# 📊 Guia Visual, Legenda de Cores e Uso do `wintop`

Bem-vindo à documentação oficial do **`wintop`**. Este guia explica detalhadamente o significado de cada elemento visual da interface, a legenda de cores, os gráficos em tempo real e como interpretar cada painel no Windows Terminal.

### 📑 Índice da Documentação (`/docs`)
1. **[📖 Manual Completo de Uso, Ações e Funcionalidades (`MANUAL.md`)](../MANUAL.md)**
2. **[📊 Guia Visual, Legenda de Cores e Uso (Este documento)](./guia-visual-e-cores.md)**
3. **[⚙️ Guia de Customização, Paletas e `config.toml`](./configuracao-e-temas.md)**
4. **[⚡ Arquitetura Interna e Engenharia de Performance no Windows](./arquitetura-e-performance.md)**
5. **[🏛️ Registros de Decisão Arquitetural — ADRs (`docs/adr/`)](../adr/README.md)**

---

## 🎨 1. Legenda Geral de Cores (Semântica Visual)

O `wintop` utiliza um sistema semântico de cores para que você identifique gargalos de hardware em menos de 1 segundo apenas batendo o olho na tela.

Por padrão (configurável na seção `[theme]` do [`config.toml`](../../config.toml)), toda barra de progresso (`█░`) e número percentual segue **três faixas de estado**:

| Cor Visual | Nome no `config.toml` | Valor Padrão | Faixa Padrão (`%`) | O que significa? |
| :--- | :--- | :--- | :---: | :--- |
| 🟢 **Verde Brilhante** | `ok` | `"bright_green"` | **`0%` a `74,9%`** | **Normal / Saudável.** O recurso (CPU, RAM, Disco, GPU) está operando com folga. |
| 🟠 **Âmbar / Amarelo** | `warn` | `"#f59e0b"` | **`75,0%` a `89,9%`** | **Atenção / Alerta Moderado.** O recurso ultrapassou o limiar `warn_threshold` (`75%`). Em discos, indica que a partição está ficando cheia; em CPU/GPU, indica carga alta sustentada ou temperatura elevada (`>= 75°C`). |
| 🔴 **Vermelho Crítico** | `crit` | `"bright_red"` | **`90,0%` a `100%`** | **Crítico / Saturação.** O recurso atingiu ou superou `crit_threshold` (`90%`). Indica gargalo iminente (disco quase sem espaço, RAM esgotada ou thermal throttling acima de `90°C`). |
| 🔵 **Ciano Brilhante** | `accent` | `"bright_cyan"` | *(Fixo)* | **Destaque / Taxas de Saída.** Usado em títulos de painéis, atalhos de teclado, taxa de **Escrita de Disco**, taxa de **Upload de Rede** e rotação de **Fan da GPU**. |
| ⚪ **Cinza Discreto** | `muted` | `"grey50"` | *(Fixo)* | **Informação Secundária / Inativo.** Usado em rótulos auxiliares, espaço vazio das barras (`░`) e processos da Watchlist que estão `INATIVOS`. |

> [!NOTE]
> **Por que o alerta (`warn`) usa `#f59e0b` (TrueColor) em vez de `bright_yellow`?**
> No tema padrão *Campbell* do Windows Terminal, a cor ANSI `bright_yellow` é mapeada pela Microsoft para `#F9F1A5` (um creme quase branco). Usando o código hexadecimal TrueColor `#f59e0b`, o `wintop` garante um **âmbar/dourado real e nítido** em qualquer configuração do Windows Terminal.

---

## 📈 2. Como Ler as Barras e Sparklines Unicode

O `wintop` utiliza dois tipos de elementos gráficos em texto puro (custo zero de GPU/CPU):

1. **Barras de Ocupação Instantânea (`████████░░░░░░`):**
   - Representam o percentual **atual** (`0%` a `100%`).
   - Os blocos cheios (`█`) mostram a parte ocupada (colorida em Verde, Âmbar ou Vermelho conforme a tabela acima).
   - Os blocos pontilhados (`░` em cinza) mostram a capacidade livre restante.
2. **Gráficos Históricos / Sparklines (`▁▂▃▄▅▆▇█`):**
   - Mostram a evolução da métrica nos últimos **`45` ciclos** (configurável em `history_size`).
   - Lê-se da **esquerda (mais antigo)** para a **direita (momento atual)**.
   - Cada caractere possui 8 níveis verticais de altura: `▁` (mínimo/zero) até `█` (pico máximo).
   - Em **CPU, Memória e GPU**, a escala do sparkline é fixa de `0%` a `100%`.
   - Em **Rede (Download/Upload) e Disco (Leitura/Escrita)**, a escala do sparkline é **auto-ajustável (relativa ao maior pico recente)**, permitindo visualizar tanto tráfegos leves (KB/s) quanto transferências pesadas (MB/s ou GB/s).

---

## 🖥️ 3. Explicação Detalhada de Cada Painel

### 3.1. Barra Superior (Cabeçalho & Auto-Telemetria)
Localizada no topo da tela, dividida em três zonas:
- **Esquerda:** `⚡ wintop │ <Nome-do-PC> │ Up: <Tempo-Ligado> │ Procs: <Total-de-Processos>`.
- **Centro:** Guia rápido de atalhos interativos (`[q] Sair`, `[r] Reload`, `[s] Sort:CPU%/RAM`) e o intervalo de atualização atual (`(1.0s)`). Quando você pressiona `r` ou `s`, uma confirmação verde aparece aqui por 2 segundos.
- **Direita (`self: 16.7 MB │ 0.34% CPU`):** É a **Auto-Telemetria** do próprio `wintop`:
  - Mostra exatamente quanta memória RAM e CPU o monitor está consumindo naquele instante.
  - Fica **verde** enquanto estiver abaixo do orçamento rígido (`< 40 MB RAM` e `< 0,50% CPU`).

---

### 3.2. Painel `CPU`
Monitora o processador central em três níveis:
- **Linha `Total`:** Barra geral de uso da CPU (`0%` a `100%`) + contagem de núcleos físicos/lógicos (`ex: 8C/16T`), clock base (`GHz`) e **Temperatura (`🌡 XX°C` ou `🌡 N/D`)**.
- **Linha `Hist`:** Sparkline (`▁▂▃▅▇`) com o histórico recente de carga total da CPU.
- **Grade de Núcleos (`C00`, `C01`, `C02`...):** Mostra barras individuais para cada thread lógica do processador. Se um único núcleo travar em `100%` (aplicação *single-thread*), apenas a barra daquele núcleo ficará vermelha (`crit`), mesmo que a CPU total esteja em `12%`.

#### 🌡️ Por que a temperatura da CPU pode mostrar `🌡 N/D` e como ativar?
Em processadores desktop (como **AMD Ryzen** ou **Intel Core**), o sensor de temperatura (`Tctl/Tdie` na SMU da AMD ou registrador MSR `0x19C` na Intel) só pode ser lido diretamente por um **driver de Kernel (*Ring-0*)** — é por isso que nem o Gerenciador de Tarefas do Windows mostra a temperatura da CPU.

Para manter consumo `< 0,5%` de CPU e rodar sem exigir Administrador no terminal, o `wintop` detecta automaticamente na memória RAM (*Shared Memory* em `0,001 ms`) qualquer um dos seguintes utilitários abertos em segundo plano:
1. **[Core Temp](https://www.alcpu.com/CoreTemp/)** (~1 MB de RAM): Ativo por padrão assim que o Core Temp é aberto (marque *Options -> Settings -> Start Core Temp with Windows*).
2. **MSI Afterburner**: Ativo automaticamente se o MSI Afterburner estiver aberto monitorando `CPU temperature`.
3. **HWiNFO64**: Nas configurações do HWiNFO64, marque **`Shared Memory Support`** (lê o sensor `CPU (Tctl/Tdie)`).
4. **AIDA64**: Em *Preferences -> Hardware Monitoring -> External Applications*, marque **`Enable Shared Memory`**.
5. **Arquivo `.sensor` (`cpu_temp_file` no `config.toml`)**: Você também pode apontar o caminho de um arquivo `.sensor` contendo a temperatura em `°C`.

---

### 3.3. Painel `Memória`
Monitora a memória física principal e o arquivo de paginação do Windows:
- **RAM:** Barra percentual de uso + detalhamento exato em `GB`/`MB` de memória **Usada**, **Total** e **Livre (Disponível)**.
- **Hist:** Sparkline mostrando a curva de ocupação da RAM ao longo do tempo.
- **Swap (Arquivo de Paginação do Windows):** Mostra o uso de memória virtual em disco (`pagefile.sys`). Se o Swap ficar âmbar/vermelho junto com a RAM, o sistema está sofrendo *thrashing* (falta de memória física).

---

### 3.4. Painel `GPU NVIDIA`
Ativado automaticamente quando o driver NVIDIA (`nvml.dll`) é detectado no sistema, combinando métricas do driver NVIDIA e contadores WDDM 2.0+ do Gerenciador de Tarefas do Windows (`\GPU Engine(*)\Utilization Percentage`):
- **Cabeçalho do Dispositivo:** Índice e modelo da placa (ex.: `[0] NVIDIA GeForce GTX 1660 Ti`).
- **Linha de Telemetria Térmica/Elétrica/Barramento:**
  - `Temp`: Temperatura do chip gráfico em `°C` (verde `< 75°C`, âmbar `75–89°C`, vermelho `>= 90°C`).
  - `Fan`: Percentual de rotação das ventoinhas da placa de vídeo (em ciano).
  - `Pwr`: Consumo elétrico instantâneo da placa em Watts (`W`).
  - `Bus`: Uso da controladora de barramento de memória da GPU (`%`).
- **Grade 2×2 de Motores (Idêntica ao Gerenciador de Tarefas do Windows):**
  - **`3D`:** Uso do motor gráfico principal (DirectX, Vulkan, OpenGL, CUDA/Compute).
  - **`Copy`:** Uso do motor DMA de cópia e transferência de memória entre RAM e VRAM via PCIe.
  - **`V.Dec` (Video Decode):** Uso do decodificador de vídeo por hardware (NVDEC — vídeos em navegadores, streaming, players).
  - **`V.Enc` (Video Encode):** Uso do codificador de vídeo por hardware (NVENC — OBS, gravação de tela, renderização de vídeo).
- **VRAM:** Uso percentual e absoluto (`Usado / Total` em MB/GB) da memória dedicada de vídeo.
- **Hist:** Sparkline da carga principal da GPU.

---

### 3.5. Painel `Discos & I/O` (Explicação Detalhada)
Este painel combina **velocidade de transferência em tempo real (I/O)** no topo e **ocupação de espaço por unidade** na tabela abaixo:

```text
I/O Leitura:   0 B/s ▁▁▃▁▁▁  │  Escrita:  152.0 KB/s █▂▁▁▃▁
Unid.   FS     Uso               %      Usado / Total
C:\     NTFS   ████████████░░  84.5%   1.5 TB / 1.8 TB   <-- Âmbar (>= 75%)
D:\     NTFS   ███████████░░░  80.1%   746.5 GB / 931.5 GB <-- Âmbar (>= 75%)
E:\     NTFS   ████████████░░  87.9%   392.7 GB / 446.5 GB <-- Âmbar (>= 75%)
G:\     NTFS   ███████░░░░░░░  49.2%   458.8 GB / 931.5 GB <-- Verde (< 75%)
```

1. **Linha Superior (`I/O Leitura` e `Escrita`):**
   - **I/O Leitura (Verde `ok`):** Velocidade atual de dados lidos de todos os discos somados (`B/s`, `KB/s`, `MB/s`, `GB/s`) + sparkline do histórico recente de leitura.
   - **Escrita (Ciano `accent`):** Velocidade atual de gravação nos discos + sparkline do histórico recente de escrita.
2. **Tabela de Unidades (`Unid.`, `FS`, `Uso`, `%`, `Usado / Total`):**
   - Lista apenas unidades fixas/montadas com mídia válida (ignora leitores ópticos ou cartões desconectados).
   - **Cor da Barra `Uso` e da coluna `%`:**
     - 🟢 **Verde (`0%` a `74,9%`):** A unidade tem bastante espaço livre (como o `G:\` com `49.2%`).
     - 🟠 **Âmbar (`75,0%` a `89,9%`):** A unidade passou do limiar de atenção (`warn_threshold = 75.0`), indicando que mais de 3/4 do disco está ocupado (como `C:\`, `D:\` e `E:\`).
     - 🔴 **Vermelho (`>= 90,0%`):** A unidade atingiu o limiar crítico (`crit_threshold = 90.0`), exigindo limpeza de espaço.

> [!TIP]
> **Seus discos ficam sempre entre 80% e 88% e você prefere que continuem verdes?**
> Basta abrir o [`config.toml`](../../config.toml), mudar `warn_threshold = 88.0` (ou `90.0`) e pressionar a tecla **`r`** com o `wintop` aberto! As barras de `C:\`, `D:\` e `E:\` ficarão verdes imediatamente.

---

### 3.6. Painel `Rede`
Exibe o tráfego global de todas as interfaces de rede ativas (Ethernet + Wi-Fi):
- **▼ Download (Verde `ok`):** Taxa atual de recebimento (`B/s`, `KB/s`, `MB/s`), total acumulado recebido desde o boot do Windows e sparkline da velocidade de download.
- **▲ Upload (Ciano `accent`):** Taxa atual de envio, total acumulado enviado e sparkline da velocidade de upload.

---

### 3.7. Painel `Top Processos`
Lista os processos individuais (por `PID`) que mais consomem recursos no sistema:
- **Título `Top Processos (2s)`:** Mostra a cadência de varredura de processos (`refresh_rate_sec * process_every_n_ticks`).
- **Colunas:**
  - `PID`: Identificador único do processo no Windows.
  - `Processo`: Nome do executável.
  - `CPU%`: Uso de CPU **normalizado pelo total de núcleos lógicos** (`0%` a `100%`, idêntico ao Gerenciador de Tarefas do Windows).
  - `RAM`: Memória física ativa (*Working Set / RSS*) alocada pelo processo.
  - `MEM%`: Percentual da RAM total da máquina usado por aquele processo.
  - `DISCO`: Taxa instantânea de I/O em disco (Leitura + Escrita em `B/s`, `KB/s`, `MB/s`) daquele processo.
- **Ordenação Dinâmica (Tecla `s`):** A coluna que possui a seta **`▼`** (`CPU% ▼`, `RAM ▼` ou `DISCO ▼`) indica o critério atual de ordenação. Pressione **`s`** a qualquer momento para ciclar instantaneamente entre os maiores consumidores de CPU, Memória ou Disco.

---

### 3.8. Painel `Watchlist (Soma por App)`
Diferente do *Top Processos* (que mostra cada `PID` separado), a **Watchlist** monitora uma lista fixa de aplicações críticas definidas por você no `config.toml` e **soma todas as instâncias abertas** de cada uma:
- **`Aplicação`:** Nome do executável monitorado (ex.: `sqlservr.exe`, `dockerd.exe`, `python.exe`, `code.exe`).
- **`Inst.` (`[N]`):** Quantidade de processos/instâncias daquele executável rodando simultaneamente (ex.: `code.exe [29]` significa 29 processos do VS Code abertos).
- **`Σ CPU%`:** Soma total de CPU de todas as instâncias daquela aplicação.
- **`Σ RAM`:** Soma da memória RAM de todas as instâncias daquela aplicação.
- **`Σ DISCO`:** Soma da taxa de leitura + escrita em disco (`B/s`, `KB/s`, `MB/s`) de todas as instâncias daquela aplicação.
- **`Status`:**
  - 🟢 **`ATIVO`**: Pelo menos 1 instância está em execução no momento.
  - ⚪ **`INATIVO`** (linha inteira em cinza discreto): Nenhuma instância daquele executável está aberta no momento (`[0]`).
