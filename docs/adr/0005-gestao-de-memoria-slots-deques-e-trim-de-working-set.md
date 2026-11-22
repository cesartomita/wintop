# ADR-0005: Gestão de Memória com `slots=True`, `deque(maxlen)` e `EmptyWorkingSet`

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Embora aplicações Python CLI frequentemente consumam entre `50 MB` e `120 MB` de RAM devido ao carregamento do interpretador, tabelas Unicode do `rich` e inicialização de drivers nativos (como `nvmlInit_v2()`), o orçamento estrito do `wintop` exige **`< 40,0 MB` de RAM RSS** em execução contínua sem vazamentos de memória ao longo de horas/dias.

Durante o primeiro benchmark com telemetria NVIDIA ativada, o processo atingiu **56,89 MB de Working Set (RSS)** logo após a inicialização, mesmo antes de acumular históricos.

---

## 2. Decisão

Adotar quatro invariantes obrigatórias de gerenciamento de memória:

1. **`@dataclass(slots=True)` em Todas as Estruturas de Dados:**
   - Todas as classes de configuração (`PanelsConfig`, `ThemeConfig`, `AppConfig`) e todas as estruturas de snapshot/cache (`_CachedProc`, `CpuSnapshot`, `MemorySnapshot`, `DiskPartitionSnapshot`, `DiskSnapshot`, `NetworkSnapshot`, `GpuDeviceSnapshot`, `GpuSnapshot`, `ProcessEntry`, `WatchlistEntry`, `SelfTelemetry`, `SystemSnapshot`) utilizam `@dataclass(slots=True)`, eliminando o dicionário `__dict__` por instância e reduzindo a fragmentação de heap ao gerar centenas de `ProcessEntry` por varredura.
2. **Buffers Circulares com Teto Fixo (`collections.deque(maxlen=N)`):**
   - Todas as séries históricas (`cpu_history`, `mem_history`, `net_recv_history`, `net_sent_history`, `disk_read_history`, `disk_write_history`, `gpu_history` — 7 séries no coletor + 7 referências no snapshot) usam `collections.deque(maxlen=config.history_size)`, garantindo consumo $O(1)$ e impedindo crescimento ilimitado em execuções de longa duração.
3. **Limpeza Contínua de Caches de Processos:**
   - A cada varredura em `_collect_processes()`, PIDs encerrados são removidos imediatamente via `self._proc_cache.keys() - current_pids` e `self._denied_pids.intersection_update(current_pids)`.
4. **Trim Único de Working Set Pós-Warm-Up (`_trim_working_set`):**
   - Ao final de `_prime_process_cache()`, executa-se `_psw.cext.heap_trim()` seguido de `psapi.EmptyWorkingSet(wintypes.HANDLE(-1))`.
   - Isso devolve ~35 MB de páginas frias de inicialização (tabelas Unicode, símbolos de import e bootstrap da `nvml.dll`) para a *Standby List* do kernel Windows, mantendo na RAM física apenas as páginas quentes do loop de monitoramento.
5. **Ciclo de Vida Determinístico de Handles:**
   - Todos os handles nativos (`nvmlShutdown`, `PdhCloseQuery`, `UnmapViewOfFile`, `CloseHandle`) são encerrados dentro de blocos `try...finally` (em `_probe_shm` e via `collector.close()` no `finally` de `main.py`).

---

## 3. Alternativas Consideradas

- **Chamar `EmptyWorkingSet` em todos os ciclos do loop:** Rejeitado porque forçaria *soft page faults* constantes ao descarregar páginas quentes necessárias no ciclo seguinte, elevando o uso de CPU.
- **Executar `gc.collect()` agressivo a cada segundo:** Rejeitado por adicionar pausas de coleta de lixo desnecessárias quando as alocações já são mínimas e sem ciclos de referência.

---

## 4. Consequências

### Positivas
- Redução imediata do RSS inicial de **56,89 MB** para **~16–19 MB** (margem de > 50% abaixo do limite de `40,0 MB`).
- Estabilidade absoluta de memória em execuções contínuas (zero crescimento de listas históricas ou caches órfãos).

### Negativas / Trade-offs
- Exige disciplina estrita para que qualquer nova dataclass ou histórico respeite `slots=True` e `deque(maxlen=N)` (garantido automaticamente pelo Quality Gate descrito no [ADR-0008](./0008-governanca-automatizada-quality-gate-e-sincronizacao-de-manual.md)).

---

## 5. Referências e Pontos no Código

- Dataclasses em [`config.py`](../../config.py) e [`collectors.py`](../../collectors.py)
- `_trim_working_set()`, `deques` e `close()` em [`collectors.py`](../../collectors.py)
- `try...finally: collector.close()` em [`main.py`](../../main.py)
