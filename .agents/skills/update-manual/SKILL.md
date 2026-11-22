---
name: update-manual
description: Cria, mantém e sincroniza o manual completo de uso (docs/MANUAL.md) e os guias em /docs sempre que novas ações, atalhos de teclado, temas, estilos de barra, painéis, métricas ou opções do config.toml forem adicionados ou alterados no wintop.
---

# Skill: Atualização Contínua do Manual (`update-manual`)

Esta skill garante que o **[Manual Completo de Uso e Operação (`docs/MANUAL.md`)](../../../docs/MANUAL.md)** e os documentos complementares em `/docs` estejam **100% sincronizados** com o código-fonte do `wintop`.

## Quando Ativar Esta Skill

Ative e execute o fluxo desta skill **obrigatoriamente** sempre que qualquer uma das seguintes alterações ocorrer no repositório:
1. **Novos Atalhos de Teclado / Ações Interativas** em `main.py` ou `ui.py` (ex.: novas teclas além de `q`, `r`, `s`, `t`, `b`).
2. **Novos Temas ou Estilos de Barra** adicionados aos dicionários `THEME_PRESETS` ou `BAR_STYLES` em `config.py`.
3. **Novas Métricas ou Painéis Visuais** adicionados em `collectors.py` e `ui.py` (ex.: novos contadores de hardware, sensores térmicos, motores de GPU, colunas na tabela de processos).
4. **Novas Chaves no `config.toml`** (seções `[general]`, `[panels]`, `[theme]`, `[watchlist]`).
5. **Solicitação Direta do Usuário** para criar, revisar ou atualizar o manual ou a documentação em `/docs`.

---

## Fluxo Passo a Passo de Atualização

### Passo 1: Inspecionar a Fonte da Verdade no Código
Antes de editar o manual, verifique os arquivos-fonte para extrair os valores exatos:
- **`config.py`**:
  - Catálogo `THEME_PRESETS` (nomes dos temas e paletas `ok`, `warn`, `crit`, `accent`, `title`, `border`, `muted`, `bar_style`).
  - Catálogo `BAR_STYLES` (nomes dos estilos e tuplas `(bar_fill, bar_empty)`).
  - Dataclasses `AppConfig`, `PanelsConfig`, `ThemeConfig` (chaves suportadas no `config.toml` e seus valores padrão).
- **`main.py`**:
  - Loop interativo (`msvcrt.kbhit()` / `msvcrt.getwch()`) para listar todas as teclas de ação em tempo real.
- **`ui.py`**:
  - Cabeçalho (`_build_header`) e métodos `_build_*_panel` para confirmar os rótulos exatos exibidos na TUI.

### Passo 2: Atualizar `docs/MANUAL.md`
Edite [`docs/MANUAL.md`](../../../docs/MANUAL.md) mantendo a estrutura padronizada:
1. **Índice Navegável** no topo.
2. **Seção 1 (Instalação e Execução)**: Comandos `uv run wintop`, flags de CLI (`--config`, `--interval`, `--top`).
3. **Seção 2 (Ações Interativas e Atalhos de Teclado)**: Tabela resumida + subseção detalhada para cada tecla (`[t]`, `[b]`, `[s]`, `[r]`, `[q]`, etc.).
4. **Seção 3 (Catálogo de Temas e Estilos de Barra)**: Tabelas completas com todos os presets de `THEME_PRESETS` e todos os estilos de `BAR_STYLES`.
5. **Seção 4 (Guia Visual de Cada Painel)**: Explicação detalhada dos painéis (`Cabeçalho`, `CPU`, `Memória`, `Discos & I/O`, `Rede`, `GPU NVIDIA` com motores `3D`/`Copy`/`V.Dec`/`V.Enc`/`Bus`/`VRAM`, `Top Processos` e `Watchlist`).
6. **Seção 5 (Legenda Semântica de Cores e Gráficos)**: Significado de `ok`, `warn`, `crit`, `accent`, barras e sparklines `▁▂▃▄▅▆▇█`.
7. **Seção 6 (Referência Completa do `config.toml`)**: Tabela com chave, tipo, padrão e descrição de todas as opções.
8. **Seção 7 (Troubleshooting / FAQ)**: Solução de dúvidas comuns (temperatura `🌡 N/D`, processos protegidos, orçamento de recursos).

### Passo 3: Sincronizar Documentos Correlatos (se aplicável)
- Se um novo tema ou estilo de barra foi criado, atualize também [`docs/guias/configuracao-e-temas.md`](../../../docs/guias/configuracao-e-temas.md).
- Se um novo comando principal ou tecla de atalho foi criado, atualize a tabela de atalhos no [`README.md`](../../../README.md) da raiz.

### Passo 4: Executar o Script de Validação Automática
Execute o script de verificação incluído nesta skill para garantir que nenhum tema, estilo de barra, chave de configuração ou atalho ficou faltando no manual:

```powershell
uv run .agents/skills/update-manual/scripts/check_manual_sync.py
```

O script deve retornar `STATUS: OK (100% sincronizado)` com código de saída `0`.

### Passo 5: Registrar no Changelog da Memória Persistente
Registre a atualização no topo de [`.agents/memory/CHANGELOG.md`](../../memory/CHANGELOG.md) conforme o protocolo de memória do projeto.
