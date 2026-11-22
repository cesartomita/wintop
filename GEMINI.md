# GEMINI.md — Contexto do Projeto `wintop` para Google Antigravity

Consulte e siga integralmente as diretrizes arquiteturais e de performance detalhadas em @[AGENTS.md](./AGENTS.md).

## Regras Essenciais no Antigravity
- **Memória Persistente (`.agents/memory/`):** Consulte `@[CONTEXT.md](./.agents/memory/CONTEXT.md)` antes de mudanças estruturais e atualize sempre o topo de `@[CHANGELOG.md](./.agents/memory/CHANGELOG.md)` após concluir alterações relevantes (incluindo notas de *Rollback*).
- **Orçamento de Performance:** Qualquer alteração em `collectors.py`, `ui.py` ou `main.py` deve manter o consumo do próprio processo `wintop` abaixo de **40 MB de RAM (RSS)** e **0,5% de CPU média em idle** no Windows.
- **Execução de Comandos:** Utilize `uv run ...` para testar ou validar scripts dentro deste workspace.
- **Zero WMI / Zero Subprocess:** Nunca introduza chamadas a `wmi`, `win32com` ou `subprocess`.
- **Proteção contra Fallback Lento do `psutil` no Windows:** Preserve `_can_open_process_fast(pid)` e `_denied_pids` em `collectors.py` para evitar chamadas repetidas a `NtQuerySystemInformation(SystemProcessInformation)` em processos protegidos do sistema.
