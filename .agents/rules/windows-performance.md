# Regra de Performance Windows (`wintop`)

Ao editar qualquer arquivo Python neste repositório (`main.py`, `collectors.py`, `ui.py`, `config.py`):

1. **Orçamento Obrigatório:** O processo `wintop` deve consumir `< 40 MB` de RAM (RSS) e `< 0,5%` de CPU média em idle.
2. **Estruturas de Dados:** Utilize sempre `@dataclass(slots=True)` para snapshots/configurações e `collections.deque(maxlen=N)` para séries históricas.
3. **Coleta de Processos no Windows (`collectors.py`):**
   - Nunca remova `_can_open_process_fast(pid)` nem o conjunto `self._denied_pids`. No Windows, chamar `proc.cpu_percent()` ou `proc.memory_info()` em processos onde `OpenProcess` retorna `ERROR_ACCESS_DENIED` faz o `psutil` acionar um fallback silencioso via `NtQuerySystemInformation(SystemProcessInformation)` (~6ms por processo protegido).
   - Nunca chame `proc.name()` em todo ciclo para PIDs que já estão em `self._proc_cache`.
4. **TUI (`main.py` / `ui.py`):**
   - Mantenha `Live(..., auto_refresh=False)` para evitar a thread de refresh interna do Rich.
   - Use apenas `msvcrt.kbhit()` / `msvcrt.getwch()` para atalhos de teclado no Windows.
