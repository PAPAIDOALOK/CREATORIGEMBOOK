"""Testes do gerador local (SDXL + Lightning) sem placa e sem rede: o pipeline é falso.

Rodar: .\\venv\\Scripts\\python.exe -m pytest -q test_gerador_local.py
"""
import io
import os
import sys

import pytest
from PIL import Image

import gerador_local as gl


class OutOfMemoryError(RuntimeError):
    """Mesmo nome da exceção do torch.cuda: é pelo nome que o gerador reconhece a falta de memória."""


class PipelineFalso:
    def __init__(self, falhas_de_memoria=0):
        self.chamadas = []
        self.offload = False
        self.falhas = falhas_de_memoria

    def enable_model_cpu_offload(self):
        self.offload = True

    def __call__(self, **kw):
        self.chamadas.append(kw)
        if self.falhas > 0:
            self.falhas -= 1
            raise OutOfMemoryError("CUDA out of memory")

        class Saida:
            images = [Image.new("RGB", (kw["width"], kw["height"]), "white")]

        return Saida()


class GeradorDeSementeFalso:
    def __init__(self, s):
        self.s = s

    def initial_seed(self):
        return self.s


@pytest.fixture(autouse=True)
def sem_torch_nos_testes(monkeypatch):
    # aqui não há torch: a semente vira um objeto falso com o mesmo initial_seed() do torch.Generator
    monkeypatch.setattr(gl, "_criar_gerador", GeradorDeSementeFalso)


def gerador_com(pipe):
    cargas = []

    def carregar():
        cargas.append(1)
        return pipe

    return gl.GeradorLocal(carregar=carregar), cargas


def test_gera_png_896x1152_com_8_passos_e_guidance_0():
    pipe = PipelineFalso()
    g, _ = gerador_com(pipe)
    png, semente = g.gerar("cute hero")
    im = Image.open(io.BytesIO(png))
    assert im.format == "PNG" and im.size == (896, 1152)
    kw = pipe.chamadas[0]
    assert kw["prompt"] == "cute hero"
    assert (kw["width"], kw["height"]) == (gl.LARGURA, gl.ALTURA) == (896, 1152)
    assert kw["num_inference_steps"] == gl.PASSOS == 8
    assert kw["guidance_scale"] == 0
    assert isinstance(semente, int)


def test_carrega_uma_vez_so():
    g, cargas = gerador_com(PipelineFalso())
    g.gerar("a")
    g.gerar("b")
    assert len(cargas) == 1


def test_semente_fixa_repete_e_semente_none_sorteia():
    pipe = PipelineFalso()
    g, _ = gerador_com(pipe)
    _, s1 = g.gerar("a", semente=1234)
    assert s1 == 1234
    assert pipe.chamadas[0]["generator"].initial_seed() == 1234
    sementes = {g.gerar("a")[1] for _ in range(5)}
    assert len(sementes) > 1


def test_falta_de_memoria_liga_offload_e_tenta_de_novo():
    pipe = PipelineFalso(falhas_de_memoria=1)
    g, _ = gerador_com(pipe)
    png, _ = g.gerar("a")
    assert pipe.offload is True
    assert len(pipe.chamadas) == 2
    assert png.startswith(b"\x89PNG")


def test_segunda_falta_de_memoria_vira_erro():
    g, _ = gerador_com(PipelineFalso(falhas_de_memoria=2))
    with pytest.raises(gl.ErroGeradorLocal):
        g.gerar("a")


def test_sem_torch_situacao_diz_sem_bibliotecas(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)  # import torch passa a falhar
    s = gl.situacao()
    assert s["bibliotecas"] is False and s["pronto"] is False
    assert s["mensagem"] == gl.MSG_SEM_BIBLIOTECAS


def test_sem_marca_pronto_nao_carrega(monkeypatch, tmp_path):
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    monkeypatch.setattr(gl, "_info_da_placa", lambda: ("NVIDIA GeForce RTX 3060", 12.0))
    monkeypatch.setattr(gl, "_bibliotecas_instaladas", lambda: True)
    s = gl.situacao()
    assert s["modelos"] is False and s["mensagem"] == gl.MSG_SEM_MODELOS
    carregou = []
    monkeypatch.setattr(gl, "_carregar_pipeline", lambda: carregou.append(1))
    with pytest.raises(gl.ErroGeradorLocal, match="Modelos não baixados"):
        gl.GeradorLocal().gerar("a")
    assert carregou == []


def test_sem_placa_gera_no_processador(monkeypatch, tmp_path):
    # sem NVIDIA o gerador continua pronto: roda no processador (como o FastSD CPU), só que mais devagar
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    (tmp_path / "PRONTO").write_text("ok", encoding="utf-8")
    monkeypatch.setattr(gl, "_bibliotecas_instaladas", lambda: True)
    monkeypatch.setattr(gl, "_info_da_placa", lambda: (None, None))
    s = gl.situacao()
    assert s["placa"] is None and s["pronto"] is True and s["modo"] == "processador"
    assert s["mensagem"] == gl.MSG_PROCESSADOR


def test_dispositivo_placa_ou_processador():
    assert gl._dispositivo("NVIDIA GeForce RTX 3060") == ("cuda", "float16")
    assert gl._dispositivo(None) == ("cpu", "float32")  # meia precisão no processador sai preta ou lenta


def test_tudo_pronto(monkeypatch, tmp_path):
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    (tmp_path / "PRONTO").write_text("ok", encoding="utf-8")
    monkeypatch.setattr(gl, "_bibliotecas_instaladas", lambda: True)
    monkeypatch.setattr(gl, "_info_da_placa", lambda: ("NVIDIA GeForce RTX 3060", 12.0))
    s = gl.situacao()
    assert s == {"bibliotecas": True, "placa": "NVIDIA GeForce RTX 3060", "memoria_gb": 12.0,
                 "modelos": True, "pronto": True, "mensagem": None, "modo": "placa"}


def test_hf_home_aponta_para_modelos(monkeypatch):
    monkeypatch.setenv("HF_HOME", "C:/outro/lugar")
    gl.preparar_ambiente()
    assert os.environ["HF_HOME"] == str(gl.PASTA_MODELOS)
    assert gl.PASTA_MODELOS.name == "modelos"


def test_importar_ja_define_hf_home_antes_de_qualquer_biblioteca():
    # o huggingface_hub lê o HF_HOME uma vez só, quando é importado: o gerador_local precisa defini-lo ao ser importado
    import subprocess
    codigo = "import os; import gerador_local as gl; print(os.environ['HF_HOME'] == str(gl.PASTA_MODELOS))"
    env = {**os.environ, "HF_HOME": "C:/outro/lugar"}
    r = subprocess.run([sys.executable, "-c", codigo], cwd=os.path.dirname(gl.__file__), env=env,
                       capture_output=True, text=True)
    assert r.stdout.strip() == "True", r.stderr


def test_erro_ao_carregar_vira_erro_do_gerador():
    def carregar():
        raise RuntimeError("arquivo corrompido")

    with pytest.raises(gl.ErroGeradorLocal, match="arquivo corrompido"):
        gl.GeradorLocal(carregar=carregar).gerar("a")


def test_situacao_nao_importa_torch(monkeypatch, tmp_path):
    # a aba Status chama situacao() a cada segundo: nada de importar torch nem abrir a placa no servidor
    monkeypatch.setattr(gl, "PASTA_MODELOS", tmp_path)
    monkeypatch.setattr(gl, "_info_da_placa", lambda: ("NVIDIA GeForce RTX 3060", 12.0))
    import builtins
    importados = []
    original = builtins.__import__

    def vigia(nome, *a, **k):
        importados.append(nome)
        return original(nome, *a, **k)

    monkeypatch.setattr(builtins, "__import__", vigia)
    gl.situacao()
    assert not [n for n in importados if n.split(".")[0] in ("torch", "diffusers", "huggingface_hub")]


def test_placa_pelo_nvidia_smi(monkeypatch):
    class R:
        returncode = 0
        stdout = "NVIDIA GeForce RTX 3060, 12288\n"

    monkeypatch.setattr(gl.subprocess, "run", lambda *a, **k: R())
    gl._consultar_placa.cache_clear()
    assert gl._consultar_placa() == ("NVIDIA GeForce RTX 3060", 12.0)


def test_sem_nvidia_smi_sem_placa(monkeypatch):
    def nao_existe(*a, **k):
        raise FileNotFoundError("nvidia-smi")

    monkeypatch.setattr(gl.subprocess, "run", nao_existe)
    gl._consultar_placa.cache_clear()
    assert gl._consultar_placa() == (None, None)
    gl._consultar_placa.cache_clear()


def test_nova_tentativa_acontece_fora_do_except():
    # a exceção da falta de memória (com os tensores da tentativa que falhou) já foi solta quando tenta de novo
    pipe = PipelineFalso(falhas_de_memoria=1)
    dentro_do_except = []
    original = pipe.__call__

    def chamar(**kw):
        dentro_do_except.append(sys.exc_info()[0] is not None)
        return original(**kw)

    pipe.__call__ = chamar
    g = gl.GeradorLocal(carregar=lambda: chamar_como_pipe(pipe, chamar))
    g.gerar("a")
    assert dentro_do_except == [False, False]


def chamar_como_pipe(pipe, chamar):
    class Envelope:
        def __call__(self, **kw):
            return chamar(**kw)

        def enable_model_cpu_offload(self):
            pipe.enable_model_cpu_offload()

    return Envelope()


class PipeComLora:
    def __init__(self):
        self.carregou = []
        self.fundiu = []

    def load_lora_weights(self, caminho, **kw):
        self.carregou.append(caminho)

    def fuse_lora(self, lora_scale=1.0, **kw):
        self.fundiu.append(lora_scale)


def test_lora_de_livro_de_colorir_e_aplicada(monkeypatch, tmp_path):
    arquivo = tmp_path / "lora.safetensors"
    arquivo.write_bytes(b"x")
    monkeypatch.setattr(gl, "_caminho_lora", lambda: str(arquivo))
    pipe = PipeComLora()
    assert gl._aplicar_lora(pipe) is True
    assert pipe.carregou == [str(arquivo)]
    assert pipe.fundiu == [gl.PESO_LORA]


def test_sem_lora_baixada_gera_mesmo_assim(monkeypatch, caplog):
    def falta():
        raise FileNotFoundError("lora não baixada")

    monkeypatch.setattr(gl, "_caminho_lora", falta)
    pipe = PipeComLora()
    assert gl._aplicar_lora(pipe) is False
    assert pipe.carregou == [] and "instalar-gerador-local.bat" in caplog.text


def test_lora_e_de_livro_de_colorir_e_licenca_comercial():
    assert gl.REPO_LORA == "artificialguybr/ColoringBookRedmond-V2"
    assert gl.ARQUIVO_LORA.endswith(".safetensors")
    assert "ColoringBookAF" in gl.GATILHO_LORA


class Tensor:
    def __init__(self, nome):
        self.nome = nome
        self.convertido = False

    def float(self):
        t = Tensor(self.nome)
        t.convertido = True
        return t


class PipeProcessador(PipelineFalso):
    """No processador os codificadores de texto ficam em bf16: o texto é codificado à parte e vai em fp32 ao UNet."""
    _creatorigem_processador = True

    def encode_prompt(self, prompt, device=None, num_images_per_prompt=1, do_classifier_free_guidance=True, **kw):
        self.codificou = (prompt, device, do_classifier_free_guidance)
        return Tensor("pe"), None, Tensor("pooled"), None


def test_no_processador_codifica_o_texto_a_parte_em_fp32():
    pipe = PipeProcessador()
    g, _ = gerador_com(pipe)
    g.gerar("hero", semente=1)
    kw = pipe.chamadas[0]
    assert "prompt" not in kw and pipe.codificou == ("hero", "cpu", False)
    assert kw["prompt_embeds"].convertido and kw["pooled_prompt_embeds"].convertido
    assert kw["guidance_scale"] == 0 and kw["num_inference_steps"] == gl.PASSOS


def test_na_placa_manda_o_texto_direto():
    pipe = PipelineFalso()
    g, _ = gerador_com(pipe)
    g.gerar("hero", semente=1)
    assert pipe.chamadas[0]["prompt"] == "hero"
