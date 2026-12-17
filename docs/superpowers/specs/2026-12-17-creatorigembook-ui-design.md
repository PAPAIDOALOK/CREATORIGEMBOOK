# Design — Interface web do CREATORIGEMBOOK

**Status:** aprovado pelo parceiro em 2026-12-17.
**Data:** 2026-12-17
**Depende de:** `docs/superpowers/specs/2026-12-17-creatorigembook-design.md` (setup já concluído e mergeado na `main`).

---

## 1. Intenção e por quê

O CREATORIGEM hoje é só linha de comando. O parceiro quer **"o programa com interface completa"**: rodar geração, ver os livros, rodar testes e acompanhar o status sem tocar no terminal. A interface é uma camada por cima — o CLI continua intacto e é a base testada.

## 2. Decisões do parceiro (palavras dele)

- "QUERO O PROGRAMA COM INTERFACE COMPLETA".
- Tipo: **web local no navegador** (escolha entre web/tkinter/PyQt).
- v1 com as 4 telas: **geração, galeria, botão de testes, log/status** (marcou todas).
- Arquitetura: **Flask + HTML próprio** (escolha entre Flask/Gradio/FastAPI).
- Interação no projeto inteiro: **sempre por opções**.

## 3. Approaches consideradas

| # | Abordagem | O que dá | O que custa |
|---|-----------|----------|-------------|
| 1 | **Flask + HTML próprio (escolhida)** | dependência leve, visual sob nosso controle, progresso por polling, sirvo PNG/PDF direto | escrever o HTML/JS (aceitável: 1 página com 4 abas) |
| 2 | Gradio | UI em ~50 linhas de Python | visual genérico, dependência pesada, pouco controle sobre galeria/log |
| 3 | FastAPI + frontend à parte | API robusta, caminho para multi-usuário | mais peças que o necessário para ferramenta local |

## 4. Como vai ser (decisões)

### 4.1 Estrutura — nada do upstream é tocado

- Pasta nova `ui/`: `app.py` (servidor + rotas + gerador de jobs), `templates/index.html`, `static/app.js`, `static/style.css`, `test_app.py`.
- `requirements-ui.txt` novo com `flask` e `pytest` — o `requirements.txt` original fica intacto.
- CLI original continua funcionando como sempre.

### 4.2 Servidor

- Flask em `127.0.0.1:5000` (só a máquina local; sem autenticação porque não expõe nada fora do loopback).
- Início: `.\venv\Scripts\python.exe ui\app.py` (documentado no README). Instalação: `.\venv\Scripts\python.exe -m pip install -r requirements-ui.txt`.

### 4.3 Geração em segundo plano

- **Subprocesso**, não import: `venv\python coloring_book_generator.py ...` com `cwd` na raiz do projeto. Motivo: isola crash, captura o stdout inteiro como log e não acopla a UI ao código upstream.
- **Uma geração por vez** (fila `queue`): evita rate-limit do Pollinations — já vimos 503 em uso normal.
- Progresso: o stdout tem `page N/M` — a UI recebe `N` e `M` por polling (1 s) em `GET /api/status`.
- O `--pdf` é sempre ligado nas gerações da UI (a galeria depende dele).

### 4.4 Galeria

- Lê `output/` do disco a cada pedido: cada pasta vira um cartão com miniatura da `images/page_001.png`, nome, data e `metadata.json`.
- `Abrir PDF` = servir o arquivo; `Abrir pasta` = `explorer <caminho>` com o caminho **validado dentro de `output/`** (sem traversal).

### 4.5 Testes pela interface

- 3 botões = os 3 scripts já validados no setup, sempre com `-X utf8`:
  `test_quality_assurance.py --full`, `test_expanded_coverage.py`, `test_improved_lineart.py --quick`.
- Mesma fila dos jobs; PASS/FAIL pelo exit code; saída completa no log.

### 4.6 Status

- Versão do Python, tema do backend, resultado da última geração (ok/erro + hora), últimos erros tipo `503` e avisos `DPI` extraídos do log, log rolante.

### 4.7 Frontend

- Página única com 4 abas (Gerar, Galeria, Testes, Status), HTML/CSS/JS puro — sem build, sem framework JS.
- Barra de progresso = `current/total` do job ativo; enquanto há job, a UI consulta `/api/status` a cada segundo.

## 5. Constraints

- Python 3.12 no `venv` existente; Windows/PowerShell; Flask via `requirements-ui.txt`.
- Nenhum arquivo do upstream modificado; nenhum `git push`.
- Backend segue sendo `pollinations` (grátis, sem chave); internet necessária para gerar.

## 6. Non-goals

- Multi-usuário, acesso remoto, autenticação, HTTPS.
- Substituir ou esconder o CLI.
- Editar/implementar lógica no código do upstream.
- Fila persistente: jobs vivem em memória (recarregou o servidor, zerou).

## 7. Anti-goals

- Duas gerações simultâneas (rate-limit).
- UI travada esperando a geração (tem de ser em background).
- Executar caminho de arquivo vindo da URL sem validar dentro de `output/`.

## 8. O que fica para o implementador decidir

- Regex exata para extrair `N/M` do stdout (ajustar ao formato real observado).
- Layout fino das abas (mesmo esboço aprovado: topo com status, formulário + progresso).
- Se `--title` vazio, deixar o gerador usar o padrão dele.

## 9. Teste de aceitação

1. `pip install -r requirements-ui.txt` e `python ui\app.py` abrem `http://127.0.0.1:5000`.
2. Gerar 1 página **pela interface**: barra de progresso avança, termina em sucesso, o livro aparece na galeria com PDF clicável.
3. Galeria lista os livros já existentes de `output/` com miniatura.
4. Botão de testes roda os 3 scripts com `-X utf8` e mostra ✅/❌.
5. Status mostra log com aviso DPI/erro 503 quando eles acontecem.
6. CLI antigo continua funcionando (suíte verde como no setup).
7. `pytest ui/` verde.
