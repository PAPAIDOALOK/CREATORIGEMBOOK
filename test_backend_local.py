"""O backend `local` no gerador de livros (CLI) — sem placa: o GeradorLocal é falso.

Rodar: .\\venv\\Scripts\\python.exe -m pytest -q test_backend_local.py
"""
import io
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

import coloring_book_generator as cbg
import gerador_local as gl

RAIZ = Path(__file__).parent


def png(w=896, h=1152):
    b = io.BytesIO()
    Image.new("L", (w, h), 255).save(b, format="PNG")
    return b.getvalue()


class LocalFalso:
    def __init__(self, erro=None):
        self.erro = erro

    def gerar(self, prompt, semente=None):
        if self.erro:
            raise self.erro
        return png(), 4242


def test_backend_padrao_do_cli_e_local():
    r = subprocess.run([sys.executable, "-X", "utf8", "coloring_book_generator.py", "--help"],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    assert "{local," in r.stdout.replace(" ", "")
    assert "default: local" in r.stdout


def test_erro_do_gerador_local_vira_none(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(cbg, "_gerador_local", lambda: LocalFalso(gl.ErroGeradorLocal(gl.MSG_SEM_MODELOS)))
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="local")
    assert gen.generate_image_local("hero") is None
    assert gl.MSG_SEM_MODELOS in caplog.text


def test_gera_pelo_backend_local(monkeypatch, tmp_path):
    monkeypatch.setattr(cbg, "_gerador_local", lambda: LocalFalso())
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="local")
    dados = gen._generate_image_bytes("hero")
    assert Image.open(io.BytesIO(dados)).size == (896, 1152)
    assert gen._ultima_semente == 4242


def test_semente_vai_para_o_metadata(monkeypatch, tmp_path):
    monkeypatch.setattr(cbg, "_gerador_local", lambda: LocalFalso())
    monkeypatch.setattr(cbg.time, "sleep", lambda s: None)
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="local", force_lineart=True)
    livro = gen.generate_book("cute_heroes", num_pages=1, book_title="T")
    import json
    meta = json.loads((Path(livro) / "metadata.json").read_text(encoding="utf-8"))
    assert meta["pages_data"][0]["seed"] == 4242


def test_check_local_sai_1_quando_nao_esta_pronto(monkeypatch, capsys):
    monkeypatch.setattr(gl, "situacao", lambda: {"pronto": False, "mensagem": gl.MSG_SEM_MODELOS})
    monkeypatch.setattr(sys, "argv", ["coloring_book_generator.py", "--check-local"])
    with pytest.raises(SystemExit) as fim:
        cbg.main()
    assert fim.value.code == 1
    assert gl.MSG_SEM_MODELOS in capsys.readouterr().out


def test_check_local_sai_0_quando_pronto(monkeypatch):
    monkeypatch.setattr(gl, "situacao", lambda: {"pronto": True, "mensagem": None})
    monkeypatch.setattr(sys, "argv", ["coloring_book_generator.py", "--check-local"])
    with pytest.raises(SystemExit) as fim:
        cbg.main()
    assert fim.value.code == 0


def test_erro_inesperado_no_gerador_local_vira_none(monkeypatch, tmp_path):
    monkeypatch.setattr(cbg, "_gerador_local", lambda: LocalFalso(RuntimeError("CUDA error: no kernel image")))
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="local")
    assert gen.generate_image_local("hero") is None


def test_prompt_local_pede_so_traco_com_gatilho_da_lora(monkeypatch, tmp_path):
    vistos = []

    class Guarda(LocalFalso):
        def gerar(self, prompt, semente=None):
            vistos.append(prompt)
            return super().gerar(prompt, semente)

    monkeypatch.setattr(cbg, "_gerador_local", lambda: Guarda())
    gen = cbg.ColoringBookGenerator(output_dir=str(tmp_path), backend="local", force_lineart=True)
    gen.generate_image_local("cute puppy superhero")
    p = vistos[0]
    assert p.startswith(gl.GATILHO_LORA)
    assert "cute puppy superhero" in p
    for termo in ("line art", "no shading", "white background", "no black fill"):
        assert termo in p, termo
