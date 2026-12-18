"""Monta um livro de colorir com história pronto para a Amazon KDP (paperback 8,5 x 11 pol, miolo preto e branco).

    python montar_kdp.py --historia livros_kdp/natal_ursos/historia.json --paginas <pasta com page_NNN.png> \
        --capa-arte <png da arte da capa> --saida livros_kdp/natal_ursos/saida

Gera dois PDFs, os que a KDP pede:
  * miolo.pdf  — páginas 8,5 x 11 sem sangria: título, copyright, "este livro pertence a", e para cada cena uma
                 página de texto (à esquerda) e a página de colorir (à direita), e o fim. Número par de páginas.
  * capa.pdf   — capa inteira (contracapa + lombada + capa) com 0,125 pol de sangria, lombada calculada pelo
                 número de páginas (papel branco: páginas x 0,002252 pol), espaço livre para o código de barras.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from reportlab.lib.colors import Color, HexColor, white, black
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

RAIZ = Path(__file__).parent
FONTES = RAIZ / "livros_kdp" / "fontes"
LARGURA, ALTURA = 8.5 * inch, 11 * inch
SANGRIA = 0.125 * inch
ESPESSURA_PAGINA = 0.002252  # polegadas por página, miolo preto e branco em papel branco (KDP)

VERMELHO = HexColor("#B0222C")
VERMELHO_ESCURO = HexColor("#7E1219")
VERDE = HexColor("#1E5B3A")
VERDE_ESCURO = HexColor("#123D26")
DOURADO = HexColor("#E8B64A")
CREME = HexColor("#FFF6E5")


def registrar_fontes() -> None:
    for nome, arq in (("Titulo", "mountains-of-christmas-latin-700-normal.ttf"),
                      ("Texto", "fredoka-latin-500-normal.ttf"),
                      ("TextoForte", "fredoka-latin-600-normal.ttf")):
        if nome not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(nome, str(FONTES / arq)))


# ---------------------------------------------------------------- enfeites em traço (dá para colorir no miolo)

def floco(c: canvas.Canvas, x: float, y: float, r: float, largura: float = 1.5) -> None:
    """Floco de neve de 6 pontas com galhinhos."""
    c.saveState()
    c.setLineWidth(largura)
    c.setLineCap(1)
    for k in range(6):
        a = math.radians(60 * k + 90)
        dx, dy = math.cos(a), math.sin(a)
        c.line(x, y, x + r * dx, y + r * dy)
        for f in (0.45, 0.7):
            bx, by = x + r * f * dx, y + r * f * dy
            for s in (-1, 1):
                b = a + s * math.radians(40)
                c.line(bx, by, bx + r * 0.28 * math.cos(b), by + r * 0.28 * math.sin(b))
    c.restoreState()


def azevinho(c: canvas.Canvas, x: float, y: float, tam: float, angulo: float = 0) -> None:
    """Raminho de azevinho: duas folhas e três frutinhas, só contorno."""
    c.saveState()
    c.translate(x, y)
    c.rotate(angulo)
    c.setLineWidth(1.6)
    for lado in (-1, 1):
        p = c.beginPath()
        p.moveTo(0, 0)
        p.curveTo(lado * tam * 0.35, tam * 0.25, lado * tam * 0.75, tam * 0.2, lado * tam, tam * 0.45)
        p.curveTo(lado * tam * 0.8, tam * 0.05, lado * tam * 0.4, -tam * 0.15, 0, 0)
        c.drawPath(p, stroke=1, fill=0)
    for bx, by in ((0, tam * 0.12), (-tam * 0.13, tam * 0.02), (tam * 0.13, tam * 0.02)):
        c.circle(bx, by, tam * 0.09, stroke=1, fill=0)
    c.restoreState()


def moldura(c: canvas.Canvas, margem: float) -> None:
    """Moldura dupla de cantos redondos com enfeites nos cantos (preto no branco, para colorir)."""
    c.saveState()
    c.setStrokeColor(black)
    c.setLineWidth(3)
    c.roundRect(margem, margem, LARGURA - 2 * margem, ALTURA - 2 * margem, 28)
    c.setLineWidth(1.2)
    d = 9
    c.roundRect(margem + d, margem + d, LARGURA - 2 * (margem + d), ALTURA - 2 * (margem + d), 22)
    for (x, y, ang) in ((margem + 40, ALTURA - margem - 40, -45), (LARGURA - margem - 40, ALTURA - margem - 40, 45),
                        (margem + 40, margem + 40, -135), (LARGURA - margem - 40, margem + 40, 135)):
        azevinho(c, x, y, 34, ang)
    c.restoreState()


def texto_centralizado(c, texto, fonte, tamanho, x_centro, y_topo, largura, entrelinha=1.35):
    """Quebra o texto em linhas e escreve centralizado a partir de y_topo; devolve o y depois da última linha."""
    linhas = []
    for paragrafo in texto.split("\n"):
        linhas += simpleSplit(paragrafo, fonte, tamanho, largura) or [""]
    c.setFont(fonte, tamanho)
    y = y_topo
    for linha in linhas:
        c.drawCentredString(x_centro, y, linha)
        y -= tamanho * entrelinha
    return y


def altura_texto(texto, fonte, tamanho, largura, entrelinha=1.35):
    n = sum(len(simpleSplit(p, fonte, tamanho, largura) or [""]) for p in texto.split("\n"))
    return n * tamanho * entrelinha


# ---------------------------------------------------------------- miolo

def pagina_titulo(c, h):
    moldura(c, 0.6 * inch)
    y = texto_centralizado(c, h["titulo"], "Titulo", 60, LARGURA / 2, ALTURA - 3.0 * inch, 6.2 * inch, 1.1)
    y = texto_centralizado(c, h["historia"], "TextoForte", 24, LARGURA / 2, y - 18, 6 * inch)
    texto_centralizado(c, h["subtitulo"], "Texto", 18, LARGURA / 2, y - 6, 6 * inch)
    for i, (x, y2, r) in enumerate(((2.4, 3.6, 28), (4.25, 3.1, 40), (6.1, 3.6, 28))):
        floco(c, x * inch, y2 * inch, r, 2)
    texto_centralizado(c, h["autor"], "TextoForte", 20, LARGURA / 2, 1.6 * inch, 6 * inch)


def pagina_copyright(c, h, ano):
    c.setFont("Texto", 11)
    linhas = [
        f"{h['titulo']}: {h['historia']}",
        f"Copyright \u00a9 {ano} {h['autor']}. All rights reserved.",
        "",
        "No part of this book may be reproduced or shared in any form without written permission",
        "from the publisher, except for brief quotations in reviews.",
        "",
        "Illustrations were created with the help of AI image tools and finished by the publisher.",
        "",
        "Coloring tip: place a sheet of paper behind the page you are coloring,",
        "so markers do not bleed through to the next page.",
    ]
    y = 4.2 * inch
    for linha in linhas:
        c.drawCentredString(LARGURA / 2, y, linha)
        y -= 16
    floco(c, LARGURA / 2, 5.4 * inch, 26, 1.6)


def pagina_pertence(c, h):
    moldura(c, 0.6 * inch)
    texto_centralizado(c, "This book belongs to", "Titulo", 46, LARGURA / 2, ALTURA / 2 + 1.6 * inch, 6 * inch)
    c.setLineWidth(1.5)
    c.line(1.8 * inch, ALTURA / 2 - 0.2 * inch, LARGURA - 1.8 * inch, ALTURA / 2 - 0.2 * inch)
    for x in (2.6, 4.25, 5.9):
        floco(c, x * inch, ALTURA / 2 - 1.6 * inch, 30, 2)


def pagina_texto(c, numero, texto):
    moldura(c, 0.6 * inch)
    # número da cena dentro de um círculo (para colorir)
    c.setLineWidth(2.5)
    c.circle(LARGURA / 2, ALTURA - 1.75 * inch, 0.42 * inch, stroke=1, fill=0)
    c.setFont("TextoForte", 30)
    c.drawCentredString(LARGURA / 2, ALTURA - 1.75 * inch - 11, str(numero))
    largura = 5.6 * inch
    tamanho = 26
    while altura_texto(texto, "Texto", tamanho, largura) > 5.2 * inch and tamanho > 16:
        tamanho -= 1
    h = altura_texto(texto, "Texto", tamanho, largura)
    texto_centralizado(c, texto, "Texto", tamanho, LARGURA / 2, ALTURA / 2 + h / 2 + 0.2 * inch, largura)
    for x in (2.7, 4.25, 5.8):
        floco(c, x * inch, 1.75 * inch, 18, 1.5)


def pagina_imagem(c, png: Path):
    c.drawImage(ImageReader(str(png)), 0, 0, LARGURA, ALTURA)


def pagina_fim(c, h):
    moldura(c, 0.6 * inch)
    texto_centralizado(c, "Merry Christmas!", "Titulo", 54, LARGURA / 2, ALTURA - 3.2 * inch, 6 * inch)
    texto_centralizado(c, "Thank you for coloring Pip's story.\nIf you enjoyed this book, a short review on Amazon\n"
                          "helps other families find it.", "Texto", 18, LARGURA / 2, ALTURA / 2 + 0.6 * inch,
                       6 * inch, 1.5)
    for x in (2.6, 4.25, 5.9):
        floco(c, x * inch, 2.6 * inch, 32, 2)


def pagina_desenho_livre(c):
    moldura(c, 0.6 * inch)
    texto_centralizado(c, "Draw your favorite part of the story!", "TextoForte", 24, LARGURA / 2,
                       ALTURA - 1.75 * inch, 5.4 * inch)


def montar_miolo(h: dict, paginas: Path, saida: Path, ano: int) -> int:
    registrar_fontes()
    # fonte inicial embutida: a KDP exige todas as fontes embutidas (o padrão Helvetica não vem embutido)
    c = canvas.Canvas(str(saida), pagesize=(LARGURA, ALTURA), initialFontName="Texto")
    c.setTitle(f"{h['titulo']} - interior")
    c.setAuthor(h["autor"])
    total = 0

    def nova():
        nonlocal total
        c.showPage()
        total += 1

    pagina_titulo(c, h); nova()
    pagina_copyright(c, h, ano); nova()
    pagina_pertence(c, h); nova()
    for i, cena in enumerate(h["cenas"], start=1):
        png = paginas / f"page_{i:03d}.png"
        if not png.exists():
            raise FileNotFoundError(f"Falta a página da cena {i}: {png}")
        pagina_texto(c, i, cena["texto"]); nova()   # par (esquerda)
        pagina_imagem(c, png); nova()               # ímpar (direita)
    pagina_fim(c, h); nova()
    pagina_desenho_livre(c); nova()
    if total % 2:
        nova()  # a KDP imprime em folhas: número par de páginas
    c.save()
    return total


# ---------------------------------------------------------------- capa

def fundo_flocos(c, x0, y0, w, h, cor, semente=3):
    """Flocos claros espalhados (padrão fixo) sobre a área."""
    import random
    rnd = random.Random(semente)
    c.saveState()
    c.setStrokeColor(cor)
    for _ in range(int(w * h / (inch * inch) * 0.9)):
        floco(c, x0 + rnd.random() * w, y0 + rnd.random() * h, rnd.uniform(6, 16), 1.2)
    c.restoreState()


def texto_contornado(c, texto, fonte, tamanho, x, y, cor, contorno, espessura):
    t = c.beginText()
    t.setTextOrigin(x - pdfmetrics.stringWidth(texto, fonte, tamanho) / 2, y)
    t.setFont(fonte, tamanho)
    t.setTextRenderMode(1)
    c.saveState()
    c.setStrokeColor(contorno)
    c.setLineWidth(espessura)
    c.setLineJoin(1)
    t.textLine(texto)
    c.drawText(t)
    c.restoreState()
    c.setFillColor(cor)
    c.setFont(fonte, tamanho)
    c.drawCentredString(x, y, texto)


def arte_colorida(arte: Path) -> bool:
    """A arte da capa é colorida (ocupa a frente inteira) ou traço preto e branco (vai num cartão branco)?"""
    import cv2
    img = cv2.imread(str(arte))
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return float((hsv[:, :, 1] > 60).mean()) > 0.15


def preparar_frente(arte: Path, largura_pol: float, altura_pol: float, pasta: Path) -> Path:
    """Recorta a arte colorida no formato da frente (com sangria) e escurece em degradê o alto e o pé,
    para o título e a faixa ficarem legíveis. Devolve um JPEG de alta qualidade."""
    import cv2
    import numpy as np
    img = cv2.imread(str(arte)).astype(np.float32)
    h, w = img.shape[:2]
    alvo = largura_pol / altura_pol
    if w / h > alvo:  # sobra largura: corta dos dois lados
        nw = int(round(h * alvo))
        x0 = (w - nw) // 2
        img = img[:, x0:x0 + nw]
    else:
        nh = int(round(w / alvo))
        y0 = (h - nh) // 2
        img = img[y0:y0 + nh]
    h, w = img.shape[:2]
    y = np.linspace(0, 1, h)[:, None, None]
    topo = np.clip(1 - y / 0.30, 0, 1) ** 1.6 * 0.80   # 30% de cima
    pe = np.clip((y - 0.80) / 0.20, 0, 1) ** 1.4 * 0.70  # 20% de baixo
    escuro = np.array([28, 18, 120], np.float32)  # vermelho escuro (BGR)
    a = np.maximum(topo, pe)
    img = img * (1 - a) + escuro * a
    saida = pasta / "_frente.jpg"
    cv2.imwrite(str(saida), np.clip(img, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
    return saida


def montar_capa(h: dict, arte: Path, miniaturas: list, num_paginas: int, saida: Path) -> dict:
    registrar_fontes()
    lombada = num_paginas * ESPESSURA_PAGINA * inch
    W = SANGRIA + LARGURA + lombada + LARGURA + SANGRIA
    H = SANGRIA + ALTURA + SANGRIA
    c = canvas.Canvas(str(saida), pagesize=(W, H), initialFontName="Texto")
    c.setTitle(f"{h['titulo']} - cover")
    c.setAuthor(h["autor"])
    x_frente = SANGRIA + LARGURA + lombada  # onde começa a capa (frente)

    # fundos: contracapa verde, lombada + frente vermelhas (com sangria)
    c.setFillColor(VERDE)
    c.rect(0, 0, SANGRIA + LARGURA, H, stroke=0, fill=1)
    c.setFillColor(VERMELHO)
    c.rect(SANGRIA + LARGURA, 0, W - SANGRIA - LARGURA, H, stroke=0, fill=1)
    fundo_flocos(c, 0, 0, SANGRIA + LARGURA, H, Color(1, 1, 1, alpha=0.13), 5)
    fundo_flocos(c, SANGRIA + LARGURA, 0, W - SANGRIA - LARGURA, H, Color(1, 1, 1, alpha=0.13), 9)

    # ---------- frente
    cx = x_frente + LARGURA / 2
    topo = SANGRIA + ALTURA
    titulo = h["titulo"].split(" ")
    linha1, linha2 = " ".join(titulo[:-1]), titulo[-1]  # "Cozy Christmas" / "Bears"
    texto_contornado(c, linha1, "Titulo", 66, cx, topo - 1.45 * inch, white, VERMELHO_ESCURO, 7)
    texto_contornado(c, linha2, "Titulo", 92, cx, topo - 2.55 * inch, DOURADO, VERMELHO_ESCURO, 8)
    colorida = arte_colorida(arte)
    if colorida:
        # arte colorida na frente inteira (da lombada até a sangria de fora), por baixo do título
        frente = preparar_frente(arte, (LARGURA + SANGRIA) / inch, H / inch, saida.parent)
        c.drawImage(ImageReader(str(frente)), x_frente, 0, LARGURA + SANGRIA, H)
        texto_contornado(c, linha1, "Titulo", 66, cx, topo - 1.45 * inch, white, VERMELHO_ESCURO, 7)
        texto_contornado(c, linha2, "Titulo", 92, cx, topo - 2.55 * inch, DOURADO, VERMELHO_ESCURO, 8)
    # arte de traço: num cartão branco com borda dourada
    cart_w, cart_h = 5.6 * inch, 6.3 * inch
    cart_x, cart_y = cx - cart_w / 2, SANGRIA + 1.55 * inch
    if not colorida:
        c.setFillColor(white)
        c.setStrokeColor(DOURADO)
        c.setLineWidth(6)
        c.roundRect(cart_x, cart_y, cart_w, cart_h, 24, stroke=1, fill=1)
        img = ImageReader(str(arte))
        iw, ih = img.getSize()
        esc = min((cart_w - 0.4 * inch) / iw, (cart_h - 0.4 * inch) / ih)
        c.drawImage(img, cx - iw * esc / 2, cart_y + (cart_h - ih * esc) / 2, iw * esc, ih * esc)
    # faixa com o subtítulo
    c.setFillColor(VERDE)
    c.setStrokeColor(DOURADO)
    c.setLineWidth(3)
    faixa_w = 6.6 * inch
    c.roundRect(cx - faixa_w / 2, SANGRIA + 0.72 * inch, faixa_w, 0.62 * inch, 12, stroke=1, fill=1)
    c.setFillColor(white)
    c.setFont("TextoForte", 21)
    c.drawCentredString(cx, SANGRIA + 0.93 * inch, h["subtitulo"])
    c.setFont("TextoForte", 16)
    c.setFillColor(CREME)
    c.drawCentredString(cx, SANGRIA + 0.42 * inch, h["autor"])  # texto a mais de 0,25 pol do corte

    # ---------- contracapa
    bx = SANGRIA + LARGURA / 2
    margem = SANGRIA + 0.6 * inch
    larg_txt = LARGURA - 1.2 * inch
    c.setFillColor(DOURADO)
    c.setFont("Titulo", 40)
    c.drawCentredString(bx, topo - 1.25 * inch, "Help Pip save Christmas!")
    c.setFillColor(white)
    blurb = ("On a stormy Christmas Eve, a little bear named Pip sees Santa's sleigh tossed by the wind, and a big "
             "red sack of presents falls into the snowy forest. With Papa Bear and his friends Benny Bunny, Fifi Fox "
             "and Olive the Owl, Pip sets off to deliver every gift before morning.")
    y = texto_centralizado(c, blurb, "Texto", 15, bx, topo - 1.85 * inch, larg_txt, 1.45)
    itens = ["30 story scenes to read and color", "A cozy story about kindness and giving",
             "Large 8.5 x 11 in pages with clear line art", "Perfect Christmas gift for ages 4-8"]
    y -= 8
    c.setFont("TextoForte", 15)
    for item in itens:
        c.setFillColor(DOURADO)
        c.circle(margem + 0.45 * inch, y + 5, 4, stroke=0, fill=1)
        c.setFillColor(white)
        c.drawString(margem + 0.62 * inch, y, item)
        y -= 24
    # miniaturas de páginas internas
    n = len(miniaturas)
    mw = 2.05 * inch
    mh = mw * 11 / 8.5
    esp = (LARGURA - 1.2 * inch - n * mw) / max(1, n - 1)
    my = SANGRIA + 1.75 * inch
    for k, mini in enumerate(miniaturas):
        mx = margem + k * (mw + esp)
        c.saveState()
        c.translate(mx + mw / 2, my + mh / 2)
        c.rotate((-4, 2, -2)[k % 3])
        c.setFillColor(white)
        c.setStrokeColor(DOURADO)
        c.setLineWidth(2.5)
        c.rect(-mw / 2, -mh / 2, mw, mh, stroke=1, fill=1)
        c.drawImage(ImageReader(str(mini)), -mw / 2 + 4, -mh / 2 + 4, mw - 8, mh - 8)
        c.restoreState()
    # assinatura (canto inferior esquerdo; o código de barras da KDP vai no canto inferior direito)
    c.setFillColor(CREME)
    c.setFont("TextoForte", 14)
    c.drawString(margem, SANGRIA + 0.7 * inch, h["autor"])

    c.save()
    return {"largura_pol": round(W / inch, 4), "altura_pol": round(H / inch, 4),
            "lombada_pol": round(lombada / inch, 4), "paginas": num_paginas}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--historia", type=Path, required=True)
    p.add_argument("--paginas", type=Path, required=True, help="pasta com page_001.png ... page_NNN.png")
    p.add_argument("--capa-arte", type=Path, required=True)
    p.add_argument("--miniaturas", type=int, nargs="*", default=[1, 9, 26], help="cenas que aparecem na contracapa")
    p.add_argument("--ano", type=int, default=2026)
    p.add_argument("--saida", type=Path, required=True)
    a = p.parse_args(argv)
    h = json.loads(a.historia.read_text(encoding="utf-8"))
    a.saida.mkdir(parents=True, exist_ok=True)
    total = montar_miolo(h, a.paginas, a.saida / "miolo.pdf", a.ano)
    medidas = montar_capa(h, a.capa_arte, [a.paginas / f"page_{n:03d}.png" for n in a.miniaturas], total,
                          a.saida / "capa.pdf")
    (a.saida / "medidas.json").write_text(json.dumps(medidas, indent=2), encoding="utf-8")
    print(f"Miolo: {total} páginas | Capa: {medidas}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
