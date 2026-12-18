# 📖 Manual Completo de Uso, Ações e Funcionalidades (`wintop`)

> **Versão atual do Manual:** `v0.8.0`  
> **Público-alvo:** Usuários e operadores do `wintop` no Windows Terminal.

---

## Sumário
1. [Início Rápido e Formas de Execução](#1-início-rápido-e-formas-de-execução)
2. [Central de Ações e Atalhos em Tempo Real](#2-central-de-ações-e-atalhos-em-tempo-real)
3. [Catálogo de Temas (`[t]`) e Estilos de Barra (`[b]`)](#3-catálogo-de-temas-t-e-estilos-de-barra-b)
4. [Guia Completo dos Painéis e Métricas](#4-guia-completo-dos-painéis-e-métricas)
5. [Configuração Avançada (`config.toml`)](#5-configuração-avançada-configtoml)
6. [Perguntas Frequentes e Solução de Problemas (FAQ)](#6-perguntas-frequentes-e-solução-de-problemas-faq)

> **Documentos Complementares em `/docs`:** [📊 Guia Visual e Cores](./guias/guia-visual-e-cores.md) · [⚙️ Paletas e Customização](./guias/configuracao-e-temas.md) · [⚡ Arquitetura e Performance](./guias/arquitetura-e-performance.md) · [🏛️ ADRs](./adr/README.md)

---

## 1. Início Rápido e Formas de Execução

O `wintop` pode ser iniciado diretamente no **Windows Terminal** usando o gerenciador **`uv` (Astral)** ou `python`/`pip` padrão:

```powershell
# 1. Execução recomendada via Astral uv
uv run wintop

# 2. Execução direta pelo script principal (metadados PEP 723)
uv run main.py

# 3. Especificando um arquivo de configuração alternativo
uv run wintop --config caminho/para/meu_config.toml

# 4. Diagnosticar por que a temperatura da CPU está ativa ou em N/D
uv run wintop --diag-temp

# 5. Iniciar automaticamente o MSI Afterburner minimizado (/m) ao abrir o wintop
uv run wintop --msi-afterburner

# 6. Instalando como comando global no Windows (para rodar 'wintop' de qualquer pasta)
uv tool install -e .
```

---

## 2. Central de Ações e Atalhos em Tempo Real

O `wintop` possui um sistema de leitura de teclado não-bloqueante nativo do Windows (`msvcrt`), permitindo executar ações **instantaneamente** durante o uso com **0,00% de custo de CPU**:

| Tecla | Nome da Ação | O que acontece na tela? |
| :---: | :--- | :--- |
| **`t`** | **Alternar Tema de Cores** | Cicla imediatamente pelos **9 temas integrados** (`default` → `btop_line` → `cyberpunk` → `nord` → `dracula` → `matrix` → `ubuntu` → `tokyo_night` → `solarized`). Cada tema aplica sua própria paleta TrueColor e seu estilo de barra padrão. |
| **`b`** | **Alternar Estilo de Barra** | Cicla imediatamente pelos **7 formatos visuais de barra** (`█░` → `━─` → `■·` → `⣿·` → `▓░` → `┃·` → `●○`), mantendo as cores do tema que estiver ativo no momento. |
| **`d`** | **Alternar Modo Detalhado de Discos** | Alterna o painel **Discos & I/O** entre **Compacto** (até 5 unidades + `FS` + `Ativ.%`) e **Detalhado** (até 8 unidades com `Ativ.%`, `Leitura`, `Gravação` e `Resp.` em `ms`), mantendo o painel **Rede** visível (`7:3`). |
| **`s`** | **Alternar Ordenação de Processos** | Cicla instantaneamente o critério do painel **Top Processos** entre **Maior Uso de CPU (`CPU% ▼`)** → **Maior Uso de Memória (`RAM ▼`)** → **Maior Uso de Disco (`DISCO ▼`)**. |
| **`r`** | **Hot-Reload (`config.toml`)** | Recarrega o arquivo `config.toml` do disco ao vivo. Ideal para ligar/desligar painéis, editar a `watchlist` ou testar cores customizadas sem fechar o programa. |
| **`q`** ou **`Ctrl+C`** | **Sair Limpamente** | Encerra o monitoramento imediatamente, restaurando o buffer do terminal e fechando os handles nativos (`nvml.dll` e `pdh.dll`). |
| *(Redimensionar Janela)* | **Reflow Automático** | Ao redimensionar a janela do Windows Terminal ou dividir painéis (`Alt+Shift+D`), o `wintop` detecta a nova resolução em `< 80 ms` e redesenha a grade na hora. |

> [!NOTE]
> Sempre que você aciona **`t`**, **`b`**, **`s`** ou **`r`**, uma confirmação visual verde aparece no centro da barra superior por 2,5 segundos (ex.: `• Tema: btop_line [━─]` ou `• Barra: braille [⣿·]`).

---

## 3. Catálogo de Temas (`[t]`) e Estilos de Barra (`[b]`)

### 3.1. Os 9 Temas Integrados (Tecla `t`)

| Código (`preset`) | Estilo Visual | Normal (`ok`) | Alerta (`warn`) | Crítico (`crit`) | Destaque (`accent`) | Borda (`border`) | Barra Padrão |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`default`** | Clássico Windows Terminal | `bright_green` | `#f59e0b` | `bright_red` | `bright_cyan` | `cyan` | `block` (`█░`) |
| **`btop_line`** | Moderno Fino (Estilo `btop`) | `#10b981` | `#f59e0b` | `#f43f5e` | `#38bdf8` | `#0284c7` | **`line` (`━─`)** |
| **`cyberpunk`** | Neon Alto Contraste | `#00ff9f` | `#fcee09` | `#ff0055` | `#00f0ff` | `#7928ca` | `square` (`■·`) |
| **`nord`** | Ártico Suave / Conforto Visual | `#a3be8c` | `#ebcb8b` | `#bf616a` | `#88c0d0` | `#5e81ac` | `braille` (`⣿·`) |
| **`dracula`** | Roxo/Rosa Vampiro | `#50fa7b` | `#ffb86c` | `#ff5555` | `#ff79c6` | `#bd93f9` | `shaded` (`▓░`) |
| **`matrix`** | Terminal Fósforo Verde | `#00ff41` | `#eab308` | `#ef4444` | `#4ade80` | `#15803d` | `pipe` (`┃·`) |
| **`ubuntu`** | Ubuntu Yaru / Canonical (Orange & Aubergine) | `#38b44a` | `#f99b11` | `#ef2929` | `#e95420` | `#924d8b` | `dot` (`●○`) |
| **`tokyo_night`** | Tokyo Night (Indigo & Neon Cyan) | `#9ece6a` | `#e0af68` | `#f7768e` | `#7dcfff` | `#7aa2f7` | `line` (`━─`) |
| **`solarized`** | Solarized Clássico (Teal & Gold) | `#859900` | `#b58900` | `#dc322f` | `#2aa198` | `#268bd2` | `shaded` (`▓░`) |

---

### 3.2. Os 7 Estilos de Barra de Uso (Tecla `b`)

Você pode usar qualquer estilo de barra com qualquer tema pressionando **`b`**:

| Código (`bar_style`) | Demonstração (`60%`) | Preenchido / Vazio | Quando usar? |
| :--- | :--- | :---: | :--- |
| **`block`** | `████████████░░░░░░░░` | `█` / `░` | Visual sólido clássico de alta visibilidade. |
| **`line`** | `━━━━━━━━━━━━────────` | `━` / `─` | **Forma de linha fina:** excelente para separar visualmente barras empilhadas (`C:\`, `D:\`, `E:\` e motores da GPU) sem que elas encostem umas nas outras. |
| **`square`** | `■■■■■■■■■■■■········` | `■` / `·` | Blocos quadrados com margem superior/inferior natural. |
| **`braille`** | `⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿········` | `⣿` / `·` | Pontos Braille densos idênticos ao `btop` original. |
| **`shaded`** | `▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░` | `▓` / `░` | Textura reticulada suave. |
| **`pipe`** | `┃┃┃┃┃┃┃┃┃┃┃┃········` | `┃` / `·` | Barras verticais clássicas estilo `htop`. |
| **`dot`** | `●●●●●●●●●●●●○○○○○○○○` | `●` / `○` | Círculos/pílulas inspirados no design GNOME / Ubuntu Yaru. |

---

### 3.3. Legenda Semântica das Cores de Estado

Independentemente do tema escolhido, as cores das barras e números percentuais sempre obedecem aos limiares configurados (`warn_threshold = 75.0` e `crit_threshold = 90.0`):
- 🟢 **Cor `ok` (`0%` a `74,9%`):** Operação normal / saudável.
- 🟠 **Cor `warn` (`75,0%` a `89,9%`):** Atenção / carga elevada / disco passando de 75% de ocupação / temperatura entre `75°C` e `89°C`.
- 🔴 **Cor `crit` (`>= 90,0%`):** Estado crítico / saturação de recurso / temperatura `>= 90°C`.
- 🔵 **Cor `accent`:** Títulos, atalhos de teclado, **Escrita de Disco**, **Upload de Rede** e **Fan da GPU**.
- ⚪ **Cor `muted`:** Rótulos auxiliares, trilhas vazias e processos `INATIVOS` na Watchlist.

---

## 4. Guia Completo dos Painéis e Métricas

### 4.1. Cabeçalho Superior e Auto-Telemetria (`self`)
- **Esquerda:** Nome da máquina (`hostname`), tempo de atividade do Windows (`Up: hh:mm:ss`) e número total de processos ativos no sistema (`Procs: N`).
- **Centro:** Barra interativa mostrando os atalhos (`[q]`, `[r]`, `[s]`, `[t]`, `[b]`, `[d]`), o tema atual, o formato da barra e o modo de discos.
- **Direita (`self: XX.X MB │ X.XX% CPU`):** Mede em tempo real o próprio processo `wintop`. Fica verde enquanto o consumo estiver dentro do orçamento rígido (`< 40,0 MB RAM` e `< 0,50% CPU`).

---

### 4.2. Painel `CPU`
- **`Total`:** Barra de uso global do processador + contagem de núcleos físicos e threads lógicas (`ex: 8C/16T`), frequência base (`GHz`) e **Temperatura (`🌡 XX°C` ou `🌡 N/D`)**.
- **`Hist`:** Gráfico histórico (*sparkline* `▁▂▃▄▅▆▇█`) dos últimos `45` ciclos.
- **Grade de Núcleos (`C00`, `C01`...):** Exibe a carga individual de cada núcleo lógico em colunas adaptativas.
- **Fontes de Temperatura da CPU Suportadas (Detecção Automática em `0,001 ms`):**
  1. **Core Temp** (`CoreTempMappingObject`)
  2. **HWiNFO64** (`Global\HWiNFO_SENS_SM2` — lê `CPU (Tctl/Tdie)` ou `CPU Package`)
  3. **MSI Afterburner** (`MAHMSharedMemory` — lê `CPU temperature`)
  4. **AIDA64** (`AIDA64_SensorValues` — lê `TCPU`)
  5. **Arquivo `.sensor` customizado** (`cpu_temp_file` no `config.toml`)
  6. **Zona Térmica ACPI Nativa** (`pdh.dll` `\Thermal Zone Information(*)\Temperature`)

---

### 4.3. Painel `Memória`
- **`RAM`:** Uso percentual e absoluto (`Usado / Total` e `Livre` em `GB`/`MB`) da memória física.
- **`Hist`:** Sparkline da evolução do uso de RAM.
- **`Swap`:** Uso do arquivo de paginação do Windows (`pagefile.sys`).

---

### 4.4. Painel `GPU NVIDIA` (Sub-Motores do Gerenciador de Tarefas)
Lê diretamente a `nvml.dll` do driver NVIDIA combinada com os contadores WDDM 2.0+ do Windows (`\GPU Engine(*)\Utilization Percentage` em `pdh.dll`):
- **Linha de Telemetria:**
  - `Temp`: Temperatura da GPU em `°C`.
  - `Fan`: Rotação da ventoinha em `%`.
  - `Pwr`: Consumo elétrico atual em Watts (`W`).
  - `Bus`: Uso da controladora de barramento de memória (`%`).
- **Barras de Motores Individuais (Empilhadas com largura de 22 blocos):**
  - **`3D:`** Motor gráfico 3D e shaders (jogos, DirectX, Vulkan, OpenGL, CUDA).
  - **`Copy:`** Motor DMA de transferência de memória entre RAM e VRAM.
  - **`V.Dec:`** Decodificador de vídeo dedicado (NVDEC — vídeos em navegadores, YouTube, Twitch, players).
  - **`V.Enc:`** Codificador de vídeo dedicado (NVENC — gravação/streaming no OBS, exportação de vídeo).
  - **`VRAM:`** Uso percentual e absoluto (`Usado / Total` em `GB`) da memória de vídeo dedicada.
- **`Hist:`** Sparkline da carga principal da placa de vídeo.

---

### 4.5. Painel `Discos & I/O`
- **Topo (`I/O Leitura`, `Escrita` e `Ativ.`):** Mostra a velocidade instantânea de leitura (em verde `ok`) e gravação (em ciano `accent`) somando todos os discos físicos, acompanhadas de sparklines auto-escaláveis, além do **Tempo de Atividade Global (`Ativ.: XX%`)** lido via `pdh.dll` (`\LogicalDisk(_Total)\% Idle Time`).
- **Modo Compacto (`[d]` desligado — até 5 unidades):** Exibe `Unid.`, `FS`, `Uso`, `%`, `Usado / Total` e **`Ativ.%`** (porcentagem de uso / tempo ativo equivalente ao Gerenciador de Tarefas do Windows).
- **Modo Detalhado (`[d]` ativado — até 8 unidades):** Amplia o painel na faixa do meio (proporção `7:3` com **Rede**) e substitui `FS` pelas métricas por unidade: **`Ativ.%`**, **`Leitura`** (`B/s`), **`Gravação`** (`B/s`) e **`Resp.`** (tempo médio de resposta `\LogicalDisk(*)\Avg. Disk sec/Transfer` em `ms`: `< 10 ms` verde `ok`, `10–49 ms` âmbar `warn`, `>= 50 ms` vermelho `crit`).
- A barra `Uso` muda automaticamente de **verde (`ok`)** para **âmbar (`warn`, `>= 75%`)** e **vermelho (`crit`, `>= 90%`)** conforme o disco enche.

---

### 4.6. Painel `Rede`
- **`▼ Download` (Verde `ok`):** Velocidade atual de recepção (`B/s`, `KB/s`, `MB/s`), total de bytes recebidos desde o boot e sparkline de velocidade.
- **`▲ Upload` (Ciano `accent`):** Velocidade atual de envio, total de bytes enviados desde o boot e sparkline de velocidade.

---

### 4.7. Painel `Top Processos`
- Lista os processos individuais (`PID`) de maior consumo no sistema.
- **Colunas exibidas:**
  - **`PID` e `Processo`:** Identificador e nome do executável.
  - **`CPU%`:** Uso de CPU normalizado pelo total de núcleos lógicos (`0%` a `100%`, igual ao Gerenciador de Tarefas do Windows).
  - **`RAM` e `MEM%`:** Memória física ativa (*Working Set / RSS*) e percentual sobre a RAM total.
  - **`DISCO`:** Taxa instantânea de leitura + escrita em disco (`B/s`, `KB/s`, `MB/s`) daquele processo, lida via syscall nativa `GetProcessIoCounters` (`_psw.cext.proc_io_counters`). Processos sem atividade (`0 B/s`) ficam discretos em cinza (`muted`), atividade moderada destaca-se em ciano (`accent`), atividade intensa (`>= 10 MB/s`) em âmbar (`warn`) e saturação (`>= 50 MB/s`) em vermelho (`crit`).
- Pressione **`s`** para ciclar instantaneamente a ordenação entre **`CPU% ▼`** → **`RAM ▼`** → **`DISCO ▼`**.

---

### 4.8. Painel `Watchlist (Soma por App)`
- Monitora os executáveis listados em `[watchlist]` no `config.toml` (ex.: `sqlservr.exe`, `dockerd.exe`, `python.exe`, `code.exe`, `wt.exe`).
- Agrupa todas as instâncias abertas do mesmo aplicativo, exibindo a contagem **`[N]`**, a soma de CPU (**`Σ CPU%`**), a soma de memória (**`Σ RAM`**), a soma de leitura/escrita em disco (**`Σ DISCO`**) e o status (**`ATIVO`** / **`INATIVO`**).
- Inclui descoberta automática no *Service Control Manager* do Windows para monitorar serviços protegidos (como SQL Server e Docker) mesmo quando o terminal não está rodando como Administrador.

---

## 5. Configuração Avançada (`config.toml`)

Resumo de todas as chaves disponíveis no arquivo [`config.toml`](../config.toml):

| Seção | Chave | Padrão | Valores / Efeito |
| :--- | :--- | :---: | :--- |
| `[general]` | `refresh_rate_sec` | `1.0` | Intervalo de atualização em segundos (`0.25` a `30.0`). |
| `[general]` | `history_size` | `45` | Largura máxima dos históricos/sparklines (`10` a `240`). |
| `[general]` | `process_every_n_ticks` | `2` | Atualiza processos a cada `N` ciclos (`2` = a cada 2s). |
| `[general]` | `top_processes_count` | `20` | Quantidade de processos exibidos no Top Processos (`3` a `50`). |
| `[general]` | `sort_by` | `"cpu"` | `"cpu"`, `"memory"` ou `"disk"`. |
| `[general]` | `show_empty_gpu` | `false` | Se `false`, oculta o painel GPU caso não haja GPU NVIDIA. |
| `[general]` | `cpu_temp_file` | `""` | Caminho opcional para arquivo `.sensor` com a temperatura da CPU. |
| `[general]` | `auto_start_msi_afterburner` | `false` | Se `true`, inicia automaticamente o MSI Afterburner minimizado (`/m`) ao abrir o `wintop`. |
| `[general]` | `disk_detailed` | `false` | Se `true`, inicia o painel **Discos & I/O** em modo detalhado (alternável ao vivo com `d`). |
| `[panels]` | `cpu`, `memory`, `disks`, `network`, `gpu`, `top_processes`, `watchlist` | `true` | `true` ou `false` (remove o painel e redistribui o espaço na tela). |
| `[theme]` | `preset` | `"default"` | `"default"`, `"btop_line"`, `"cyberpunk"`, `"nord"`, `"dracula"`, `"matrix"`, `"ubuntu"`, `"tokyo_night"`, `"solarized"`. |
| `[theme]` | `bar_style` | `"block"` | `"block"`, `"line"`, `"square"`, `"braille"`, `"shaded"`, `"pipe"`, `"dot"`. |
| `[theme]` | `ok`, `warn`, `crit`, `accent`, `border`, `muted` | *(Cores)* | Aceita nomes Rich (`"bright_green"`) ou Hex TrueColor (`"#f59e0b"`). |
| `[theme]` | `warn_threshold` / `crit_threshold` | `75.0` / `90.0` | Limiares percentuais para cor de alerta e cor crítica. |
| `[watchlist]` | `targets` | `[...]` | Lista de executáveis monitorados na Watchlist (com ou sem `.exe`). |

---

## 6. Perguntas Frequentes e Solução de Problemas (FAQ)

### P1: Por que a temperatura da CPU mostra `🌡 N/D` em PCs Desktop?
Em processadores desktop (AMD Ryzen / Intel Core), o registrador térmico do processador fica bloqueado pelo kernel do Windows (*Ring-0*). Execute `uv run wintop --diag-temp` para verificar exatamente qual das 6 fontes está ativa, bloqueada ou faltando habilitar, e abra uma destas opções em segundo plano (sem precisar reiniciar o `wintop`):
1. **MSI Afterburner:** abra-o e, em *Configurações → Monitoramento*, marque **Temperatura da CPU**. Você também pode iniciá-lo automaticamente pelo `wintop` usando `uv run wintop --msi-afterburner` ou definindo `auto_start_msi_afterburner = true` no `config.toml`.
2. **HWiNFO64:** abra no modo *Sensors-only* com **Shared Memory Support** ativado nas configurações.
3. **[Core Temp](https://www.alcpu.com/CoreTemp/)** ou **AIDA64:** abra minimizado na bandeja do sistema.
4. **Permissão igual:** se o utilitário estiver rodando como *Administrador*, execute o Windows Terminal também como Administrador.

### P2: Meus discos estão com 80%–88% de uso e quero que a barra fique verde em vez de âmbar. Como faço?
Abra o [`config.toml`](../config.toml), altere `warn_threshold = 90.0` na seção `[theme]`, salve o arquivo e pressione a tecla **`r`** no `wintop`.

### P3: Como deixar o tema `ubuntu`, `btop_line` (ou `cyberpunk` / `dracula`) fixo ao abrir o programa?
No [`config.toml`](../config.toml), na seção `[theme]`, defina `preset = "ubuntu"` (ou qualquer outro tema desejado) e comente ou remova as linhas `ok = ...` abaixo dele caso queira usar as cores originais do preset.
