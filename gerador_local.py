"""Gerador de imagens no próprio computador: Stable Diffusion XL base 1.0 + SDXL-Lightning (8 passos).

Sem API, sem chave e sem limite: roda na placa NVIDIA ou, sem ela, no processador (mais devagar). Os modelos ficam em `modelos/` (fora do git), baixados por
`instalar-gerador-local.bat` (que roda `baixar_modelos.py`). Licenças: SDXL base 1.0 (CreativeML Open RAIL++-M) e
SDXL-Lightning (openrail++) e a LoRA ColoringBook.Redmond V2 (CreativeML OpenRAIL-M), todas permitem vender as imagens.
"""
from __future__ import annotations

import functools
import importlib.util
import io
import logging
import os
import random
import subprocess
from pathlib import Path
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

PASTA_MODELOS = Path(__file__).parent / "modelos"
MODELO_BASE = "stabilityai/stable-diffusion-xl-base-1.0"
REPO_LIGHTNING = "ByteDance/SDXL-Lightning"
ARQUIVO_UNET = "sdxl_lightning_8step_unet.safetensors"
PASSOS = 8
# Estilo "livro de colorir" (LoRA ColoringBook.Redmond V2, CreativeML OpenRAIL-M: permite vender as imagens).
# Sem ela o SDXL costuma desenhar com sombra e áreas pretas, mesmo pedindo "line art".
REPO_LORA = "artificialguybr/ColoringBookRedmond-V2"
ARQUIVO_LORA = "ColoringBookRedmond-ColoringBook-ColoringBookAF.safetensors"
GATILHO_LORA = "ColoringBookAF, Coloring Book"
PESO_LORA = 0.9
LARGURA, ALTURA = 896, 1152  # retrato mais próximo de 8,5 x 11 que o SDXL faz bem

MSG_SEM_BIBLIOTECAS = "Bibliotecas do gerador local não instaladas: dê dois cliques em instalar-gerador-local.bat."
MSG_PROCESSADOR = ("Sem placa NVIDIA: gerando no processador do computador (cada página leva alguns minutos; "
                   "um livro de 30 páginas pode levar uma ou duas horas).")
MSG_SEM_MODELOS = "Modelos não baixados: dê dois cliques em instalar-gerador-local.bat."


class ErroGeradorLocal(Exception):
    """Falha do gerador local com uma mensagem que pode ir direto para a tela."""


def preparar_ambiente() -> None:
    """Faz o Hugging Face guardar e ler os modelos em `modelos/`. Precisa vir ANTES de importar diffusers ou
    huggingface_hub: eles leem o HF_HOME uma vez só, ao serem importados. Por isso roda já ao importar este módulo."""
    os.environ["HF_HOME"] = str(PASTA_MODELOS)


preparar_ambiente()


def _bibliotecas_instaladas() -> bool:
    """Só procura as bibliotecas, sem importar (importar o torch leva segundos e a aba Status chama isto toda hora)."""
    for nome in ("torch", "diffusers", "huggingface_hub"):
        try:
            if importlib.util.find_spec(nome) is None:
                return False
        except (ImportError, ValueError):
            return False
    return True


@functools.lru_cache(maxsize=1)
def _consultar_placa() -> tuple[Optional[str], Optional[float]]:
    """Nome e memória (GB) da placa NVIDIA pelo nvidia-smi (vem com o driver), sem abrir a placa neste processo."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None, None
    linha = r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else ""
    try:
        nome, mib = [x.strip() for x in linha.split(",")]
        return nome, round(float(mib) / 1024, 1)
    except ValueError:
        return None, None


def _info_da_placa() -> tuple[Optional[str], Optional[float]]:
    return _consultar_placa()


def situacao() -> dict:
    """Se o gerador local está pronto e, se não, o motivo, na ordem: bibliotecas, modelos. Não importa torch.

    Com placa NVIDIA gera na placa; sem ela, gera no processador (mais devagar, mesmo resultado)."""
    preparar_ambiente()
    s = {"bibliotecas": False, "placa": None, "memoria_gb": None, "modelos": False, "pronto": False, "mensagem": None}
    s["modelos"] = (PASTA_MODELOS / "PRONTO").exists()
    if not _bibliotecas_instaladas():
        s["mensagem"] = MSG_SEM_BIBLIOTECAS
        return s
    s["bibliotecas"] = True
    s["placa"], s["memoria_gb"] = _info_da_placa()
    s["modo"] = "placa" if s["placa"] else "processador"
    if not s["modelos"]:
        s["mensagem"] = MSG_SEM_MODELOS
    else:
        s["pronto"] = True
        if s["placa"] is None:
            s["mensagem"] = MSG_PROCESSADOR
    return s


def _dispositivo(placa: Optional[str]) -> tuple[str, str]:
    """Onde e com que precisão rodar: fp16 na placa NVIDIA; fp32 no processador (fp16 no processador sai preto)."""
    return ("cuda", "float16") if placa else ("cpu", "float32")


def _carregar_pipeline() -> Any:
    """Monta o pipeline SDXL com o UNet do Lightning (na placa em fp16, ou no processador em fp32), só com arquivos já
    baixados. Sem placa é a mesma ideia do FastSD CPU: um modelo destilado de poucos passos rodando no processador."""
    preparar_ambiente()
    import torch
    from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file

    dispositivo, precisao = _dispositivo(_info_da_placa()[0])
    tipo = getattr(torch, precisao)
    if dispositivo == "cpu":
        logger.info("  Sem placa NVIDIA: gerando no processador (mais devagar)")
        torch.set_num_threads(max(1, os.cpu_count() or 1))
    config = UNet2DConditionModel.load_config(MODELO_BASE, subfolder="unet", local_files_only=True)
    with torch.device("meta"):  # sem alocar memória: os pesos de verdade entram no load_state_dict(assign=True)
        unet = UNet2DConditionModel.from_config(config)
    pesos = load_file(hf_hub_download(REPO_LIGHTNING, ARQUIVO_UNET, local_files_only=True), device=dispositivo)
    for k in list(pesos):  # converte um por um: nunca ficam as duas cópias inteiras na memória
        pesos[k] = pesos[k].to(tipo)
    unet.load_state_dict(pesos, assign=True)
    del pesos
    extras = {}
    if dispositivo == "cpu":
        # no processador, tudo em fp32 passa dos 14 GB de memória; os codificadores de texto (usados uma vez por página)
        # ficam em bf16 e o resto em fp32 cabe em ~12 GB (as máquinas do GitHub têm 16 GB)
        from transformers import CLIPTextModel, CLIPTextModelWithProjection
        meia = torch.bfloat16
        extras["text_encoder"] = CLIPTextModel.from_pretrained(
            MODELO_BASE, subfolder="text_encoder", torch_dtype=meia, variant="fp16", local_files_only=True)
        extras["text_encoder_2"] = CLIPTextModelWithProjection.from_pretrained(
            MODELO_BASE, subfolder="text_encoder_2", torch_dtype=meia, variant="fp16", local_files_only=True)
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODELO_BASE, unet=unet, torch_dtype=tipo, variant="fp16", local_files_only=True, **extras,
    ).to(dispositivo)
    if dispositivo == "cpu":
        pipe.text_encoder.to(torch.bfloat16)
        pipe.text_encoder_2.to(torch.bfloat16)
        # decodificar 896 x 1152 de uma vez pede vários GB a mais; os nomes mudam entre versões do diffusers
        if hasattr(pipe.vae, "enable_tiling"):
            pipe.vae.enable_tiling()
        if hasattr(pipe, "enable_attention_slicing"):
            pipe.enable_attention_slicing()
        pipe._creatorigem_processador = True
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    _aplicar_lora(pipe)
    return pipe


def _caminho_lora() -> str:
    from huggingface_hub import hf_hub_download
    return hf_hub_download(REPO_LORA, ARQUIVO_LORA, local_files_only=True)


def _aplicar_lora(pipe: Any) -> bool:
    """Liga o estilo livro de colorir. Sem a LoRA baixada (instalação antiga), gera assim mesmo e avisa."""
    try:
        caminho = _caminho_lora()
    except Exception:  # noqa: BLE001 - arquivo ainda não baixado
        logger.warning("  Estilo livro de colorir não instalado: rode o instalar-gerador-local.bat de novo "
                       "(baixa só o que falta, ~170 MB). Gerando sem ele.")
        return False
    pipe.load_lora_weights(caminho)
    pipe.fuse_lora(lora_scale=PESO_LORA)
    return True


def _criar_gerador(semente: int) -> Any:
    import torch

    return torch.Generator("cpu").manual_seed(semente)


def _liberar_memoria_da_placa() -> None:
    try:
        import gc
        import torch
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - sem torch (testes) ou sem placa: nada a liberar
        pass


def _falta_de_memoria(e: BaseException) -> bool:
    return type(e).__name__ == "OutOfMemoryError" or "out of memory" in str(e).lower()


def _texto(pipe: Any, prompt: str) -> dict:
    """Na placa, o texto vai direto. No processador os codificadores de texto ficam em bf16 (economia de memória):
    o texto é codificado à parte e entregue ao UNet (fp32) já convertido."""
    if not getattr(pipe, "_creatorigem_processador", False):
        return {"prompt": prompt}
    pe, _, pooled, _ = pipe.encode_prompt(prompt=prompt, device="cpu", num_images_per_prompt=1,
                                          do_classifier_free_guidance=False)
    return {"prompt_embeds": pe.float(), "pooled_prompt_embeds": pooled.float()}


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
                logger.info("  Carregando o gerador local (SDXL + Lightning)...")
                self._pipe = _carregar_pipeline()
            else:
                self._pipe = self._carregar()
        return self._pipe

    def gerar(self, prompt: str, semente: Optional[int] = None) -> tuple[bytes, int]:
        """A página em PNG (896 x 1152) e a semente usada (sorteada quando `semente` é None).

        Qualquer falha (ao carregar ou ao gerar) vira ErroGeradorLocal: quem chama perde só esta página."""
        try:
            pipe = self._pipeline()
        except ErroGeradorLocal:
            raise
        except Exception as e:  # noqa: BLE001 - arquivo faltando ou corrompido, versão errada, placa sem memória...
            raise ErroGeradorLocal(f"Não deu para carregar o gerador local: {e}") from e
        if semente is None:
            semente = random.randrange(2**31)
        args = dict(width=LARGURA, height=ALTURA, num_inference_steps=PASSOS, guidance_scale=0, **_texto(pipe, prompt))
        faltou_memoria = False
        try:
            imagem = pipe(generator=_criar_gerador(semente), **args).images[0]
        except Exception as e:  # noqa: BLE001 - só a falta de memória tem segunda chance
            if not _falta_de_memoria(e):
                raise ErroGeradorLocal(f"Erro no gerador local: {e}") from e
            faltou_memoria = True
        if faltou_memoria:
            # já fora do except: a exceção (e os tensores da tentativa que falhou) foi solta antes de tentar de novo
            logger.warning("  Pouca memória na placa: tentando de novo com parte do modelo na memória do computador")
            _liberar_memoria_da_placa()
            pipe.enable_model_cpu_offload()
            try:
                imagem = pipe(generator=_criar_gerador(semente), **args).images[0]
            except Exception as e2:  # noqa: BLE001
                raise ErroGeradorLocal(f"Memória da placa insuficiente mesmo com o modelo dividido: {e2}") from e2
        saida = io.BytesIO()
        imagem.save(saida, format="PNG")
        return saida.getvalue(), semente
