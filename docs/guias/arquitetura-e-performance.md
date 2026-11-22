# ⚡ Arquitetura Interna e Engenharia de Performance no Windows

Este documento detalha as decisões de engenharia de sistemas que permitem ao **`wintop`** operar no Windows 10/11 consumindo **~16,7 MB de RAM** e **~0,34% de CPU média** monitorando mais de 430 processos simultâneos e GPU NVIDIA.

---

## 1. Fluxo de Dados e Isolamento de Responsabilidades

```mermaid
flowchart TD
    subgraph Config ["1. Configuração (config.py)"]
        TOML["config.toml"] -->|tomllib nativo| APPCFG["AppConfig / ThemeConfig / PanelsConfig\n(@dataclass slots=True)"]
    end

    subgraph Coleta ["2. Coletor Windows-Optimized (collectors.py)"]
        FAST["_can_open_process_fast(pid)\n(cext.proc_times / proc_memory_info)"]
        CACHE["_proc_cache: dict[int, _CachedProc]\n_denied_pids: set[int]"]
        SCM["_discover_protected_watchlist_services()\n(psutil.win_service_iter)"]
        NVML["ctypes.WinDLL('nvml.dll')\nGPU Temp / Fan / Power / VRAM"]
        CPUTEMP["_WindowsCpuTempReader\nCoreTemp Shared Memory + pdh.dll"]
        SNAP["SystemSnapshot (@dataclass slots=True)\n+ deques(maxlen=N)"]
    end

    subgraph Interface ["3. Renderização Passiva (ui.py & main.py)"]
        LAYOUT["DashboardRenderer\n(Rich Layout Dinâmico)"]
        LIVE["Live(auto_refresh=False)\n+ msvcrt.kbhit() (80ms slices)"]
    end

    APPCFG --> Coleta
    FAST --> CACHE
    SCM --> CACHE
    CACHE --> SNAP
    NVML --> SNAP
    CPUTEMP --> SNAP
    SNAP --> LAYOUT
    APPCFG --> LAYOUT
    LAYOUT --> LIVE
```

---

## 2. As 5 Otimizações Críticas no Windows

### 2.1. Eliminação do Fallback Silencioso `NtQuerySystemInformation` do `psutil`
Em um sistema Windows 11 típico com ~430 processos em execução, cerca de **170 processos** pertencem a contas protegidas (`SYSTEM`, `LocalService`, `NetworkService`) e negam chamadas `OpenProcess` feitas por usuários não-administradores (`ERROR_ACCESS_DENIED`).

- **O Problema Oculto no `psutil._pswindows`:** Quando você chama `proc.cpu_percent()`, `proc.memory_info()`, `proc.name()` ou `with proc.oneshot():` em um PID onde `OpenProcess` falha, o `psutil` **não lança `AccessDenied`**. Em vez disso, ele captura `PermissionError` internamente e executa `self._proc_info()`, que chama a API nativa `NtQuerySystemInformation(SystemProcessInformation)`. Essa syscall copia a tabela inteira de todos os 430 processos e ~6.000 threads do kernel para o espaço de usuário a **cada chamada** (~6 ms por processo × 170 processos × 2 chamadas = **~2.000 ms de CPU por ciclo**).
- **A Solução do `wintop` (`_can_open_process_fast`):** Quando um novo PID aparece em `psutil.pids()`, testamos diretamente as primitivas C `_psw.cext.proc_times(pid)` e `_psw.cext.proc_memory_info(pid)` em **0,002 ms**. Se o kernel negar `OpenProcess`, o PID é inserido imediatamente em `self._denied_pids` e nunca aciona o fallback lento. Os ~250 processos acessíveis são lidos via handles leves em **~4,6 ms totais**.

### 2.2. Monitoramento de Serviços Protegidos na Watchlist via SCM
Como consequência do isolamento de `_denied_pids`, serviços Windows rodando sob `NT Service` (como `sqlservr.exe` do SQL Server) seriam ignorados quando o terminal não está como Administrador.
- **Solução (`_discover_protected_watchlist_services`):** Na inicialização (e ao recarregar o `config.toml`), o coletor percorre `psutil.win_service_iter()` (que consulta o *Service Control Manager* do Windows em poucos milissegundos) e identifica apenas os PIDs cujo binário corresponde a um item da `[watchlist]`. Exclusivamente para esses 1 ou 2 PIDs, a flag `use_oneshot=True` é habilitada.

### 2.3. Trim de Working Set (`psapi.EmptyWorkingSet`)
Ao carregar o interpretador Python, as tabelas Unicode do `Rich` e a `nvml.dll` da NVIDIA (`nvmlInit_v2()`), o Windows mapeia cerca de **35 MB** de páginas de inicialização (tabelas de símbolos e código de bootstrap de DLLs) no *Working Set* (RSS) do processo — páginas que nunca mais são tocadas durante o loop principal.
- **Solução (`_trim_working_set`):** Ao final do warm-up inicial em `SystemCollector.__init__()`, invocamos `_psw.cext.heap_trim()` seguido de `psapi.EmptyWorkingSet(wintypes.HANDLE(-1))`. Isso devolve todas as páginas frias de inicialização para a *Standby List* do kernel Windows, mantendo na RAM física apenas as páginas quentes do loop (**~16,66 MB de RSS médio**).

### 2.4. Leitura Direta de `nvml.dll` e Sensores Térmicos via `ctypes`
- **GPU NVIDIA:** Em vez de invocar `nvidia-smi.exe` via `subprocess` (que custa ~80 ms e cria processos filhos a cada segundo), o `wintop` carrega `nvml.dll` do próprio driver Windows via `ctypes.WinDLL("nvml.dll")` e consulta `nvmlDeviceGetTemperature`, `nvmlDeviceGetFanSpeed`, `nvmlDeviceGetPowerUsage`, `nvmlDeviceGetUtilizationRates` e `nvmlDeviceGetMemoryInfo` em **0,05 ms**.
- **CPU:** Como o kernel Windows bloqueia instruções `RDMSR` em *Ring-3*, `_WindowsCpuTempReader` lê primeiro a memória compartilhada `CoreTempMappingObject` via `OpenFileMappingW` / `MapViewOfFile` (`0,001 ms`) ou o contador ACPI `\Thermal Zone Information(*)\Temperature` via `pdh.dll`.

### 2.5. Loop Passivo sem Thread de Refresh (`Live(auto_refresh=False)`)
Por padrão, `rich.live.Live` inicia uma thread em background que redesenha toda a árvore de `Layout` 4 vezes por segundo (`250 ms`), adquirindo locks e consumindo CPU mesmo quando nenhuma métrica mudou.
- **Solução:** Desativamos `auto_refresh=False` e chamamos `live.update(renderer.render(snapshot), refresh=True)` exatamente 1 vez por ciclo. Durante a espera entre ciclos, dormimos em fatias de `80 ms` verificando apenas `msvcrt.kbhit()` e `console.size`, mantendo **0,00% de CPU durante o sleep** e resposta imediata (`< 80 ms`) para teclado e redimensionamento de janela.
