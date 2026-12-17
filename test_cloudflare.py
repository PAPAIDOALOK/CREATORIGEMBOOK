"""Backend Cloudflare Workers AI (FLUX.1 schnell), sem rede: as respostas são falsas."""
import base64
import json

import pytest

import coloring_book_generator as cbg

IMAGEM = b"\xff\xd8" + b"j" * 20000  # 'jpeg' falso, grande o bastante


class Resposta:
    def __init__(self, status=200, corpo=None):
        self.status_code = status
        self._corpo = corpo if corpo is not None else {"success": True, "result": {"image": base64.b64encode(IMAGEM).decode()}}
        self.text = json.dumps(self._corpo)
        self.headers = {}

    def json(self):
        return self._corpo


@pytest.fixture
def cf(monkeypatch, tmp_path):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "conta123")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok_abc")
    monkeypatch.setattr(cbg, "ARQUIVO_CLOUDFLARE", tmp_path / "cloudflare.txt")
    monkeypatch.setattr(cbg.time, "sleep", lambda s: None)
    pedidos = []

    def com(*respostas):
        fila = list(respostas)

        def post(url, headers=None, json=None, timeout=None):
            pedidos.append({"url": url, "headers": headers, "json": json})
            return fila.pop(0)

        monkeypatch.setattr(cbg.requests, "post", post)
        return cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="cloudflare", force_lineart=True)

    return com, pedidos


def test_gera_e_decodifica_a_imagem(cf):
    com, pedidos = cf
    gen = com(Resposta())
    assert gen.generate_image_cloudflare("cute puppy", semente=7) == IMAGEM
    p = pedidos[0]
    assert p["url"] == "https://api.cloudflare.com/client/v4/accounts/conta123/ai/run/@cf/black-forest-labs/flux-1-schnell"
    assert p["headers"]["Authorization"] == "Bearer tok_abc" and "tok_abc" not in p["url"]
    assert p["json"]["seed"] == 7 and p["json"]["steps"] == cbg.CLOUDFLARE_PASSOS
    assert "cute puppy" in p["json"]["prompt"] and "line art" in p["json"]["prompt"]


def test_pelo_backend_padrao(cf):
    com, _ = cf
    gen = com(Resposta())
    assert gen._generate_image_bytes("mandala") == IMAGEM


def test_erro_passageiro_tenta_de_novo(cf):
    com, pedidos = cf
    gen = com(Resposta(500, {"success": False}), Resposta(429, {"success": False}), Resposta())
    assert gen.generate_image_cloudflare("x") == IMAGEM and len(pedidos) == 3


def test_cota_do_dia_acabou_avisa_e_desiste(cf, caplog):
    com, pedidos = cf
    corpo = {"success": False, "errors": [{"code": 4006, "message": "you have used up your daily free allocation of 10,000 neurons"}]}
    gen = com(Resposta(429, corpo))
    assert gen.generate_image_cloudflare("x") is None and len(pedidos) == 1
    assert "cota grátis do dia" in caplog.text


def test_sem_chaves_nao_pede(monkeypatch, tmp_path, caplog):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setattr(cbg, "ARQUIVO_CLOUDFLARE", tmp_path / "nao_existe.txt")
    chamadas = []
    monkeypatch.setattr(cbg.requests, "post", lambda *a, **k: chamadas.append(1))
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="cloudflare")
    assert gen.generate_image_cloudflare("x") is None and chamadas == []
    assert "CLOUDFLARE_API_TOKEN" in caplog.text


def test_chaves_pelo_arquivo(monkeypatch, tmp_path):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    arq = tmp_path / "cloudflare.txt"
    arq.write_text("conta_arquivo\n  tok_arquivo \n", encoding="utf-8")
    monkeypatch.setattr(cbg, "ARQUIVO_CLOUDFLARE", arq)
    assert cbg.ler_chaves_cloudflare() == ("conta_arquivo", "tok_arquivo")
