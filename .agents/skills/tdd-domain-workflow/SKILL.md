---
name: tdd-domain-workflow
description: >-
  Padroniza o ciclo TDD Red -> Green -> Refactor usando `unittest` da stdlib no wintop
  (tests/test_config.py, tests/test_collectors.py, tests/test_ui.py) mantendo a arquitetura
  enxuta de 4 módulos na raiz. Use sempre que implementar ou refatorar regras, cálculos ou parsers.
---

# Fluxo TDD (`wintop`)

---

## 1. Diretrizes para Código Testável nos 4 Módulos

1. **Funções puras quando possível:** Extraia cálculos, normalizações e parsers (como `_normalize_exe_key`, `_parse_mahm_ptr`, `fmt_bytes`, `render_bar`) para funções ou métodos testáveis em memória sem precisar de hardware/processos reais.
2. **Alocação Mínima:** Todas as classes de configuração e snapshots devem usar `@dataclass(slots=True)`.
3. **Zero Dependências Extras:** Use exclusivamente `unittest` (e `tempfile`, `ctypes`, `io.StringIO`) da stdlib do Python 3.12+.

---

## 2. Ciclo TDD (`Red -> Green -> Refactor`)

Runner oficial (zero dependências extras, compatível com `pytest`):

```powershell
# Rodar toda a suíte
uv run python -m unittest discover -s tests -v

# Rodar apenas um arquivo de teste
uv run python -m unittest tests.test_ui -v
```

### Passo a Passo Obrigatório
1. **RED:** Adicione o caso de teste em `tests/test_<modulo>.py` descrevendo o contrato esperado (sucesso + fallback/erro + borda). Execute o `unittest` e confirme que falha pelo motivo esperado.
2. **GREEN:** Escreva a menor implementação limpa em `config.py`, `collectors.py`, `ui.py` ou `main.py` até que todos os testes passem.
3. **REFACTOR:** Remova duplicações, verifique docstrings concisas e reexecute a suíte completa + `check_guardrails.py --bench`.
