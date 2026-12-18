# Histórico de Mudanças e Memória do Projeto (`CHANGELOG.md`)

Este arquivo registra cronologicamente (do mais recente para o mais antigo) todas as evoluções arquiteturais, otimizações de performance e alterações funcionais do **`wintop`**, servindo como trilha de auditoria e guia de reversão (*Rollback*) para desenvolvedores e agentes de IA.

---

## [2026-12-06] — v0.8.0: Telemetria de Atividade/Latência de Discos (`pdh.dll`) e Modo Detalhado `[d]`
- **Contexto / Motivação**: Exibir porcentagem de atividade do disco (`Ativ.%`, equivalente ao Gerenciador de Tarefas do Windows), além de leitura, gravação e tempo médio de resposta (`ms`) por unidade sem aumentar a poluição visual no modo padrão.
- **Solução Aplicada**:
  1. Adicionado `_WindowsDiskPerfReader` em `collectors.py` consultando `\LogicalDisk(*)` via `pdh.dll` (`% Idle Time`, `Avg. Disk sec/Transfer`, `Disk Read Bytes/sec`, `Disk Write Bytes/sec`) em ~`0,38 ms`/ciclo com buffer reutilizável e fechamento em `SystemCollector.close()`.
  2. Adicionados `disk_detailed = false` em `config.toml`/`config.py` e atalho ao vivo **`[d]`** em `main.py`/`ui.py` alternando entre Compacto (5 discos, `FS` + `Ativ.%`, `3:2`) e Detalhado (8 discos, `Ativ.%`, `Leitura`, `Gravação`, `Resp. ms`, `7:3` na faixa e `row_mid ratio=3`).
  3. Cobertura completa via `unittest` (`tests/test_config.py`, `tests/test_collectors.py`, `tests/test_ui.py`) e sincronização de `docs/MANUAL.md`, `docs/guias/configuracao-e-temas.md`, `README.md`, `check_manual_sync.py` e `changelog/specs/002-disco-detalhado-pdh.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`, `config.py`, `config.toml`, `ui.py`, `main.py`, `tests/test_config.py`, `tests/test_collectors.py`, `tests/test_ui.py`, `docs/MANUAL.md`, `docs/guias/configuracao-e-temas.md`, `README.md`, `.agents/skills/update-manual/scripts/check_manual_sync.py`
  - `[NEW]` `changelog/specs/002-disco-detalhado-pdh.md`
- **Impacto de Recursos**: Mantido dentro do orçamento (`< 40,0 MB RAM` e `< 0,50% CPU`, validado via `check_guardrails.py --bench`).
- **Notas de Reversão (*Rollback*)**: Remover `_WindowsDiskPerfReader` e os novos campos opcionais de `DiskPartitionSnapshot`/`DiskSnapshot` em `collectors.py`, `disk_detailed` em `config.py`/`config.toml`, o atalho `d` em `main.py`, a ramificação detalhada em `ui.py`, e restaurar `docs/MANUAL.md`/`check_manual_sync.py`.

---

## [2026-11-29] — v0.7.4: Galeria de Mídia Sanitizada (`docs/assets/`) e Gerador Reprodutível
- **Contexto / Motivação**: Exibir screenshots e GIF animado do `wintop` no `README.md` com dados 100% mascarados, moldura autêntica do Windows Terminal (Windows 11) e script portátil para regerar facilmente caso o layout da TUI mude.
- **Solução Aplicada**:
  1. Gerados `docs/assets/wintop-demo.gif` (`941.5 KB`) e 4 screenshots PNG (`default`, `ubuntu`, `tokyo_night`, `cyberpunk`) em `218×45` colunas (`2677×1151 px`) com fonte `Cascadia Mono` e moldura Windows 11 Terminal, incorporados no `README.md`.
  2. Salvo o gerador portátil em `.agents/skills/update-manual/scripts/generate_assets.py` e documentado o contexto/parâmetros em `update-manual/SKILL.md`, `.agents/memory/CONTEXT.md` e `changelog/CONTEXTO_APRENDIZADO.md`.
- **Arquivos Modificados**:
  - `[NEW]` `docs/assets/*`, `.agents/skills/update-manual/scripts/generate_assets.py`
  - `[MODIFY]` `README.md`, `.agents/skills/update-manual/SKILL.md`, `.agents/memory/CONTEXT.md`
- **Impacto de Recursos**: Neutro no runtime do `wintop` (apenas documentação, mídia e script auxiliar sob demanda).
- **Notas de Reversão (*Rollback*)**: Remover `docs/assets/`, `.agents/skills/update-manual/scripts/generate_assets.py` e reverter as seções adicionadas em `README.md`, `SKILL.md` e `CONTEXT.md`.

---

## [2026-11-28] — v0.7.3: Estrutura SDD + TDD e Remoção de Emoticon Térmico
- **Contexto / Motivação**: Estruturar o repositório para desenvolvimento orientado por IA com **SDD** e **TDD** (mantendo a arquitetura enxuta dos 4 módulos na raiz, sem DDD/`domain/`), criando o diário local `changelog/` (ignorado pelo `.gitignore`), as skills do fluxo (`sdd-feature-builder`, `tdd-domain-workflow`, `project-changelog`), guardrails numerados `G-01`..`G-09` em `AGENTS.md`, além da remoção do emoticon `🌡` na exibição da temperatura da CPU.
- **Solução Aplicada**:
  1. Criada a estrutura local `changelog/` (`README.md`, `CHANGELOG.md`, `CONTEXTO_APRENDIZADO.md`, `specs/README.md`, `specs/001-baseline.md`), com `/changelog/` adicionado ao `.gitignore`.
  2. Criadas as skills `.agents/skills/sdd-feature-builder/` (com `sdd-template.md` e `subagent-prompts.md`), `tdd-domain-workflow/` e `project-changelog/`, e atualizado `AGENTS.md` com mapa arquitetural e guardrails `G-01`..`G-09`.
  3. Removido o emoticon `🌡 ` da renderização da temperatura da CPU em `ui.py` e `main.py` (coberto em `tests/test_ui.py`).
- **Arquivos Modificados**:
  - `[NEW]` `changelog/*`, `.agents/skills/sdd-feature-builder/*`, `.agents/skills/tdd-domain-workflow/*`, `.agents/skills/project-changelog/*`
  - `[MODIFY]` `AGENTS.md`, `.gitignore`, `ui.py`, `main.py`, `tests/test_ui.py`
- **Impacto de Recursos**: Neutro no loop da TUI (`< 40,0 MB RAM` e `< 0,50% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover `changelog/`, as 3 novas skills em `.agents/skills/`, restaurar `🌡` em `ui.py`/`main.py`/`tests/test_ui.py` e reverter `AGENTS.md`/`.gitignore`.

---

## [2026-11-28] — v0.7.2: Suíte de Testes Automatizados (`tests/`) com `unittest`
- **Contexto / Motivação**: Garantir verificação automatizada de comportamento (além da auditoria AST e do benchmark) usando apenas a stdlib `unittest` do Python 3.12+, sem adicionar dependências externas ao projeto.
- **Solução Aplicada**:
  1. Criados `tests/test_config.py`, `tests/test_collectors.py` e `tests/test_ui.py` cobrindo validação/clamping TOML, catálogos de temas/barras, parsers binários de temperatura (`Core Temp`, `HWiNFO64`, `MSI Afterburner MAHM`, `AIDA64` e `.sensor`), ordenação Top-K, formatação/renderização Rich e ciclo único somente-leitura do `SystemCollector`.
  2. Documentado o comando `uv run python -m unittest discover -s tests -v` em `AGENTS.md` e incluído no roteiro de `.agents/agents/revisor-pre-commit.md`.
- **Arquivos Modificados**:
  - `[NEW]` `tests/test_config.py`, `tests/test_collectors.py`, `tests/test_ui.py`
  - `[MODIFY]` `AGENTS.md`, `.agents/agents/revisor-pre-commit.md`
- **Impacto de Recursos**: Neutro (arquivos de teste em `tests/` não são importados pelo `wintop` em runtime; validado abaixo de `< 40,0 MB RAM` e `< 0,50% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover a pasta `tests/` e as linhas de comando de teste em `AGENTS.md` e `.agents/agents/revisor-pre-commit.md`.

---

## [2026-11-28] — v0.7.1: Subagente `revisor-pre-commit` e Delegação de Pesquisa ao `research`
- **Contexto / Motivação**: Obter uma segunda opinião isolada (contexto próprio, somente leitura) antes de cada commit e evitar que investigações volumosas (ex.: engenharia reversa do `MSIAfterburner.exe` para descobrir `/m` vs `/s`) encham o contexto da conversa principal.
- **Solução Aplicada**:
  1. Criado o subagente `.agents/agents/revisor-pre-commit.md`, que lê o `git diff`, roda `check_guardrails.py --bench` e `check_manual_sync.py` e audita 10 regras do `AGENTS.md` não cobertas pelos scripts, devolvendo veredito e achados por arquivo/linha.
  2. Documentada em `AGENTS.md` e `.agents/rules/memory-protocol.md` a delegação ao `revisor-pre-commit` e ao subagente embutido `research`.
- **Arquivos Modificados**:
  - `[NEW]` `.agents/agents/revisor-pre-commit.md`
  - `[MODIFY]` `AGENTS.md`, `.agents/rules/memory-protocol.md`
- **Impacto de Recursos**: Neutro (apenas governança de agentes; nenhum módulo executado pelo `wintop` foi alterado).
- **Notas de Reversão (*Rollback*)**: Remover `.agents/agents/` e os bullets/itens correspondentes em `AGENTS.md` e `.agents/rules/memory-protocol.md`.

---

## [2026-11-28] — v0.7.0: Estilo de Barra `dot` (`●○`) para Ubuntu e Novos Temas `tokyo_night` e `solarized`
- **Contexto / Motivação**: Dar ao tema `ubuntu` um estilo de barra exclusivo inspirado nos indicadores circulares GNOME/Yaru (`dot`: `●○`) e expandir o catálogo de temas integrados com `tokyo_night` e `solarized`.
- **Solução Aplicada**:
  1. Adicionado `"dot": ("●", "○")` a `BAR_STYLES` em `config.py` (total de 7 estilos de barra) e atribuído como `bar_style` padrão do preset `ubuntu`.
  2. Adicionados os presets `"tokyo_night"` (`bar_style = "line"`) e `"solarized"` (`bar_style = "shaded"`) a `THEME_PRESETS` em `config.py` (total de 9 temas).
  3. Atualizados comentários em `config.toml` e documentação em `docs/MANUAL.md`, `docs/guias/configuracao-e-temas.md` e `README.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `config.py`, `config.toml`, `docs/MANUAL.md`, `docs/guias/configuracao-e-temas.md`, `README.md`
- **Impacto de Recursos**: Neutro (apenas entradas estáticas de dicionário e documentação; validado abaixo de `< 40,0 MB RAM` e `< 0,50% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover `"dot"` de `BAR_STYLES`, restaurar `"bar_style": "block"` no preset `"ubuntu"`, remover `"tokyo_night"` e `"solarized"` de `THEME_PRESETS` em `config.py` e reverter as tabelas na documentação.

---

## [2026-11-28] — v0.6.9: Flag `--msi-afterburner`, `auto_start_msi_afterburner` e Atualização da Watchlist
- **Contexto / Motivação**: Permitir iniciar o MSI Afterburner minimizado na bandeja (`/m`) automaticamente ao abrir o `wintop` (sob demanda via CLI `--msi-afterburner` ou via `config.toml`), ajustar o padrão `top_processes_count = 20` e atualizar os alvos da `[watchlist]` para processos reais ativos no Windows (SQL Server + PolyBase, Docker Desktop + `com.docker.backend.exe`, `vmmemWSL` + `vmmem`, `Evernote.exe`, `python.exe`, `chrome.exe`, `code.exe`, `wt.exe`).
- **Solução Aplicada**:
  1. Adicionada `ensure_msi_afterburner_running()` em `collectors.py` usando Win32 `ShellExecuteW` (`shell32.dll` nativo via `ctypes`, zero `subprocess`) para abrir `MSIAfterburner.exe /m` (minimizado na bandeja, mantendo o processo ativo mesmo com `StartWithWindows=0`) e aguardar em duas etapas (UAC até 12s + `MAHMSharedMemory` até 6s).
  2. Adicionado `--msi-afterburner` em `main.py` e `auto_start_msi_afterburner = false` (padrão `false`) em `config.py` / `config.toml`.
  3. Atualizada a lista `[watchlist].targets` em `config.toml` e sincronizado `docs/MANUAL.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `config.toml`, `config.py`, `collectors.py`, `main.py`, `docs/MANUAL.md`
- **Impacto de Recursos**: Neutro no loop da TUI (`< 40,0 MB RAM` e `< 0,50% CPU`; só executa na inicialização quando habilitado).
- **Notas de Reversão (*Rollback*)**: Remover `ensure_msi_afterburner_running` de `collectors.py`, `--msi-afterburner` de `main.py`, `auto_start_msi_afterburner` de `config.py`/`config.toml` e restaurar a seção correspondente em `docs/MANUAL.md`.

---

## [2026-11-22] — v0.6.8: Renomeação do Projeto e CLI para `wintop`
- **Contexto / Motivação**: Simplificar e padronizar a identidade do projeto e o comando de terminal do nome hifenizado anterior para `wintop`, seguindo a ergonomia tradicional da família `*top` (`htop`, `btop`, `nvtop`).
- **Arquivos Modificados**:
  - Empacotamento e configuração: `pyproject.toml`, `uv.lock`, `config.toml`
  - Código-fonte: `main.py`, `ui.py`, `collectors.py`
  - Documentação e governança: `README.md`, `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `docs/MANUAL.md`, `docs/guias/*`, `docs/adr/*`, `.agents/*`
- **Impacto de Recursos**: Neutro (validado via `check_guardrails.py --bench` abaixo de `< 40,0 MB RAM` e `< 0,50% CPU`).
- **Notas de Reversão (*Rollback*)**: Restaurar `name` e script em `pyproject.toml` e reverter as substituições de nome nos arquivos modificados.

---

## [2026-11-21] — v0.6.7: Reorganização de `/docs` (`MANUAL.md` Único na Raiz de `docs/` + `docs/guias/`)
- **Contexto / Motivação**: Deixar apenas `docs/MANUAL.md` na raiz da pasta `docs/`, movendo os guias complementares para a subpasta `docs/guias/` junto à pasta `docs/adr/`.
- **Arquivos Movidos / Modificados**:
  - `[MOVE]` `docs/README.md` → `docs/guias/guia-visual-e-cores.md`
  - `[MOVE]` `docs/configuracao-e-temas.md` → `docs/guias/configuracao-e-temas.md`
  - `[MOVE]` `docs/arquitetura-e-performance.md` → `docs/guias/arquitetura-e-performance.md`
  - `[MODIFY]` `docs/MANUAL.md`, `README.md`, `.agents/skills/update-manual/SKILL.md`
- **Impacto de Recursos**: Neutro (apenas organização de documentação).
- **Notas de Reversão (*Rollback*)**: Mover os 3 arquivos de volta para `docs/` (renomeando `guia-visual-e-cores.md` para `README.md`) e restaurar os links anteriores.

---

## [2026-11-21] — v0.6.6: Documentação Oficial de Architecture Decision Records (`docs/adr/`)
- **Contexto / Motivação**: Consolidar todas as decisões arquiteturais, restrições de performance no Windows e regras de negócio do `wintop` (confirmadas via `/grill-me`) em ADRs formais seguindo o padrão Michael Nygard em Português.
- **Regras de Negócio Formalizadas**: Exclusividade para Windows 10/11; monitoramento estritamente somente-leitura para sempre; foco em GPU NVIDIA (`nvml.dll`) com AMD/Intel em *Proposto / Futuro*; proibição permanente de distribuir driver *Ring-0* próprio para CPU.
- **Arquivos Criados / Modificados**:
  - `[NEW]` `docs/adr/README.md` (índice mestre com diagrama Mermaid)
  - `[NEW]` `docs/adr/0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md` .. `0008-governanca-automatizada-quality-gate-e-sincronizacao-de-manual.md`
  - `[MODIFY]` `.agents/memory/CONTEXT.md`, `docs/README.md`, `README.md`
- **Impacto de Recursos**: Neutro (apenas documentação).
- **Notas de Reversão (*Rollback*)**: Remover a pasta `docs/adr/` e restaurar os links anteriores em `CONTEXT.md`, `docs/README.md` e `README.md`.

---

## [2026-11-18] — v0.6.5: Correção Binária dos Leitores de Temperatura da CPU e Flag `--diag-temp`
- **Contexto / Motivação**: Corrigir falhas de layout binário no `_WindowsCpuTempReader` que impediam a leitura da temperatura da CPU mesmo quando MSI Afterburner, HWiNFO64 ou Core Temp estavam abertos, além de adicionar uma flag CLI de diagnóstico (`--diag-temp`) para o usuário identificar imediatamente quando nenhuma fonte Ring-0 está ativa.
- **Correções Aplicadas (`collectors.py`)**:
  1. **MSI Afterburner (`MAHMSharedMemory`):** Corrigida a assinatura em *little-endian* para aceitar `b"MHAM"` (`'MAHM'` em `DWORD`), corrigido o offset de `dwSrcId` (`0x80` = `MONITORING_SOURCE_ID_CPU_TEMPERATURE`) de `1324` para **`1320`** conforme `MAHMSharedMemory.h`, e adicionado fallback para `szLocalizedSrcName` (ex.: `"Temperatura da CPU"`).
  2. **HWiNFO64 (`Global\HWiNFO_SENS_SM2`):** Corrigida a assinatura em *little-endian* para aceitar `b"SiWH"` (`'HWiS'` em `DWORD`) e leitura de `szLabelUser` (`base + 140`) em UTF-8.
  3. **Core Temp:** Adicionada tentativa em `CoreTempMappingObjectEx` (versões modernas) e tratamento de `ucDeltaToTjMax` (`TjMax - val`).
  4. **AIDA64 & Mapeamento Seguro:** Usado `map_size=0` em `MapViewOfFile` para evitar falhas se a seção alocada for menor que 16 KB.
  5. **Diagnóstico (`diagnose_sources` + `--diag-temp` em `main.py`):** Exibe em tabela o estado exato de todas as 6 fontes (incluindo detecção de `ERROR_ACCESS_DENIED` e `PDH_NO_DATA`).
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`, `main.py`, `docs/MANUAL.md`, `README.md`, `.agents/skills/update-manual/scripts/check_manual_sync.py`
- **Impacto de Recursos**: Validado via `check_guardrails.py --bench` dentro de `< 40,0 MB RAM` e `< 0,50% CPU` (zero custo adicional no loop da TUI; `--diag-temp` só executa sob demanda na CLI).
- **Notas de Reversão (*Rollback*)**: Reverter `_WindowsCpuTempReader` em `collectors.py` e remover `--diag-temp` / `_run_temp_diagnostic` em `main.py`.

---

## [2026-11-18] — v0.6.4: Adição do Tema `ubuntu` (Paleta Yaru / Canonical)
- **Contexto / Motivação**: Adicionar um 7º preset de tema integrado inspirado nas cores oficiais do Ubuntu (Canonical / Yaru), disponível tanto via `preset = "ubuntu"` no `config.toml` quanto ao vivo pela tecla **`t`**.
- **Paleta Aplicada (`THEME_PRESETS["ubuntu"]`)**:
  - `ok`: `#38b44a` (Ubuntu Yaru Green)
  - `warn`: `#f99b11` (Canonical Amber)
  - `crit`: `#ef2929` (Ubuntu Terminal Red)
  - `accent`: `#e95420` (Ubuntu Orange oficial)
  - `border`: `#924d8b` (Ubuntu Light Aubergine)
  - `muted`: `#8c7f89` (Ubuntu Warm Grey discreto)
  - `bar_style`: `block` (`█░`)
- **Arquivos Modificados**:
  - `[MODIFY]` `config.py`, `config.toml`, `docs/MANUAL.md`, `docs/configuracao-e-temas.md`, `README.md`
- **Impacto de Recursos**:
  - **RAM (RSS)**: `19,23 MB` média (`19,55 MB` pico) — abaixo de `< 40,0 MB`.
  - **CPU (Idle @ 1.0s)**: `0,325%` média (`0,475%` pico) — abaixo de `< 0,50%`.
  - **Manual (`check_manual_sync.py`)**: `STATUS: OK` (7 temas verificados).
- **Notas de Reversão (*Rollback*)**: Remover a entrada `"ubuntu"` de `THEME_PRESETS` em `config.py` e reverter as referências correspondentes na documentação.

---

## [2026-11-15] — v0.6.3: Criação do `.gitignore`
- **Contexto / Motivação**: Garantir higiene do repositório antes do versionamento/publicação pública, ignorando `.venv/`, `__pycache__/`, `wintop.egg-info/`, arquivos `.sensor` locais, `.env` e artefatos de IDE/Windows.
- **Arquivos Modificados**:
  - `[NEW]` `.gitignore`
- **Validação**: `audit_repo.py` confirmou `Existe: sim` e `Entradas ausentes: nenhuma`.
- **Impacto de Recursos**: Neutro.
- **Notas de Reversão (*Rollback*)**: Remover `.gitignore`.

---

## [2026-11-15] — v0.6.2: Skill Local de Quality Gate de Performance e Guardrails (`performance-guardrails`)
- **Contexto / Motivação**: Criar um *Quality Gate* automatizado dentro do projeto (`.agents/skills/performance-guardrails/`) para auditar cada alteração nos 4 pilares críticos: (1) Orçamento de CPU e Polling, (2) Gestão e Vazamento de Memória, (3) Guardrails de Resiliência e Fallbacks, e (4) Segurança e Limites Operacionais.
- **Solução Aplicada**:
  1. Criada a skill `.agents/skills/performance-guardrails/SKILL.md` com critérios objetivos para os 4 pilares e protocolo de execução.
  2. Criado o auditor automatizado `scripts/check_guardrails.py` baseado em análise AST (`ast` stdlib) + varredura de segurança + modo `--bench` para validar o orçamento em runtime (`< 40,0 MB RAM` e `< 0,50% CPU`).
  3. Vinculada a execução do Quality Gate em `AGENTS.md` e `.agents/rules/memory-protocol.md`.
- **Arquivos Modificados**:
  - `[NEW]` `.agents/skills/performance-guardrails/SKILL.md`
  - `[NEW]` `.agents/skills/performance-guardrails/scripts/check_guardrails.py`
  - `[MODIFY]` `AGENTS.md`, `.agents/rules/memory-protocol.md`
- **Impacto de Recursos**: Validado via `check_guardrails.py --bench` em **`19,65 MB` RAM média (pico `20,00 MB`)** e **`0,327%` CPU média (pico `0,381%`)** — neutro em runtime (não altera módulos executados pelo `wintop`).
- **Notas de Reversão (*Rollback*)**: Remover a pasta `.agents/skills/performance-guardrails/` e as referências correspondentes em `AGENTS.md` e `.agents/rules/memory-protocol.md`.

---

## [2026-11-15] — v0.6.1: Skill de Preparação para Publicação Open Source (`preparador-open-source`)
- **Contexto / Motivação**: Padronizar a preparação do repositório para publicação pública no GitHub (auditoria de dados sensíveis, licenças, `.gitignore`, `pyproject.toml`, geração de `LICENSE` MIT e `README.md` fiel ao código).
- **Arquivos Modificados**:
  - `[NEW]` `.agents/skills/preparador-open-source/SKILL.md`
  - `[NEW]` `.agents/skills/preparador-open-source/scripts/audit_repo.py` (stdlib apenas; retorna exit 1 se houver achados de severidade ALTA)
  - `[NEW]` `.agents/skills/preparador-open-source/templates/` (`LICENSE-MIT.txt`, `gitignore-python.txt`, `README-template.md`)
- **Primeira auditoria do `wintop`**: 0 dados sensíveis no conteúdo; `.gitignore` ausente; campo `license` ausente no `pyproject.toml`; dependências (`psutil` BSD-3, `rich` MIT, `nvidia-ml-py` BSD-3) compatíveis com MIT.
- **Impacto de Recursos**: Neutro (não altera o runtime do `wintop`).
- **Notas de Reversão (*Rollback*)**: Remover a pasta `.agents/skills/preparador-open-source/`.

---

## [2026-11-15] — v0.6.0: Uso de Disco por Processo (`DISCO` / `Σ DISCO`) e Ordenação por Disco (`[s]`)
- **Contexto / Motivação**: Exibir a taxa instantânea de I/O de disco (Leitura + Escrita em `B/s`, `KB/s`, `MB/s`) para cada processo no painel `Top Processos` (`DISCO`) e na `Watchlist` (`Σ DISCO`), além de permitir ordenar os processos por uso de disco pressionando `s` (`CPU% ▼` → `RAM ▼` → `DISCO ▼`).
- **Solução Aplicada**:
  1. Adicionado `_read_proc_io_bytes_fast(pid)` em `collectors.py` consultando `_psw.cext.proc_io_counters(pid)` (`GetProcessIoCounters` direto em C, sem alocar `namedtuple` e sem acionar `_proc_info()`), calculando a derivada exata por `proc_dt` a partir de `_CachedProc.last_io_bytes`.
  2. Adicionado `resort_snapshot_processes()` em `collectors.py` para reordenar instantaneamente `self._last_proc_entries` em memória (`< 0,1 ms`) ao pressionar `s` em `main.py`.
  3. Adicionadas as colunas `DISCO` (`_build_top_processes_panel`) e `Σ DISCO` (`_build_watchlist_panel` com `collapse_padding=True, pad_edge=False`) em `ui.py`, com coloração semântica via `style_for_disk_rate()`.
  4. Atualizado `docs/MANUAL.md` e validado via `check_manual_sync.py`.
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`, `config.py`, `config.toml`, `ui.py`, `main.py`, `docs/MANUAL.md`, `docs/README.md`, `README.md`
- **Impacto de Recursos**:
  - **RAM (RSS)**: **`15,58 MB` média (`16,55 MB` pico)** — bem abaixo do limite `< 40,0 MB`.
  - **CPU (Idle @ 1.0s)**: **`0,275%` média (`0,381%` pico)** — bem abaixo do limite `< 0,50%`.
- **Notas de Reversão (*Rollback*)**:
  - Para remover a coluna de disco dos processos, remover `disk_bytes_per_sec` de `ProcessEntry`/`WatchlistEntry` em `collectors.py` e remover a coluna `dsk_hdr` / `Σ DISCO` em `ui.py`.

---

## [2026-11-15] — v0.5.1: Manual Completo de Operação (`docs/MANUAL.md`) e Skill de Sincronização (`update-manual`)
- **Contexto / Motivação**:
  1. Consolidar em um único manual de referência (`docs/MANUAL.md`) o guia completo de uso do `wintop` e todas as novas ações e features adicionadas (atalhos interativos `q`, `r`, `s`, `t`, `b`, os 6 temas de cores, os 6 estilos de barra de uso, sub-motores de GPU `3D`/`Copy`/`V.Dec`/`V.Enc`/`Bus`/`VRAM`, leitura universal de temperatura da CPU, legenda de cores dos discos e configuração do `config.toml`).
  2. Criar uma Skill dedicada do Antigravity (`.agents/skills/update-manual/SKILL.md`) acompanhada de script validador automatizado (`check_manual_sync.py`) e regra em `.agents/rules/memory-protocol.md` para garantir que o manual seja sempre atualizado quando novas features ou ações forem criadas.
- **Arquivos Modificados**:
  - `[NEW]` `docs/MANUAL.md`
  - `[NEW]` `.agents/skills/update-manual/SKILL.md`
  - `[NEW]` `.agents/skills/update-manual/scripts/check_manual_sync.py`
  - `[MODIFY]` `README.md`, `docs/README.md`, `AGENTS.md`, `.agents/rules/memory-protocol.md`
- **Impacto de Recursos**: Neutro (`17,87 MB RAM` | `0,298% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover `docs/MANUAL.md` e a pasta `.agents/skills/update-manual/`.

---

## [2026-11-15] — v0.5.0: Sistema de Temas Dinâmicos (`[t]`) e Estilos de Barra (`[b]`) em Tempo Real
- **Contexto / Motivação**: Permitir que o usuário alterne temas de cores completos e diferentes estilos de barra de uso (incluindo o bloco cheio `█░`, a linha fina anterior `━─`, quadrados `■·`, Braille `⣿·`, `▓░` e `┃·`) em tempo real pressionando `t` e `b` durante a execução.
- **Solução Aplicada**:
  1. Adicionados os catálogos `BAR_STYLES` (6 estilos de barra) e `THEME_PRESETS` (6 temas: `default`, `btop_line`, `cyberpunk`, `nord`, `dracula`, `matrix`) em `config.py`, junto aos métodos `cycle_theme()` e `cycle_bar_style()`.
  2. Atualizados `ui.py` (`render_bar` dinâmico e cabeçalho com `[t]Tema` e `[b]Barra`) e `main.py` (tratamento imediato das teclas `t` e `b` com `live.update(..., refresh=True)` instantâneo).
  3. Atualizados `config.toml`, `README.md` e `docs/configuracao-e-temas.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `config.py`, `config.toml`, `ui.py`, `main.py`, `README.md`, `docs/configuracao-e-temas.md`
- **Impacto de Recursos**:
  - **RAM (RSS)**: `17,87 MB` média (`18,62 MB` pico — orçamento `< 40,0 MB`).
  - **CPU (Idle @ 1.0s)**: `0,298%` média (`0,369%` pico — orçamento `< 0,50%`).
- **Notas de Reversão (*Rollback*)**:
  - Para fixar apenas o tema padrão, definir `preset = "default"` e `bar_style = "block"` em `config.toml` ou remover os blocos `if key == "t":` / `if key == "b":` em `main.py`.

---

## [2026-11-15] — v0.4.0: Motores Individuais da GPU (`3D`, `Copy`, `Video Decode`, `Video Encode` e `Bus`)
- **Contexto / Motivação**: Exibir no painel `GPU NVIDIA` as barras individuais de utilização dos motores internos da placa de vídeo (`3D`, `Copy`, `Video Decode` / `V.Dec`, `Video Encode` / `V.Enc` e controladora de barramento `Bus`), idênticas à aba de desempenho de GPU do Gerenciador de Tarefas do Windows.
- **Solução Aplicada**:
  1. Criada a classe `_WindowsGpuEngineReader` em `collectors.py` consultando `\GPU Engine(*)\Utilization Percentage` via `pdh.dll` com buffer `ctypes` estático reutilizável (alocação zero no loop) e combinando com `nvmlDeviceGetDecoderUtilization`, `nvmlDeviceGetEncoderUtilization` e `nvmlDeviceGetUtilizationRates` (`util.memory`) da `nvml.dll`.
  2. Atualizado `_build_gpu_panel` em `ui.py` com lista vertical alinhada (`3D`, `Copy`, `V.Dec`, `V.Enc`, `VRAM`) com barras largas (`width=22`) + indicador `Bus:%` na linha de telemetria.
  3. Atualizada a documentação em `docs/README.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`, `ui.py`, `docs/README.md`
- **Impacto de Recursos**:
  - **RAM (RSS)**: `18,41 MB` média (`18,74 MB` pico — orçamento `< 40,0 MB`).
  - **CPU (Idle @ 1.0s)**: `0,345%` média (`0,369%` pico — orçamento `< 0,50%`).
- **Notas de Reversão (*Rollback*)**:
  - Para voltar apenas à barra única `Core`, remover `_WindowsGpuEngineReader` de `collectors.py` e restaurar a linha única `line_core` em `_build_gpu_panel` (`ui.py`).

---

## [2026-11-15] — v0.3.3: Leitor Universal de Temperatura de CPU via Shared Memory (Core Temp, HWiNFO64, MSI Afterburner e AIDA64)
- **Contexto / Motivação**:
  1. Em processadores desktop como o **AMD Ryzen 7 5800XT**, o sensor térmico (`Tctl/Tdie` na SMU `0x00059800`) não é exposto pela BIOS via ACPI (`pdh.dll` retorna `PDH_NO_DATA`) e exige driver *Ring-0* (o `FanControl.exe` lê via `\\.\PawnIO`, mas não exporta em memória pública).
  2. Expandir o `_WindowsCpuTempReader` para suportar todas as principais memórias compartilhadas públicas de sensores Ring-0 no Windows sem custo de CPU (`~0,001 ms` via `ctypes`).
- **Solução Aplicada**:
  1. Adicionado suporte binário em `_WindowsCpuTempReader` (`collectors.py`) para:
     - **Core Temp** (`CoreTempMappingObject`)
     - **HWiNFO64** (`Global\HWiNFO_SENS_SM2` -> `CPU (Tctl/Tdie)` / `CPU Package`)
     - **MSI Afterburner** (`MAHMSharedMemory` -> `CPU temperature` / `0x80`)
     - **AIDA64** (`AIDA64_SensorValues` -> `TCPU`)
     - **Arquivo `.sensor` customizado** (`cpu_temp_file` em `config.toml` e `config.py`).
  2. Documentado em `docs/README.md` como habilitar qualquer uma das fontes em CPUs Ryzen/Intel desktop.
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`, `config.py`, `config.toml`, `docs/README.md`
- **Impacto de Recursos**: Neutro (`~16,7 MB RAM` | `~0,34% CPU`).
- **Notas de Reversão (*Rollback*)**:
  - Para manter apenas Core Temp e PDH, remover os métodos `_read_hwinfo_shm`, `_read_mahm_shm`, `_read_aida64_shm` e `_read_custom_file` de `_WindowsCpuTempReader` em `collectors.py`.

---

## [2026-11-15] — v0.3.2: Criação da Documentação Visual e Técnica em `/docs`
- **Contexto / Motivação**: Documentar em detalhes o significado visual de cada painel (especialmente `Discos & I/O`, barras `█░`, sparklines `▁▂▃▄▅▆▇█` e legenda semântica de cores), opções avançadas do `config.toml` e a arquitetura interna de performance no Windows.
- **Arquivos Modificados**:
  - `[NEW]` `docs/README.md` (Guia Visual, Legenda de Cores e Explicação de Cada Painel)
  - `[NEW]` `docs/configuracao-e-temas.md` (Guia de Customização, Paletas TrueColor e `config.toml`)
  - `[NEW]` `docs/arquitetura-e-performance.md` (Arquitetura Interna e Otimizações no Windows)
  - `[MODIFY]` `README.md` (adicionados links diretos para `/docs`)
- **Impacto de Recursos**: Neutro (`~16,7 MB RAM` | `~0,34% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover o diretório `docs/` e a seção `## 📚 Documentação Detalhada (/docs)` do `README.md`.

---

## [2026-11-15] — v0.3.1: Ajuste de Paleta TrueColor de Alerta e I/O no Windows Terminal
- **Contexto / Motivação**:
  1. No tema padrão *Campbell* do Windows Terminal, a cor ANSI `bright_yellow` é mapeada para `#F9F1A5` (um creme quase branco), fazendo com que discos acima do limiar de alerta (`C:\` 84,5%, `D:\` 80,1%, `E:\` 87,9%) e a taxa de `Escrita` parecessem "barras brancas".
- **Solução Aplicada**:
  1. Substituído `warn = "bright_yellow"` por TrueColor âmbar vibrante `warn = "#f59e0b"` em `config.toml` e `config.py`, mantendo os caracteres de bloco originais (`█`/`░` nas barras e `▁▂▃▄▅▆▇█` nos sparklines).
  2. Alterada a cor de `Escrita` de I/O em `_build_disks_panel` (`ui.py`) de `thm.warn` para `thm.accent` (`bright_cyan`), alinhando-a com o indicador de Upload do painel de Rede.
- **Arquivos Modificados**:
  - `[MODIFY]` `config.toml`, `config.py`, `ui.py`
- **Impacto de Recursos**: Neutro (`~16,7 MB RAM` | `~0,34% CPU`).
- **Notas de Reversão (*Rollback*)**:
  - Para voltar à cor ANSI padrão, definir `warn = "bright_yellow"` em `config.toml` e restaurar `thm.warn` no bloco de `Escrita` em `_build_disks_panel` (`ui.py`).

---

## [2026-11-15] — v0.3.0: Memória Persistente de Agentes (`.agents/memory/`)
- **Contexto / Motivação**: Criar estrutura de memória de longo prazo (`CONTEXT.md` com ADRs consolidados e `CHANGELOG.md` cronológico com instruções de rollback) para preservar o conhecimento arquitetural entre sessões de agentes de IA.
- **Arquivos Modificados**:
  - `[NEW]` `.agents/memory/CONTEXT.md`
  - `[NEW]` `.agents/memory/CHANGELOG.md`
  - `[NEW]` `.agents/rules/memory-protocol.md`
  - `[MODIFY]` `AGENTS.md`, `GEMINI.md`
- **Impacto de Recursos**: Neutro (`~16,7 MB RAM` | `~0,34% CPU`).
- **Notas de Reversão (*Rollback*)**: Remover a pasta `.agents/memory/` e o arquivo `.agents/rules/memory-protocol.md`, revertendo as referências em `AGENTS.md` e `GEMINI.md`.

---

## [2026-11-15] — v0.2.0: Telemetria Nativa de Temperatura (GPU NVIDIA `nvml.dll` + CPU) e Trim de Working Set
- **Contexto / Motivação**:
  1. Adicionar leitura de temperatura (`°C`), rotação de ventoinha (`Fan %`) e potência (`W`) da placa de vídeo NVIDIA (GeForce GTX 1660 Ti) diretamente via `ctypes.WinDLL("nvml.dll")`, sem depender da instalação manual de `nvidia-ml-py`.
  2. Adicionar leitura de temperatura de CPU sem WMI/subprocess via memória compartilhada do Core Temp (`CoreTempMappingObject`) e fallback ACPI via `pdh.dll`.
  3. Resolver o aumento de Working Set (RSS) causado pelo carregamento inicial da `nvml.dll` (~56,8 MB) aplicando `psapi.EmptyWorkingSet(HANDLE(-1))` ao término do warm-up inicial (`_trim_working_set()`).
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py` (adicionados `_WindowsCpuTempReader`, structs `_NvmlUtilization`/`_NvmlMemory`, leitura direta de `nvml.dll` em `_init_nvml`/`_collect_gpu` e `_trim_working_set()`)
  - `[MODIFY]` `ui.py` (exibição de `🌡 XX°C` / `🌡 N/D` no painel de CPU e linha `Temp | Fan | Pwr` no painel de GPU NVIDIA)
  - `[MODIFY]` `README.md`, `AGENTS.md`
- **Impacto de Recursos**:
  - **RAM (RSS)**: Caiu de `36,15 MB` (sem GPU) / `56,89 MB` (com `nvml.dll` sem trim) para **`16,66 MB` médios (`17,12 MB` pico)**.
  - **CPU (Idle @ 1.0s)**: **`0,342%` média (`0,450%` pico)** monitorando 435 processos + GPU NVIDIA.
- **Notas de Reversão (*Rollback*)**:
  - Para desativar apenas o trim de Working Set: remover a chamada `self._trim_working_set()` no final de `_prime_process_cache()` em `collectors.py`.
  - Para voltar ao uso exclusivo de `pynvml` opcional: remover o bloco `ctypes.WinDLL("nvml.dll")` em `_init_nvml()` e `_collect_gpu()` em `collectors.py`.

---

## [2026-11-15] — v0.1.2: Empacotamento Astral `uv`, `README.md` e Arquivos de Contexto de IA
- **Contexto / Motivação**: Habilitar execução direta do comando `uv run wintop` (além de `uv run main.py`) configurando `[build-system]` (`setuptools`) e `py-modules` no `pyproject.toml`, além de documentar o projeto em `README.md`, `AGENTS.md`, `GEMINI.md`, `CLAUDE.md` e `.agents/rules/windows-performance.md`.
- **Arquivos Modificados**:
  - `[MODIFY]` `pyproject.toml`
  - `[NEW]` `README.md`
  - `[NEW]` `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`
  - `[NEW]` `.agents/rules/windows-performance.md`
- **Impacto de Recursos**: Neutro.
- **Notas de Reversão (*Rollback*)**: Remover `[build-system]` e `[tool.setuptools]` de `pyproject.toml` caso se deseje usar apenas execução via script `uv run main.py`.

---

## [2026-11-15] — v0.1.1: Otimização Crítica de Coleta de Processos no Windows (`_can_open_process_fast`)
- **Contexto / Motivação**: No primeiro benchmark real com 411 processos, o uso médio de CPU ficou em `1,626%` (~1.950 ms por varredura de processos) porque o `psutil._pswindows` captura `PermissionError` silenciosamente nos ~169 processos protegidos do sistema e executa `_proc_info()` (`NtQuerySystemInformation(SystemProcessInformation)`) 2 a 3 vezes por processo inacessível.
- **Solução Aplicada**:
  - Criação de `_can_open_process_fast(pid)` testando `_psw.cext.proc_times(pid)` e `_psw.cext.proc_memory_info(pid)` em `0,002 ms` antes de instanciar/consultar processos novos, isolando processos inacessíveis em `self._denied_pids`.
  - Criação de `_discover_protected_watchlist_services()` via `psutil.win_service_iter()` para monitorar serviços protegidos que estejam na `watchlist` (como `sqlservr.exe`) usando `use_oneshot=True` apenas nesses PIDs.
- **Arquivos Modificados**:
  - `[MODIFY]` `collectors.py`
- **Impacto de Recursos**:
  - Tempo de coleta de processos reduzido de **~1.955 ms** para **~14,4 ms** (**135x mais rápido**).
  - Uso médio de CPU caiu de **`1,626%`** para **`0,275%`** (dentro do orçamento `< 0,50%`).
- **Notas de Reversão (*Rollback*)**: **NÃO REVERTER** sem substituir por outro mecanismo de filtro de `ERROR_ACCESS_DENIED`, pois a remoção de `_can_open_process_fast(pid)` reintroduz imediatamente o fallback lento de `NtQuerySystemInformation` do `psutil` no Windows.

---

## [2026-11-15] — v0.1.0: Implementação Inicial do `wintop`
- **Contexto / Motivação**: Criação do monitor de recursos TUI estilo `btop` para Windows Terminal em Python 3.12+ utilizando apenas `psutil` e `rich`, com configuração externa via `config.toml` (`tomllib`), snapshots `@dataclass(slots=True)`, históricos `deque(maxlen=N)`, layout dinâmico adaptativo e atalhos nativos via `msvcrt` (`q`, `r`, `s`).
- **Arquivos Criados**:
  - `[NEW]` `config.toml`, `config.py`, `collectors.py`, `ui.py`, `main.py`, `pyproject.toml`, `requirements.txt`
