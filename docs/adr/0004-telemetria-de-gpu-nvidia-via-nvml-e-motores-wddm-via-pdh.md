# ADR-0004: Telemetria de GPU NVIDIA via `nvml.dll` e Motores WDDM via `pdh.dll`

- **Status:** Aceito *(Telemetria dedicada AMD/Intel: Proposto / Futuro)*
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Para exibir um painel de GPU completo — com temperatura (`°C`), rotação de ventoinha (`Fan %`), potência (`W`), controlador de barramento (`Bus %`), memória VRAM e utilização individual dos motores internos (**`3D`**, **`Copy`**, **`V.Dec`**, **`V.Enc`**) equivalente ao Gerenciador de Tarefas do Windows — era preciso evitar o padrão comum de executar `nvidia-smi.exe` via `subprocess`:
- Cada chamada a `nvidia-smi.exe` cria um novo processo Win32 (~80 ms e pico de CPU/alocação).
- A NVML sozinha fornece carga global (`util.gpu`), `mem_ctrl_pct` (`util.memory`), `Decoder` e `Encoder`, mas não expõe separadamente o motor **`Copy`** nem todos os sub-motores unificados pelo escalonador **WDDM 2.0+** do Windows (ex.: computação CUDA / gráficos combinados).

Além disso, máquinas sem GPU NVIDIA dedicada (ou notebooks com gráficos integrados Intel/AMD) não devem exibir painel vazio ou quebrar por ausência de bibliotecas externas.

---

## 2. Decisão

1. **Carregamento Direto de `nvml.dll` via `ctypes` (com Fallback em `pynvml`):**
   - `SystemCollector._init_nvml()` carrega `ctypes.WinDLL("nvml.dll")` diretamente do driver oficial da NVIDIA já presente no Windows (`~0,05 ms` por consulta), eliminando a necessidade de pacotes extras obrigatórios.
   - Caso `nvml.dll` não seja encontrada diretamente, tenta `pynvml` (extra opcional `gpu` em `pyproject.toml`) como fallback secundário.
   - Lê `Temp`, `Fan %`, `Power (W)`, `Bus %` (`util.memory`), `VRAM` (`nvmlDeviceGetMemoryInfo`), `Decoder` e `Encoder`.
2. **Leitura dos Sub-Motores WDDM 2.0+ via `pdh.dll` (`_WindowsGpuEngineReader`):**
   - Consulta o contador nativo `\GPU Engine(*)\Utilization Percentage` via `pdh.dll` reutilizando um buffer `ctypes` único (`_buf_cap` inicial de `64 KB`, redimensionado apenas sob `PDH_MORE_DATA`), agregando instâncias por sufixo `_engtype_*`:
     - `eng_3d`: `max(nvml_gpu_pct, wddm_3d)` (agrupando `3D`, `Cuda`, `Compute_0`, `Compute_1`, `Graphics_1`, `VR`)
     - `eng_copy`: `wddm_copy` (`Copy`)
     - `eng_vdec`: `max(nvml_dec, wddm_vdec)` (`VideoDecode`)
     - `eng_venc`: `max(nvml_enc, wddm_venc)` (`VideoEncode`)
   - A atualização PDH WDDM acompanha a cadência `process_every_n_ticks` (`refresh_wddm=refresh_procs`), diluindo o custo de iteração do array.
3. **Auto-Ocultação Inteligente do Painel GPU:**
   - Quando `show_empty_gpu = false` (padrão) e nenhuma GPU NVIDIA compatível for detectada, `DashboardRenderer` oculta automaticamente o painel `GPU` e expande os painéis `CPU` e `Memória` na faixa superior.
4. **Regra para GPUs AMD e Intel (*Status: Proposto / Futuro*):**
   - No estágio atual, a telemetria completa de GPU é **focada em NVIDIA** via `nvml.dll`.
   - O suporte dedicado a sensores térmicos/fan/power/VRAM de GPUs **AMD Radeon** (via biblioteca nativa `ADLX` carregada por `ctypes`) e **Intel Arc/UHD** (via `IGCL` / `ze_loader.dll`) fica registrado como **evolução futura proposta**, mantendo os contadores WDDM via `pdh.dll` já agnósticos de fabricante como base reaproveitável.

---

## 3. Alternativas Consideradas

- **Invocar `nvidia-smi --query-gpu=...` via `subprocess`:** Proibido pelo [ADR-0001](./0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md) por custo alto de criação de processos no Windows.
- **Tornar `nvidia-ml-py` dependência obrigatória:** Descartado para manter a instalação base enxuta (`psutil` + `rich`) e funcionar *out-of-the-box* quando o driver NVIDIA está instalado.

---

## 4. Consequências

### Positivas
- Suporte nativo e zero-dependência para temperatura, fan, potência, barramento, VRAM e todos os motores (`3D`, `Copy`, `V.Dec`, `V.Enc`) de GPUs NVIDIA.
- Experiência visual adaptativa sem painéis vazios em máquinas corporativas ou sem GPU dedicada.

### Negativas / Trade-offs
- Máquinas equipadas apenas com GPUs AMD ou Intel ainda não exibem o painel completo de temperatura/VRAM (até a implementação da extensão futura proposta).
- O contador WDDM `\GPU Engine(*)\Utilization Percentage` agrega o uso principal no índice `idx == 0`.

---

## 5. Referências e Pontos no Código

- Leitor WDDM `_WindowsGpuEngineReader` e coleta NVML (`_init_nvml`, `_collect_gpu`): [`collectors.py`](../../collectors.py)
- Renderização empilhada dos motores GPU e auto-ocultação: [`ui.py`](../../ui.py)
- Configuração `show_empty_gpu`: [`config.py`](../../config.py), [`config.toml`](../../config.toml)
