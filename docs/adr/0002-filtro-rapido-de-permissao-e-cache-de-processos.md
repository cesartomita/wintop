# ADR-0002: Filtro Rápido de Permissão, Cache Persistente e I/O Nativo de Processos

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Em uma sessão comum do Windows 11 executando sem privilégios de Administrador, existem cerca de 400+ processos ativos, dos quais aproximadamente **150 a 170** pertencem a contas protegidas (`SYSTEM`, `LocalService`, `NetworkService`) e recusam `OpenProcess` com `ERROR_ACCESS_DENIED`.

Durante o profiling inicial do projeto, observou-se uma armadilha severa de performance no `psutil._pswindows`:
- Quando `proc.cpu_percent()`, `proc.memory_info()`, `proc.io_counters()` ou `proc.oneshot()` são chamados em um processo onde `OpenProcess` falha, o `psutil` **não levanta `AccessDenied`** imediatamente; ele captura `PermissionError` de forma silenciosa e executa o fallback `self._proc_info()`, que invoca `NtQuerySystemInformation(SystemProcessInformation)` varrendo toda a tabela de processos e threads do kernel (~6 ms **por PID** = **~2.000 ms de CPU por ciclo**, elevando o uso do `wintop` para `1,63%+` de CPU).

Além disso, era necessário exibir o uso instantâneo de disco (`DISCO` em `B/s`, `KB/s`, `MB/s`) para cada processo no painel **Top Processos** e somá-lo na **Watchlist** sem violar o teto de `< 0,50%` de CPU.

---

## 2. Decisão

1. **Fast-Probe de Permissão antes de Instanciar/Consultar Processos:**
   - Todo novo PID acima de `4` (`pid <= 4` é sempre ignorado na coleta comum) passa obrigatoriamente por `_can_open_process_fast(pid)`, que testa diretamente as primitivas em C `_psw.cext.proc_times(pid)` e `_psw.cext.proc_memory_info(pid)` em **`~0,002 ms`**.
   - Se o kernel negar acesso (`PermissionError` / `OSError`), o PID é imediatamente isolado em `self._denied_pids: set[int]`, impedindo que o fallback `NtQuerySystemInformation` seja acionado.
2. **Cache Persistente de Processos (`_proc_cache`):**
   - Instâncias `psutil.Process`, nome resolvido, `exe_key` e o acumulador anterior `last_io_bytes` são mantidos em `self._proc_cache: dict[int, _CachedProc]`, permitindo calcular deltas de `cpu_percent(None)` e taxas de disco sem recriar objetos a cada ciclo.
3. **Leitura Direta de I/O de Disco via Extensão C (`_read_proc_io_bytes_fast`):**
   - Em vez de chamar `proc.io_counters()` (que aloca `namedtuple` e possui fallback silencioso para `_proc_info()`), lê-se diretamente `_psw.cext.proc_io_counters(pid)` somando `read_bytes + write_bytes` (`ret[2] + ret[3]`) em **`~3,4 ms` totais** para ~250 processos acessíveis (`~0,01%` de CPU adicional a cada 2s).
4. **Cadência Diferenciada e Top-K em $O(N \log K)$:**
   - A varredura completa da tabela de processos executa a cada `process_every_n_ticks` ciclos (padrão `2` = a cada `2,0s`).
   - Os `top_processes_count` maiores processos são extraídos com `heapq.nlargest` ($O(N \log K)$) em vez de ordenação completa ($O(N \log N)$).
   - Pressionar **`s`** (`CPU% ▼` → `RAM ▼` → `DISCO ▼`) chama `resort_snapshot_processes()`, que reordena `self._last_proc_entries` em memória em `< 0,1 ms` sem disparar nenhuma syscall nova.

---

## 3. Alternativas Consideradas

- **Chamar `psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info', 'io_counters'])`:** Descartado porque gera centenas de chamadas silenciosas a `_proc_info()` nos processos protegidos e recria objetos `Process` e metadados repetidamente.
- **Executar `tasklist` / `typeperf` ou consultas WMI (`Win32_PerfRawData_PerfProc_Process`):** Proibido pelo [ADR-0001](./0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md).

---

## 4. Consequências

### Positivas
- Redução do custo de coleta de ~250 processos acessíveis para **~4,6 ms** (CPU+RAM) + **~3,4 ms** (I/O de disco) a cada varredura.
- Uso médio total do `wintop` mantido confortavelmente entre `0,27%` e `0,35%` de CPU mesmo monitorando I/O por processo.
- Resposta instantânea ao alternar critérios de ordenação via tecla `s`.

### Negativas / Trade-offs
- Processos protegidos pelo sistema operacional (`SYSTEM` / `Antimalware` / drivers) não aparecem no painel **Top Processos** quando o terminal roda sem privilégios elevados.
- A dependência interna de `psutil._pswindows.cext` exige atenção caso futuras versões principais do `psutil` alterem a assinatura da extensão C (protegida pelo fallback `if _psw is None` e blocos `try...except`).

---

## 5. Referências e Pontos no Código

- Filtro `_can_open_process_fast`, `_read_proc_io_bytes_fast`, `_collect_processes` e `resort_snapshot_processes`: [`collectors.py`](../../collectors.py)
- Coluna `DISCO` e coloração semântica `style_for_disk_rate`: [`ui.py`](../../ui.py)
- Ciclo de ordenação `toggle_sort_by`: [`config.py`](../../config.py)
