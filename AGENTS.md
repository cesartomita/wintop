# AGENTS.md — Contexto Permanente, Guardrails e Fluxo SDD + TDD (`wintop`)

Este repositório contém o **`wintop`**, um monitor de recursos em terminal (estilo `btop`) para **Windows Terminal** escrito em **Python 3.12+**. Qualquer agente de IA que modificar este código **DEVE** seguir o fluxo **SDD + TDD** e preservar rigorosamente as invariantes de arquitetura e de performance abaixo.

---

## 1. Visão Geral, Stack e Arquitetura

- **Plataforma:** Windows 10 / Windows 11 (exclusivo, em modo **100% somente-leitura**).
- **Stack:** Python `3.12+`, `psutil>=5.9.8`, `rich>=13.7.0`, opcional `nvidia-ml-py` (leitura GPU NVIDIA primária via `ctypes.WinDLL("nvml.dll")` + PDH WDDM), gerenciado por **Astral `uv`**.
- **Arquitetura Modular Enxuta (4 módulos principais na raiz):**
  - **Configuração (`config.py`, `config.toml`):** Carregamento via `tomllib` da stdlib, presets de temas/barras, validação defensiva/clamping e fallback seguro.
  - **Coletores (`collectors.py`):** `SystemCollector`, snapshots, fast-probe Win32 (`_can_open_process_fast`), leitura térmica Ring-3 em cascata de 6 fontes, NVML/PDH e `ShellExecuteW` (`/m`) para MSI Afterburner sob demanda.
  - **Apresentação TUI (`ui.py`, `main.py`):** `DashboardRenderer` adaptativo, loop `Live(auto_refresh=False, screen=True)` sem threads extras e leitura de teclado `msvcrt.kbhit()`.

### Mapa de Pastas e Módulos

| Caminho | Responsabilidade |
| :--- | :--- |
| `config.toml` | Configuração externa do usuário (`[general]`, `[panels]`, `[theme]`, `[watchlist]`). |
| `config.py` | Carregamento via `tomllib`, presets de temas/barras e `@dataclass(slots=True)`. |
| `collectors.py` | `SystemCollector`, snapshots, cache `_proc_cache`, `_denied_pids`, GPU e sensores térmicos. |
| `ui.py` | `DashboardRenderer`, barras TrueColor, sparklines Unicode e painéis adaptativos. |
| `main.py` | Entrypoint CLI (`wintop`: `--config`, `--diag-temp`, `--msi-afterburner`), loop `Live` e teclado. |
| `tests/` | Suíte automatizada `unittest` (`test_config.py`, `test_collectors.py`, `test_ui.py`). |
| `docs/` | Manual completo (`docs/MANUAL.md`), guias (`docs/guias/`) e ADRs 0001–0008 (`docs/adr/`). |
| `changelog/` | Diário local (**ignorado no Git**): `CHANGELOG.md`, `CONTEXTO_APRENDIZADO.md` e `specs/NNN-*.md`. |
| `.agents/` | Regras, memória persistente (`CONTEXT.md`, `CHANGELOG.md`), subagente `revisor-pre-commit` e skills. |

---

## 2. Guardrails Numerados (Inegociáveis)

- **G-01 — Orçamento Rígido de Recursos:** Manter **RAM RSS `< 40,0 MB`** (com `_trim_working_set()`) e **CPU média em idle (`1.0s`) `< 0,50%`**.
- **G-02 — Dependências e Parsing Nativos:** Apenas `psutil` e `rich` são obrigatórios (`nvidia-ml-py` opcional). Use `tomllib`, `collections.deque(maxlen=N)` e `heapq.nlargest(top_k, ...)` ($O(N \log K)$).
- **G-03 — Proibição Absoluta de WMI, `subprocess` e Ações Destrutivas:** Nunca use `wmi`, `win32com` ou `subprocess` (`tasklist`, `wmic`, `powershell`, `nvidia-smi`). O `wintop` é **somente-leitura para sempre** (proibido `kill`/`terminate`/alteração de prioridade).
- **G-04 — Renderização Passiva (`auto_refresh=False`):** Nunca ative `auto_refresh=True` no `rich.live.Live`; atualize explicitamente via `live.update(..., refresh=True)` e mantenha `screen=True` + captura de `KeyboardInterrupt` + `finally: collector.close()`.
- **G-05 — Proteção contra Fallback Lento do `psutil` no Windows:** Nunca chame `proc.oneshot()` indiscriminadamente para todos os PIDs. Preserve `_can_open_process_fast(pid)` e `_denied_pids` (evita `NtQuerySystemInformation` de ~6ms/PID) e restrinja `use_oneshot=True` aos PIDs protegidos de serviços da `watchlist` descobertos via `_discover_protected_watchlist_services()`.
- **G-06 — Alocação Mínima e Tipagem Python 3.12+:** Use `from __future__ import annotations`, type hints nativos (`list[...]`, `dict[...]`, `X | None`) e `@dataclass(slots=True)` em todas as configurações e snapshots. Normalize CPU por processo por `logical_cpus`.
- **G-07 — Segurança de Credenciais e Dados Sensíveis:** Nunca grave caminhos com usuário local (`C:\Users\<nome>`), hostnames, IPs privados, tokens ou credenciais no código ou em arquivos versionados; mantenha arquivos `.env*`, `.sensor` e `/changelog/` no `.gitignore`.
- **G-08 — Fluxo Obrigatório SDD + TDD:** Qualquer nova feature deve iniciar pela skill [`.agents/skills/sdd-feature-builder/SKILL.md`](./.agents/skills/sdd-feature-builder/SKILL.md): entrevista (*grill-me*) → Spec em `changelog/specs/NNN-<slug>.md` com **aprovação explícita** → testes (`Red -> Green -> Refactor` via `tdd-domain-workflow`) antes de código de produção.
- **G-09 — Sincronização de Changelog e Manual:** Ao concluir qualquer alteração relevante, atualize `changelog/CHANGELOG.md` + `changelog/CONTEXTO_APRENDIZADO.md` (skill `project-changelog`), `.agents/memory/CHANGELOG.md` e, quando houver mudança em UI/CLI/config, `docs/MANUAL.md` (skill `update-manual`).

---

## 3. Memória Persistente, Quality Gate e Subagentes (`.agents/`)

- **Antes de iniciar alterações relevantes:** Consulte [`.agents/memory/CONTEXT.md`](./.agents/memory/CONTEXT.md), [`.agents/memory/CHANGELOG.md`](./.agents/memory/CHANGELOG.md) e `changelog/CONTEXTO_APRENDIZADO.md`.
- **Quality Gate de Performance e Guardrails:** Execute `uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench` (skill `performance-guardrails`).
- **Sincronização do Manual:** Execute `uv run .agents/skills/update-manual/scripts/check_manual_sync.py` (skill `update-manual`).
- **Antes de commitar (segunda opinião):** Delegue ao subagente somente-leitura [`.agents/agents/revisor-pre-commit.md`](./.agents/agents/revisor-pre-commit.md) (`revisor-pre-commit`).
- **Investigações com muita saída (engenharia reversa, logs, SDKs):** Delegue ao subagente embutido `research` (somente leitura); se precisar rodar scripts Python de leitura, use `self` sem editar arquivos.

---

## 4. Comandos Úteis para Desenvolvimento e Verificação

```powershell
# Executar o aplicativo via Astral uv
uv run wintop

# Executar diretamente o script principal
uv run main.py

# Testar com suporte a GPU NVIDIA
uv run --extra gpu wintop

# Verificar CLI / argumentos
uv run wintop --help

# Executar a suíte de testes automatizados (stdlib unittest, zero dependências extras)
uv run python -m unittest discover -s tests -v

# Validar guardrails (AST + benchmark) e sincronização do manual
uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench
uv run .agents/skills/update-manual/scripts/check_manual_sync.py
```
