# ⚡ wintop

Monitor de recursos em terminal (estilo `btop`) ultra-leve, modular e altamente customizável, projetado especificamente para rodar no **Windows Terminal** com **Python 3.12+**.

<p align="center">
  <img src="./docs/assets/wintop-demo.gif" alt="wintop em ação alternando temas ao vivo no Windows Terminal" width="960" />
</p>

<details>
<summary>📸 Ver screenshots por tema (<code>default</code>, <code>ubuntu</code>, <code>tokyo_night</code>, <code>cyberpunk</code>)</summary>

| `default` (`█░`) | `ubuntu` (`●○`) |
| :---: | :---: |
| ![wintop tema default](./docs/assets/wintop-default.png) | ![wintop tema ubuntu](./docs/assets/wintop-ubuntu.png) |

| `tokyo_night` (`━─`) | `cyberpunk` (`■·`) |
| :---: | :---: |
| ![wintop tema tokyo_night](./docs/assets/wintop-tokyo-night.png) | ![wintop tema cyberpunk](./docs/assets/wintop-cyberpunk.png) |

</details>

---

## 🎯 Destaques e Orçamento de Performance

Diferente de monitores genéricos portados do Linux que sofrem com o custo de syscalls no Windows, o **wintop** foi engenheirado sob restrições estritas de recursos:

| Métrica | Orçamento Alvo | Medido em Produção (435 processos + GPU) |
| :--- | :---: | :---: |
| **Consumo de RAM (RSS)** | `< 40,0 MB` | **~16,7 MB** |
| **Uso Médio de CPU (Idle @ 1s)** | `< 0,50%` | **~0,34%** |
| **Chamadas WMI (`wmi` / `win32com`)** | `0` | **0** |
| **Subprocessos (`tasklist`, `nvidia-smi`, `powershell`)** | `0` | **0** |
| **Threads em Background** | `0` | **0** |

### Funcionalidades
- **Painéis Dinâmicos (`config.toml`):** Ative ou oculte individualmente `cpu`, `memory`, `disks`, `network`, `gpu`, `top_processes` e `watchlist`. O layout se reorganiza automaticamente para ocupar o espaço disponível.
- **Temperatura e Telemetria de GPU NVIDIA Nativa (`nvml.dll`):** Lê diretamente do driver da NVIDIA via `ctypes` (sem exigir pacotes extras): **Temperatura (`°C`)**, **Rotação da Ventoinha (`Fan %`)**, **Consumo (`W`)**, uso de Core (`%`) e VRAM.
- **Temperatura da CPU (Zero-WMI):** Lê a temperatura da CPU via memória compartilhada do **Core Temp** (`CoreTempMappingObject` em `0,001ms`, se aberto em background) ou via zona térmica ACPI nativa do Windows (`pdh.dll`).
- **Watchlist com Agregação por Aplicativo:** Monitore executáveis críticos (ex.: `sqlservr.exe`, `dockerd.exe`, `python.exe`, `code.exe`) somando CPU% e RAM de todas as instâncias ativas — inclusive serviços protegidos do Windows mesmo sem rodar o terminal como Administrador.
- **Auto-Telemetria em Tempo Real:** O cabeçalho exibe continuamente o uso de RAM (MB) e CPU (%) do próprio processo `wintop`.
- **Atalhos Nativos sem Threads (`msvcrt`):** Recarregue o `config.toml` ou alterne a ordenação de processos ao vivo com custo zero de CPU.

---

## 📚 Documentação Detalhada (`/docs`)

Consulte a pasta `/docs` (com o manual principal na raiz e guias/ADRs organizados em subpastas):
- **[📖 Manual Completo de Uso, Ações e Funcionalidades (`docs/MANUAL.md`)](./docs/MANUAL.md)** — Manual passo a passo cobrindo instalação, todas as teclas interativas (`q`, `r`, `s`, `t`, `b`), os 9 temas, os 7 estilos de barra, motores de GPU (`3D`, `Copy`, `V.Dec`, `V.Enc`, `Bus`), sensores de CPU e FAQ.
- **[📊 Guia Visual, Legenda de Cores e Explicação de Cada Painel](./docs/guias/guia-visual-e-cores.md)** — Entenda o significado das cores (Verde, Âmbar `#f59e0b`, Vermelho, Ciano), barras de discos (`█░`), sparklines (`▁▂▃▄▅▆▇█`), I/O e Watchlist.
- **[⚙️ Guia de Customização, Paletas e `config.toml`](./docs/guias/configuracao-e-temas.md)** — Todas as opções do `config.toml`, exemplos de paletas TrueColor prontas e uso do Hot-Reload (`r`).
- **[⚡ Arquitetura Interna e Engenharia de Performance no Windows](./docs/guias/arquitetura-e-performance.md)** — Detalhamento técnico de como o `wintop` opera com `~16,7 MB RAM` e `~0,34% CPU`.
- **[🏛️ Registros de Decisão Arquitetural (`docs/adr/`)](./docs/adr/README.md)** — Catálogo completo de ADRs (0001–0008) no padrão Michael Nygard documentando regras de negócio e decisões técnicas.

---

## 🚀 Como Iniciar

### Pré-requisitos
- **Windows 10 ou 11** (recomendado usar no **Windows Terminal** para suporte completo a cores TrueColor e caracteres Unicode Braille/Block).
- **Python 3.12+** ou **[uv (Astral)](https://docs.astral.sh/uv/)**.

---

### Opção 1: Usando `uv` da Astral (Recomendado)

O projeto possui suporte completo ao `uv` (tanto via `pyproject.toml`/`uv.lock` quanto via metadados inline PEP 723 no `main.py`).

```powershell
# 1. Executar diretamente pelo comando do pacote
uv run wintop

# 2. Ou executar diretamente o arquivo principal
uv run main.py

# 3. Executar habilitando leitura de GPU NVIDIA (instala nvidia-ml-py isoladamente)
uv run --extra gpu wintop

# 4. Passar um arquivo de configuração customizado
uv run wintop --config caminho/para/meu_config.toml

# 5. Diagnosticar as 6 fontes de temperatura da CPU
uv run wintop --diag-temp

# 6. Iniciar automaticamente o MSI Afterburner minimizado (/m) caso esteja fechado
uv run wintop --msi-afterburner
```

#### Instalação Global como Ferramenta CLI via `uv`
Se desejar chamar `wintop` de qualquer diretório no Windows Terminal:
```powershell
uv tool install -e .
# Ou com suporte a GPU NVIDIA:
uv tool install -e ".[gpu]"
```

---

### Opção 2: Usando `pip` + `venv` Tradicional

```powershell
# 1. Criar e ativar o ambiente virtual
python -m venv .venv
.\.venv\Scripts\activate

# 2. Instalar dependências leves (psutil e rich)
pip install -r requirements.txt

# (Opcional) Instalar suporte a GPU NVIDIA
pip install nvidia-ml-py

# 3. Iniciar o monitor
python main.py
```

---

## ⌨️ Atalhos de Teclado em Execução

| Tecla | Ação |
| :---: | :--- |
| **`q`** ou **`Ctrl+C`** | Encerra o `wintop` limpa e instantaneamente |
| **`r`** | Recarrega o arquivo `config.toml` ao vivo (atualiza painéis, cores, cadência e watchlist sem reiniciar) |
| **`s`** | Cicla instantaneamente a ordenação do painel **Top Processos** entre **CPU%** (`cpu`), **RAM** (`memory`) e **Disco** (`disk`) |
| **`t`** | Alterna ao vivo entre os **9 Temas de Cores** (`default`, `btop_line`, `cyberpunk`, `nord`, `dracula`, `matrix`, `ubuntu`, `tokyo_night`, `solarized`) |
| **`b`** | Alterna ao vivo entre os **7 Estilos de Barra de Uso** (`█░`, `━─`, `■·`, `⣿·`, `▓░`, `┃·`, `●○`) |
| **`d`** | Alterna o painel **Discos & I/O** entre Compacto (`Ativ.%`) e Detalhado (`Ativ.%`, `Leitura`, `Gravação`, `Resp. ms`) |

---

## ⚙️ Customização (`config.toml`)

Toda a configuração reside no arquivo [`config.toml`](./config.toml). Se o arquivo for removido ou contiver algum valor inválido, o `wintop` aplica fallback automático para os padrões seguros.

```toml
[general]
refresh_rate_sec = 1.0        # Intervalo base de atualização (segundos)
history_size = 45             # Tamanho dos gráficos históricos (sparklines)
process_every_n_ticks = 2     # Atualiza lista de processos a cada N ciclos (2 = a cada 2s)
top_processes_count = 20      # Número máximo de processos no Top Processos
sort_by = "cpu"               # Ordenação inicial: "cpu", "memory" ou "disk"
show_empty_gpu = false        # Se false, oculta o painel GPU quando indisponível

[panels]
cpu = true
memory = true
disks = true
network = true
gpu = true
top_processes = true
watchlist = true

[theme]
ok = "bright_green"
warn = "bright_yellow"
crit = "bright_red"
accent = "bright_cyan"
border = "cyan"
muted = "grey50"
warn_threshold = 70.0         # Limiar (%) para cor de alerta (amarelo)
crit_threshold = 90.0         # Limiar (%) para cor crítica (vermelho)

[watchlist]
targets = [
    "sqlservr.exe",
    "dockerd.exe",
    "python.exe",
    "code.exe",
    "wt.exe",
]
```

---

## 🏗️ Arquitetura do Projeto

```text
wintop/
├── main.py          # Entrypoint, loop Live(auto_refresh=False), leitura de teclas msvcrt e resize
├── config.py        # Carregamento via tomllib nativo, validação e dataclasses (slots=True)
├── collectors.py    # Coleta de métricas Windows-optimized, cache de PIDs e integração NVML
├── ui.py            # Renderizador Rich adaptativo, barras de progresso e sparklines Unicode
├── config.toml      # Configuração padrão editável pelo usuário
├── pyproject.toml   # Configuração de pacote e dependências para uv / pip
├── requirements.txt # Lista enxuta para pip
├── AGENTS.md        # Contexto arquitetural e restrições de performance para Agentes de IA
├── GEMINI.md        # Regras de contexto para Google Antigravity / Gemini
└── CLAUDE.md        # Contexto para Claude Code
```

### Decisões Críticas de Engenharia no Windows (`collectors.py`)
1. **Prevenção da Tempestade de `NtQuerySystemInformation` no `psutil`:**
   No Windows sem privilégios elevados, ~150+ processos de sistema negam `OpenProcess` (`ERROR_ACCESS_DENIED`). Quando `proc.cpu_percent()` ou `proc.memory_info()` são chamados nesses processos, o `psutil` captura `PermissionError` internamente e recorre a `_proc_info()`, que executa `NtQuerySystemInformation(SystemProcessInformation)` varrendo toda a tabela de processos e threads do kernel (~6ms por processo = **~2.000ms de CPU por ciclo**). O `wintop` realiza um *fast-probe* via `_can_open_process_fast(pid)` em `0,002ms` na entrada do cache, isolando PIDs inacessíveis em `_denied_pids` e lendo os ~250 processos acessíveis em **~4,6ms totais**.
2. **Descoberta Seletiva via Windows Service Control Manager (SCM):**
   Para permitir que serviços em background (como `sqlservr.exe` ou `dockerd.exe`) apareçam com métricas reais na `watchlist` mesmo sem Administrador, o coletor cruza os alvos da `watchlist` com `psutil.win_service_iter()` e habilita `proc.oneshot()` exclusivamente para esses poucos PIDs.
3. **Renderização Passiva sem Thread Interna (`auto_refresh=False`):**
   Por padrão, `rich.live.Live` cria uma thread que redesenha a interface 4 vezes por segundo. No `wintop`, usamos `auto_refresh=False` e disparamos `live.update(..., refresh=True)` apenas uma vez por ciclo de coleta (ou imediatamente ao detectar tecla/redimensionamento de janela).
