"""Divisão das páginas entre as placas do Kaggle (sem placa e sem rede)."""
from pathlib import Path

import gerar_na_nuvem as nv
import rodar_no_kaggle as rk


def test_duas_placas_dividem_o_livro_ao_meio():
    assert rk.dividir(30, 2) == (2, 15)
    assert rk.dividir(3, 2) == (2, 2)
    assert rk.dividir(5, 0) == (1, 5)  # sem placa: tudo numa parte só


def test_cada_parte_vai_para_uma_placa_e_cobre_todas_as_paginas():
    cmds = rk.comandos("cute_heroes", 7, "enhanced", 2, Path("/tmp/p"))
    assert [env["CUDA_VISIBLE_DEVICES"] for _, env in cmds] == ["0", "1"]
    vistas = []
    for cmd, _ in cmds:
        parte, por_parte = int(cmd[cmd.index("--parte") + 1]), int(cmd[cmd.index("--por-parte") + 1])
        vistas += nv.paginas_da_parte(7, parte, por_parte)
    assert vistas == list(range(7))


def test_sem_nvidia_smi_zero_placas(monkeypatch):
    def nao_existe(*a, **k):
        raise FileNotFoundError("nvidia-smi")

    monkeypatch.setattr(rk.subprocess, "run", nao_existe)
    assert rk.contar_placas() == 0
