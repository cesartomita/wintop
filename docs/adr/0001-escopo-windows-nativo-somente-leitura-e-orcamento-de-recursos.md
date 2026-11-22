# ADR-0001: Escopo Windows Nativo, Monitoramento Somente-Leitura e Orçamento de Recursos

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Monitores de recursos genéricos portados do Linux ou baseados em frameworks pesados frequentemente apresentam consumo elevado de CPU e RAM no Windows por abstraírem as particularidades do kernel NT e recorrerem a chamadas lentas como WMI ou subprocessos (`tasklist`, `wmic`, `powershell`, `nvidia-smi`).

Além disso, utilitários interativos que oferecem ações destrutivas (como encerramento ou alteração de prioridade de processos) ampliam a superfície de risco operacional em ambientes Windows — especialmente quando executados por usuários que buscam apenas telemetria rápida no **Windows Terminal**.

Era necessário estabelecer, desde a fundação do **`wintop`**, fronteiras claras de plataforma, segurança operacional e teto estrito de recursos.

---

## 2. Decisão

1. **Exclusividade Windows 10/11 (Windows Terminal):**
   - O `wintop` é e continuará sendo uma ferramenta **exclusiva para Windows 10/11**, projetada para tirar proveito máximo das APIs nativas Win32/NT (`ctypes`, `msvcrt`, `pdh.dll`, `psapi.dll`, `nvml.dll`, `_pswindows.cext`) e dos recursos TrueColor/Unicode do Windows Terminal, sem camadas de compatibilidade Linux/macOS.
2. **Operação Estritamente Somente-Leitura (*Read-Only Forever*):**
   - O `wintop` é um monitor **100% somente-leitura**. Não existem e não serão adicionados comandos para encerrar (`kill`/`terminate`), suspender ou alterar a prioridade de processos do sistema.
3. **Orçamento Rígido de Recursos (Inegociável):**
   - **Memória RAM (RSS):** `< 40,0 MB` em execução contínua (operação observada em produção/benchmark entre `~15,6 MB` e `~19,8 MB`).
   - **Uso Médio de CPU (Idle @ 1.0s):** `< 0,50%` monitorando 400+ processos e GPU NVIDIA (operação observada entre `~0,26%` e `~0,42%`).
4. **Proibições Arquiteturais Absolutas:**
   - **Proibido WMI** (`wmi`, `win32com`) em qualquer módulo.
   - **Proibido `subprocess`** (`subprocess.run`, `Popen`, `os.popen`, `os.system`).
   - **Dependências mínimas:** Apenas `psutil>=5.9.8` e `rich>=13.7.0` como dependências obrigatórias (`nvidia-ml-py` opcional em `[project.optional-dependencies]`), utilizando a biblioteca padrão do **Python 3.12+** (`tomllib`, `ctypes`, `msvcrt`, `heapq`, `collections.deque`) para parsing e estruturas de dados.

---

## 3. Alternativas Consideradas

- **Suporte multiplataforma (Windows + Linux + macOS):** Descartado porque exigiria ramificações condicionais, abstrações genéricas para leitura de teclado (`termios`/`tty`), sensores térmicos (`lm-sensors`/IOKit) e processos, diluindo as otimizações Win32 que garantem `< 0,50%` de CPU.
- **Permitir ações de gerenciamento de processos (ex.: encerrar tarefas com confirmação):** Descartado por regra de negócio para manter o princípio do menor privilégio e eliminar qualquer risco de instabilidade no sistema hospedeiro.
- **Interface baseada em `Textual` ou Electron/Tauri:** Descartado para evitar overhead de runtime, event loops pesados e consumo de memória acima de `40 MB`.

---

## 4. Consequências

### Positivas
- Simplicidade arquitetural e código altamente coeso em 4 módulos principais (`main.py`, `collectors.py`, `ui.py`, `config.py`).
- Consumo de RAM e CPU previsível e inferior ao de monitores gráficos nativos.
- Zero risco de impacto acidental nos processos monitorados graças à postura somente-leitura.

### Negativas / Trade-offs
- O aplicativo não executa em Linux ou macOS.
- Usuários que precisarem encerrar processos ou ajustar prioridades devem continuar utilizando ferramentas dedicadas do sistema operacional (como Gerenciador de Tarefas ou Process Explorer).

---

## 5. Referências e Pontos no Código

- Declaração de dependências e Python `>= 3.12`: [`pyproject.toml`](../../pyproject.toml)
- Diretrizes inegociáveis e proibições: [`AGENTS.md`](../../AGENTS.md)
- Validação automática em runtime e AST: [`.agents/skills/performance-guardrails/scripts/check_guardrails.py`](../../.agents/skills/performance-guardrails/scripts/check_guardrails.py)
