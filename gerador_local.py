"""Gerador de imagens no próprio computador: Stable Diffusion XL base 1.0 + SDXL-Lightning (8 passos).

Sem API, sem chave e sem limite: roda na placa NVIDIA. Os modelos ficam em `modelos/` (fora do git), baixados por
`instalar-gerador-local.bat` (que roda `baixar_modelos.py`). Licenças: SDXL base 1.0 (CreativeML Open RAIL++-M) e
SDXL-Lightning (openrail++), as duas permitem vender as imagens.
"""
from __future__ import annotations

import io
import logging
import os
import random
from pathlib import Path
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

PASTA_MODELOS = Path(__file__).parent / "modelos"
MODELO_BASE = "stabilityai/stable-diffusion-xl-base-1.0"
REPO_LIGHTNING = "ByteDance/SDXL-Lightning"
ARQUIVO_UNET = "sdxl_lightning_8step_unet.safetensors"
PASSOS = 8
LARGURA, ALTURA = 896, 1152  # retrato mais próximo de 8,5 x 11 que o SDXL faz bem

MSG_SEM_BIBLIOTECAS = "Bibliotecas do gerador local não instaladas: dê dois cliques em instalar-gerador-local.bat."
MSG_SEM_PLACA = "Placa NVIDIA não encontrada: o gerador local precisa de uma placa NVIDIA com CUDA."
MSG_SEM_MODELOS = "Modelos não baixados: dê dois cliques em instalar-gerador-local.bat."


class ErroGeradorLocal(Exception):
    """Falha do gerador local com uma mensagem que pode ir direto para a tela."""


def preparar_ambiente() -> None:
    """Faz o Hugging Face guardar e ler os modelos em `modelos/` (antes de importar diffusers)."""
    os.environ["HF_HOME"] = str(PASTA_MODELOS)


def _bibliotecas_instaladas() -> bool:
    try:
        import torch  # noqa: F401
        import diffusers  # noqa: F401
    except ImportError:
        return False
    return True


def _info_da_placa() -> tuple[Optional[str], Optional[float]]:
    """Nome e memória (GB) da placa NVIDIA, ou (None, None) sem CUDA."""
    import torch

    if not torch.cuda.is_available():
        return None, None
    p = torch.cuda.get_device_properties(0)
    return p.name, round(p.total_memory / 1024**3, 1)


def situacao() -> dict:
    """Se o gerador local está pronto e, se não, o motivo, na ordem: bibliotecas, placa, modelos."""
    s = {"bibliotecas": False, "placa": None, "memoria_gb": None, "modelos": False, "pronto": False, "mensagem": None}
    s["modelos"] = (PASTA_MODELOS / "PRONTO").exists()
    if not _bibliotecas_instaladas():
        s["mensagem"] = MSG_SEM_BIBLIOTECAS
        return s
    s["bibliotecas"] = True
    s["placa"], s["memoria_gb"] = _info_da_placa()
    if s["placa"] is None:
        s["mensagem"] = MSG_SEM_PLACA
    elif not s["modelos"]:
        s["mensagem"] = MSG_SEM_MODELOS
    else:
        s["pronto"] = True
    return s


def _carregar_pipeline() -> Any:
    """Monta o pipeline SDXL com o UNet do Lightning, em fp16 na placa, só com arquivos já baixados."""
    preparar_ambiente()
    import torch
    from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file

    config = UNet2DConditionModel.load_config(MODELO_BASE, subfolder="unet", local_files_only=True)
    unet = UNet2DConditionModel.from_config(config).to("cuda", torch.float16)
    unet.load_state_dict(load_file(hf_hub_download(REPO_LIGHTNING, ARQUIVO_UNET, local_files_only=True), device="cuda"))
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODELO_BASE, unet=unet, torch_dtype=torch.float16, variant="fp16", local_files_only=True,
    ).to("cuda")
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    return pipe


def _criar_gerador(semente: int) -> Any:
    import torch

    return torch.Generator("cpu").manual_seed(semente)


def _falta_de_memoria(e: BaseException) -> bool:
    return type(e).__name__ == "OutOfMemoryError" or "out of memory" in str(e).lower()


class GeradorLocal:
    """Gera páginas na placa; carrega o pipeline na primeira página e reaproveita nas seguintes."""

    def __init__(self, carregar: Optional[Callable[[], Any]] = None):
        self._carregar = carregar
        self._pipe: Any = None

    def _pipeline(self) -> Any:
        if self._pipe is None:
            if self._carregar is None:
                s = situacao()
                if not s["pronto"]:
                    raise ErroGeradorLocal(s["mensagem"])
                logger.info("  Carregando o gerador local (SDXL + Lightning) na placa...")
                self._pipe = _carregar_pipeline()
            else:
                self._pipe = self._carregar()
        return self._pipe

    def gerar(self, prompt: str, semente: Optional[int] = None) -> tuple[bytes, int]:
        """A página em PNG (896 x 1152) e a semente usada (sorteada quando `semente` é None)."""
        pipe = self._pipeline()
        if semente is None:
            semente = random.randrange(2**31)
        args = dict(prompt=prompt, width=LARGURA, height=ALTURA, num_inference_steps=PASSOS, guidance_scale=0)
        try:
            imagem = pipe(generator=_criar_gerador(semente), **args).images[0]
        except Exception as e:  # noqa: BLE001 - só a falta de memória tem segunda chance
            if not _falta_de_memoria(e):
                raise ErroGeradorLocal(f"Erro no gerador local: {e}") from e
            logger.warning("  Pouca memória na placa: tentando de novo com parte do modelo na memória do computador")
            pipe.enable_model_cpu_offload()
            try:
                imagem = pipe(generator=_criar_gerador(semente), **args).images[0]
            except Exception as e2:  # noqa: BLE001
                raise ErroGeradorLocal(f"Memória da placa insuficiente mesmo com o modelo dividido: {e2}") from e2
        saida = io.BytesIO()
        imagem.save(saida, format="PNG")
        return saida.getvalue(), semente
