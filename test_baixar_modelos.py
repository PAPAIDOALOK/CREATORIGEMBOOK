"""O download dos modelos só marca PRONTO quando tudo baixou. Sem rede: os downloads são falsos.

Rodar: .\\venv\\Scripts\\python.exe -m pytest -q test_baixar_modelos.py
"""
import baixar_modelos as bm
import gerador_local as gl


def test_baixar_modelos_so_marca_pronto_no_fim(monkeypatch, tmp_path):
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    chamadas = []
    monkeypatch.setattr(bm, "_snapshot", lambda repo, padroes: chamadas.append(("base", repo, tuple(padroes))))
    monkeypatch.setattr(bm, "_arquivo", lambda repo, nome: chamadas.append(("unet", repo, nome)))
    assert bm.baixar() == 0
    assert (tmp_path / "PRONTO").exists()
    assert chamadas[0][1] == gl.MODELO_BASE and chamadas[1] == ("unet", gl.REPO_LIGHTNING, gl.ARQUIVO_UNET)
    assert chamadas[2] == ("unet", gl.REPO_LORA, gl.ARQUIVO_LORA)  # estilo livro de colorir
    padroes = chamadas[0][2]
    assert "vae/diffusion_pytorch_model.fp16.safetensors" in padroes
    assert "vae_1_0/diffusion_pytorch_model.fp16.safetensors" in padroes  # o diffusers novo exige
    assert not any(p.startswith("unet/diffusion") for p in padroes)  # o UNet vem do Lightning


def test_falha_no_download_nao_marca_pronto(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    monkeypatch.setattr(bm, "_snapshot", lambda repo, padroes: None)

    def falha(repo, nome):
        raise OSError("conexão caiu")

    monkeypatch.setattr(bm, "_arquivo", falha)
    assert bm.baixar() == 1
    assert not (tmp_path / "PRONTO").exists()
    assert "conexão caiu" in capsys.readouterr().out


def test_baixar_de_novo_apaga_marca_antiga_antes(monkeypatch, tmp_path):
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    (tmp_path / "PRONTO").write_text("velho", encoding="utf-8")
    visto = []
    monkeypatch.setattr(bm, "_snapshot", lambda repo, padroes: visto.append((tmp_path / "PRONTO").exists()))
    monkeypatch.setattr(bm, "_arquivo", lambda repo, nome: None)
    assert bm.baixar() == 0
    assert visto == [False]
