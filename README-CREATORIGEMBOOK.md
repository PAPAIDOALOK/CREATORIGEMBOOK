# CREATORIGEMBOOK — livros de colorir para a Amazon KDP

Gera livros de colorir prontos para a KDP: a IA desenha cada página, o programa transforma o desenho em traço
preto no branco (linhas inteiras e grossas, sem sombra), encaixa na página 8,5 × 11 pol a 300 DPI com margem de
segurança e monta o PDF.

Baseado em [ElliottSax/coloring-books](https://github.com/ElliottSax/coloring-books), com a interface web, o gerador
local, a geração na nuvem do GitHub, a conversão de traço nova e os temas novos da Origem.

**19 temas:** mandalas, animals, nature, geometric, fantasy, patterns, inspirational, ocean, flowers, zen,
christmas, halloween, celtic, japanese, space, food, architecture, `cute_heroes` (Little Super Heroes, infantil) e
`cannabis_fun` (Chill Cannabis Fun, só para adultos).

---

## Escolha como gerar

| Jeito | Precisa instalar? | Precisa de chave? | Velocidade | Para quem |
|---|---|---|---|---|
| **1. Nuvem do GitHub + Cloudflare** (recomendado) | Não | Sim, grátis (uma vez) | Rápida: segundos por página | Quem quer livros rápidos sem o PC |
| **1a. Nuvem do GitHub, modelo próprio** | Não | Não | Lenta por página, mas várias ao mesmo tempo | Quem quer o traço do estilo livro de colorir |
| **1b. Kaggle** (placa de vídeo grátis) | Não | Não | Rápida: segundos por página | Quem quer livros rápidos de graça |
| **2. No seu PC, com a interface** | Sim, uma vez (~7 GB) | Não | Rápida com placa NVIDIA; lenta sem ela | Quem gera muitos livros |
| **3. Pollinations (pela linha de comando)** | Só o básico | Sim (grátis) | Rápida | Testes rápidos |

Todos usam a mesma conversão de traço e montam o mesmo PDF.

---

## 1. Gerar na nuvem do GitHub com a Cloudflare (rápido, sem instalar nada)

O botão **Gerar livro** do GitHub usa, por padrão, o **Cloudflare Workers AI** (modelo FLUX.1 schnell, licença
Apache 2.0, pode vender). Cada página sai em segundos. A Cloudflare dá **10.000 "neurons" grátis por dia**, sem
cartão: com as configurações daqui, umas **130 páginas por dia**. A cota volta à meia-noite UTC (21h em Brasília).

### Ligar a Cloudflare (uma vez, ~5 minutos)

1. **Conta:** crie em https://dash.cloudflare.com/sign-up (grátis, sem cartão) e confirme o e-mail.
2. **Abrir a página certa:** no painel da Cloudflare, abra **Workers AI** (menu da esquerda, em **AI**) e clique em
   **Use REST API**.
3. **Token e Account ID:** clique em **Create a Workers AI API Token** → **Create API Token** → **Copy API Token**
   (guarde: é o token). Na mesma página, copie o valor de **Account ID**.
4. **Guardar no GitHub:** abra https://github.com/PAPAIDOALOK/CREATORIGEMBOOK/settings/secrets/actions →
   **New repository secret** duas vezes:
   - Name `CLOUDFLARE_ACCOUNT_ID`, Secret: o Account ID;
   - Name `CLOUDFLARE_API_TOKEN`, Secret: o token.

Os segredos do GitHub ficam escondidos (nem aparecem nos registros). Nunca cole o token em conversa ou no código.

No PC (opcional): crie `cloudflare.txt` na pasta do projeto com o Account ID na 1ª linha e o token na 2ª (ele fica
fora do Git) e gere com `--backend cloudflare`.

Pronto: o **Gerar livro** (abaixo) já usa a Cloudflare. Para usar o modelo próprio (mais lento, com o estilo livro
de colorir), escolha **gerador → github** ao pedir o livro.

## 1a. Pedir e pegar o livro na nuvem do GitHub

O GitHub roda o gerador de graça nos computadores dele (o repositório é público). Cada máquina gera algumas
páginas ao mesmo tempo que as outras; no fim, uma máquina junta tudo e monta o PDF.

### Pedir um livro

**Pelo site do GitHub:**

1. Abra https://github.com/PAPAIDOALOK/CREATORIGEMBOOK/actions
2. Clique em **Gerar livro** (à esquerda) e depois em **Run workflow** (à direita).
3. Preencha:
   - **Tema**: a chave do tema, por exemplo `cute_heroes` (lista acima).
   - **Quantas páginas**: de 1 a 100.
   - **Título do livro**.
   - **Páginas por máquina**: deixe `2` (só vale para o gerador `github`).
   - **gerador**: `cloudflare` (rápido, padrão) ou `github` (modelo próprio, lento).
4. Clique no botão verde **Run workflow**.

**Ou pelo Claude:** peça "gera um livro de 30 páginas do tema X" e ele dispara daqui.

### Pegar o livro pronto

Quando o ✅ verde aparecer em Actions, o livro estará na branch **livros**:
https://github.com/PAPAIDOALOK/CREATORIGEMBOOK/tree/livros/livros

Cada livro tem uma pasta com:

| Arquivo | O que é |
|---|---|
| `Titulo.pdf` | o PDF para enviar à KDP |
| `images/page_NNN.png` | cada página em traço, 2550 × 3300 px (300 DPI) |
| `brutas/bruta_NNN.png` | o desenho original da IA de cada página, para conferir |
| `metadata.json` | pedido e semente de cada página (para refazer igual) |

Para baixar o PDF: clique nele e depois em **Download raw file** (ícone de seta).

### Bom saber

- Com a **Cloudflare**, um livro de 30 páginas fica pronto em poucos minutos. Se a cota do dia acabar, as páginas
  que faltaram aparecem como `"ok": false` no `metadata.json`.
- Com o gerador **github**, a primeira vez baixa os modelos (~7 GB) para o cache do GitHub; as máquinas não têm
  placa de vídeo, então cada página leva uns 6 minutos, mas até 20 máquinas trabalham ao mesmo tempo.
- Uma página que falhar aparece como `"ok": false` no `metadata.json`; o resto do livro sai assim mesmo.

---

## 1b. Gerar no Kaggle (placa de vídeo grátis, rápido)

O Kaggle (do Google) empresta de graça duas placas de vídeo T4 por até 30 horas por semana, sem cartão. Com
elas cada página leva segundos, com o mesmo estilo livro de colorir da nuvem do GitHub.

### Preparar (uma vez)

1. Crie a conta em https://www.kaggle.com (pode entrar com a conta Google).
2. Verifique o telefone em **Settings → Phone verification** (sem isso o Kaggle não libera placa nem internet).
3. Abra https://www.kaggle.com/code e clique em **New Notebook**.
4. No menu **File → Import Notebook**, cole no campo **Link** o endereço
   `https://github.com/PAPAIDOALOK/CREATORIGEMBOOK/blob/main/kaggle/gerar_livro.ipynb` e importe.
5. No painel da direita, em **Session options**: **Accelerator → GPU T4 x2** e **Internet → On**.
6. Clique em **Save Version** (no alto) para o caderno ficar guardado na sua conta.

### Gerar um livro

1. Abra o caderno salvo em https://www.kaggle.com/code (aba **Your Work**).
2. Na segunda célula, mude `TEMA`, `PAGINAS` e `TITULO`.
3. Clique em **Run All**.
4. No fim aparecem as páginas e o link do PDF. O PDF também fica na aba **Output**, à direita, para baixar.

Na primeira vez de cada sessão o caderno baixa os modelos (~7 GB, uns 2 minutos no Kaggle); depois cada página
leva poucos segundos, com as duas placas trabalhando ao mesmo tempo. Desligue a sessão (botão **Stop**) quando
terminar, para não gastar as horas da semana.

---

## 2. Instalar no seu PC (Windows)

### O que precisa

- **Windows 10 ou 11**.
- **Python 3.12** — https://www.python.org/downloads/release/python-3120/ (na instalação, marque
  *Add python.exe to PATH*). Confira com `py -0p`: a linha `3.12` precisa aparecer.
- **Git** (opcional, para atualizar fácil) — https://git-scm.com/download/win
- **Espaço:** uns 12 GB livres (modelos + bibliotecas).
- **Memória:** 16 GB de RAM recomendados.
- **Placa de vídeo:** NVIDIA deixa tudo rápido (segundos por página). **Sem NVIDIA também funciona**, no
  processador, só que cada página leva alguns minutos.

### Baixar o projeto

Com Git (no PowerShell):

```powershell
cd "$HOME\Documents"
git clone https://github.com/PAPAIDOALOK/CREATORIGEMBOOK.git
cd CREATORIGEMBOOK
```

Sem Git: em https://github.com/PAPAIDOALOK/CREATORIGEMBOOK clique em **Code → Download ZIP** e extraia.

### Instalar (uma vez)

Dê **dois cliques em `instalar.bat`**. Ele faz tudo sozinho:

1. cria o ambiente Python (`venv\`);
2. instala as bibliotecas do gerador e da interface;
3. instala o PyTorch e baixa os modelos de IA (~7 GB) para `modelos\`;
4. confere se está tudo pronto e abre a interface.

Se a internet cair no meio, rode de novo: o que já baixou não baixa outra vez.

### Usar a interface

Dê dois cliques em **`reiniciar-interface.bat`** (abre a interface; se já estiver aberta, reinicia) e acesse
http://127.0.0.1:5000 no navegador. Deixe a janela preta aberta enquanto usa.

- **Gerar** — tema, título, número de páginas e tipo de traço; botão **▶ GERAR** com progresso ao vivo.
- **Galeria** — os livros prontos, com **Abrir PDF** e **Abrir pasta**.
- **Testes** — roda os testes pela interface.
- **Status** — mostra se o gerador está pronto, e se está usando a placa ou o processador.

Os livros ficam em `output\`.

### Usar pela linha de comando

```powershell
# ver os temas
.\venv\Scripts\python.exe -X utf8 coloring_book_generator.py --list-themes

# gerar 30 páginas com PDF no gerador local
.\venv\Scripts\python.exe -X utf8 coloring_book_generator.py --theme cute_heroes --pages 30 --force-lineart --pdf --output output

# conferir se o gerador local está pronto (placa ou processador, modelos)
.\venv\Scripts\python.exe -X utf8 coloring_book_generator.py --check-local
```

Use sempre `.\venv\Scripts\python.exe` (não o `python` solto) e o `-X utf8`.

### Atualizar para a versão mais nova

Com Git: `git pull` na pasta do projeto e depois dois cliques em `instalar.bat` (só baixa o que falta, por
exemplo o estilo livro de colorir novo). Sem Git: baixe o ZIP de novo e copie a pasta `modelos\` da versão antiga
para a nova, para não baixar os 7 GB outra vez.

---

## 3. Pollinations com chave (opcional)

O Pollinations é um serviço gratuito de IA na internet. **Sem chave, ele põe o logo dele na imagem**, e a KDP
recusa página com logo — por isso o gerador se recusa a usar o Pollinations sem chave.

1. Crie a conta grátis em https://enter.pollinations.ai e copie a chave.
2. Na pasta do projeto, crie o arquivo **`pollinations_token.txt`** com a chave dentro (ele fica fora do Git).
3. Gere com `--backend pollinations`:

```powershell
.\venv\Scripts\python.exe -X utf8 coloring_book_generator.py --backend pollinations --theme mandalas --pages 5 --force-lineart --pdf --output output
```

Nunca cole a chave em conversas ou no código: só no arquivo.

---

## Como a página é feita

1. **Desenho:** SDXL base 1.0 + SDXL-Lightning (8 passos) + o estilo **ColoringBook.Redmond V2**, com o pedido
   "só traço, sem sombra, sem preenchimento preto".
2. **Traço:** quando a IA já entrega o desenho em traço (o normal, com o estilo livro de colorir), o programa só
   limpa: separa preto e branco, tira sujeira e engrossa linhas finas demais, mantendo hachuras e detalhes. Quando
   vem um desenho sombreado, a imagem é separada em poucos tons e a borda entre eles vira linha (manchas pretas
   grandes viram só contorno).
3. **Página:** o desenho entra em 8,5 × 11 pol a 300 DPI **sem esticar**, com 0,5 pol de margem branca
   (a KDP pede no mínimo 0,375 pol).
4. **PDF:** página de título + uma página de colorir por folha.

**Licenças dos modelos** (todas permitem vender as imagens): SDXL base 1.0 e SDXL-Lightning (CreativeML Open
RAIL++-M), ColoringBook.Redmond V2 (CreativeML OpenRAIL-M). O código original do ElliottSax/coloring-books não tem
licença declarada.

---

## Testes

```powershell
.\venv\Scripts\python.exe -m pytest -q test_lineart_qualidade.py test_pollinations.py test_backend_local.py test_gerador_local.py test_baixar_modelos.py test_gerar_na_nuvem.py test_rodar_no_kaggle.py test_cloudflare.py ui\test_app.py
.\venv\Scripts\python.exe -X utf8 test_expanded_coverage.py
```

Nenhum desses testes precisa de internet nem de placa de vídeo. O `test_lineart_qualidade.py` confere a qualidade
do traço: linhas contínuas, contorno único, pupila cheia, traço grosso, desenho sem esticar e margem da KDP.

---

## Problemas comuns

| O que aparece | O que fazer |
|---|---|
| `Python 3.12 nao encontrado` | Instale o Python 3.12 (link acima) e rode o `instalar.bat` de novo. |
| `Modelos não baixados` | Rode o `instalar.bat` (ou `instalar-gerador-local.bat`) de novo. |
| Status diz "no processador (mais devagar)" | Normal sem placa NVIDIA. Um livro de 30 páginas pode levar 1 a 2 horas; ou use a nuvem do GitHub. |
| `Estilo livro de colorir não instalado` | Rode o instalador de novo: baixa só esse arquivo (~170 MB). |
| `Pollinations sem chave` | Crie a chave (seção 3) ou use o gerador local / a nuvem. |
| `Cloudflare sem chaves` | Faça os 4 passos da seção 1 (os dois segredos no GitHub). |
| `acabou a cota grátis do dia` | Espere a meia-noite UTC (21h em Brasília) ou gere com o gerador `github`. |
| A interface não abre | Dê dois cliques em `reiniciar-interface.bat` e veja a mensagem na janela preta. |
| Erro de driver no PyTorch | Atualize o driver da NVIDIA e rode o instalador de novo. |
| Página com desenho estranho | Veja o `bruta_NNN.png` (o original da IA) e gere a página de novo com outra semente. |
