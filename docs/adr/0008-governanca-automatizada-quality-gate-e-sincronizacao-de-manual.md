# ADR-0008: Governança Automatizada via Quality Gate e Sincronização de Manual

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Em ferramentas leves de monitoramento de sistema, o maior risco estrutural não ocorre na versão inicial (`v0.1.0`), mas pela **degradação gradual**:
- **Performance Drift:** cada nova métrica, sensor ou coluna adicionada pode reintroduzir silenciosamente um `subprocess`, uma dataclass sem `slots=True`, um `deque` ilimitado ou uma leitura custosa de processos que quebra o orçamento de `< 40,0 MB RAM` / `< 0,50% CPU`.
- **Documentation Drift:** novos temas, estilos de barra, atalhos de teclado ou opções do `config.toml` acabam ficando fora do manual se não houver verificação automatizada.

---

## 2. Decisão

Instituir uma camada de **governança automatizada e memória persistente** dentro de `.agents/` (referenciada por `AGENTS.md`, `GEMINI.md` e `CLAUDE.md`):

1. **Quality Gate em 4 Pilares (`performance-guardrails`):**
   - O script `check_guardrails.py` analisa a AST (usando `ast` da stdlib) e valida:
     - **Pilar 1 (CPU & Polling):** ausência de `subprocess`/`wmi`/`win32com`/`os.popen`, `Live(auto_refresh=False)`, `_can_open_process_fast`, `_denied_pids`, `_proc_cache` e `heapq.nlargest`;
     - **Pilar 2 (Memória):** 100% das `@dataclass` com `slots=True`, 100% das chamadas `deque(...)` com `maxlen=N`, `EmptyWorkingSet`, fechamento de handles nativos e `collector.close()` em `try...finally`;
     - **Pilar 3 (Resiliência):** captura de `NoSuchProcess`/`AccessDenied`/`ZombieProcess`, validação TOML defensiva e `Live(..., screen=True)` + `KeyboardInterrupt`;
     - **Pilar 4 (Segurança):** zero caminhos locais com usuário, IPs privados ou credenciais hardcoded, além da guarda `pid <= 4`.
   - O modo `--bench` executa ciclos reais medindo o próprio processo (`self_telemetry`) para aprovar apenas se **RAM média `< 40,0 MB`** e **CPU média `< 0,50%`**.
2. **Validação Automática do Manual (`update-manual`):**
   - `check_manual_sync.py` importa `config.py` e verifica se **todos** os temas (`THEME_PRESETS`), estilos de barra (`BAR_STYLES`), campos de configuração (`AppConfig`, `PanelsConfig`, `ThemeConfig`), atalhos (`[q]`, `[r]`, `[s]`, `[t]`, `[b]`) e flags CLI (`--diag-temp`) estão documentados em [`docs/MANUAL.md`](../MANUAL.md).
3. **Auditoria Pré-Publicação Open Source (`preparador-open-source`):**
   - `audit_repo.py` verifica vazamento de dados sensíveis, compatibilidade de licenças (MIT / BSD-3), higiene do `.gitignore` e metadados de `pyproject.toml`.
4. **Trilha de Memória Persistente:**
   - Registro obrigatório de cada alteração relevante no topo de [`.agents/memory/CHANGELOG.md`](../../.agents/memory/CHANGELOG.md) (com impacto medido e instruções de rollback) e decisões arquiteturais consolidadas em [`docs/adr/`](./README.md).

---

## 3. Alternativas Consideradas

- **Confiar apenas em revisão manual de código e memória do desenvolvedor/agente:** Rejeitado porque verificações manuais falham com frequência após múltiplas iterações rápidas (como ocorreu no `bright_yellow` ou em campos novos de configuração).
- **Adotar ferramentas pesadas de CI/lint externas (ex.: pytest + tox + plugins complexos como dependências obrigatórias):** Descartado para manter os validadores autônomos e executáveis em segundos via `uv run` usando apenas stdlib + código do projeto.

---

## 4. Consequências

### Positivas
- Regressões de CPU, memória, handles abertos ou documentação desatualizada são detectadas imediatamente em segundos antes da conclusão de qualquer tarefa.
- Onboarding instantâneo para mantenedores humanos e agentes de IA.

### Negativas / Trade-offs
- Exige que os scripts de validação em `.agents/skills/` sejam atualizados caso novas convenções ou atalhos passem a fazer parte do conjunto obrigatório.

---

## 5. Referências e Pontos no Código

- Skill de Quality Gate: [`.agents/skills/performance-guardrails/SKILL.md`](../../.agents/skills/performance-guardrails/SKILL.md) e [`check_guardrails.py`](../../.agents/skills/performance-guardrails/scripts/check_guardrails.py)
- Skill de Sincronização de Manual: [`.agents/skills/update-manual/SKILL.md`](../../.agents/skills/update-manual/SKILL.md) e [`check_manual_sync.py`](../../.agents/skills/update-manual/scripts/check_manual_sync.py)
- Regras e Memória: [`AGENTS.md`](../../AGENTS.md), [`.agents/rules/memory-protocol.md`](../../.agents/rules/memory-protocol.md), [`.agents/memory/CHANGELOG.md`](../../.agents/memory/CHANGELOG.md)
