# CREATORIGEMBOOK — Setup do repo coloring-books Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deixar o clone de `ElliottSax/coloring-books` rodando de ponta a ponta nesta máquina Windows: ambiente virtual com dependências, CLI respondendo, 1 livro de 1 página (PNG + PDF) gerado e README local com os comandos que funcionam.

**Architecture:** Setup puro sobre código existente — nada é reescrito. Ambiente virtual Python 3.12 dentro da pasta (o padrão do sistema é 3.15, sem wheel garantido do OpenCV), comandos sempre com o venv ativo e caminho entre aspas (a pasta raiz tem espaço: `Projeto Padrão`).

**Tech Stack:** Python 3.12 (`C:\Users\ORIGEM\AppData\Local\Programs\Python\Python312`), venv, pip, requests/Pillow/reportlab/opencv-python/numpy, Pollinations.ai (grátis, sem chave).

**Spec:** `docs/superpowers/specs/2026-12-17-creatorigembook-design.md`

## Global Constraints

- Python **3.12** obrigatório no venv (`py -3.12`); o 3.15 padrão do sistema não deve ser usado.
- Nome da pasta do venv: `venv` (já coberto pelo `.gitignore` atual — não alterar o `.gitignore`).
- Todos os comandos executados com `workdir` = `C:\Users\ORIGEM\Documents\Projeto Padrão\CREATORIGEMBOOK` e aspas em caminhos com espaço.
- Backend de geração: `pollinations` (padrão, gratuito, sem chave).
- Não alterar código Python do upstream; apenas `README-CREATORIGEMBOOK.md` e `docs/` são nossos.
- Commits locais apenas; **nunca** `git push` (remote aponta para o repo de terceiros).

## Review Focus

1. **Pollinations.ai externo indisponível/slow** — geração pode falhar ou travar; esperado: erro visível na Task 3, instalação e `--list-themes` continuam funcionando (Task 2 prova isso).
2. **Espaço no caminho raiz (`Projeto Padrão`)** — comando sem aspas quebra de forma confusa; esperado: todos os passos usam `workdir` fixo e nenhum depende de caminho montado por string.
3. **Python errado no PATH** — sem venv ativo, `python` resolve para 3.15; esperado: cada passo usa explicitamente `venv\Scripts\python.exe`, nunca `python` solto.
4. **`--pages 1` fora do comportamento suportado** — gerador pode exigir mínimo ou falhar com 1 página; esperado: Task 3 detecta e registra o menor valor que funciona, sem inventar correção no código.
5. **PDF só sai com `--pdf`** — PNG existe mas PDF não; esperado: Task 3 verifica a existência dos dois artefatos por nome.

---

### Task 1: Ambiente virtual e dependências

**Files:**
- Create: `venv/` (intermediário, ignorado pelo git)
- Modify: nenhum

**Interfaces:**
- Consumes: `requirements.txt` do repo (`requests>=2.28.0`, `Pillow>=9.0.0`, `reportlab>=4.0.0`, `opencv-python>=4.8.0`, `numpy>=1.24.0`)
- Produces: executável `venv\Scripts\python.exe` com `cv2`, `PIL`, `reportlab`, `requests`, `numpy` importáveis — usado por todas as tasks seguintes.

- [ ] **Step 1: Criar o venv com Python 3.12**

Run: `py -3.12 -m venv venv` (workdir = pasta do projeto)
Expected: pasta `venv\Scripts\` existe com `python.exe`

- [ ] **Step 2: Instalar as dependências**

Run: `venv\Scripts\python.exe -m pip install --upgrade pip` e depois `venv\Scripts\python.exe -m pip install -r requirements.txt`
Expected: exit 0, sem erro de wheel; `opencv-python` instala com sucesso

- [ ] **Step 3: Verificar os imports**

Run: `venv\Scripts\python.exe -c "import cv2, numpy, PIL, reportlab, requests; print('OK', cv2.__version__)"`
Expected: imprime `OK 4.x.x` (ou superior)

- [ ] **Step 4: Commit**

```powershell
git add docs/
git commit -m "docs: design e plano do setup CREATORIGEMBOOK"
```

---

### Task 2: Smoke test do CLI

**Files:**
- Modify: nenhum (verificação pura)

**Interfaces:**
- Consumes: `venv\Scripts\python.exe` da Task 1
- Produces: confirmação de que `coloring_book_generator.py` importa e o `--list-themes` funciona — pré-condição da Task 3.

- [ ] **Step 1: Listar os temas**

Run: `venv\Scripts\python.exe coloring_book_generator.py --list-themes`
Expected: saída lista os 7 temas (`mandalas`, `animals`, `nature`, `geometric`, `fantasy`, `patterns`, `inspirational`) e exit 0 — prova que o código roda no 3.12 sem alteração (Review Focus 3).

> **Errata (execução em 2026-12-17):** o repo v2.2.1 lista **17** temas — os 7 esperados estavam todos presentes; aceitação cumprida. Detalhe no `README-CREATORIGEMBOOK.md`.

- [ ] **Step 2: Ajuda do script de teste**

Run: `venv\Scripts\python.exe test_improved_lineart.py --help`
Expected: exit 0 mostrando `--quick`/`--full` (só valida importação; não roda geração aqui).

---

### Task 3: Geração de 1 página (PNG + PDF)

**Files:**
- Create: `output/<pasta_do_livro>/images/page_001.png`, `output/<pasta_do_livro>/*.pdf` (artefatos, ignorados pelo git)

**Interfaces:**
- Consumes: CLI real da Task 2 (`--theme`, `--pages`, `--output`, `--pdf`, `--force-lineart`, `--lineart-method`, `--backend`)
- Produces: evidência de ponta a ponta citada no §9 do design; caminho real do PDF registrado no README (Task 4).

- [ ] **Step 1: Gerar 1 página com PDF**

Run: `venv\Scripts\python.exe coloring_book_generator.py --theme mandalas --pages 1 --force-lineart --lineart-method enhanced --pdf --output output`
Expected: exit 0; nova pasta `output\*_*/` criada

- [ ] **Step 2: Conferir os artefatos**

Run: comando de listagem que verifique `images\page_001.png` **e** `*.pdf` dentro da pasta gerada
Expected: os dois existem e não estão vazios (Review Focus 5). Se `--pages 1` for rejeitado (Review Focus 4), repetir com o menor valor aceito e registrar qual funcionou — sem mexer no código.

- [ ] **Step 3: Confirmar que a falha do serviço externo seria visível**

Run: repetir Step 1 apenas se o primeiro falhou; se falhou por timeout/HTTP do Pollinations (Review Focus 1), registrar o erro exato no README na Task 4 e pular para ela — instalação e Task 2 já provaram que o ambiente está íntegro.

---

### Task 4: README local com os comandos que funcionam

**Files:**
- Create: `README-CREATORIGEMBOOK.md` (raiz do projeto)

**Interfaces:**
- Consumes: comandos exatos que passaram nas Tasks 1–3 (inclusive o caminho real do PDF e a versão do Python usada)
- Produce: instrução reproduzível do zero — critério de aceitação §9 do design.

- [ ] **Step 1: Escrever o README**

Conteúdo mínimo: ativação do venv (`venv\Scripts\Activate.ps1` ou uso direto de `venv\Scripts\python.exe`), instalação, `--list-themes`, comando de geração que funcionou, local do PDF gerado, nota sobre a necessidade de internet e sobre o Pollinations.ai. Nada de comando que não tenha sido executado com sucesso.

- [ ] **Step 2: Conferir o README contra o design**

Run: reler `docs/superpowers/specs/2026-12-17-creatorigembook-design.md` §4 e §9
Expected: cada item tem correspondência no README; se algo falhou de verdade (ex.: Pollinations fora), está escrito lá como limitação conhecida

- [ ] **Step 3: Commit final**

```powershell
git add README-CREATORIGEMBOOK.md
git commit -m "docs: README local do CREATORIGEMBOOK com comandos validados"
```
