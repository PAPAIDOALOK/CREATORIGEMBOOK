# CREATORIGEMBOOK

Clone local do [ElliottSax/coloring-books](https://github.com/ElliottSax/coloring-books) — gerador de livros de colorir (coloring books) para a Amazon KDP: imagens de IA grátis → arte de linha preto-no-branco → PDF 300 DPI no tamanho 8,5×11.

Setup validado nesta máquina em **2026-12-17**. Todos os comandos marcados como ✅ foram executados com sucesso; os demais são referência do repositório e **não foram testados** aqui.

## Requisitos

- **Python 3.12** — o `python` do PATH desta máquina é o 3.15; este projeto usa sempre o 3.12, por compatibilidade com o OpenCV. Confira com `py -0p` que a entrada `3.12` aparece na lista.
- **Internet** — necessária em dois momentos: no `pip install` e na geração (o backend padrão `pollinations` é gratuito e não exige chave de API).

## De onde veio esta pasta

Esta pasta foi criada com (ambos os comandos executados com sucesso em 2026-12-17) ✅:

```powershell
cd "C:\Users\ORIGEM\Documents\Projeto Padrão"
git clone https://github.com/ElliottSax/coloring-books.git "C:\Users\ORIGEM\Documents\Projeto Padrão\CREATORIGEMBOOK"
py -0p   # confirme que Python 3.12 aparece na lista antes de seguir
```

> Os documentos deste projeto (`README-CREATORIGEMBOOK.md`, `docs/superpowers/`) existem apenas nesta cópia local — o repo original do GitHub não os tem.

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

> Esta versão do código (v2.2.1) lista **19 temas** — os 7 originais (`mandalas`, `animals`, `nature`, `geometric`, `fantasy`, `patterns`, `inspirational`) mais `ocean`, `flowers`, `zen`, `christmas`, `halloween`, `celtic`, `japanese`, `space`, `food`, `architecture`, mais `cute_heroes` (Little Super Heroes, heróis fofos originais, infantil) e `cannabis_fun` (Chill Cannabis Fun, bem-humorado, só para adultos). O README original do repo ainda diz 7.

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

Outros scripts do repositório (**não testados** nesta máquina): `batch_generator.py` (vários livros), `complete_book_workflow.py` (fluxo completo), `cover_generator.py` / `generate_covers.py` (capas).

## Gerador local (sem API) — o padrão

As páginas são geradas **na placa NVIDIA deste computador**, com Stable Diffusion XL base 1.0 + SDXL-Lightning
(8 passos): sem chave, sem limite, sem espera e sem logo de terceiros, uns segundos por página. As duas licenças
(openrail++) permitem vender as imagens. A interface usa só este gerador.

**Instalar (uma vez):** dê dois cliques em `instalar-gerador-local.bat`. Ele instala o PyTorch para NVIDIA (CUDA 12.6)
e as bibliotecas no `venv`, baixa uns **7 GB** de modelos para `modelos\` (fora do git) confere tudo e, se
estiver pronto, reinicia a interface sozinho. Se a internet cair no meio, rode de novo: o que já baixou não baixa outra vez.

**Conferir:** `.\venv\Scripts\python.exe -X utf8 coloring_book_generator.py --check-local` (sai com 0 quando está
pronto). A aba **Status** da interface mostra a mesma coisa, com o nome e a memória da placa.

Se der erro de driver no passo do PyTorch, atualize o driver da NVIDIA (GeForce Experience ou nvidia.com) e rode o
instalador de novo.

## Pollinations: espera, novas tentativas e chave gratuita

Pelo CLI ainda dá para usar o Pollinations (`--backend pollinations`). Sem chave, ele aceita **um pedido a cada 45 segundos** (por internet) e recusa os outros com o erro 402. O
gerador espera esse tempo entre as páginas e tenta cada página até **5 vezes**, respeitando o "tente de novo em X
segundos" que o Pollinations manda. Por isso um livro de 30 páginas sem chave leva cerca de **25 minutos**, e as
imagens saem com o pequeno logo deles.

Com a **chave gratuita** (conta em https://enter.pollinations.ai), a espera cai para 3 segundos e o logo some. Para usar:

- crie o arquivo `pollinations_token.txt` na pasta do projeto com a chave dentro (ele fica fora do git), **ou**
- no PowerShell, antes de gerar ou de abrir a interface: `$env:POLLINATIONS_TOKEN = "sua-chave"`.

A chave só vai no cabeçalho do pedido, nunca no endereço. Os testes disso rodam sem internet:

```powershell
.\venv\Scripts\python.exe -m pytest -q test_pollinations.py
```

## Suíte de testes (validada) ✅

```powershell
.\venv\Scripts\python.exe -X utf8 test_quality_assurance.py --full   # ✅ 6/6 unit + integração
.\venv\Scripts\python.exe -X utf8 test_expanded_coverage.py          # ✅ 11/11
.\venv\Scripts\python.exe -X utf8 test_improved_lineart.py --quick   # ✅ SUCCESS
```

> O `-X utf8` é **obrigatório** no Windows: sem ele, esses scripts quebram no banner com caracteres Unicode (o stdout usa cp1252). Os dois últimos usam rede (Pollinations).

## Interface web (validada) ✅

O projeto tem uma interface local no navegador (Flask), em cima do CLI — nenhum arquivo original foi alterado.

```powershell
# 1) instalar as dependências da UI (uma vez)
.\venv\Scripts\python.exe -m pip install -r requirements-ui.txt

# 2) abrir a interface (abre o servidor; o navegador vai para http://127.0.0.1:5000)
.\venv\Scripts\python.exe -X utf8 ui\app.py
```

Quatro abas:

- **Gerar** — escolhe tema (19), título, páginas e arte de linha; botão **▶ GERAR** com barra de progresso ao vivo (`página N/M`) e log em tempo real.
- **Galeria** — cartões dos livros em `output/` com miniatura da 1ª página, botões **Abrir PDF** e **Abrir pasta**.
- **Testes** — roda os 3 scripts da suíte acima pela interface (mesmos comandos, com `-X utf8`) e mostra ✅/❌ com a saída.
- **Status** — fila (livre/ocupada), último trabalho, resultado (`exit 0`) e log rolante (erros `503`, avisos de DPI).

Notas: o servidor escuta **só na sua máquina** (`127.0.0.1`); a fila fica **em memória** (reiniciou o servidor, zerou); só roda **uma geração/teste por vez** (evita rate-limit do Pollinations); a geração usa o gerador local (veja acima). Validado de ponta a ponta em 2026-12-17: geração real de 1 página pela interface → `exit 0` → livro com PDF na galeria.

Testes da própria interface:

```powershell
.\venv\Scripts\python.exe -m pytest ui\ -v   # ✅ 11 passed
```

## Avisos conhecidos

- **DPI 299.9994:** na primeira geração o gerador avisou `DPI metadata is (299.9994, 299.9994), should be 300`. É arredondamento do upscale para 2550×3300 — valor muito próximo de 300; **a aceitação na KDP não foi testada** (fora do escopo deste setup). Não é erro de instalação.
- **Pollinations.ai fora do ar:** se o serviço falhar, a geração mostra erro HTTP/timeout. A instalação e o `--list-themes` continuam funcionando — o problema seria do serviço, não do ambiente.
- **Pollinations degradado pode demorar:** cada página espera até 120 s e ainda tenta de novo por até 180 s antes de desistir — com `--pages 30`, um serviço ruim pode parecer travado por **~5 minutos por página**. Um erro `503` pontual já foi observado em 2026-12-17; repetir a execução resolveu.
- **Sempre use `.\venv\Scripts\python.exe`**, nunca `python` solto: o `python` do PATH é o 3.15 do sistema.

## Documentos do projeto

- Design: `docs/superpowers/specs/2026-12-17-creatorigembook-design.md`
- Plano: `docs/superpowers/plans/2026-12-17-creatorigembook-setup.md`
- Documentação original do repo: `README.md`, `SETUP_GUIDE.md`, `QUICK_REFERENCE.md`, `CHANGELOG.md` (em inglês)
