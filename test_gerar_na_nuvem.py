"""Divisão do livro em partes para o GitHub Actions e montagem do PDF, sem placa e sem rede."""
import io
import json

import cv2
import numpy as np
import pytest

import gerar_na_nuvem as nv
import test_lineart_qualidade as tq


def test_partes_cobrem_todas_as_paginas_sem_repetir():
    assert nv.partes(30, 2) == list(range(15))
    vistas = [i for p in nv.partes(7, 3) for i in nv.paginas_da_parte(7, p, 3)]
    assert vistas == list(range(7))


def test_pedido_da_pagina_e_sempre_o_mesmo():
    prompts, var = ["a", "b"], ["", ", x", ", y"]
    assert nv.pedido_da_pagina(prompts, var, 4) == nv.pedido_da_pagina(prompts, var, 4) == "a, x"


class GeradorFalso:
    def __init__(self):
        self.sementes = []
        from coloring_book_generator import ColoringBookGenerator
        self._real = ColoringBookGenerator(force_lineart=True)

    def generate_image_local(self, prompt, semente=None):
        self.sementes.append(semente)
        return tq.desenho_de_teste(lado=512)

    def _post_process_image(self, dados):
        return self._real.convert_to_coloring_page(dados)


def test_gerar_parte_e_montar_pdf(tmp_path):
    falso = GeradorFalso()
    for parte in nv.partes(3, 2):
        nv.gerar("cute_heroes", 3, parte, 2, tmp_path / "partes" / f"p{parte}", gerador=falso)
    assert falso.sementes == [nv.SEMENTE_BASE + i for i in range(3)]
    pdf = nv.montar("cute_heroes", "Teste Nuvem", tmp_path / "partes", tmp_path / "livro")
    assert pdf.exists() and pdf.stat().st_size > 1000
    meta = json.loads((tmp_path / "livro" / "metadata.json").read_text(encoding="utf-8"))
    assert meta["generated"] == 3 and [p["pagina"] for p in meta["pages_data"]] == [1, 2, 3]
    assert len(list((tmp_path / "livro" / "brutas").glob("bruta_*.png"))) == 3
    pagina = cv2.imread(str(tmp_path / "livro" / "images" / "page_001.png"), cv2.IMREAD_GRAYSCALE)
    assert pagina.shape == (3300, 2550) and set(np.unique(pagina)) <= {0, 255}


class CloudflareFalso(GeradorFalso):
    def generate_image_local(self, prompt, semente=None):
        raise AssertionError("não devia usar o modelo local")

    def generate_image_cloudflare(self, prompt, semente=None):
        self.sementes.append(semente)
        return tq.desenho_de_teste(lado=512)


def test_gerar_pela_cloudflare(tmp_path):
    falso = CloudflareFalso()
    r = nv.gerar("cute_heroes", 2, 0, 2, tmp_path / "p", gerador=falso, backend="cloudflare")
    assert [p["ok"] for p in r["paginas"]] == [True, True] and falso.sementes == [nv.SEMENTE_BASE, nv.SEMENTE_BASE + 1]


def test_tema_colorido_nao_vira_traco(tmp_path, monkeypatch):
    import coloring_book_generator as cbg
    monkeypatch.setitem(cbg.THEMES, "capa_teste", {"name": "t", "variacoes": False, "colorido": True,
                                                   "prompts": ["bear"]})
    monkeypatch.setenv("CREATORIGEMBOOK_SEM_ESTILO", "0")  # o monkeypatch apaga a variável no fim do teste
    falso = GeradorFalso()
    nv.gerar("capa_teste", 1, 0, 1, tmp_path / "p", gerador=falso)
    import os
    assert os.environ.get("CREATORIGEMBOOK_SEM_ESTILO") == "1"
    assert (tmp_path / "p" / "page_001.png").read_bytes() == (tmp_path / "p" / "bruta_001.png").read_bytes()


def test_refazer_so_algumas_paginas(tmp_path):
    assert nv.lista_paginas("7,8, 29-30") == [7, 8, 29, 30]
    falso = GeradorFalso()
    for parte in nv.partes(4, 2):
        nv.gerar("cute_heroes", 30, parte, 2, tmp_path / f"p{parte}", gerador=falso, so_paginas=[7, 8, 29, 30])
    assert falso.sementes == [nv.SEMENTE_BASE + i for i in (6, 7, 28, 29)]
    assert (tmp_path / "p1" / "page_030.png").exists()


def test_variante_muda_a_semente(tmp_path):
    falso = GeradorFalso()
    nv.gerar("cute_heroes", 30, 0, 1, tmp_path / "v", gerador=falso, so_paginas=[12], variante=2)
    assert falso.sementes == [nv.SEMENTE_BASE + 11 + 2000]
