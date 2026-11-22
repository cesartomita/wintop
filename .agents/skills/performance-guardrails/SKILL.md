---
name: performance-guardrails
description: Audita o wintop como Quality Gate automático em quatro pilares — Orçamento de CPU e Polling, Gestão e Vazamento de Memória, Guardrails de Resiliência e Fallbacks, e Segurança e Limites Operacionais. Use sempre que adicionar ou modificar coletores, sensores, painéis, atalhos interativos ou quando o usuário pedir revisão de performance, memória, resiliência ou segurança neste repositório.
---

# Skill: Quality Gate de Performance e Guardrails (`performance-guardrails`)

Em ferramentas leves de monitoramento, o maior risco não é a primeira versão, mas a **degradação gradual** a cada nova métrica, processo ou painel adicionado. Esta skill atua como um **Quality Gate automático** para garantir que o `wintop` permaneça dentro do orçamento estrito (**`< 40,0 MB RAM RSS`** e **`< 0,50% CPU` média em idle @ 1s**) e seguro para o terminal e para o sistema operacional.

---

## Quando Acionar Esta Skill

Acione e execute esta skill **obrigatoriamente** sempre que:
1. Um **novo coletor, contador PDH/NVML, memória compartilhada ou leitura por processo** for adicionado em `collectors.py`.
2. Um **novo painel, tabela ou atualização visual** for adicionado ou modificado em `ui.py` ou `main.py`.
3. Uma **nova opção de configuração ou ação interativa** (especialmente ações sobre processos) for introduzida em `config.py` / `main.py`.
4. O usuário pedir uma **auditoria de performance, memória, resiliência ou segurança** sobre um trecho de código ou sobre o repositório inteiro.

---

## Os 4 Pilares de Auditoria

### Pilar 1 — Orçamento de CPU e Polling (`< 0,50% CPU` média)
- **Proibição de subprocessos e WMI em loop (ou em qualquer ponto):** Bloqueia `subprocess` (`run`, `Popen`, `call`, `check_output`), `os.system`, `os.popen`, `wmi` e `win32com`.
- **Consultas custosas de SO e fallback lento do `psutil` no Windows:**
  - Todo PID novo deve passar pelo filtro rápido `_can_open_process_fast(pid)` (testando `_psw.cext.proc_times(pid)` e `_psw.cext.proc_memory_info(pid)` em `~0,002 ms`) e PIDs protegidos devem permanecer isolados em `self._denied_pids` para nunca acionar `_proc_info()` (`NtQuerySystemInformation`, ~6 ms/PID).
  - Leituras mais pesadas (varredura de processos, partições montadas, enumeração WDDM) devem respeitar cadência diferenciada (`process_every_n_ticks`), não o tick de renderização puro.
  - Ordenação Top-K deve usar `heapq.nlargest` ($O(N \log K)$) e não `sorted()` ($O(N \log N)$).
- **Operações redundantes por frame:**
  - Exige `Live(..., auto_refresh=False)` em `main.py` (proibindo a thread interna de redraw 4x/s do Rich).
  - Instâncias `psutil.Process` devem ser reaproveitadas no cache persistente `_proc_cache` em vez de recriadas a cada tick.
  - Buffers `ctypes` em leitores PDH (como `_WindowsGpuEngineReader`) devem ser pré-alocados e reutilizados entre ciclos.

### Pilar 2 — Gestão e Vazamento de Memória (`< 40,0 MB RAM RSS`)
- **Estruturas limitadas:** Todo buffer de histórico/sparkline em `collectors.py` **DEVE** usar `collections.deque(maxlen=N)`. É proibido manter listas ou dicionários históricos que crescem indefinidamente; `_proc_cache` e `_denied_pids` devem limpar PIDs encerrados a cada ciclo (`dead_pid`).
- **Alocação enxuta:** Todas as classes de configuração (`config.py`) e snapshots/estruturas de telemetria (`collectors.py`) **DEVEM** usar `@dataclass(slots=True)` e tipos primitivos enxutos.
- **Ciclo de vida de recursos e Trim pós-warmup:**
  - Handles nativos e DLLs (`nvmlShutdown`, `PdhCloseQuery`, `CloseHandle`, `UnmapViewOfFile`) e arquivos devem ser fechados de forma determinística (`with` ou `collector.close()` dentro de `try...finally` em `main.py`).
  - `_trim_working_set()` (`EmptyWorkingSet`) deve permanecer após o warm-up inicial para manter o RSS ativo enxuto (~15–18 MB).

### Pilar 3 — Guardrails de Resiliência e Fallbacks
- **Degradação graciosa:** Ausência de GPU NVIDIA (`nvml.dll`/`pynvml`), contadores WDDM/ACPI (`pdh.dll`), memória compartilhada de temperatura (`🌡 N/D`) ou permissão/encerramento súbito de processo (`psutil.NoSuchProcess`, `psutil.AccessDenied`, `psutil.ZombieProcess`, `PermissionError`, `OSError`) **NUNCA** podem derrubar a TUI nem inundar o terminal com stack traces.
- **Validação defensiva de configuração (`config.py`):** `load_config()` deve capturar `(OSError, tomllib.TOMLDecodeError)` e todos os campos devem passar por sanitização (`_as_bool`, `_as_int`, `_as_float`, `_as_str` com limites `min_val`/`max_val`) com fallback automático para valores padrão seguros.
- **Proteção de terminal (`main.py`):** Uso obrigatório de `with Live(..., screen=True, auto_refresh=False, transient=True):`, tratamento de `KeyboardInterrupt` e bloco `finally: collector.close()` para nunca deixar o terminal do usuário sem cursor ou com alternate screen presa.

### Pilar 4 — Segurança e Limites Operacionais
- **Zero dados sensíveis ou fixos:** Impede caminhos locais com usuário (`C:\Users\...`, `/home/...`), IPs privados internos, tokens/chaves/senhas hardcoded ou connection strings em `*.py` e `config.toml`.
- **Princípio do menor privilégio:**
  - Coleta deve ignorar processos centrais do kernel (`pid <= 4`).
  - **Bloqueio de ações destrutivas desprotegidas:** Se no futuro o `wintop` ganhar ações interativas sobre processos (`.kill()`, `.terminate()`, `os.kill`, `TerminateProcess`), o código **DEVE** exigir confirmação explícita na UI **e** bloquear expressamente processos críticos do Windows (`PID <= 4`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `winlogon.exe`, `svchost.exe`).

---

## Fluxo de Execução da Skill

### Passo 1: Executar Auditoria Estática (AST + Regras dos 4 Pilares)
Na raiz do repositório, execute:

```powershell
uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py
```

O script analisa a AST de `main.py`, `collectors.py`, `ui.py`, `config.py` e o conteúdo de `config.toml`, validando automaticamente todos os 4 pilares.

### Passo 2: Executar Verificação de Orçamento em Runtime (`--bench`)
Sempre que houver alteração em `collectors.py`, `ui.py`, `config.py` ou `main.py`, execute também o benchmark de orçamento:

```powershell
uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench
```

O modo `--bench` instancia `SystemCollector` e `DashboardRenderer`, executa 4 ciclos completos de coleta + renderização (`1.0s` cada, descartando o tick 0 de warmup) e exige:
- **RAM RSS média `< 40,0 MB`**
- **CPU média `< 0,50%`**

### Passo 3: Revisão Manual Complementar e Relatório
Mesmo com saída `0` do script, inspecione visualmente o diff alterado para confirmar:
- Que nenhum novo sensor faz leitura bloqueante dentro de `read_*`/`_collect_*` sem cache ou intervalo adequado;
- Que novas chaves do `config.toml` ou novos atalhos foram sincronizados via skill [`update-manual`](../update-manual/SKILL.md) e registrados em [`.agents/memory/CHANGELOG.md`](../../memory/CHANGELOG.md).

Ao responder ao usuário, apresente o parecer estruturado nos **4 Pilares** (`PASS` / `FAIL`), com os números medidos de RAM/CPU (quando `--bench` for executado) e correções acionáveis para qualquer violação encontrada.
