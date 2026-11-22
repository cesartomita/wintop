# ADR-0007: TUI Passiva sem Threads, Temas TrueColor e Configuração TOML

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Uma interface em terminal estilo `btop` precisa ser responsiva ao teclado e ao redimensionamento de janela no Windows Terminal, oferecer personalização visual rica e recarregar configurações em execução — mas sem violar o orçamento de `< 0,50%` de CPU:
- Por padrão, `rich.live.Live(..., auto_refresh=True)` cria uma **thread interna** que redesenha toda a árvore de `Layout` 4 vezes por segundo (`250 ms`), consumindo CPU contínua mesmo quando nenhum dado mudou.
- Threads dedicadas de captura de teclado (`input()` ou libs como `keyboard`/`pynput`) introduzem sincronização complexa, hooks globais invasivos ou consumo adicional de memória.
- No Windows Terminal usando o esquema padrão *Campbell*, cores ANSI como `bright_yellow` são renderizadas como um creme pálido (`#F9F1A5`), prejudicando o contraste de alertas visuais.

---

## 2. Decisão

1. **Loop Passivo de Renderização (`Live(auto_refresh=False)`):**
   - `main.py` utiliza `with Live(console=console, screen=True, auto_refresh=False, transient=True):`, desativando totalmente a thread de refresh do Rich e garantindo restauração limpa da tela do terminal ao sair (inclusive sob `KeyboardInterrupt`).
   - `live.update(renderer.render(snapshot), refresh=True)` é chamado explicitamente apenas 1 vez por ciclo de coleta (ou imediatamente após ação de teclado/resize).
2. **Polling Fatiado em 80 ms com `msvcrt.kbhit()`:**
   - O intervalo `refresh_rate_sec` entre ciclos é aguardado em fatias de `time.sleep(min(0.08, remaining))`.
   - Em cada fatia, verifica apenas `msvcrt.kbhit()` (zero threads extras, `0,00%` CPU durante a espera) tratando `[q]` (sair), `[r]` (hot-reload), `[s]` (ciclar ordenação `CPU%` → `RAM` → `DISCO`), `[t]` (ciclar tema) e `[b]` (ciclar barra), além de detectar mudança imediata em `console.size` para reflow instantâneo em `< 80 ms`.
3. **Configuração via `tomllib` Nativo e Sessão Efêmera:**
   - `config.py` usa exclusivamente `tomllib` da biblioteca padrão do Python 3.12+ com sanitização defensiva (`_as_bool`, `_as_int`, `_as_float`, `_as_str`) e fallback automático em caso de `OSError` ou `TOMLDecodeError`.
   - Alternâncias ao vivo pelas teclas **`t`**, **`b`** e **`s`** aplicam-se à sessão corrente sem reescrever o `config.toml` em disco (preservando os comentários do usuário no arquivo). Alterações permanentes são feitas no `config.toml` e aplicadas via **`r`**.
4. **Paletas TrueColor e Estilos de Barra Modulares:**
   - Catálogo `THEME_PRESETS` com 7 temas (`default`, `btop_line`, `cyberpunk`, `nord`, `dracula`, `matrix`, `ubuntu`) usando códigos Hex TrueColor onde necessário (como `#f59e0b` para alerta âmbar real em vez de `bright_yellow` e `#e95420`/`#924d8b` no tema `ubuntu`).
   - Catálogo `BAR_STYLES` com 6 formatos (`block` `█░`, `line` `━─`, `square` `■·`, `braille` `⣿·`, `shaded` `▓░`, `pipe` `┃·`).

---

## 3. Alternativas Consideradas

- **`Live(auto_refresh=True)` padrão do Rich:** Descartado porque desperdiça ~4 renders/s desnecessários em tela estática.
- **Usar `textual` ou `curses` (`windows-curses`):** Descartado por adicionar dependência extra, aumentar consumo de RAM ou limitar suporte TrueColor/Unicode.
- **Persistir alterações de `[t]`/`[b]`/`[s]` diretamente no `config.toml`:** Descartado porque `tomllib` é somente-leitura e regravar TOML via serializer simples destruiria os comentários explicativos do usuário.

---

## 4. Consequências

### Positivas
- Zero threads em background e uso praticamente zero de CPU durante o repouso entre coletas.
- Resposta visual imediata (`< 80 ms`) para troca de temas, barras, ordenação e divisão de painéis no Windows Terminal.
- Nítida distinção semântica entre estados `ok`, `warn`, `crit` e `accent`.

### Negativas / Trade-offs
- Atalhos interativos funcionam apenas quando a janela do Windows Terminal está com foco (comportamento esperado e seguro, sem hooks globais de teclado).
- Preferências trocadas em tempo real (`t`, `b`, `s`) retornam ao valor do `config.toml` ao reiniciar ou pressionar `r`.

---

## 5. Referências e Pontos no Código

- Loop `Live(auto_refresh=False)` e `_poll_key()`: [`main.py`](../../main.py)
- Renderizador adaptativo `DashboardRenderer`: [`ui.py`](../../ui.py)
- Catálogos `THEME_PRESETS`, `BAR_STYLES` e parser `load_config`: [`config.py`](../../config.py), [`config.toml`](../../config.toml)
