"""Baixa os modelos do gerador local para `modelos/` (uns 7 GB, uma vez só).

Rodado pelo instalar-gerador-local.bat. Só marca `modelos/PRONTO` quando tudo baixou: um download interrompido
deixa o gerador dizendo "Modelos não baixados" e basta rodar de novo (o que já veio não baixa outra vez).
"""
import sys

import gerador_local as gl

# do SDXL base só o necessário, em fp16; o UNet vem do SDXL-Lightning
PADROES_BASE = [
    "model_index.json",
    "scheduler/*",
    "tokenizer/*",
    "tokenizer_2/*",
    "text_encoder/config.json",
    "text_encoder/model.fp16.safetensors",
    "text_encoder_2/config.json",
    "text_encoder_2/model.fp16.safetensors",
    "unet/config.json",
    "vae/config.json",
    "vae/diffusion_pytorch_model.fp16.safetensors",
    # o diffusers novo confere se a cópia do repositório está completa e exige também esta pasta (~160 MB),
    # mesmo sem usá-la; sem ela o gerador não carrega ("snapshot is incomplete")
    "vae_1_0/config.json",
    "vae_1_0/diffusion_pytorch_model.fp16.safetensors",
]


def _snapshot(repo, padroes):
    from huggingface_hub import snapshot_download
    snapshot_download(repo, allow_patterns=padroes)


def _arquivo(repo, nome):
    from huggingface_hub import hf_hub_download
    hf_hub_download(repo, nome)


def baixar() -> int:
    gl.preparar_ambiente()
    gl.PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    marca = gl.PASTA_MODELOS / "PRONTO"
    marca.unlink(missing_ok=True)
    try:
        print(f"Baixando {gl.MODELO_BASE} (partes em fp16, ~2 GB)...", flush=True)
        _snapshot(gl.MODELO_BASE, PADROES_BASE)
        print(f"Baixando {gl.REPO_LIGHTNING}/{gl.ARQUIVO_UNET} (~5 GB)...", flush=True)
        _arquivo(gl.REPO_LIGHTNING, gl.ARQUIVO_UNET)
        print(f"Baixando o estilo livro de colorir {gl.REPO_LORA} (~170 MB)...", flush=True)
        _arquivo(gl.REPO_LORA, gl.ARQUIVO_LORA)
    except Exception as e:  # noqa: BLE001 - qualquer falha: avisa e deixa sem a marca
        print(f"ERRO no download: {e}")
        print("Rode o instalar-gerador-local.bat de novo: o que já baixou não baixa outra vez.")
        return 1
    marca.write_text("ok", encoding="utf-8")
    print(f"Modelos prontos em {gl.PASTA_MODELOS}")
    return 0


if __name__ == "__main__":
    sys.exit(baixar())
