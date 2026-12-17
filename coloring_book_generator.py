#!/usr/bin/env python3
"""
Adult Coloring Book Generator for Amazon KDP
Generates intricate line art designs and compiles into print-ready PDFs.

Version 2.1.0 - Enhanced Quality Assurance
- Automatic quality validation on every generated image
- Pre-flight dependency checks
- Post-generation verification
- Comprehensive error handling
- Prevents recurrence of known issues
"""

import os
import json
import time
import random
import requests
import shutil
import threading
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Tuple, Any
import logging
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Quality Assurance Constants
MIN_PRINT_WIDTH = 2550  # 8.5" at 300 DPI
MIN_PRINT_HEIGHT = 3300  # 11" at 300 DPI
REQUIRED_DPI = 300
MAX_ACCEPTABLE_COLORS = 2  # For line art (black & white only)

# Image Quality Constants
MIN_FILE_SIZE_BYTES = 10_000  # 10KB - smaller indicates generation issue
MAX_FILE_SIZE_BYTES = 10_000_000  # 10MB - larger may cause upload issues
RATE_LIMIT_DELAY_SECONDS = 2  # Delay between API calls to avoid rate limiting

# Prompt Variations (shared between generators)
PROMPT_VARIATIONS = [
    "",
    ", with extra fine details",
    ", with bold thick lines",
    ", with intricate background patterns",
    ", centered composition",
    ", full page design",
]

# API Keys (set via environment variable)
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN")
HF_TOKEN = os.environ.get("HF_TOKEN")

# Pollinations: sem chave, um pedido por vez e 45 s entre eles por IP (recusa com 402 e Retry-After);
# com a chave gratuita de enter.pollinations.ai, sem essa espera e sem o logo deles na imagem.
POLLINATIONS_INTERVALO_SEM_CHAVE = 46  # segundos entre pedidos sem chave
POLLINATIONS_INTERVALO_COM_CHAVE = 3   # segundos entre pedidos com chave
POLLINATIONS_TENTATIVAS = 5            # tentativas por página antes de desistir dela
ARQUIVO_CHAVE_POLLINATIONS = Path(__file__).parent / "pollinations_token.txt"
_trava_pollinations = threading.Lock()  # o gerador paralelo também passa por aqui: um pedido por vez
_ultimo_pedido_pollinations = [0.0]


_gerador_local_unico = None


def _gerador_local():
    """O GeradorLocal deste processo (o modelo carrega uma vez e serve todas as páginas do livro)."""
    global _gerador_local_unico
    if _gerador_local_unico is None:
        import gerador_local
        _gerador_local_unico = gerador_local.GeradorLocal()
    return _gerador_local_unico


def ler_chave_pollinations() -> Optional[str]:
    """A chave do Pollinations: a variável POLLINATIONS_TOKEN ou o arquivo pollinations_token.txt (fora do git)."""
    chave = os.environ.get("POLLINATIONS_TOKEN", "").strip()
    if not chave and ARQUIVO_CHAVE_POLLINATIONS.exists():
        chave = ARQUIVO_CHAVE_POLLINATIONS.read_text(encoding="utf-8").strip()
    return chave or None


# Cloudflare Workers AI: FLUX.1 schnell (Apache 2.0, pode vender), 10.000 "neurons" grátis por dia.
# Com 6 passos uma imagem 1024 x 1024 gasta ~77 neurons: ~130 páginas por dia de graça.
CLOUDFLARE_MODELO = "@cf/black-forest-labs/flux-1-schnell"
CLOUDFLARE_PASSOS = 6
CLOUDFLARE_TENTATIVAS = 4
ARQUIVO_CLOUDFLARE = Path(__file__).parent / "cloudflare.txt"  # fora do git: 1ª linha Account ID, 2ª o token


def ler_chaves_cloudflare() -> tuple:
    """(Account ID, token): variáveis CLOUDFLARE_ACCOUNT_ID e CLOUDFLARE_API_TOKEN (segredos do GitHub) ou o arquivo
    cloudflare.txt (no PC). (None, None) se faltar alguma."""
    conta = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not (conta and token) and ARQUIVO_CLOUDFLARE.exists():
        linhas = [l.strip() for l in ARQUIVO_CLOUDFLARE.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(linhas) >= 2:
            conta, token = linhas[0], linhas[1]
    return (conta, token) if conta and token else (None, None)


def _segundos_retry_after(valor: Optional[str]) -> float:
    """O Retry-After em segundos (aceita número ou data HTTP); inválido ou ausente vira 0."""
    if not valor:
        return 0.0
    try:
        return max(0.0, float(valor))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return max(0.0, parsedate_to_datetime(valor).timestamp() - time.time())
    except (TypeError, ValueError):
        return 0.0

# KDP Print Dimensions (in pixels at 300 DPI)
KDP_SIZES = {
    "8.5x11": (2550, 3300),      # Standard US Letter
    "8x10": (2400, 3000),         # Popular coloring book size
    "6x9": (1800, 2700),          # Trade paperback
    "8.25x8.25": (2475, 2475),    # Square format
}


# ==================== QUALITY ASSURANCE FUNCTIONS ====================

def validate_dependencies() -> Dict[str, bool]:
    """Check if all required dependencies are installed.

    Returns:
        Dict with dependency name and availability status
    """
    deps = {
        'opencv': False,
        'numpy': False,
        'PIL': False,
        'reportlab': False,
        'requests': True  # Already imported above
    }

    try:
        import cv2
        deps['opencv'] = True
        logger.debug(f"✓ OpenCV {cv2.__version__} available")
    except ImportError:
        logger.warning("✗ OpenCV not available - line art processing will be disabled")

    try:
        import numpy
        deps['numpy'] = True
        logger.debug(f"✓ NumPy {numpy.__version__} available")
    except ImportError:
        logger.warning("✗ NumPy not available - line art processing will be disabled")

    try:
        from PIL import Image
        deps['PIL'] = True
        logger.debug("✓ Pillow available")
    except ImportError:
        logger.warning("✗ Pillow not available - PDF generation may fail")

    try:
        from reportlab.pdfgen import canvas
        deps['reportlab'] = True
        logger.debug("✓ ReportLab available")
    except ImportError:
        logger.warning("✗ ReportLab not available - PDF generation will be disabled")

    return deps


def validate_image_quality(image_path: Path,
                          min_width: int = MIN_PRINT_WIDTH,
                          min_height: int = MIN_PRINT_HEIGHT,
                          check_binary: bool = True,
                          required_dpi: int = REQUIRED_DPI) -> Dict[str, Any]:
    """Validate that a generated image meets print quality standards.

    Args:
        image_path: Path to the image file
        min_width: Minimum acceptable width in pixels
        min_height: Minimum acceptable height in pixels
        check_binary: Whether to check for pure black & white
        required_dpi: Required DPI for print quality

    Returns:
        Dict with validation results and any issues found
    """
    try:
        from PIL import Image
        import numpy as np
    except ImportError:
        return {
            'valid': False,
            'error': 'PIL/NumPy not available for validation',
            'warnings': []
        }

    results = {
        'valid': True,
        'warnings': [],
        'issues': [],
        'metrics': {}
    }

    try:
        img = Image.open(image_path)
        width, height = img.size

        # Check dimensions
        results['metrics']['width'] = width
        results['metrics']['height'] = height
        results['metrics']['physical_width'] = width / required_dpi
        results['metrics']['physical_height'] = height / required_dpi

        if width < min_width or height < min_height:
            results['valid'] = False
            results['issues'].append(
                f"CRITICAL: Image too small ({width}x{height}), needs {min_width}x{min_height} for print"
            )

        # Check DPI metadata
        dpi = img.info.get('dpi', (72, 72))
        results['metrics']['dpi'] = dpi

        if dpi[0] < required_dpi or dpi[1] < required_dpi:
            results['warnings'].append(
                f"DPI metadata is {dpi}, should be {required_dpi} for print"
            )

        # Check color mode
        results['metrics']['mode'] = img.mode

        # Check binary (pure black & white) if requested
        if check_binary:
            arr = np.array(img)
            unique_colors = len(np.unique(arr))
            results['metrics']['unique_colors'] = unique_colors

            if unique_colors > MAX_ACCEPTABLE_COLORS:
                results['warnings'].append(
                    f"Image has {unique_colors} colors, expected {MAX_ACCEPTABLE_COLORS} for line art"
                )

        # Check file size (should be reasonable, not too small or huge)
        file_size = image_path.stat().st_size
        results['metrics']['file_size_kb'] = file_size / 1024

        if file_size < MIN_FILE_SIZE_BYTES:
            results['warnings'].append(
                f"File size very small ({file_size/1024:.1f}KB), may indicate generation issue"
            )
        elif file_size > MAX_FILE_SIZE_BYTES:
            results['warnings'].append(
                f"File size very large ({file_size/1024/1024:.1f}MB), may cause upload issues"
            )

        # Log validation summary
        if results['valid'] and not results['warnings']:
            logger.debug(f"✓ Quality validation passed: {image_path.name}")
        elif results['warnings']:
            logger.warning(f"⚠ Quality warnings for {image_path.name}: {', '.join(results['warnings'])}")

    except Exception as e:
        results['valid'] = False
        results['error'] = f"Validation failed: {str(e)}"
        logger.error(f"Validation error for {image_path}: {e}")

    return results


def check_system_resources() -> Dict[str, Any]:
    """Check available system resources before generation.

    Returns:
        Dict with resource availability information
    """
    import shutil

    resources = {
        'disk_space_available': True,
        'memory_available': True,
        'warnings': []
    }

    # Check disk space in output directory
    try:
        stat = shutil.disk_usage(Path.cwd())
        free_gb = stat.free / (1024**3)
        resources['free_disk_gb'] = free_gb

        if free_gb < 1:
            resources['disk_space_available'] = False
            resources['warnings'].append(f"Low disk space: {free_gb:.2f} GB free")
        elif free_gb < 5:
            resources['warnings'].append(f"Limited disk space: {free_gb:.2f} GB free")
    except Exception as e:
        resources['warnings'].append(f"Could not check disk space: {e}")

    return resources


def preflight_checks(force_lineart: bool = False) -> bool:
    """Run all pre-flight checks before generation.

    Args:
        force_lineart: Whether line art processing is required

    Returns:
        True if all critical checks pass, False otherwise
    """
    logger.info("Running pre-flight checks...")

    all_ok = True

    # Check dependencies
    deps = validate_dependencies()

    if force_lineart and not (deps['opencv'] and deps['numpy']):
        logger.error("CRITICAL: Line art processing requires OpenCV and NumPy")
        logger.error("Install with: pip install opencv-python numpy")
        all_ok = False

    # Check system resources
    resources = check_system_resources()

    if not resources['disk_space_available']:
        logger.error("CRITICAL: Insufficient disk space")
        all_ok = False

    for warning in resources.get('warnings', []):
        logger.warning(warning)

    if all_ok:
        logger.info("✓ All pre-flight checks passed")
    else:
        logger.error("✗ Pre-flight checks failed - cannot proceed")

    return all_ok


# ==================== END QUALITY ASSURANCE FUNCTIONS ====================

# ==================== THEME LOADING ====================

def load_themes(themes_file: Path = None) -> Dict[str, Dict]:
    """Load coloring book themes from JSON file.

    Args:
        themes_file: Path to themes JSON file (default: themes/themes.json)

    Returns:
        Dictionary of themes

    Raises:
        FileNotFoundError: If themes file not found
        json.JSONDecodeError: If themes file is invalid
    """
    if themes_file is None:
        # Default to themes/themes.json relative to this file
        script_dir = Path(__file__).parent
        themes_file = script_dir / "themes" / "themes.json"

    if not themes_file.exists():
        logger.error(f"Themes file not found: {themes_file}")
        raise FileNotFoundError(f"Themes file not found: {themes_file}")

    try:
        with open(themes_file, 'r', encoding='utf-8') as f:
            themes = json.load(f)
        logger.debug(f"Loaded {len(themes)} themes from {themes_file}")
        return themes
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in themes file: {e}")
        raise


# Load themes at module level
try:
    THEMES = load_themes()
except FileNotFoundError:
    logger.warning("Themes file not found, using empty themes dict")
    THEMES = {}
except Exception as e:
    logger.warning(f"Error loading themes: {e}, using empty themes dict")
    THEMES = {}

# ==================== END THEME LOADING ====================

# Legacy theme data replaced with JSON configuration
# THEMES dictionary moved to themes/themes.json for easier maintenance



# --- Conversão para traço -------------------------------------------------------------------
# Largura mínima do traço na página final (pixels a 300 dpi) para cada método.
LARGURA_TRACO = {"enhanced": 11, "standard": 7, "detailed": 4}
# Desenho que já vem como traço (pouco cinza): só limpa e engrossa linhas finas demais (pixels a 300 dpi)
LARGURA_TRACO_PRONTO = {"enhanced": 6, "standard": 5, "detailed": 3}
LIMITE_MEIOS_TONS = 0.30  # fração de pixels cinza (nem branco nem preto) abaixo da qual o desenho pode ser traço
LIMITE_AREAS_CINZA = 0.01  # ...e quase nenhuma área cinza larga (pintura ou sombra)
TONS = 4  # quantos tons de cinza separam as regiões do desenho
MARGEM_PAGINA_POL = 0.5  # área livre em volta do desenho (a KDP pede no mínimo 0,375 pol)


def _encaixar(largura: int, altura: int, target_size: tuple):
    """Tamanho e posição do desenho na página: sem esticar, com a margem de MARGEM_PAGINA_POL."""
    pag_l, pag_a = target_size
    margem = int(round(MARGEM_PAGINA_POL * 300 * pag_l / 2550))
    fator = min((pag_l - 2 * margem) / largura, (pag_a - 2 * margem) / altura)
    novo_l, novo_a = max(1, int(round(largura * fator))), max(1, int(round(altura * fator)))
    return novo_l, novo_a, (pag_l - novo_l) // 2, (pag_a - novo_a) // 2


def _traco_pronto(cinza, method: str, target_size: tuple):
    """Desenho que já é traço: amplia suave, separa preto e branco, tira sujeira e engrossa só linhas finas demais."""
    import cv2
    import numpy as np

    altura, largura = cinza.shape
    novo_l, novo_a, x0, y0 = _encaixar(largura, altura, target_size)
    grande = cv2.resize(cinza, (novo_l, novo_a), interpolation=cv2.INTER_CUBIC)
    otsu, _ = cv2.threshold(grande, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    limite = min(max(otsu, 110), 170)
    tinta = (grande < limite).astype(np.uint8)
    # sujeira: pontinhos soltos menores que ~1 mm²
    n, rot, stats, _ = cv2.connectedComponentsWithStats(tinta, connectivity=8)
    manter = np.zeros(n, bool)
    manter[1:] = stats[1:, cv2.CC_STAT_AREA] >= 120
    tinta = manter[rot].astype(np.uint8)
    alvo = LARGURA_TRACO_PRONTO.get(method, LARGURA_TRACO_PRONTO["standard"])
    disco = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (alvo, alvo))
    finas = tinta & (1 - cv2.morphologyEx(tinta, cv2.MORPH_OPEN, disco))
    tinta = tinta | cv2.dilate(finas, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    tinta = (cv2.GaussianBlur(tinta * 255, (0, 0), 1.0) >= 128).astype(np.uint8)
    pag_l, pag_a = target_size
    pagina = np.full((pag_a, pag_l), 255, np.uint8)
    pagina[y0:y0 + novo_a, x0:x0 + novo_l][tinta > 0] = 0
    return pagina


def extrair_traco(img, method: str = "enhanced", target_size: tuple = (2550, 3300)):
    """Transforma a imagem da IA em traço preto e branco, pronto para colorir.

    - Separa a imagem em poucos tons; a borda entre dois tons vira linha. Funciona com desenho
      só de traço e com desenho sombreado (a IA às vezes ignora o pedido de "só traço").
    - Linhas pretas finas e áreas pretas pequenas (pupilas) ficam cheias, sem virar linha dupla.
    - Manchas pretas grandes (cabelo, capa) viram só o contorno, para poder colorir dentro.
    - Tira sujeira, fecha falhas pequenas, engrossa o traço até a largura do método.
    - Encaixa o desenho na página sem esticar, com margem branca em volta.
    Devolve uma matriz uint8 (0 = tinta, 255 = papel) do tamanho target_size.
    """
    import cv2
    import numpy as np

    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    altura, largura = img.shape[:2]
    escala_px = max(altura, largura) / 1024.0  # 1.0 para uma imagem de ~1024 px

    # 0. A IA já entregou traço pronto (fundo branco, linhas pretas, quase nada de cinza)? Então só limpa:
    #    separar por tons estragaria o desenho (borra hachuras e detalhes finos).
    #    No traço, o cinza é só a borda suave das linhas e hachuras finas; áreas cinza largas (pintura, sombra)
    #    sobrevivem a uma erosão de 9 px e mandam para o caminho dos tons.
    cinza_original = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    meio = ((cinza_original > 60) & (cinza_original < 200)).astype(np.uint8)
    areas_cinza = cv2.erode(meio, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    if meio.mean() < LIMITE_MEIOS_TONS and areas_cinza.mean() < LIMITE_AREAS_CINZA:
        return _traco_pronto(cinza_original, method, target_size)

    # 1. Separa a imagem em poucos tons (preto, cinzas, branco). Desenho só de traço ou com sombra,
    #    as áreas de mesmo tom viram regiões; a linha da página nasce da borda entre elas.
    suave = cv2.bilateralFilter(img, 9, 50, 50)
    suave = cv2.bilateralFilter(suave, 9, 50, 50)
    cinza = cv2.cvtColor(suave, cv2.COLOR_BGR2GRAY)
    amostra = cinza.reshape(-1, 1).astype(np.float32)
    criterio = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(7)
    _, rotulos, centros = cv2.kmeans(amostra, TONS, None, criterio, 3, cv2.KMEANS_PP_CENTERS)
    ordem = np.argsort(np.argsort(centros.ravel()))  # 0 = tom mais escuro
    tons = ordem[rotulos.ravel()].reshape(cinza.shape).astype(np.uint8)
    centros_ordenados = np.sort(centros.ravel())
    # regiões pequenas demais somem no tom da vizinhança
    tons = cv2.medianBlur(tons, 5)
    tons = cv2.medianBlur(tons, 5)

    # 2. Tinta fina: o tom mais escuro (se for escuro de verdade) em partes finas fica cheio, como está
    #    (linhas do desenho, pupilas). Manchas escuras grossas (cabelo, capa) ficam só com o contorno.
    tinta = np.zeros(cinza.shape, np.uint8)
    if centros_ordenados[0] < 110:
        escuro = (tons == 0).astype(np.uint8)
        dist = cv2.distanceTransform(escuro, cv2.DIST_L2, 5)
        grossa = max(6.0, 0.03 * max(altura, largura))
        n, rot = cv2.connectedComponents(escuro)
        maximos = np.zeros(n, np.float32)
        np.maximum.at(maximos, rot.ravel(), dist.ravel())
        tinta = ((maximos <= grossa)[rot] & (escuro > 0)).astype(np.uint8)
        tons[tinta > 0] = 255  # a tinta fina não conta como região (senão a linha sai dupla)

    # 3. Linha na borda entre dois tons diferentes (fora da tinta fina).
    bordas = np.zeros(cinza.shape, np.uint8)
    bordas[:, 1:] |= (tons[:, 1:] != tons[:, :-1])
    bordas[1:, :] |= (tons[1:, :] != tons[:-1, :])
    bordas[tons == 255] = 0
    perto_da_tinta = cv2.dilate(tinta, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    bordas[(perto_da_tinta > 0) & (tinta == 0)] = 0
    bordas = cv2.dilate(bordas, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))  # 1 px some ao ampliar

    traco = tinta | bordas

    # 4. Tira sujeira (pedacinhos soltos) e fecha falhas pequenas.
    traco = cv2.morphologyEx(traco, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    n, rot, stats, _ = cv2.connectedComponentsWithStats(traco, connectivity=8)
    area_min = int(40 * escala_px * escala_px)
    manter = np.zeros(n, bool)
    manter[1:] = stats[1:, cv2.CC_STAT_AREA] >= area_min
    traco = manter[rot].astype(np.uint8)

    # 5. Encaixa na página sem esticar, com margem.
    pag_l, pag_a = target_size
    margem = int(round(MARGEM_PAGINA_POL * 300 * pag_l / 2550))
    fator = min((pag_l - 2 * margem) / largura, (pag_a - 2 * margem) / altura)
    novo_l, novo_a = max(1, int(round(largura * fator))), max(1, int(round(altura * fator)))
    grande = cv2.resize(traco * 255, (novo_l, novo_a), interpolation=cv2.INTER_LINEAR)
    grande = cv2.GaussianBlur(grande, (0, 0), max(0.8, fator * 0.5))
    grande = (grande >= 128).astype(np.uint8)

    # 6. Engrossa só as partes mais finas que a largura do método (o que já é grosso fica como está).
    alvo = LARGURA_TRACO.get(method, LARGURA_TRACO["standard"])
    disco = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (alvo, alvo))
    finas = grande & (1 - cv2.morphologyEx(grande, cv2.MORPH_OPEN, disco))
    grande = grande | cv2.dilate(finas, disco)
    # bordas redondas, sem calombos nem serrilhado
    grande = cv2.medianBlur(grande * 255, 5)
    grande = (cv2.GaussianBlur(grande, (0, 0), 1.2) >= 128).astype(np.uint8)

    pagina = np.full((pag_a, pag_l), 255, np.uint8)
    x0, y0 = (pag_l - novo_l) // 2, (pag_a - novo_a) // 2
    pagina[y0:y0 + novo_a, x0:x0 + novo_l][grande > 0] = 0
    return pagina


class ColoringBookGenerator:
    """Generate adult coloring book pages using AI."""

    def __init__(self, output_dir: str = "output", backend: str = "huggingface", force_lineart: bool = False, lineart_method: str = "enhanced"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.api_token = REPLICATE_API_TOKEN
        self.hf_token = HF_TOKEN
        self.backend = backend  # "huggingface", "pollinations", or "replicate"
        self.force_lineart = force_lineart  # Post-process to pure B&W line art
        self.lineart_method = lineart_method  # "enhanced", "standard", or "detailed"
        self._ultima_semente = None  # semente da última página do gerador local (vai para o metadata)

    def generate_image_replicate(self, prompt: str, size: tuple = (2550, 3300)) -> Optional[str]:
        """Generate a coloring page using Replicate API."""

        # Enhanced prompt for line art
        full_prompt = f"{prompt}, black and white line art, no shading, no gradients, no gray tones, pure black lines on pure white background, high contrast, suitable for coloring, clean crisp lines, 300 DPI print quality"

        negative_prompt = "color, colored, shading, gradient, gray, grayscale, shadows, blur, low quality, photograph, realistic, 3d render"

        try:
            # Using SDXL for high quality line art
            response = requests.post(
                "https://api.replicate.com/v1/predictions",
                headers={
                    "Authorization": f"Token {self.api_token}",
                    "Content-Type": "application/json"
                },
                json={
                    "version": "39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",  # SDXL
                    "input": {
                        "prompt": full_prompt,
                        "negative_prompt": negative_prompt,
                        "width": min(size[0], 1024),  # SDXL max
                        "height": min(size[1], 1024),
                        "num_inference_steps": 30,
                        "guidance_scale": 7.5,
                    }
                },
                timeout=30
            )

            if response.status_code != 201:
                logger.error(f"API error: {response.status_code} - {response.text}")
                return None

            prediction = response.json()
            prediction_id = prediction["id"]

            # Poll for completion
            for _ in range(60):  # 5 minute timeout
                time.sleep(5)

                status_response = requests.get(
                    f"https://api.replicate.com/v1/predictions/{prediction_id}",
                    headers={"Authorization": f"Token {self.api_token}"},
                    timeout=30
                )

                if status_response.status_code == 200:
                    result = status_response.json()
                    if result["status"] == "succeeded":
                        output = result.get("output")
                        if output:
                            return output[0] if isinstance(output, list) else output
                    elif result["status"] == "failed":
                        logger.error(f"Generation failed: {result.get('error')}")
                        return None

            logger.error("Generation timed out")
            return None

        except Exception as e:
            logger.error(f"Error generating image: {e}")
            return None

    def generate_image_local(self, prompt: str, size: tuple = (896, 1152), semente: Optional[int] = None) -> Optional[bytes]:
        """Gera a página na placa NVIDIA deste computador (SDXL + Lightning), sem API. Erro: registra e devolve None."""
        import gerador_local
        if self.force_lineart:
            full_prompt = (f"{gerador_local.GATILHO_LORA}, {prompt}, black and white line art, thick clean outlines, "
                           "simple shapes, white background, no shading, no gray, no black fill, no text")
        else:
            full_prompt = (f"{gerador_local.GATILHO_LORA}, {prompt}, coloring book page, thick black outlines, "
                           "pure white background, no shading, no gray, no black fill, no text")
        try:
            logger.info("  Gerando no seu computador (SDXL + Lightning)...")
            dados, self._ultima_semente = _gerador_local().gerar(full_prompt, semente=semente)
            logger.info(f"  Success! Got {len(dados)} bytes (semente {self._ultima_semente})")
            return dados
        except gerador_local.ErroGeradorLocal as e:
            logger.error(f"  {e}")
            return None
        except Exception as e:  # noqa: BLE001 - erro inesperado perde só esta página, nunca o livro
            logger.error(f"  Erro inesperado no gerador local: {e}")
            return None

    def generate_image_cloudflare(self, prompt: str, semente: Optional[int] = None) -> Optional[bytes]:
        """Gera a página no Cloudflare Workers AI (FLUX.1 schnell): segundos por imagem, cota grátis diária."""
        import base64
        conta, token = ler_chaves_cloudflare()
        if not conta:
            logger.error("  Cloudflare sem chaves: defina CLOUDFLARE_ACCOUNT_ID e CLOUDFLARE_API_TOKEN (segredos do GitHub) "
                         "ou crie cloudflare.txt (1ª linha o Account ID, 2ª o token).")
            return None
        full_prompt = (f"{prompt}, black and white coloring book page, clean bold black outlines, line art only, "
                       "white background, no shading, no gray, no color, no black fill, no text")
        corpo = {"prompt": full_prompt[:2048], "steps": CLOUDFLARE_PASSOS}
        if semente is not None:
            corpo["seed"] = int(semente)
        url = f"https://api.cloudflare.com/client/v4/accounts/{conta}/ai/run/{CLOUDFLARE_MODELO}"
        for tentativa in range(1, CLOUDFLARE_TENTATIVAS + 1):
            try:
                r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=corpo, timeout=120)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                logger.warning(f"  Cloudflare sem resposta ({type(e).__name__}); tentando de novo")
                time.sleep(3 * tentativa)
                continue
            if r.status_code == 200:
                try:
                    dados = base64.b64decode(r.json()["result"]["image"])
                except (ValueError, KeyError, TypeError) as e:
                    logger.warning(f"  Cloudflare respondeu sem imagem ({e}); tentando de novo")
                    continue
                logger.info(f"  Success! Got {len(dados)} bytes (Cloudflare)")
                return dados
            texto = r.text[:300]
            if "daily free allocation" in texto or (r.status_code == 429 and "neurons" in texto.lower()):
                logger.error("  Cloudflare: acabou a cota grátis do dia (10.000 neurons, ~130 páginas). "
                             "Ela volta à meia-noite UTC (21h em Brasília).")
                return None
            if r.status_code == 429 or r.status_code >= 500:
                logger.warning(f"  Cloudflare ocupado ({r.status_code}); tentando de novo")
                time.sleep(3 * tentativa)
                continue
            logger.error(f"  Cloudflare recusou ({r.status_code}): {texto}")
            return None
        logger.error(f"  Cloudflare: desisti depois de {CLOUDFLARE_TENTATIVAS} tentativas")
        return None

    def generate_image_pollinations(self, prompt: str, size: tuple = (1024, 1024)) -> Optional[bytes]:
        """Generate a coloring page using Pollinations.ai (completely free, no API key)."""
        import urllib.parse

        # IMPROVED: Generate high-contrast images that convert well to line art
        # Instead of trying to force the AI to make line art, we generate clear images
        # and convert them with our enhanced edge detection
        if self.force_lineart:
            # A conversão aproveita as linhas pretas da imagem: pede o desenho já em traço
            full_prompt = f"{prompt}, black and white line art, clean bold outlines, simple shapes, white background, coloring book page, no shading, no text"
        else:
            # Traditional approach for direct line art generation
            full_prompt = f"{prompt}, BOLD AND EASY coloring book style, EXTRA THICK black outlines, LARGE simple shapes, MINIMAL detail, pure black lines on white background, NO shading NO gradients NO gray tones, simple chunky shapes easy to color, thick bold lineart, cartoon style simplicity, big areas to fill with color, no intricate patterns, no fine details"

        chave = ler_chave_pollinations()
        if not chave:
            # Sem chave o Pollinations põe o logo dele na imagem (ignora nologo), e a KDP recusa página com logo.
            logger.error("  Pollinations sem chave: as páginas sairiam com a marca d'água do Pollinations. "
                         "Crie a chave grátis em enter.pollinations.ai e salve em pollinations_token.txt, "
                         "ou use o gerador local (--backend local).")
            return None
        caminho = urllib.parse.quote(full_prompt)
        # com a chave gratuita (enter.pollinations.ai): sem logo e sem a espera longa; a chave vai só no cabeçalho
        url = f"https://gen.pollinations.ai/image/{caminho}?width={size[0]}&height={size[1]}&nologo=true&model=flux"
        cabecalhos = {"Authorization": f"Bearer {chave}"}
        intervalo = POLLINATIONS_INTERVALO_COM_CHAVE

        for tentativa in range(1, POLLINATIONS_TENTATIVAS + 1):
            espera = intervalo
            with _trava_pollinations:
                # sem chave, o Pollinations aceita um pedido por vez, com 45 s entre eles (por IP)
                falta = _ultimo_pedido_pollinations[0] + intervalo - time.time()
                if falta > 0:
                    logger.info(f"  Aguardando {falta:.0f}s pelo Pollinations...")
                    time.sleep(falta)
                _ultimo_pedido_pollinations[0] = time.time()
                try:
                    logger.info(f"  Requesting from Pollinations.ai (tentativa {tentativa}/{POLLINATIONS_TENTATIVAS})...")
                    response = requests.get(url, headers=cabecalhos, timeout=180)
                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                    logger.warning(f"  Pollinations sem resposta ({type(e).__name__}); tentando de novo")
                    _ultimo_pedido_pollinations[0] = time.time()
                    continue
                _ultimo_pedido_pollinations[0] = time.time()

            tipo = response.headers.get('content-type', '')
            if response.status_code == 200 and 'image' in tipo and len(response.content) > 10000:
                logger.info(f"  Success! Got {len(response.content)} bytes")
                return response.content
            if response.status_code == 200:
                logger.warning(f"  Pollinations respondeu sem imagem ({tipo}); tentando de novo")
                continue
            if response.status_code in (402, 429) or response.status_code >= 500:
                espera = max(intervalo, _segundos_retry_after(response.headers.get('Retry-After')))
                logger.warning(f"  Pollinations recusou agora ({response.status_code}); nova tentativa em {espera:.0f}s")
                with _trava_pollinations:
                    # empurra o próximo pedido (desta e de outras páginas) para depois da espera pedida
                    _ultimo_pedido_pollinations[0] = time.time() + espera - intervalo
                continue
            logger.warning(f"  Pollinations error: {response.status_code} (não adianta tentar de novo)")
            return None

        logger.warning(f"  Pollinations: desisti depois de {POLLINATIONS_TENTATIVAS} tentativas")
        return None

    def generate_image_huggingface(self, prompt: str, size: tuple = (1024, 1024)) -> Optional[bytes]:
        """Generate a coloring page using HuggingFace free inference API."""

        # Enhanced prompt for line art - STRONG enforcement
        full_prompt = f"{prompt}, pure black ink lines on pure white paper, adult coloring book page, clean vector line art, no fills, no shading, no gradients, no gray, no halftones, only black outlines on white, high contrast linework, professional coloring book illustration, thick clean outlines ready for coloring"

        negative_prompt = "color, colored, red, blue, green, yellow, orange, purple, pink, shading, gradient, gray, grayscale, shadows, blur, photograph, realistic, 3d render, painted, watercolor, text, words, letters, writing, caption, label, signature, logo"

        # Try the new router API with different models
        models = [
            "black-forest-labs/FLUX.1-schnell",
            "stabilityai/stable-diffusion-xl-base-1.0",
            "stabilityai/stable-diffusion-2-1",
        ]

        for model in models:
            try:
                logger.info(f"  Trying model: {model}")

                # Use new router.huggingface.co endpoint
                response = requests.post(
                    f"https://router.huggingface.co/hf-inference/models/{model}",
                    headers={
                        "Authorization": f"Bearer {self.hf_token}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "inputs": full_prompt,
                        "parameters": {
                            "negative_prompt": negative_prompt,
                            "num_inference_steps": 25,
                            "guidance_scale": 7.5,
                        }
                    },
                    timeout=180
                )

                if response.status_code == 200:
                    # Response is the image bytes directly
                    content_type = response.headers.get('content-type', '')
                    if 'image' in content_type:
                        logger.info(f"  Success with {model}")
                        return response.content
                    else:
                        logger.warning(f"  Unexpected response type: {content_type}")
                elif response.status_code == 503:
                    # Model loading, wait and retry
                    logger.info(f"  Model loading, waiting...")
                    time.sleep(30)
                    # Retry same model
                    response = requests.post(
                        f"https://router.huggingface.co/hf-inference/models/{model}",
                        headers={
                            "Authorization": f"Bearer {self.hf_token}",
                            "Content-Type": "application/json"
                        },
                        json={"inputs": full_prompt},
                        timeout=180
                    )
                    if response.status_code == 200 and 'image' in response.headers.get('content-type', ''):
                        return response.content
                else:
                    logger.warning(f"  Model {model} failed: {response.status_code} - {response.text[:300]}")

            except requests.exceptions.Timeout:
                logger.warning(f"  Model {model} timed out")
            except Exception as e:
                logger.warning(f"  Model {model} error: {e}")

        return None

    def upscale_to_print_quality(self, image_bytes: bytes, target_size: tuple = (2550, 3300)) -> bytes:
        """Upscale image to print quality resolution if needed.

        Args:
            image_bytes: Input image as bytes
            target_size: Target size for print (default: 8.5x11" at 300 DPI)

        Returns:
            Upscaled image as bytes

        Raises:
            RuntimeError: If upscaling fails critically (prevents bad outputs)
        """
        try:
            import cv2
            import numpy as np
            from PIL import Image
            from io import BytesIO

            # Load image
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            if img is None:
                logger.error("CRITICAL: Failed to decode image for upscaling")
                raise RuntimeError("Image decode failed - cannot ensure print quality")

            original_size = (img.shape[1], img.shape[0])

            # Check if upscaling needed
            if img.shape[0] < target_size[1] or img.shape[1] < target_size[0]:
                logger.info(f"  Upscaling from {img.shape[1]}x{img.shape[0]} to {target_size[0]}x{target_size[1]} for print quality")
                img = cv2.resize(img, target_size, interpolation=cv2.INTER_LANCZOS4)

                # QUALITY ASSURANCE: Verify upscaling actually worked
                if img.shape[1] != target_size[0] or img.shape[0] != target_size[1]:
                    logger.error(f"CRITICAL: Upscaling failed - got {img.shape[1]}x{img.shape[0]}, expected {target_size}")
                    raise RuntimeError("Upscaling verification failed")

                # Convert to PIL and save with DPI
                pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                pil_img.info['dpi'] = (300, 300)

                output = BytesIO()
                pil_img.save(output, format='PNG', dpi=(300, 300))

                # QUALITY ASSURANCE: Verify DPI was set
                output.seek(0)
                verify_img = Image.open(output)
                actual_dpi = verify_img.info.get('dpi', (0, 0))
                if actual_dpi[0] < 300 or actual_dpi[1] < 300:
                    logger.warning(f"DPI metadata issue: got {actual_dpi}, expected (300, 300)")

                output.seek(0)
                return output.getvalue()
            else:
                # Image already large enough, just set DPI metadata
                pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                output = BytesIO()
                pil_img.save(output, format='PNG', dpi=(300, 300))
                return output.getvalue()

        except ImportError as e:
            logger.error(f"CRITICAL: Missing dependencies for upscaling: {e}")
            logger.error("Cannot guarantee print quality without OpenCV/NumPy/Pillow")
            raise RuntimeError("Missing required dependencies - install opencv-python numpy Pillow")
        except Exception as e:
            logger.error(f"CRITICAL: Upscaling failed: {e}")
            logger.error("This means the image WILL NOT meet print quality standards!")
            raise RuntimeError(f"Upscaling failed critically: {e}")

    def convert_to_coloring_page(self, image_bytes: bytes, method: str = "enhanced",
                                 target_size: tuple = (2550, 3300)) -> bytes:
        """Post-process image to enforce pure black & white line art.

        Args:
            image_bytes: Input image as bytes
            method: 'enhanced' (thick bold lines), 'standard' (normal), or 'detailed' (fine lines)
            target_size: Target size for print (default: 8.5x11" at 300 DPI)

        Returns:
            Processed image as bytes

        Raises:
            RuntimeError: If processing fails critically
        """
        try:
            import cv2
            import numpy as np
            from io import BytesIO
            from PIL import Image

            # Load image from bytes
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            if img is None:
                logger.error("CRITICAL: Failed to decode image for line art conversion")
                raise RuntimeError("Image decode failed during line art conversion")

            # Traço: usa as linhas da IA, encaixa na página sem esticar (ver extrair_traco)
            result = extrair_traco(img, method=method, target_size=target_size)

            # Final cleanup: ensure pure white background
            # Anything not pure black becomes white
            _, result = cv2.threshold(result, 250, 255, cv2.THRESH_BINARY)

            # QUALITY ASSURANCE: Verify pure binary output
            unique_values = len(np.unique(result))
            if unique_values > MAX_ACCEPTABLE_COLORS:
                logger.warning(f"Line art has {unique_values} colors instead of 2 - applying stronger threshold")
                # Apply more aggressive binarization
                _, result = cv2.threshold(result, 127, 255, cv2.THRESH_BINARY)
                unique_values = len(np.unique(result))
                if unique_values > MAX_ACCEPTABLE_COLORS:
                    logger.error(f"CRITICAL: Could not achieve pure binary output ({unique_values} colors)")

            # Convert to PIL to set DPI metadata
            pil_img = Image.fromarray(result)
            pil_img.info['dpi'] = (300, 300)  # Set 300 DPI for print quality

            # Save to bytes with DPI metadata
            output = BytesIO()
            pil_img.save(output, format='PNG', dpi=(300, 300))

            # QUALITY ASSURANCE: Verify final output
            output.seek(0)
            verify_img = Image.open(output)
            final_size = verify_img.size
            final_dpi = verify_img.info.get('dpi', (0, 0))

            if final_size[0] != target_size[0] or final_size[1] != target_size[1]:
                logger.error(f"CRITICAL: Final image size wrong: {final_size} vs {target_size}")
                raise RuntimeError("Line art conversion produced wrong size output")

            if final_dpi[0] < 300 or final_dpi[1] < 300:
                logger.warning(f"DPI metadata may not be set correctly: {final_dpi}")

            output.seek(0)
            return output.getvalue()

        except ImportError:
            logger.error("CRITICAL: OpenCV not installed - cannot do line art conversion")
            logger.error("Install with: pip install opencv-python numpy")
            raise RuntimeError("Missing dependencies for line art conversion")
        except RuntimeError:
            # Re-raise runtime errors (our own quality checks)
            raise
        except Exception as e:
            logger.error(f"CRITICAL: Line art conversion failed: {e}")
            raise RuntimeError(f"Line art conversion failed: {e}")

    def download_image(self, url: str, filepath: Path) -> bool:
        """Download image from URL."""
        try:
            response = requests.get(url, timeout=60)
            if response.status_code == 200:
                filepath.write_bytes(response.content)
                return True
        except Exception as e:
            logger.error(f"Error downloading image: {e}")
        return False

    def _generate_image_bytes(self, prompt: str, size: tuple = (1536, 1536)) -> Optional[bytes]:
        """Generate image bytes using configured backend.

        Centralized backend selection logic shared between generators.

        Args:
            prompt: Image generation prompt
            size: Image size tuple (width, height)

        Returns:
            Image bytes on success, None on failure
        """
        if self.backend == "local":
            return self.generate_image_local(prompt)
        elif self.backend == "cloudflare":
            return self.generate_image_cloudflare(prompt)
        elif self.backend == "pollinations":
            return self.generate_image_pollinations(prompt, size=size)
        elif self.backend == "huggingface":
            return self.generate_image_huggingface(prompt)
        else:  # replicate
            import tempfile
            import uuid
            image_url = self.generate_image_replicate(prompt)
            if image_url:
                # Download to temp file then read bytes
                temp_path = Path(tempfile.gettempdir()) / f"temp_{uuid.uuid4()}.png"
                try:
                    if self.download_image(image_url, temp_path):
                        image_bytes = temp_path.read_bytes()
                        temp_path.unlink()  # Clean up
                        return image_bytes
                except Exception as e:
                    logger.error(f"Error reading temp image: {e}")
                    if temp_path.exists():
                        temp_path.unlink()
            return None

    def _post_process_image(self, image_bytes: bytes) -> bytes:
        """Post-process image (upscaling and/or line art).

        Extracted helper method to reduce code duplication.

        Args:
            image_bytes: Raw image bytes from generation

        Returns:
            Processed image bytes
        """
        if self.force_lineart:
            return self.convert_to_coloring_page(image_bytes, method=self.lineart_method)
        else:
            return self.upscale_to_print_quality(image_bytes)

    def _save_book_metadata(self, book_dir: Path, title: str, theme: str,
                           num_pages: int, generated_pages: list, timestamp: str):
        """Save book metadata to JSON file.

        Extracted helper method for better organization.

        Args:
            book_dir: Book directory path
            title: Book title
            theme: Theme name
            num_pages: Total pages requested
            generated_pages: List of successfully generated pages
            timestamp: Generation timestamp
        """
        metadata = {
            "title": title,
            "theme": theme,
            "pages": num_pages,
            "generated": len(generated_pages),
            "timestamp": timestamp,
            "pages_data": generated_pages
        }

        metadata_file = book_dir / "metadata.json"
        metadata_file.write_text(json.dumps(metadata, indent=2))

    def generate_book(self, theme: str, num_pages: int = 30, book_title: str = None) -> Path:
        """Generate a complete coloring book."""

        # PRE-FLIGHT CHECKS: Ensure system is ready
        if not preflight_checks(force_lineart=self.force_lineart):
            raise RuntimeError("Pre-flight checks failed - cannot generate book safely")

        if theme not in THEMES:
            raise ValueError(f"Unknown theme: {theme}. Available: {list(THEMES.keys())}")

        theme_data = THEMES[theme]
        title = book_title or theme_data["name"]
        safe_title = title.replace(" ", "_").replace(":", "")

        # Create book directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        book_dir = self.output_dir / f"{safe_title}_{timestamp}"
        book_dir.mkdir(parents=True, exist_ok=True)
        images_dir = book_dir / "images"
        images_dir.mkdir(exist_ok=True)

        logger.info(f"Generating coloring book: {title}")
        logger.info(f"Theme: {theme}, Pages: {num_pages}")
        logger.info(f"Output: {book_dir}")

        # Generate pages
        prompts = theme_data["prompts"]
        generated = []

        for i in range(num_pages):
            prompt = prompts[i % len(prompts)]

            # Add variety using shared variations
            prompt += random.choice(PROMPT_VARIATIONS)

            logger.info(f"Generating page {i+1}/{num_pages}...")

            image_path = images_dir / f"page_{i+1:03d}.png"
            success = False

            # Generate image using centralized backend logic
            image_bytes = self._generate_image_bytes(prompt, size=(1536, 1536))
            if image_bytes:
                # Post-process (upscale and/or convert to line art)
                image_bytes = self._post_process_image(image_bytes)
                image_path.write_bytes(image_bytes)
                success = True

            if success:
                # QUALITY ASSURANCE: Validate the generated image
                validation = validate_image_quality(
                    image_path,
                    check_binary=self.force_lineart
                )

                if not validation['valid']:
                    logger.error(f"  ✗ Quality validation FAILED for {image_path.name}")
                    for issue in validation.get('issues', []):
                        logger.error(f"    - {issue}")
                    logger.error("  This is a CRITICAL error - image will not print correctly!")
                    # Don't add to generated list if validation fails critically
                    success = False
                elif validation.get('warnings'):
                    logger.warning(f"  ⚠ Quality warnings for {image_path.name}:")
                    for warning in validation['warnings']:
                        logger.warning(f"    - {warning}")

                if success:
                    # Add metrics to metadata
                    page_data = {
                        "page": i + 1,
                        "prompt": prompt,
                        "file": str(image_path.name),
                        "quality_metrics": validation.get('metrics', {})
                    }
                    if self.backend == "local" and getattr(self, "_ultima_semente", None) is not None:
                        page_data["seed"] = self._ultima_semente
                    generated.append(page_data)
                    logger.info(f"  ✓ Saved and validated: {image_path.name}")
            else:
                logger.warning(f"  ✗ Failed to generate page {i+1}")

            # Rate limiting
            time.sleep(2)

        # Save metadata using helper method
        self._save_book_metadata(book_dir, title, theme, num_pages, generated, timestamp)

        logger.info(f"Generated {len(generated)}/{num_pages} pages")
        logger.info(f"Book saved to: {book_dir}")

        return book_dir

    def create_pdf(self, book_dir: Path, size: str = "8.5x11") -> Optional[Path]:
        """Compile images into a print-ready PDF."""
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.pdfgen import canvas
            from reportlab.lib.units import inch
            from PIL import Image
        except ImportError:
            logger.error("Install reportlab and Pillow: pip install reportlab Pillow")
            return None

        images_dir = book_dir / "images"
        if not images_dir.exists():
            logger.error(f"Images directory not found: {images_dir}")
            return None

        # Get all images
        images = sorted(images_dir.glob("*.png"))
        if not images:
            logger.error("No images found")
            return None

        # Load metadata
        metadata_file = book_dir / "metadata.json"
        if metadata_file.exists():
            metadata = json.loads(metadata_file.read_text())
            title = metadata.get("title", "Coloring Book")
        else:
            title = "Coloring Book"

        # Create PDF
        pdf_path = book_dir / f"{title.replace(' ', '_')}.pdf"

        # Use letter size for KDP
        page_width, page_height = letter

        c = canvas.Canvas(str(pdf_path), pagesize=letter)

        # Add title page
        c.setFont("Helvetica-Bold", 36)
        c.drawCentredString(page_width/2, page_height/2 + 50, title)
        c.setFont("Helvetica", 18)
        c.drawCentredString(page_width/2, page_height/2 - 20, "Adult Coloring Book")
        c.showPage()

        # Add coloring pages
        margin = 0.5 * inch
        content_width = page_width - 2 * margin
        content_height = page_height - 2 * margin

        for img_path in images:
            try:
                img = Image.open(img_path)
                img_width, img_height = img.size

                # Calculate scaling to fit page
                scale = min(content_width / img_width, content_height / img_height)
                new_width = img_width * scale
                new_height = img_height * scale

                # Center on page
                x = (page_width - new_width) / 2
                y = (page_height - new_height) / 2

                c.drawImage(str(img_path), x, y, new_width, new_height)
                c.showPage()

            except Exception as e:
                logger.error(f"Error adding {img_path}: {e}")

        c.save()
        logger.info(f"PDF created: {pdf_path}")

        return pdf_path


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Generate Adult Coloring Books for KDP")
    parser.add_argument("--theme", choices=list(THEMES.keys()), default="mandalas",
                       help="Coloring book theme")
    parser.add_argument("--pages", type=int, default=30,
                       help="Number of pages (default: 30)")
    parser.add_argument("--title", type=str, default=None,
                       help="Custom book title")
    parser.add_argument("--output", type=str, default="output",
                       help="Output directory")
    parser.add_argument("--pdf", action="store_true",
                       help="Also create PDF")
    parser.add_argument("--list-themes", action="store_true",
                       help="List available themes")
    parser.add_argument("--backend", choices=["local", "cloudflare", "pollinations", "huggingface", "replicate"], default="local",
                       help="Image generation backend (default: local - SDXL + Lightning na placa NVIDIA, sem API)")
    parser.add_argument("--check-local", action="store_true",
                       help="Mostra se o gerador local (placa, bibliotecas e modelos) está pronto e sai")
    parser.add_argument("--force-lineart", action="store_true",
                       help="Post-process images to pure black & white line art using edge detection")
    parser.add_argument("--lineart-method", choices=["enhanced", "standard", "detailed"], default="enhanced",
                       help="Line art extraction method: enhanced (thick bold lines), standard (balanced), detailed (fine lines)")

    args = parser.parse_args()

    if args.check_local:
        import gerador_local
        situacao = gerador_local.situacao()
        for chave, valor in situacao.items():
            print(f"{chave}: {valor}")
        sys.exit(0 if situacao["pronto"] else 1)

    if args.list_themes:
        print("\nAvailable Themes:")
        print("-" * 40)
        for key, data in THEMES.items():
            print(f"  {key}: {data['name']}")
            print(f"    Prompts: {len(data['prompts'])}")
        return

    generator = ColoringBookGenerator(
        output_dir=args.output,
        backend=args.backend,
        force_lineart=args.force_lineart,
        lineart_method=args.lineart_method
    )

    book_dir = generator.generate_book(
        theme=args.theme,
        num_pages=args.pages,
        book_title=args.title
    )

    if args.pdf and book_dir:
        generator.create_pdf(book_dir)


if __name__ == "__main__":
    main()
