"""Gera um livro inteiro no Kaggle, usando as placas de vídeo grátis (2 x T4) ao mesmo tempo.

Chamado pelo caderno kaggle/gerar_livro.ipynb (veja README-CREATORIGEMBOOK.md, seção Kaggle):

    python rodar_no_kaggle.py --tema cute_heroes --paginas 30 --titulo "Little Super Heroes" --saida /kaggle/working/livro

1. baixa os modelos (uma vez por sessão, ~7 GB) se ainda não estiverem em modelos/;
2. divide as páginas entre as placas: cada placa roda um gerar_na_nuvem.py com a sua parte;
3. junta tudo e monta o PDF em --saida (é a pasta que o Kaggle deixa baixar).
"""
from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parent


def contar_placas() -> int:
    """Quantas placas NVIDIA a máquina tem (0 se nenhuma)."""
    try:
        r = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return 0
    return sum(1 for linha in r.stdout.splitlines() if linha.startswith("GPU "))


def dividir(paginas: int, placas: int) -> tuple[int, int]:
    """(número de partes, páginas por parte) para dividir o livro entre as placas."""
    placas = max(1, placas)
    por_parte = math.ceil(paginas / placas)
    return math.ceil(paginas / por_parte), por_parte


def comandos(tema: str, paginas: int, metodo: str, placas: int, pasta_partes: Path) -> list[tuple[list[str], dict]]:
    """Um comando por parte, cada um preso a uma placa (CUDA_VISIBLE_DEVICES)."""
    partes, por_parte = dividir(paginas, placas)
    saida = []
    for parte in range(partes):
        cmd = [sys.executable, "-X", "utf8", str(RAIZ / "gerar_na_nuvem.py"), "gerar", "--tema", tema,
               "--paginas", str(paginas), "--parte", str(parte), "--por-parte", str(por_parte),
               "--metodo", metodo, "--saida", str(pasta_partes / f"parte_{parte}")]
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(parte % max(1, placas)), "PYTHONUTF8": "1"}
        saida.append((cmd, env))
    return saida


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tema", required=True)
    p.add_argument("--paginas", type=int, required=True)
    p.add_argument("--titulo", required=True)
    p.add_argument("--metodo", default="enhanced")
    p.add_argument("--saida", type=Path, required=True)
    a = p.parse_args(argv)

    placas = contar_placas()
    print(f"Placas NVIDIA: {placas}" + ("" if placas else " (sem placa: vai gerar no processador, bem mais devagar)"))
    if not (RAIZ / "modelos" / "PRONTO").exists():
        print("Baixando os modelos (~7 GB, uma vez por sessão)...", flush=True)
        subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "baixar_modelos.py")], check=True, cwd=RAIZ)

    partes_dir = a.saida.parent / f"{a.saida.name}_partes"
    inicio = time.time()
    rodando = []
    for cmd, env in comandos(a.tema, a.paginas, a.metodo, placas, partes_dir):
        print("Iniciando:", " ".join(cmd[3:7]), "parte", cmd[cmd.index("--parte") + 1], flush=True)
        rodando.append(subprocess.Popen(cmd, env=env, cwd=RAIZ))
    falhas = sum(1 for proc in rodando if proc.wait() != 0)
    print(f"Páginas geradas em {time.time() - inicio:.0f} s" + (f" ({falhas} parte(s) com falha)" if falhas else ""))

    subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "gerar_na_nuvem.py"), "montar", "--tema", a.tema,
                    "--titulo", a.titulo, "--entrada", str(partes_dir), "--saida", str(a.saida)],
                   check=True, cwd=RAIZ)
    print(f"Livro pronto em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
