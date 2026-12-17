# CREATORIGEMBOOK — Interface Web (Flask) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Interface web local (127.0.0.1:5000) com 4 abas — Gerar (progresso ao vivo), Galeria (PDF/miniaturas), Testes (suíte com `-X utf8`) e Status (log/erros) — por cima do CLI intacto, com geração real validada de ponta a ponta pela interface.

**Architecture:** Flask em pasta nova `ui/` (nada do upstream é tocado). Geração e testes rodam em **subprocesso** dentro de um `JobManager` (fila, uma job por vez), com stdout parseado para progresso (`Generating page (\d+)/(\d+)` — formato real da linha 866 do gerador) e log rolante; a UI consulta `/api/status` por polling de 1 s. Frontend é HTML/CSS/JS puro, sem build.

**Tech Stack:** Python 3.12 (`venv\Scripts\python.exe`), Flask, pytest, vanilla JS. Backend de geração continua `pollinations`.

**Spec:** `docs/superpowers/specs/2026-12-17-creatorigembook-ui-design.md`

## Global Constraints

- Python **3.12** no `venv` existente; todos os comandos usam `.\venv\Scripts\python.exe` (nunca `python` solto do PATH).
- **Nenhum arquivo do upstream modificado.** Criados apenas: `ui/**`, `requirements-ui.txt`, `README-CREATORIGEMBOOK.md` (seção nova), `docs/**`.
- **Todo subprocesso** (gerador e testes) roda com `-X utf8` e é lido com `encoding="utf-8", errors="replace"` — evita o crash cp1252 visto na suíte.
- Servidor bindado em **127.0.0.1** (nunca 0.0.0.0); **uma job por vez** (fila) para não gerar rate-limit no Pollinations.
- Comandos de teste no PowerShell **sem aspas duplas internas** (lição da Task 4 do setup: o repasse nativo do PowerShell corrompe aspas duplas dentro de argv).
- Nunca `git push` (remote = repo de terceiros). Commits locais com a identidade já configurada.
- Galeria: qualquer caminho de arquivo servido/aberto deve resolver **dentro de `output/`** (validação contra traversal).

## Review Focus

1. **Path traversal na galeria** — nome com `../`, caminho absoluto ou barra invertida vindo da URL: esperado 404/400, nunca servir arquivo fora de `output/` → teste no Task 4 (`test_book_pdf_rejects_traversal`).
2. **Submissão dupla** — dois POSTs de geração juntos: segundo recebe 409 e o Pollinations não leva duas cargas → teste no Task 3 (`test_generate_conflict_when_busy`).
3. **Subprocesso falhando** — exit ≠ 0 ou crash no meio: status termina em `error` com o log preservado para a aba Status → teste no Task 3 (`test_failed_run_reports_error_with_log`).
4. **Job de teste inválido** — `POST /api/tests` com suite desconhecida → 400 sem enqueue → teste no Task 5 (`test_unknown_suite_rejected`).
5. **E2E real pela UI** — aceitação §9.2: gerar 1 página de verdade via API da interface, status chega em `done`, livro aparece com PDF na galeria → passo de verificação do Task 6.

---

### Task 1: Scaffold Flask e página raiz

**Files:**
- Create: `requirements-ui.txt` (conteúdo: `flask>=3.0`, `pytest>=8.0`)
- Create: `ui/app.py` (factory `create_app(output_dir: str | None = None) -> Flask`)
- Create: `ui/test_app.py`

**Interfaces:**
- Produces: `create_app()` — factory usada por todos os tasks seguintes; `app.config["OUTPUT_DIR"]` (padrão: `<raiz do projeto>/output`) — consumido pelo Task 4; `app.config["PROJECT_ROOT"]` — consumido pelo Task 5.

- [ ] **Step 1: Escrever o teste falhando**

```python
# ui/test_app.py
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ui.app import create_app

def test_index_returns_html():
    app = create_app()
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"CREATORIGEMBOOK" in resp.data
    assert b"Gerar" in resp.data
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'ui.app'` (ou flask ausente — ambos indicam falta de implementação/instalação; se for flask, o Step 3 resolve)

- [ ] **Step 3: Instalar dependências**

Run: `.\venv\Scripts\python.exe -m pip install -r requirements-ui.txt`
Expected: exit 0, flask e pytest instalados no venv

- [ ] **Step 4: Implementar `create_app` mínima**

Em `ui/app.py`: factory com rota `GET /` retornando `render_template("index.html")`, e `if __name__ == "__main__": app.run(host="127.0.0.1", port=5000)`. `index.html` mínimo com título `CREATORIGEMBOOK` e aba visível `Gerar` (o layout completo vem no Task 6).

- [ ] **Step 5: Rodar e ver passar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```powershell
git add requirements-ui.txt ui/
git commit -m "feat(ui): scaffold Flask com pagina raiz e factory create_app"
```

---

### Task 2: `/api/config` com os temas

**Files:**
- Modify: `ui/app.py` (rota nova)
- Modify: `ui/test_app.py`

**Interfaces:**
- Consumes: `THEMES` de `coloring_book_generator` (dict carregado de `themes/themes.json` na linha 318 do gerador — importável sem efeitos colaterais; `main` está sob guard)
- Produces: `GET /api/config` → `{"themes": [{"key","name"}...], "lineart_methods": ["enhanced","standard","detailed"], "defaults": {"pages": 30, "lineart_method": "enhanced"}}` — consumido pelo Task 6 (dropdowns)

- [ ] **Step 1: Escrever o teste falhando**

```python
def test_config_lists_all_themes():
    app = create_app()
    client = app.test_client()
    data = client.get("/api/config").get_json()
    keys = {t["key"] for t in data["themes"]}
    for required in ["mandalas", "animals", "nature", "geometric", "fantasy", "patterns", "inspirational"]:
        assert required in keys
    assert len(keys) >= 7
    assert data["defaults"]["lineart_method"] == "enhanced"
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: FAIL com 404 (rota não existe)

- [ ] **Step 3: Implementar a rota**

Em `ui/app.py`: `sys.path.insert(0, PROJECT_ROOT)` + `from coloring_book_generator import THEMES`; rota retorna `{themes: [{key, name: data["name"]...}], ...}` (use as chaves que o `--list-themes` imprime: `name` e `prompts` existem no valor; se a chave do nome no JSON diferir, leia o valor real de `themes/themes.json` e ajuste).

- [ ] **Step 4: Rodar e ver passar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: PASS (ambos os testes)

- [ ] **Step 5: Commit**

```powershell
git add ui/
git commit -m "feat(ui): endpoint /api/config com temas do gerador"
```

---

### Task 3: JobManager — geração, fila e status

**Files:**
- Create: `ui/jobs.py` (`JobManager`)
- Modify: `ui/app.py` (rotas `POST /api/generate`, `GET /api/status`)
- Modify: `ui/test_app.py`

**Interfaces:**
- Produces (consumido pelo Tasks 5 e 6):
  - `JobManager(run_cmd)` — `run_cmd(argv: list[str], on_line) -> int` injetável; default executa subprocesso com `-X utf8`, `encoding="utf-8", errors="replace"`, `cwd=PROJECT_ROOT`, devolve exit code
  - `submit(kind: str, argv: list[str], label: str)` → levanta `JobBusy` se houver job ativa
  - `snapshot() -> dict` → `{"job": {"kind","label","status": "queued|running|done|error","current","total","log": [str] (máx. 200), "started_at","finished_at","exit_code"} | None, "busy": bool}`
  - `POST /api/generate` body `{theme, pages, title, lineart_method}` → 202 `{"ok": true}` ou 409
  - `GET /api/status` → snapshot acima

- [ ] **Step 1: Escrever os testes falhando**

```python
def make_fake_run(lines, exit_code=0):
    def run_cmd(argv, on_line):
        for line in lines:
            on_line(line)
        return exit_code
    return run_cmd

def test_generate_reports_progress(generate_client):  # fixture: app + JobManager fake com make_fake_run(["Generating page 1/2...", "Generated 2/2 pages"])
    # POST /api/generate -> 202; poll GET /api/status ate done; assert current==2, total==2, "done" in log[0]

def test_generate_conflict_when_busy(generate_client):  # run_cmd que bloqueia ate evento
    # 1o POST -> 202; 2o POST -> 409

def test_failed_run_reports_error_with_log(generate_client):  # make_fake_run(["boom"], exit_code=1)
    # status final "error", exit_code == 1, "boom" no log
```

(Fixture `generate_client` monta o app com `app.extensions["jobs"] = JobManager(run_cmd=fake)`; na implementação o app cria o manager real por padrão e os testes injetam o fake — mesma factory do Task 1.)

- [ ] **Step 2: Rodar e ver falhar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: FAIL (JobManager/rotas não existem)

- [ ] **Step 3: Implementar `ui/jobs.py`**

Thread única consumindo `queue.Queue`; `on_line` aplica o regex `re.search(r"Generating page (\d+)/(\d+)", line)` para `current/total`; append no log com corte em 200 linhas; `status` vira `done` (exit 0) ou `error` (exit ≠ 0); lock (`threading.Lock`) em `submit`/`snapshot`.

- [ ] **Step 4: Implementar as rotas**

`POST /api/generate` monta o argv: `[PY, coloring_book_generator.py, --theme, ..., --pages, ..., --lineart_method..., --force-lineart, --pdf, --output, output]` (`title` só se não vazio) e submete `kind="generation"`; `GET /api/status` devolve `jobs.snapshot()`.

- [ ] **Step 5: Rodar e ver passar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: PASS (todos)

- [ ] **Step 6: Commit**

```powershell
git add ui/
git commit -m "feat(ui): JobManager com fila unica, progresso e status"
```

---

### Task 4: Galeria de livros

**Files:**
- Modify: `ui/app.py` (rotas `GET /api/books`, `GET /api/book/<name>/pdf`, `GET /api/book/<name>/thumb`, `POST /api/book/<name>/open`)
- Modify: `ui/test_app.py`

**Interfaces:**
- Consumes: `app.config["OUTPUT_DIR"]` (Task 1)
- Produces: `GET /api/books` → `[{"name","title","date","has_pdf","thumb_url","pdf_url"}]` — consumido pelo Task 6; validação de nome: só aceita nome presente no `listdir` de OUTPUT_DIR (isso mata traversal por construção)

- [ ] **Step 1: Escrever os testes falhando (fixture em tmp_path)**

```python
# fixture books_app: create_app(output_dir=tmp_path) com 1 livro fake
# (tmp_path/Livelo_Test_20260101_000000/{images/page_001.png, Livelo_Test.pdf, metadata.json})

def test_books_lists_existing(books_app): # GET /api/books -> 1 item, has_pdf True, title do metadata.json
def test_book_pdf_serves_file(books_app):  # GET /api/book/<name>/pdf -> 200, content-type application/pdf
def test_book_pdf_rejects_traversal(books_app):  # GET /api/book/..%2F..%2Fetc/pdf -> 404 (nunca 200 com arquivo de fora)
def test_open_folder_rejects_unknown(books_app):  # POST /api/book/nao-existe/open -> 404
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: FAIL (404s gerais — rotas não existem)

- [ ] **Step 3: Implementar as rotas**

Nome validado por pertencer ao `set(os.listdir(OUTPUT_DIR))` antes de qualquer `send_file`; `send_file` com `pathlib` montado só a partir do nome validado; `open` roda `explorer <pasta>` via `subprocess.run` **somente após validação** (mockável nos testes — monkeypatch `ui.app._open_in_explorer`).

- [ ] **Step 4: Rodar e ver passar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: PASS (todos)

- [ ] **Step 5: Commit**

```powershell
git add ui/
git commit -m "feat(ui): galeria de livros com thumb, PDF e abrir pasta (validado)"
```

---

### Task 5: Botão de testes

**Files:**
- Modify: `ui/app.py` (rota `POST /api/tests`)
- Modify: `ui/test_app.py`

**Interfaces:**
- Consumes: `JobManager.submit` (Task 3), `app.config["PROJECT_ROOT"]`
- Produces: `POST /api/tests` body `{"suite": "qa"|"coverage"|"lineart"}` → 202 ou 400. Argvs (todos com `-X utf8`):
  - `qa`: `[PY, -X, utf8, test_quality_assurance.py, --full]`
  - `coverage`: `[PY, -X, utf8, test_expanded_coverage.py]`
  - `lineart`: `[PY, -X, utf8, test_improved_lineart.py, --quick]`

- [ ] **Step 1: Escrever os testes falhando**

```python
def test_tests_enqueue_valid_suite(generate_client):  # POST {"suite":"qa"} -> 202; status mostra kind="test" e o argv contem "-X" e "utf8"
def test_unknown_suite_rejected(generate_client):     # POST {"suite":"xyz"} -> 400 e job None (nada enfileirado)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: FAIL (rota inexistente → 404; o de 400 também falha por isso)

- [ ] **Step 3: Implementar a rota**

Mapa `SUITES` com os argv acima; valida a chave antes de `submit`; `kind="test"`.

- [ ] **Step 4: Rodar e ver passar**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v`
Expected: PASS (todos)

- [ ] **Step 5: Commit**

```powershell
git add ui/
git commit -m "feat(ui): execucao da suite de testes pela interface"
```

---

### Task 6: Frontend (4 abas) + E2E real

**Files:**
- Create: `ui/templates/index.html`, `ui/static/app.js`, `ui/static/style.css`
- Modify: `ui/app.py` (servir `/static` — Flask já serve por padrão com `static_folder`)

**Interfaces:**
- Consumes: `/api/config`, `/api/generate`, `/api/status`, `/api/books`, `/api/book/<name>/{pdf,thumb}`, `/api/book/<name>/open`, `/api/tests` (Tasks 2–5)
- Produce: a página aprovada no design — topo com status do sistema; abas **Gerar | Galeria | Testes | Status**; formulário (tema, título, páginas, arte de linha) + botão GERAR + barra `current/total`; galeria em cartões; 3 botões de teste com ✅/❌; log rolante.

- [ ] **Step 1: Montar o HTML/CSS/JS**

Esboço aprovado: barra de status no topo; conteúdo das abas; `app.js` com (a) `loadConfig()` preenche os `<select>`; (b) submit → `POST /api/generate`; (c) `setInterval` de 1 s em `/api/status` **enquanto `busy`** — barra `width = current/total*100%`, texto `página N/M`; (d) abas Galeria/Testes/Status carregam sob demanda. Sem framework.

- [ ] **Step 2: Verificação estática**

Run: `.\venv\Scripts\python.exe -m pytest ui\test_app.py -v` (testes dos tasks anteriores continuam verdes)
Expected: PASS

- [ ] **Step 3: E2E real — gerar pela interface (Review Focus 5)**

Run (PowerShell, sequência): iniciar servidor em background (`.\venv\Scripts\python.exe -X utf8 ui\app.py`), `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/generate -ContentType application/json -Body '{"theme":"mandalas","pages":1,"title":"E2E_UI_Test","lineart_method":"enhanced"}'` → 202; polling de `GET /api/status` até `done` (timeout 120 s); `GET /api/books` contém `E2E_UI_Test` com `has_pdf=True`; parar o servidor.
Expected: 202 → done → livro na galeria com PDF. Se o Pollinations devolver 503 (Review Focus 1 do setup), repetir uma vez; persistindo, registrar o erro e continuar com as demais verificações.

- [ ] **Step 4: Commit**

```powershell
git add ui/
git commit -m "feat(ui): interface com 4 abas e geracao validada E2E"
```

---

### Task 7: README e regressão final

**Files:**
- Modify: `README-CREATORIGEMBOOK.md` (seção nova "Interface web")
- Modify: nenhum outro

**Interfaces:**
- Consumes: comandos validados nas Tasks 1–6
- Produce: instrução reproduzível da UI (aceitação §9.1 e §9.6 do design)

- [ ] **Step 1: Escrever a seção no README**

Instalação (`pip install -r requirements-ui.txt`), início (`.\venv\Scripts\python.exe -X utf8 ui\app.py` → `http://127.0.0.1:5000`), descrição das 4 abas, nota de que a fila é em memória e de que o backend segue o Pollinations. **Só comandos já executados com sucesso.**

- [ ] **Step 2: Regressão completa**

Run: `.\venv\Scripts\python.exe -m pytest ui\ -v` e em seguida os 3 scripts da suíte com `-X utf8`
Expected: pytest PASS; QA exit 0; coverage exit 0; lineart exit 0

- [ ] **Step 3: Commit final**

```powershell
git add README-CREATORIGEMBOOK.md
git commit -m "docs: README documenta a interface web validada"
```
