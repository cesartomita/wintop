# Spec NNN — <Título da Funcionalidade>

- **Status:** `Em rascunho` <!-- Em rascunho | Aprovada | Implementada -->
- **Data:** `YYYY-MM-DD`
- **Versão Alvo:** `vX.Y.Z`

---

## 1. Contexto e Objetivo

Descreva o problema que esta especificação resolve e o comportamento esperado no `wintop`.

---

## 2. Regras de Negócio e Invariantes

1. `<Regra ou invariante 1>` (módulo afetado, validação e fallback).
2. `<Regra ou invariante 2>`.

---

## 3. Configuração, Segurança e Contratos (Windows)

- **Chaves no `config.toml` / CLI:** nome, tipo, padrão, limites de clamping e comportamento de fallback.
- **Guardrails aplicáveis:** confirmar aderência a `< 40,0 MB RAM`, `< 0,50% CPU`, zero WMI, zero `subprocess` e postura somente-leitura (`ADR-0001`).

---

## 4. Interface TUI e Estados Limite (`ui.py`)

- **Renderização normal:** layout, colunas, cores semânticas (`ok` / `warn` / `crit`).
- **Estados de erro / vazio / indisponível:** fallback visual (ex.: `N/D`, painel oculto).

---

## 5. Critérios de Aceite (TDD)

- [ ] **Sucesso:** <cenário principal validado em `tests/`>.
- [ ] **Erro / Fallback:** <entrada inválida ou sensor ausente tratado com segurança>.
- [ ] **Borda:** <valor extremo clampeado / redimensionamento / lista vazia>.
- [ ] **Guardrails & Manual:** `unittest`, `check_manual_sync.py` e `check_guardrails.py --bench` aprovados.
