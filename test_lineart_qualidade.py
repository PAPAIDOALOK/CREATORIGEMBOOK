#!/usr/bin/env python3
"""Qualidade da conversão para traço (convert_to_coloring_page).

Desenho de teste parecido com o que a IA devolve: contornos escuros, cores lisas,
pupilas pretas cheias, um pouco de ruído de compressão, e imagem QUADRADA.
Verifica o que estragou as páginas de 17/12/2026:
  - contorno contínuo (não pontilhado)
  - contorno único (não duplicado) e pupila cheia (não um anel)
  - traço grosso o bastante para colorir
  - proporção mantida (círculo continua círculo na página retrato)
  - margem de segurança da KDP sem tinta

Rodar: python test_lineart_qualidade.py  (ou pytest)
"""
import cv2
import numpy as np

from coloring_book_generator import ColoringBookGenerator

ALVO = (2550, 3300)


def desenho_de_teste(lado=1024, ruido=True):
    img = np.full((lado, lado, 3), 246, np.uint8)
    c = lado // 2
    # cabeça: cor lisa + contorno escuro
    cv2.circle(img, (c, int(lado * .38)), int(lado * .22), (120, 180, 250), -1, cv2.LINE_AA)
    cv2.circle(img, (c, int(lado * .38)), int(lado * .22), (25, 25, 25), 7, cv2.LINE_AA)
    # pupilas pretas cheias
    for dx in (-.07, .07):
        cv2.circle(img, (int(c + dx * lado), int(lado * .35)), int(lado * .03), (15, 15, 15), -1, cv2.LINE_AA)
    # corpo: cor lisa SEM contorno (a borda tem de virar linha mesmo assim)
    cv2.ellipse(img, (c, int(lado * .78)), (int(lado * .2), int(lado * .15)), 0, 0, 360, (90, 160, 90), -1, cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (3, 3), 0)
    if ruido:
        rng = np.random.default_rng(1)
        img = np.clip(img.astype(np.int16) + rng.normal(0, 4, img.shape).astype(np.int16), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes()


def converter(metodo="enhanced", **kw):
    gen = ColoringBookGenerator(force_lineart=True)
    dados = gen.convert_to_coloring_page(desenho_de_teste(**kw), method=metodo, target_size=ALVO)
    pagina = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_GRAYSCALE)
    return pagina


def pecas_de_tinta(pagina):
    tinta = (pagina < 128).astype(np.uint8)
    n, rotulos, stats, _ = cv2.connectedComponentsWithStats(tinta, connectivity=8)
    return tinta, n - 1, stats[1:]


def maior_peca(stats):
    return stats[np.argmax(stats[:, cv2.CC_STAT_AREA])]


def test_tamanho_e_preto_e_branco():
    for metodo in ("enhanced", "standard", "detailed"):
        p = converter(metodo)
        assert (p.shape[1], p.shape[0]) == ALVO, metodo
        assert set(np.unique(p)) <= {0, 255}, metodo


def test_contorno_continuo_sem_pontilhado():
    for metodo in ("enhanced", "standard", "detailed"):
        _, n, _ = pecas_de_tinta(converter(metodo))
        # cabeça, 2 pupilas, corpo: poucas peças. O defeito dava centenas.
        assert n <= 8, f"{metodo}: {n} pedaços de traço (linha quebrada/sujeira)"


def test_pupila_cheia_e_contorno_unico():
    p = converter("enhanced")
    tinta, _, stats = pecas_de_tinta(p)
    cab = maior_peca(stats)
    x, y, w, h = cab[:4]
    # pupilas: o centro de cada uma é preto (não virou anel)
    cy = y + int(h * (.35 - .16) / .44)
    for fx in (.5 - .07 / .44, .5 + .07 / .44):
        cx = x + int(w * fx)
        assert tinta[cy - 3:cy + 4, cx - 3:cx + 4].mean() > .9, "pupila virou anel"
    # numa linha no meio da cabeça, o contorno esquerdo é UMA faixa (não duas)
    linha = tinta[y + h // 2, x:x + w // 4]
    faixas = np.count_nonzero(np.diff(linha.astype(np.int8)) == 1) + int(linha[0])
    assert faixas == 1, f"contorno duplicado ({faixas} faixas)"


def test_traco_grosso_para_colorir():
    p = converter("enhanced")
    tinta, _, stats = pecas_de_tinta(p)
    x, y, w, h = maior_peca(stats)[:4]
    linha = tinta[y + h // 2, x:x + w // 4]
    largura = int(linha.sum())
    assert largura >= 9, f"traço com {largura}px a 300 dpi (fino demais)"


def test_proporcao_mantida():
    p = converter("enhanced")
    _, _, stats = pecas_de_tinta(p)
    _, _, w, h = maior_peca(stats)[:4]
    assert abs(w / h - 1) < .04, f"círculo deformado ({w}x{h})"


def test_margem_de_seguranca_kdp():
    p = converter("enhanced")
    m = int(.375 * 300)  # 0,375 pol de cada lado
    miolo = np.zeros_like(p, bool)
    miolo[m:-m, m:-m] = True
    assert (p[~miolo] == 255).all(), "tinta na margem de segurança"


if __name__ == "__main__":
    import sys
    falhas = 0
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            try:
                f()
                print(f"  ok   {nome}")
            except AssertionError as e:
                falhas += 1
                print(f"  FALHOU {nome}: {e}")
    sys.exit(1 if falhas else 0)


def desenho_ja_em_traco(lado=1024):
    """Como a IA desenha com o estilo livro de colorir: fundo branco, linhas pretas e hachuras finas."""
    img = np.full((lado, lado), 255, np.uint8)
    cv2.circle(img, (lado // 2, lado // 2), lado // 3, 0, 4, cv2.LINE_AA)
    for k in range(12):  # hachura: 12 linhas finas paralelas, 8 px uma da outra
        y = lado // 2 - 48 + 8 * k
        cv2.line(img, (lado // 2 - 120, y), (lado // 2 + 120, y), 0, 2, cv2.LINE_AA)
    ok, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    return buf.tobytes()


def test_desenho_ja_em_traco_mantem_os_detalhes():
    gen = ColoringBookGenerator(force_lineart=True)
    dados = gen.convert_to_coloring_page(desenho_ja_em_traco(), method="enhanced", target_size=ALVO)
    p = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_GRAYSCALE)
    tinta = (p < 128).astype(np.uint8)
    # a coluna no meio cruza as 12 linhas da hachura: elas continuam separadas (não viram uma mancha)
    coluna = tinta[:, ALVO[0] // 2]
    faixas = int(np.count_nonzero(np.diff(coluna.astype(np.int8)) == 1))
    assert faixas >= 12 + 2, f"hachura borrada: {faixas} faixas"
    assert set(np.unique(p)) <= {0, 255}
