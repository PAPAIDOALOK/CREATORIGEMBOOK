"""Gera um livro nos computadores do GitHub (GitHub Actions), sem usar o PC da loja.

O livro é dividido em partes que rodam ao mesmo tempo em máquinas diferentes:

    python gerar_na_nuvem.py partes  --paginas 30 --por-parte 2         -> lista das partes (JSON)
    python gerar_na_nuvem.py gerar   --tema cute_heroes --paginas 30 --parte 3 --por-parte 2 --saida paginas/
                                     [--backend cloudflare]   (Cloudflare Workers AI em vez do modelo local)
    python gerar_na_nuvem.py montar  --tema cute_heroes --titulo "Little Heroes" --entrada paginas/ --saida livro/

Cada página usa sempre o mesmo pedido e a mesma semente (pelo número da página), então refazer uma parte
dá a mesma página. Quem chama tudo isso é o .github/workflows/livro.yml.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import sys
import time
from pathlib import Path

logger = logging.getLogger("nuvem")

SEMENTE_BASE = 20261217
COLORIDO = (", colorful children's picture book illustration, soft warm Christmas colors, cozy lighting, "
            "cute, high quality, no text")


def partes(paginas: int, por_parte: int) -> list[int]:
    """Números das partes (0, 1, 2...) para `paginas` páginas, `por_parte` em cada máquina."""
    if paginas < 1 or por_parte < 1:
        raise ValueError("paginas e por_parte precisam ser 1 ou mais")
    return list(range(math.ceil(paginas / por_parte)))


def paginas_da_parte(paginas: int, parte: int, por_parte: int) -> list[int]:
    """Índices (começando em 0) das páginas que esta parte gera."""
    inicio = parte * por_parte
    return list(range(inicio, min(inicio + por_parte, paginas)))


def pedido_da_pagina(prompts: list[str], variacoes: list[str], indice: int) -> str:
    """O pedido da página: o tema em rodízio, com a variação escolhida pelo número da página (não por sorteio)."""
    return prompts[indice % len(prompts)] + variacoes[indice % len(variacoes)]


def lista_paginas(texto: str) -> list[int]:
    """'7,8, 29-30' -> [7, 8, 29, 30] (números de página, começando em 1)."""
    saida = []
    for pedaco in (texto or "").replace(" ", "").split(","):
        if not pedaco:
            continue
        if "-" in pedaco:
            a, b = pedaco.split("-")
            saida += list(range(int(a), int(b) + 1))
        else:
            saida.append(int(pedaco))
    return saida


def gerar(tema: str, paginas: int, parte: int, por_parte: int, saida: Path, metodo: str = "enhanced",
          gerador=None, backend: str = "local", so_paginas: list[int] | None = None, variante: int = 0) -> dict:
    """Gera as páginas desta parte em `saida`: page_NNN.png (traço final) e bruta_NNN.png (o que a IA desenhou)."""
    import coloring_book_generator as cbg

    if tema not in cbg.THEMES:
        raise ValueError(f"Tema desconhecido: {tema}")
    prompts = cbg.THEMES[tema]["prompts"]
    colorido = bool(cbg.THEMES[tema].get("colorido"))  # arte colorida (capa): sem estilo de colorir e sem traço
    if colorido:
        import os
        os.environ["CREATORIGEMBOOK_SEM_ESTILO"] = "1"
    # livro com história: cada página tem o seu pedido exato, sem variações sorteadas
    variacoes = cbg.PROMPT_VARIATIONS if cbg.THEMES[tema].get("variacoes", True) else [""]
    gen = gerador or cbg.ColoringBookGenerator(output_dir=str(saida), backend=backend, force_lineart=True,
                                               lineart_method=metodo)
    desenhar = gen.generate_image_cloudflare if backend == "cloudflare" else gen.generate_image_local
    if colorido and backend != "cloudflare" and gerador is None:
        def desenhar(pedido, semente=None):
            try:
                return cbg._gerador_local().gerar(pedido + COLORIDO, semente=semente)[0]
            except Exception as e:  # noqa: BLE001 - perde só esta página
                logger.error(f"  Erro no gerador local: {e}")
                return None
    saida.mkdir(parents=True, exist_ok=True)
    relatorio = {"parte": parte, "paginas": []}
    if so_paginas:  # refazer só algumas páginas (mesmo pedido e mesma semente de antes)
        indices = [n - 1 for n in so_paginas][parte * por_parte:(parte + 1) * por_parte]
    else:
        indices = paginas_da_parte(paginas, parte, por_parte)
    for i in indices:
        pedido = pedido_da_pagina(prompts, variacoes, i)
        inicio = time.time()
        semente = SEMENTE_BASE + i + 1000 * variante  # outra variante = outro desenho para a mesma página
        bruta = desenhar(pedido, semente=semente)
        item = {"pagina": i + 1, "pedido": pedido, "semente": semente}
        if bruta:
            (saida / f"bruta_{i + 1:03d}.png").write_bytes(bruta)
            final = bruta if colorido else gen._post_process_image(bruta)
            (saida / f"page_{i + 1:03d}.png").write_bytes(final)
            item["ok"] = True
        else:
            item["ok"] = False
        item["segundos"] = round(time.time() - inicio, 1)
        logger.info(f"Página {i + 1}: {'ok' if item['ok'] else 'FALHOU'} em {item['segundos']} s")
        relatorio["paginas"].append(item)
    try:
        import resource  # só existe no Linux (as máquinas do GitHub); mede o pico de memória da parte
        relatorio["memoria_pico_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024, 1)
    except ImportError:
        pass
    (saida / f"parte_{parte:02d}.json").write_text(json.dumps(relatorio, indent=2, ensure_ascii=False),
                                                    encoding="utf-8")
    return relatorio


def montar(tema: str, titulo: str, entrada: Path, saida: Path) -> Path:
    """Junta as páginas de todas as partes num livro: images/, metadata.json e o PDF."""
    import coloring_book_generator as cbg

    imagens = saida / "images"
    brutas = saida / "brutas"
    imagens.mkdir(parents=True, exist_ok=True)
    brutas.mkdir(parents=True, exist_ok=True)
    paginas = []
    for rel in sorted(entrada.rglob("parte_*.json")):
        paginas += json.loads(rel.read_text(encoding="utf-8"))["paginas"]
    paginas.sort(key=lambda p: p["pagina"])
    for arq in entrada.rglob("page_*.png"):
        (imagens / arq.name).write_bytes(arq.read_bytes())
    for arq in entrada.rglob("bruta_*.png"):
        (brutas / arq.name).write_bytes(arq.read_bytes())
    feitas = [p for p in paginas if p.get("ok")]
    recursos = [json.loads(r.read_text(encoding="utf-8")).get("memoria_pico_gb") for r in entrada.rglob("parte_*.json")]
    metadata = {"title": titulo, "theme": tema, "pages": len(paginas), "generated": len(feitas),
                "memoria_pico_gb": max([x for x in recursos if x is not None], default=None),
                "gerado_em": "GitHub Actions", "pages_data": paginas}
    (saida / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    gen = cbg.ColoringBookGenerator(output_dir=str(saida.parent))
    pdf = gen.create_pdf(saida)
    if pdf is None:
        raise RuntimeError("Não deu para montar o PDF")
    logger.info(f"Livro pronto: {len(feitas)}/{len(paginas)} páginas, {pdf}")
    return pdf


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="comando", required=True)
    a = sub.add_parser("partes")
    a.add_argument("--paginas", type=int, required=True)
    a.add_argument("--por-parte", type=int, default=2)
    g = sub.add_parser("gerar")
    g.add_argument("--tema", required=True)
    g.add_argument("--paginas", type=int, required=True)
    g.add_argument("--parte", type=int, required=True)
    g.add_argument("--por-parte", type=int, default=2)
    g.add_argument("--metodo", default="enhanced")
    g.add_argument("--backend", choices=["local", "cloudflare"], default="local")
    g.add_argument("--so-paginas", default="", help="refazer só estas páginas, ex.: 7,8,29-30")
    g.add_argument("--variante", type=int, default=0, help="1, 2... = outro desenho (outra semente) para as mesmas páginas")
    g.add_argument("--saida", type=Path, required=True)
    m = sub.add_parser("montar")
    m.add_argument("--tema", required=True)
    m.add_argument("--titulo", required=True)
    m.add_argument("--entrada", type=Path, required=True)
    m.add_argument("--saida", type=Path, required=True)
    args = p.parse_args(argv)
    if args.comando == "partes":
        print(json.dumps(partes(args.paginas, args.por_parte)))
        return 0
    if args.comando == "gerar":
        r = gerar(args.tema, args.paginas, args.parte, args.por_parte, args.saida, args.metodo, backend=args.backend,
                  so_paginas=lista_paginas(args.so_paginas), variante=args.variante)
        return 0 if all(x["ok"] for x in r["paginas"]) else 1
    montar(args.tema, args.titulo, args.entrada, args.saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
