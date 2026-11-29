---
name: sdd-feature-builder
description: >-
  Orquestrador obrigatório para novas funcionalidades no wintop usando SDD (Spec-Driven Development)
  e TDD (Test-Driven Development). Conduz entrevista estilo Grill-Me, gera Spec em
  changelog/specs/NNN-<slug>.md com trava explícita de aprovação, executa ciclo Red -> Green -> Refactor
  em tests/ e aplica verificação final com unittest, check_manual_sync.py e check_guardrails.py --bench.
---

# SDD Feature Builder (`wintop`)

> [!CAUTION]
> **REGRA DE OURO:** É **proibido** escrever qualquer linha de código de produção (`config.py`, `collectors.py`, `ui.py`, `main.py`) antes de:
> 1. Entrevistar o usuário (Etapa 1);
> 2. Criar a especificação em `changelog/specs/NNN-<slug>.md` (Etapa 2);
> 3. Receber **aprovação explícita** do usuário sobre a Spec.

---

## Etapa 1 — Entrevista Estilo Grill-Me

Antes de propor código, faça perguntas objetivas ao usuário (use `ask_question` sempre que disponível, uma decisão por vez ou agrupadas com recomendação clara) cobrindo obrigatoriamente os 4 eixos:

1. **Regras de Negócio e Escopo:**
   - Qual comportamento exato a funcionalidade deve adicionar ou alterar?
   - Quais invariantes e limites numéricos/físicos devem ser garantidos em `config.py`, `collectors.py` ou `ui.py`?
2. **Configuração, CLI e Segurança:**
   - Exige nova chave no `config.toml` ou argumento de CLI em `main.py`?
   - Quais os valores padrão, limites de clamping e fallback se o TOML falhar?
   - Garante o modo **100% somente-leitura** (`ADR-0001`), zero caminhos/credenciais hardcoded, zero WMI e zero `subprocess`?
3. **Interface TUI e Estados Limite:**
   - Qual painel, atalho de teclado ou coluna é afetado em `ui.py`?
   - Como se comporta em estados de erro, indisponibilidade (`N/D`), terminal estreito/redimensionamento ou painel desabilitado?
4. **Critérios de Aceite (TDD):**
   - Quais os cenários de **sucesso**, **erro/fallback** e **casos de borda** que devem virar testes em `tests/`?

---

## Etapa 2 — Geração do SDD com Trava de Aprovação

1. Leia o template [`resources/sdd-template.md`](./resources/sdd-template.md).
2. Crie o arquivo `changelog/specs/NNN-<slug>.md` (ex.: `002-alerta-temperatura.md`) com `Status: Em rascunho`.
3. Adicione a entrada correspondente em `changelog/specs/README.md`.
4. Apresente um resumo objetivo da Spec ao usuário e **PARE** aguardando aprovação explícita (`"Aprovado"`, `"Pode implementar"`, etc.).

---

## Etapa 3 — Execução TDD + Subagents

Somente após a aprovação da Spec (atualize o status da Spec para `Aprovada`):

1. **Ciclo TDD (`Red -> Green -> Refactor`):**
   - **Red:** Escreva primeiro os testes que falham em `tests/` (`test_config.py`, `test_collectors.py`, `test_ui.py`). Confirme a falha com `uv run python -m unittest discover -s tests -v`.
   - **Green:** Implemente diretamente nos módulos enxutos (`config.py`, `collectors.py`, `ui.py`, `main.py`) o mínimo necessário para os testes passarem.
   - **Refactor:** Elimine duplicações, preserve `@dataclass(slots=True)` e `deque(maxlen=N)` e reexecute os testes.
2. **Delegação opcional a Subagents:**
   - Para funcionalidades médias/grandes, utilize os prompts prontos em [`resources/subagent-prompts.md`](./resources/subagent-prompts.md) (`tdd-test-writer`, `sdd-implementer`, `sdd-guardrail-auditor` e `revisor-pre-commit`).

---

## Etapa 4 — Verificação Final e Changelog

Execute em PowerShell (encadeando com `;`, nunca `&&`):

```powershell
uv run python -m unittest discover -s tests -v; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; uv run .agents/skills/update-manual/scripts/check_manual_sync.py; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench
```

1. Atualize o status da Spec em `changelog/specs/NNN-<slug>.md` e `changelog/specs/README.md` para `Implementada`.
2. Ative a skill `project-changelog` para registrar a mudança em `changelog/CHANGELOG.md`, `changelog/CONTEXTO_APRENDIZADO.md` e `.agents/memory/CHANGELOG.md`.
3. Se houver nova tecla, tema, barra ou chave do `config.toml`, atualize `docs/MANUAL.md` antes de encerrar.
