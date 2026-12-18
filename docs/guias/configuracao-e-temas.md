# ⚙️ Guia de Customização, Paletas e `config.toml`

O `wintop` foi desenhado para ser 100% customizável sem tocar no código-fonte. Todas as preferências ficam no arquivo [`config.toml`](../../config.toml) na raiz do projeto.

> [!TIP]
> **Hot-Reload (`[r]`):** Você pode editar e salvar o `config.toml` enquanto o `wintop` está aberto e pressionar a tecla **`r`** no Windows Terminal. As novas cores, limiares, painéis e alvos da Watchlist são aplicados instantaneamente!

---

## 1. Seção `[general]` — Cadência e Comportamento

```toml
[general]
refresh_rate_sec = 1.0
history_size = 45
process_every_n_ticks = 2
top_processes_count = 20
sort_by = "cpu"
show_empty_gpu = false
cpu_temp_file = ""
auto_start_msi_afterburner = false
disk_detailed = false
```

| Chave | Tipo | Padrão | Limites Aceitos | Descrição |
| :--- | :---: | :---: | :---: | :--- |
| `refresh_rate_sec` | `float` | `1.0` | `0.25` a `30.0` | Intervalo base (em segundos) para atualizar CPU, RAM, I/O de Disco, Rede e GPU. |
| `history_size` | `int` | `45` | `10` a `240` | Quantidade de pontos históricos armazenados nos sparklines (`▁▂▃▄▅▆▇█`). |
| `process_every_n_ticks` | `int` | `2` | `1` a `20` | Define a cada quantos ciclos de `refresh_rate_sec` a tabela completa de processos será varrida (`2` = a cada 2 segundos). Essencial para manter o uso de CPU `< 0,5%`. |
| `top_processes_count` | `int` | `20` | `3` a `50` | Quantidade máxima de linhas listadas no painel **Top Processos**. |
| `sort_by` | `str` | `"cpu"` | `"cpu"`, `"memory"` ou `"disk"` | Ordenação inicial do painel Top Processos (pode ser alternada ao vivo com a tecla `s`). |
| `show_empty_gpu` | `bool` | `false` | `true` / `false` | Se `false`, oculta automaticamente o painel de GPU quando não há GPU NVIDIA disponível, redistribuindo o espaço para CPU e Memória. |
| `cpu_temp_file` | `str` | `""` | Caminho de arquivo | Caminho opcional para arquivo `.sensor`/`.txt` contendo a temperatura da CPU em °C. |
| `auto_start_msi_afterburner` | `bool` | `false` | `true` / `false` | Se `true`, inicia automaticamente o MSI Afterburner minimizado (`/m`) caso esteja fechado ao abrir o `wintop`. |
| `disk_detailed` | `bool` | `false` | `true` / `false` | Se `true`, inicia o painel **Discos & I/O** no modo detalhado (alternável ao vivo com `d`). |

---

## 2. Seção `[panels]` — Layout Dinâmico Adaptativo

Você pode ligar (`true`) ou desligar (`false`) qualquer um dos 7 painéis:

```toml
[panels]
cpu = true
memory = true
disks = true
network = true
gpu = true
top_processes = true
watchlist = true
```

### Como a Grade se Adapta Automaticamente
O layout é organizado em 3 faixas horizontais:
1. **Faixa Superior:** `cpu`, `memory`, `gpu`
2. **Faixa Intermediária:** `disks`, `network`
3. **Faixa Inferior:** `top_processes`, `watchlist`

- Se você desativar um painel lateral (ex.: `watchlist = false`), o painel vizinho (`top_processes`) se expande para ocupar 100% da largura daquela faixa.
- Se você desativar todos os painéis de uma faixa (ex.: `disks = false` e `network = false`), a faixa inteira desaparece e as faixas restantes ganham mais altura vertical.

---

## 3. Seção `[theme]` — Temas Predefinidos (`[t]`), Estilos de Barra (`[b]`) e Limiares

Você pode alternar temas e estilos de barra **em tempo real** enquanto usa o monitor:
- Pressione **`t`** para alternar entre os **9 Temas Integrados** (`default` → `btop_line` → `cyberpunk` → `nord` → `dracula` → `matrix` → `ubuntu` → `tokyo_night` → `solarized`).
- Pressione **`b`** para alternar apenas o **Estilo de Barra** (`block` `█░` → `line` `━─` → `square` `■·` → `braille` `⣿·` → `shaded` `▓░` → `pipe` `┃·` → `dot` `●○`).

```toml
[theme]
preset = "default"
bar_style = "block"
ok = "bright_green"
warn = "#f59e0b"
crit = "bright_red"
accent = "bright_cyan"
border = "cyan"
muted = "grey50"

warn_threshold = 75.0
crit_threshold = 90.0
```

### Catálogo de Estilos de Barra (`bar_style`)
| Nome | Visual (`60%`) | Caracteres | Estilo |
| :--- | :--- | :---: | :--- |
| `"block"` | `██████░░░░` | `█` / `░` | Bloco cheio clássico |
| `"line"` | `━━━━━━────` | `━` / `─` | Linha horizontal fina (separa barras empilhadas) |
| `"square"` | `■■■■■■····` | `■` / `·` | Quadrados modulares |
| `"braille"` | `⣿⣿⣿⣿⣿⣿····` | `⣿` / `·` | Matriz Braille densa estilo `btop` |
| `"shaded"` | `▓▓▓▓▓▓░░░░` | `▓` / `░` | Bloco texturizado suave |
| `"pipe"` | `┃┃┃┃┃┃····` | `┃` / `·` | Barras verticais estilo `htop` |
| `"dot"` | `●●●●●●○○○○` | `●` / `○` | Círculos/pílulas inspirados no GNOME / Ubuntu Yaru |

### Formatos de Cor Suportados
O `wintop` aceita qualquer especificação de cor do **Rich** compatível com o Windows Terminal:
- **Cores Hexadecimais TrueColor (Recomendado para fidelidade exata):** Ex.: `"#22c55e"`, `"#f59e0b"`, `"#ef4444"`, `"#38bdf8"`.
- **Nomes Padrão ANSI / Xterm:** Ex.: `"bright_green"`, `"gold1"`, `"dark_orange"`, `"deep_sky_blue1"`, `"grey50"`.

### Exemplos de Paletas Prontas para `config.toml`

#### Paleta Cyberpunk / Neon
```toml
[theme]
ok = "#00ff9f"
warn = "#fcee09"
crit = "#ff0055"
accent = "#00f0ff"
border = "#7928ca"
muted = "grey46"
warn_threshold = 75.0
crit_threshold = 90.0
```

#### Paleta Sobria / Nord
```toml
[theme]
ok = "#a3be8c"
warn = "#ebcb8b"
crit = "#bf616a"
accent = "#88c0d0"
border = "#5e81ac"
muted = "#4c566a"
warn_threshold = 80.0
crit_threshold = 92.0
```

#### Paleta Ubuntu (Orange & Aubergine)
```toml
[theme]
preset = "ubuntu"
bar_style = "dot"
ok = "#38b44a"
warn = "#f99b11"
crit = "#ef2929"
accent = "#e95420"
border = "#924d8b"
muted = "#8c7f89"
warn_threshold = 75.0
crit_threshold = 90.0
```

---

## 4. Seção `[watchlist]` — Monitoramento Agregado por Aplicativo

```toml
[watchlist]
targets = [
    "sqlservr.exe",
    "dockerd.exe",
    "python.exe",
    "code.exe",
    "wt.exe",
]
```

- **Case-Insensitive:** `"SQLSERVR.EXE"`, `"sqlservr.exe"` ou `"sqlservr"` funcionam da mesma forma.
- **Suporte a Serviços do Windows sem Admin:** Mesmo que você execute o Windows Terminal com usuário padrão (sem *Executar como Administrador*), o `wintop` consulta o *Service Control Manager (SCM)* do Windows para localizar serviços que correspondam à sua `watchlist` (como SQL Server `sqlservr.exe`, PostgreSQL `postgres.exe` ou Docker `dockerd.exe`) e coleta o uso de CPU e RAM deles.
