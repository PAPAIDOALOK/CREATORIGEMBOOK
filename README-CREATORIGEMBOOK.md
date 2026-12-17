# CREATORIGEMBOOK

Clone local do [ElliottSax/coloring-books](https://github.com/ElliottSax/coloring-books) — gerador de livros de colorir (coloring books) para a Amazon KDP: imagens de IA grátis → arte de linha preto-no-branco → PDF 300 DPI no tamanho 8,5×11.

Setup validado nesta máquina em **2026-12-17**. Todos os comandos marcados como ✅ foram executados com sucesso; os demais são referência do repositório e **não foram testados** aqui.

## Requisitos

- **Python 3.12** — o `python` do PATH desta máquina é o 3.15, usado apenas como exceção; o ambiente deste projeto é 3.12 por compatibilidade com o OpenCV.
- **Internet** — o backend padrão `pollinations` é gratuito e não exige chave de API.

## Primeira vez (setup) ✅

Abra o PowerShell na pasta do projeto (`C:\Users\ORIGEM\Documents\Projeto Padrão\CREATORIGEMBOOK`):

```powershell
py -3.12 -m venv venv                                          # ✅ cria venv/
.\venv\Scripts\python.exe -m pip install --upgrade pip         # ✅
.\venv\Scripts\python.exe -m pip install -r requirements.txt   # ✅ instala requests, Pillow, reportlab, opencv-python, numpy
.\venv\Scripts\python.exe -c "import cv2, numpy, PIL, reportlab, requests; print('OK', cv2.__version__)"   # ✅ imprime OK 5.1.0
```

## Uso

Listar os temas ✅:

```powershell
.\venv\Scripts\python.exe coloring_book_generator.py --list-themes
```

> Esta versão do código (v2.2.1) lista **17 temas** — os 7 originais (`mandalas`, `animals`, `nature`, `geometric`, `fantasy`, `patterns`, `inspirational`) mais `ocean`, `flowers`, `zen`, `christmas`, `halloween`, `celtic`, `japanese`, `space`, `food`, `architecture`. O README original do repo ainda diz 7.

Gerar um livro de 1 página com PDF ✅ (comando validado de ponta a ponta):

```powershell
.\venv\Scripts\python.exe coloring_book_generator.py --theme mandalas --pages 1 --force-lineart --lineart-method enhanced --pdf --output output
```

Saída (gerada em `output\Mystical_Mandalas_20261217_100351\`):

| Arquivo | O que é | Tamanho validado |
|---|---|---|
| `images\page_001.png` | página 2550×3300 px (8,5×11 pol a 300 DPI) | 22.443 bytes |
| `Mystical_Mandalas.pdf` | PDF para upload na KDP | 13.261 bytes |
| `metadata.json` | metadados do livro | 716 bytes |

Flags principais (do `--help` do próprio script): `--theme` (tema), `--pages N` (padrão 30), `--pdf` (gera o PDF), `--backend {pollinations,huggingface,replicate}` (padrão `pollinations`), `--lineart-method {enhanced,standard,detailed}` (padrão `enhanced`), `--force-lineart`, `--title`, `--output`.

Outros scripts do repositório (**não testados** nesta máquina): `batch_generator.py` (vários livros), `complete_book_workflow.py` (fluxo completo), `cover_generator.py` / `generate_covers.py` (capas), `test_improved_lineart.py --quick` (teste de qualidade da arte de linha — `--help` validado ✅).

## Avisos conhecidos

- **DPI 299.9994:** na primeira geração o gerador avisou `DPI metadata is (299.9994, 299.9994), should be 300`. É arredondamento do upscale para 2550×3300; a KDP aceita (arredonda para 300). Não é erro de instalação.
- **Pollinations.ai fora do ar:** se o serviço falhar, a geração mostra erro HTTP/timeout. A instalação e o `--list-themes` continuam funcionando — o problema seria do serviço, não do ambiente.
- **Sempre use `.\venv\Scripts\python.exe`**, nunca `python` solto: o `python` do PATH é o 3.15 do sistema.

## Documentos do projeto

- Design: `docs/superpowers/specs/2026-12-17-creatorigembook-design.md`
- Plano: `docs/superpowers/plans/2026-12-17-creatorigembook-setup.md`
- Documentação original do repo: `README.md`, `SETUP_GUIDE.md`, `QUICK_REFERENCE.md`, `CHANGELOG.md` (em inglês)
