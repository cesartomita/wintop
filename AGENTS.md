# AGENTS.md — Guia de Contexto e Engenharia para Agentes de IA (`wintop`)

Este repositório contém o **`wintop`**, um monitor de recursos em terminal (estilo `btop`) para **Windows Terminal** escrito em **Python 3.12+**. Qualquer agente de IA que modificar este código **DEVE** preservar rigorosamente as invariantes de arquitetura e de performance abaixo.

---

## 1. Orçamento Rígido de Recursos (Inegociável)

- **Memória RAM (RSS):** `< 40,0 MB` em execução contínua (atualmente `~16,7 MB` após `_trim_working_set()`).
- **Uso Médio de CPU (Idle @ 1.0s):** `< 0,50%` (atualmente `~0,34%` monitorando 430+ processos + GPU NVIDIA).
- **Dependências Permitidas:** Apenas `psutil` e `rich` como dependências obrigatórias (leitura de GPU NVIDIA via `ctypes.WinDLL("nvml.dll")` nativo + fallback opcional `nvidia-ml-py`).

### Proibições Absolutas
1. **NUNCA use WMI (`wmi`, `win32com`)** em nenhum ponto do código.
2. **NUNCA use `subprocess`** (`tasklist`, `wmic`, `powershell`, `nvidia-smi`, etc.).
3. **NUNCA adicione bibliotecas externas de parsing/dados** (use `tomllib` da stdlib do Python 3.12+ e `collections.deque(maxlen=N)`).
4. **NUNCA ative `auto_refresh=True` no `rich.live.Live`**: a thread interna do Rich consome CPU desnecessária redesenhando a tela 4x/segundo. Mantenha `Live(..., auto_refresh=False)` e chame `live.update(..., refresh=True)` explicitamente.
5. **NUNCA chame `proc.oneshot()` indiscriminadamente para todos os PIDs no Windows**:
   - Em `psutil._pswindows`, quando `OpenProcess` falha com `ERROR_ACCESS_DENIED` (~150+ processos de sistema quando rodando sem Administrador), `proc.cpu_percent()`, `proc.memory_info()` e `proc.oneshot()` capturam `PermissionError` silenciosamente e executam `_proc_info()`, que chama `NtQuerySystemInformation(SystemProcessInformation)` varrendo toda a tabela de processos/threads do kernel (~6ms por PID = **~2.000ms de CPU por ciclo**).
   - Sempre preserve o filtro rápido `_can_open_process_fast(pid)` em `collectors.py` (que testa `_psw.cext.proc_times(pid)` e `proc_memory_info(pid)` em `0,002ms`) e mantenha PIDs inacessíveis em `self._denied_pids`.
   - Use `use_oneshot=True` **apenas** para os poucos PIDs de serviços Windows que casarem com a `watchlist` (descobertos via `_discover_protected_watchlist_services()`).

---

## 2. Mapa de Módulos e Responsabilidades

| Arquivo | Responsabilidade |
| :--- | :--- |
| `config.toml` | Configuração externa do usuário (`[general]`, `[panels]`, `[theme]`, `[watchlist]`). |
| `config.py` | Carregamento via `tomllib`, validação defensiva, fallback para padrões e `@dataclass(slots=True)` (`AppConfig`, `PanelsConfig`, `ThemeConfig`). |
| `collectors.py` | `SystemCollector` e snapshots `@dataclass(slots=True)`. Gerencia cache persistente `_proc_cache: dict[int, _CachedProc]`, `_denied_pids: set[int]`, históricos `deque(maxlen=N)` e leitura opcional de GPU via `pynvml`. |
| `ui.py` | `DashboardRenderer`. Constrói a árvore `rich.layout.Layout` dinamicamente removendo linhas/colunas de painéis desabilitados no `config.toml` (e auto-ocultando `gpu` quando indisponível, salvo se `show_empty_gpu = true`). |
| `main.py` | Entrypoint CLI (`wintop`), metadados PEP 723, loop `Live(auto_refresh=False)` e polling não-bloqueante de teclado via `msvcrt.kbhit()` (`q`, `r`, `s`) + detecção imediata de redimensionamento do terminal. |

---

## 3. Padrões de Código e Estruturas de Dados

- **Tipagem Estrita:** Use `from __future__ import annotations` e type hints nativos do Python 3.12 (`list[...]`, `dict[...]`, `X | None`).
- **Alocação Mínima:** Todas as classes de configuração e snapshots de telemetria devem usar `@dataclass(slots=True)`.
- **Top-K Processos:** Use `heapq.nlargest(top_k, entries, key=...)` ($O(N \log K)$) em vez de `sorted(entries)` ($O(N \log N)$).
- **Normalização de CPU:** O uso de CPU por processo é normalizado pelo número de núcleos lógicos (`raw_cpu / logical_cpus`), mantendo a escala de `0%` a `100%` idêntica ao Gerenciador de Tarefas do Windows.

---

## 4. Memória Persistente, Changelog, Quality Gate e Manual (`.agents/`)

- **Antes de iniciar alterações relevantes:** Consulte [`.agents/memory/CONTEXT.md`](./.agents/memory/CONTEXT.md) (ADRs consolidados) e [`.agents/memory/CHANGELOG.md`](./.agents/memory/CHANGELOG.md).
- **Ao adicionar/alterar coletores, sensores, painéis ou ações interativas:** Execute a skill de Quality Gate [`.agents/skills/performance-guardrails/SKILL.md`](./.agents/skills/performance-guardrails/SKILL.md) e valide os 4 pilares com `uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench`.
- **Ao adicionar/alterar funcionalidades, atalhos, temas, barras ou opções de configuração:** Siga a skill [`.agents/skills/update-manual/SKILL.md`](./.agents/skills/update-manual/SKILL.md) para atualizar [`docs/MANUAL.md`](./docs/MANUAL.md) e execute `uv run .agents/skills/update-manual/scripts/check_manual_sync.py`.
- **Após concluir qualquer alteração relevante:** Registre uma nova entrada no topo de [`.agents/memory/CHANGELOG.md`](./.agents/memory/CHANGELOG.md) documentando data, motivação, arquivos modificados, impacto em RAM/CPU e notas de reversão (*Rollback*).
- **Antes de commitar (segunda opinião):** Delegue ao subagente somente-leitura [`.agents/agents/revisor-pre-commit.md`](./.agents/agents/revisor-pre-commit.md) (`revisor-pre-commit`), que lê o `git diff`, roda `check_guardrails.py --bench` + `check_manual_sync.py` e devolve um veredito (`APROVADO` / `APROVADO COM RESSALVAS` / `REPROVADO`) com os achados por arquivo e linha.
- **Investigações com muita saída (engenharia reversa de binários, varredura de logs, pesquisa de SDKs de sensores):** Delegue ao subagente embutido `research` (somente leitura) para não encher o contexto da conversa principal; peça de volta apenas as conclusões (ex.: flags de linha de comando, offsets de structs). Se a investigação exigir executar scripts Python, use um subagente `self` com a instrução explícita de não editar arquivos.

---

## 5. Comandos Úteis para Desenvolvimento e Verificação

```powershell
# Executar o aplicativo via Astral uv
uv run wintop

# Executar diretamente o script principal
uv run main.py

# Testar com suporte a GPU NVIDIA
uv run --extra gpu wintop

# Verificar CLI / argumentos
uv run wintop --help
```
