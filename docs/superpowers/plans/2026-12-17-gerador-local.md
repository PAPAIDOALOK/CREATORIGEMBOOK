# Gerador local (SDXL + Lightning) — plano de implementação

> **Para quem executa (agentes):** SUB-SKILL OBRIGATÓRIA: superpowers:executing-plans (escolhida) ou superpowers:subagent-driven-development, tarefa por tarefa. Os passos usam checkbox (`- [ ]`).

**Objetivo:** o CREATORIGEMBOOK gera as páginas na placa NVIDIA do próprio computador (SDXL base 1.0 + SDXL-Lightning 8 passos), sem API, e a interface usa só esse gerador.

**Arquitetura:** um módulo novo `gerador_local.py` carrega o pipeline do diffusers uma vez por execução e devolve PNG; o `coloring_book_generator.py` ganha o backend `local` (padrão do CLI) e o `--check-local`; a interface passa `--backend local` e mostra a situação do gerador. Um `.bat` instala as bibliotecas e um `baixar_modelos.py` baixa os modelos para `modelos/`.

**Tecnologia:** Python 3.12 (Windows), PyTorch CUDA, diffusers, transformers, accelerate, safetensors, huggingface_hub, Flask, pytest.

**Especificação:** `docs/superpowers/specs/2026-12-17-gerador-local-design.md`.

## Restrições globais

- Modelos: base `stabilityai/stable-diffusion-xl-base-1.0` (variante fp16), UNet `ByteDance/SDXL-Lightning` arquivo `sdxl_lightning_8step_unet.safetensors`; 8 passos; `guidance_scale=0`; `EulerDiscreteScheduler` com `timestep_spacing="trailing"`; tamanho 896 × 1152 (largura × altura).
- Pasta dos modelos: `modelos/` na raiz do projeto, usada como `HF_HOME`; fora do git. O download, quando completo, grava `modelos/PRONTO`.
- Textos exatos:
  - `MSG_SEM_BIBLIOTECAS = "Bibliotecas do gerador local não instaladas: dê dois cliques em instalar-gerador-local.bat."`
  - `MSG_SEM_PLACA = "Placa NVIDIA não encontrada: o gerador local precisa de uma placa NVIDIA com CUDA."`
  - `MSG_SEM_MODELOS = "Modelos não baixados: dê dois cliques em instalar-gerador-local.bat."`
  - Status da interface: `Gerador: no seu computador (SDXL + Lightning)`.
- Nada de gerar pela CPU; nada de modelo com licença não comercial (SDXL-Turbo não).
- Arquivos novos e editados com quebra de linha CRLF (como o resto da pasta no Windows); testes rodam sem placa e sem rede.
- Commits com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; o push para `origin` (PAPAIDOALOK/CREATORIGEMBOOK) só depois da verificação no computador da loja.

## Pontos de atenção na revisão

1. Falta de memória na placa ao gerar: tenta de novo uma vez com `enable_model_cpu_offload()` e segue (Task 1, `falta_de_memoria_liga_offload_e_tenta_de_novo`).
2. Modelos pela metade (download interrompido): sem `modelos/PRONTO`, a situação diz `MSG_SEM_MODELOS`, nunca tenta carregar (Task 1, `sem_marca_pronto_nao_carrega`).
3. Erro numa página não derruba o livro: `generate_image_local` devolve `None` e registra a mensagem (Task 2, `erro_do_gerador_local_vira_none`).
4. Interface antiga pedindo pollinations: a interface sempre manda `--backend local` (Task 2, `generate_manda_backend_local`).
5. `HF_HOME` definido antes de importar o diffusers, senão os modelos vão para o perfil do usuário (Task 1, `hf_home_aponta_para_modelos`).

---

### Task 1: `gerador_local.py`

**Files:** Create `gerador_local.py`, `test_gerador_local.py`.

**Interfaces (produz):**
```python
PASTA_MODELOS: Path            # <projeto>/modelos
MODELO_BASE, REPO_LIGHTNING, ARQUIVO_UNET, PASSOS, LARGURA, ALTURA  # valores das restrições
class ErroGeradorLocal(Exception): ...
def preparar_ambiente() -> None          # os.environ["HF_HOME"] = str(PASTA_MODELOS) (setdefault não: sempre)
def situacao() -> dict                   # {"bibliotecas": bool, "placa": str|None, "memoria_gb": float|None,
                                         #  "modelos": bool, "pronto": bool, "mensagem": str|None}
class GeradorLocal:
    def __init__(self, carregar: Callable[[], Any] | None = None)   # padrão: _carregar_pipeline real
    def gerar(self, prompt: str, semente: int | None = None) -> tuple[bytes, int]  # PNG, semente usada
```
- `gerar` lança `ErroGeradorLocal` com a mensagem certa quando `situacao()` não está pronta (só quando `carregar` é o real); carrega uma vez (preguiçoso); falta de memória = exceção cuja classe se chama `OutOfMemoryError` → `pipe.enable_model_cpu_offload()` e repete uma vez.

- [ ] Testes (pipeline falso injetado, `situacao` com `torch` ausente simulado via `monkeypatch`): `gera_png_896x1152_com_8_passos_e_guidance_0`, `carrega_uma_vez_so`, `semente_fixa_repete_e_semente_none_sorteia`, `falta_de_memoria_liga_offload_e_tenta_de_novo`, `segunda_falta_de_memoria_vira_erro`, `sem_torch_situacao_diz_sem_bibliotecas`, `sem_marca_pronto_nao_carrega`, `hf_home_aponta_para_modelos`.
- [ ] Rodar → falha; implementar; rodar → passa; commit `feat: gerador local SDXL + Lightning`.

### Task 2: backend `local` no gerador e na interface

**Files:** Modify `coloring_book_generator.py`, `ui/app.py`, `ui/static/app.js`, `ui/test_app.py`; Create `test_backend_local.py`.

**Interfaces:**
- `ColoringBookGenerator.generate_image_local(self, prompt: str, size: tuple = (896, 1152)) -> Optional[bytes]` — usa um `GeradorLocal` único por processo; erro → loga e devolve `None`; guarda a semente em `self._ultima_semente`, que vai como `"seed"` no `page_data`.
- `_generate_image_bytes` aceita `backend == "local"`; `--backend` ganha `local` como primeira escolha e padrão; `--check-local` imprime a `situacao()` (uma linha por campo) e sai com 0 se pronto, 1 senão.
- `ui/app.py`: o argv da geração inclui `"--backend", "local"`; `/api/status` → `system.backend = "local"`, `system.gerador = "Gerador: no seu computador (SDXL + Lightning)"`, `system.local = situacao()`.
- `app.js`: na aba Status, a linha "Backend" vira a frase de `system.gerador` e mostra `system.local.mensagem` quando não está pronto.

- [ ] Testes: `backend_padrao_do_cli_e_local`, `erro_do_gerador_local_vira_none`, `semente_vai_para_o_metadata`, `check_local_sai_1_sem_modelos`, (ui) `generate_manda_backend_local`, `status_mostra_gerador_local`.
- [ ] Rodar → falha; implementar; rodar tudo (`pytest -q ui/test_app.py test_pollinations.py test_gerador_local.py test_backend_local.py`) → passa; `node --check ui/static/app.js`; commit `feat: interface e CLI usam o gerador local`.

### Task 3: instalador, download dos modelos e documentação

**Files:** Create `instalar-gerador-local.bat`, `baixar_modelos.py`, `requirements-local.txt`; Modify `.gitignore` (`modelos/`), `README-CREATORIGEMBOOK.md`.

- `requirements-local.txt`: `diffusers`, `transformers`, `accelerate`, `safetensors`, `huggingface_hub` (sem torch).
- `.bat`: `cd /d "%~dp0"`; `venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu124`; `pip install -r requirements-local.txt`; `python -X utf8 baixar_modelos.py`; `python -X utf8 coloring_book_generator.py --check-local`; `pause`.
- `baixar_modelos.py`: `preparar_ambiente()`; `snapshot_download(MODELO_BASE, allow_patterns=[só configs, tokenizers, text_encoder*/ e vae/ em fp16 *.fp16.safetensors, scheduler/, model_index.json])` (o UNet do base não precisa: vem do Lightning); `hf_hub_download(REPO_LIGHTNING, ARQUIVO_UNET)`; grava `modelos/PRONTO` só no fim; erro → mensagem e código 1, sem marca.
- README: seção "Gerador local (sem API)" com o passo de dois cliques, o tamanho do download, o `--check-local` e que o Pollinations saiu da interface.
- [ ] Teste: `baixar_modelos_so_marca_pronto_no_fim` (downloads falsos; um falha → sem `PRONTO`); rodar → passa; commit `feat: instalador do gerador local`.

### Verificação no computador da loja (com o dono)
- [ ] Dono roda `instalar-gerador-local.bat`; `--check-local` diz pronto; reiniciar a interface; gerar 2 páginas de `cute_heroes`; olhar as imagens (sem logo, traço inteiro); então push para `origin main` e `feat/ui-flask`.
