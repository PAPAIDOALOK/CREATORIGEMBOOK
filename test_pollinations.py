"""Testes do acesso ao Pollinations: espera entre pedidos, novas tentativas e chave opcional.

Rodar: .\\venv\\Scripts\\python.exe -m pytest -q test_pollinations.py
Nenhum teste usa a rede: o requests.get e o relógio são falsos.
"""
import json
from pathlib import Path

import pytest

import coloring_book_generator as cbg

IMAGEM = b"\x89PNG" + b"0" * 20_000


class Resposta:
    def __init__(self, status=200, conteudo=IMAGEM, tipo="image/jpeg", cabecalhos=None):
        self.status_code = status
        self.content = conteudo
        self.headers = {"content-type": tipo, **(cabecalhos or {})}


class Relogio:
    """Relógio falso: sleep só avança o tempo e anota quanto esperou."""

    def __init__(self):
        self.agora = 1000.0
        self.esperas = []

    def time(self):
        return self.agora

    def sleep(self, s):
        self.esperas.append(s)
        self.agora += s


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    relogio = Relogio()
    monkeypatch.setattr(cbg.time, "time", relogio.time)
    monkeypatch.setattr(cbg.time, "sleep", relogio.sleep)
    monkeypatch.delenv("POLLINATIONS_TOKEN", raising=False)
    monkeypatch.setattr(cbg, "ARQUIVO_CHAVE_POLLINATIONS", tmp_path / "pollinations_token.txt")
    cbg._ultimo_pedido_pollinations[0] = 0.0
    pedidos = []

    def com_respostas(*respostas):
        fila = list(respostas)

        def get(url, headers=None, timeout=None):
            pedidos.append({"url": url, "headers": headers or {}, "quando": relogio.agora})
            r = fila.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(cbg.requests, "get", get)
        return cbg.ColoringBookGenerator(output_dir=str(tmp_path / "out"), backend="pollinations")

    return com_respostas, pedidos, relogio, tmp_path


def test_sem_chave_espera_o_intervalo_entre_pedidos(ambiente):
    com_respostas, pedidos, relogio, _ = ambiente
    gen = com_respostas(Resposta(), Resposta())
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert pedidos[1]["quando"] - pedidos[0]["quando"] >= cbg.POLLINATIONS_INTERVALO_SEM_CHAVE
    assert pedidos[0]["url"].startswith("https://image.pollinations.ai/prompt/")
    assert "Authorization" not in pedidos[0]["headers"]


def test_402_espera_o_retry_after_e_tenta_de_novo(ambiente):
    com_respostas, pedidos, relogio, _ = ambiente
    gen = com_respostas(Resposta(402, b"{}", "application/json", {"Retry-After": "30"}), Resposta())
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert len(pedidos) == 2
    assert pedidos[1]["quando"] - pedidos[0]["quando"] >= 30


def test_429_e_erro_500_tambem_tentam_de_novo(ambiente):
    com_respostas, pedidos, _, _ = ambiente
    gen = com_respostas(Resposta(429, b"", "text/plain"), Resposta(503, b"", "text/plain"), Resposta())
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert len(pedidos) == 3


def test_tempo_esgotado_e_queda_de_conexao_tentam_de_novo(ambiente):
    com_respostas, pedidos, _, _ = ambiente
    gen = com_respostas(cbg.requests.exceptions.Timeout(), cbg.requests.exceptions.ConnectionError(), Resposta())
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert len(pedidos) == 3


def test_desiste_depois_das_tentativas_e_devolve_none(ambiente):
    com_respostas, pedidos, _, _ = ambiente
    gen = com_respostas(*[Resposta(402, b"{}", "application/json") for _ in range(cbg.POLLINATIONS_TENTATIVAS)])
    assert gen.generate_image_pollinations("mandala") is None
    assert len(pedidos) == cbg.POLLINATIONS_TENTATIVAS


def test_erro_400_nao_tenta_de_novo(ambiente):
    com_respostas, pedidos, _, _ = ambiente
    gen = com_respostas(Resposta(400, b"{}", "application/json"))
    assert gen.generate_image_pollinations("mandala") is None
    assert len(pedidos) == 1


def test_resposta_200_que_nao_e_imagem_tenta_de_novo(ambiente):
    com_respostas, pedidos, _, _ = ambiente
    gen = com_respostas(Resposta(200, b"<html>fila</html>", "text/html"), Resposta())
    assert gen.generate_image_pollinations("mandala") == IMAGEM
    assert len(pedidos) == 2


def test_chave_no_ambiente_vai_no_cabecalho_e_nunca_na_url(ambiente, monkeypatch):
    com_respostas, pedidos, _, _ = ambiente
    monkeypatch.setenv("POLLINATIONS_TOKEN", "sk_teste123")
    gen = com_respostas(Resposta(), Resposta())
    gen.generate_image_pollinations("mandala")
    gen.generate_image_pollinations("mandala")
    assert pedidos[0]["headers"]["Authorization"] == "Bearer sk_teste123"
    assert "sk_teste123" not in pedidos[0]["url"]
    assert pedidos[0]["url"].startswith("https://gen.pollinations.ai/image/")
    # com chave não precisa dos 45 s
    assert pedidos[1]["quando"] - pedidos[0]["quando"] < cbg.POLLINATIONS_INTERVALO_SEM_CHAVE


def test_chave_lida_do_arquivo(ambiente):
    com_respostas, pedidos, _, tmp_path = ambiente
    (tmp_path / "pollinations_token.txt").write_text("  sk_do_arquivo \n", encoding="utf-8")
    gen = com_respostas(Resposta())
    gen.generate_image_pollinations("mandala")
    assert pedidos[0]["headers"]["Authorization"] == "Bearer sk_do_arquivo"


def test_temas_novos_existem_com_prompts():
    temas = json.loads((Path(__file__).parent / "themes" / "themes.json").read_text(encoding="utf-8"))
    for chave in ("cute_heroes", "cannabis_fun"):
        assert chave in temas
        assert len(temas[chave]["prompts"]) >= 8
        assert temas[chave]["name"]


def test_temas_sem_personagens_ou_marcas_de_terceiros():
    temas = json.loads((Path(__file__).parent / "themes" / "themes.json").read_text(encoding="utf-8"))
    proibidos = ["marvel", "dc comics", "batman", "superman", "spider", "hulk", "iron man", "wonder woman",
                 "captain america", "avengers", "justice league", "thor", "flash", "deadpool", "x-men",
                 "snoop", "cheech", "chong", "bob marley"]
    texto = json.dumps({k: temas[k] for k in ("cute_heroes", "cannabis_fun")}).lower()
    for nome in proibidos:
        assert nome not in texto, nome


def test_themes_json_e_ascii():
    # o load_themes do Windows lia com cp1252: o arquivo fica só em ASCII por garantia
    (Path(__file__).parent / "themes" / "themes.json").read_bytes().decode("ascii")
