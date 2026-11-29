---
name: project-changelog
description: >-
  Mantém sincronizados o diário local (`changelog/CHANGELOG.md`, `changelog/CONTEXTO_APRENDIZADO.md`),
  a memória persistente (`.agents/memory/CHANGELOG.md`) e o `AGENTS.md`, além de executar a checklist
  de validação de guardrails e higiene do `.gitignore`. Use ao finalizar qualquer mudança no wintop.
---

# Project Changelog & Sincronização de Guardrails (`wintop`)

---

## 1. Quando Executar
Sempre ao concluir qualquer alteração em código (`*.py`), configuração (`config.toml`, `pyproject.toml`) ou estrutura de governança.

---

## 2. Passos de Sincronização

1. **Changelog Local (`changelog/CHANGELOG.md`):**
   - Leia o template em [`resources/entry-template.md`](./resources/entry-template.md).
   - Adicione uma nova seção `[vX.Y.Z] — YYYY-MM-DD — <Título>` no topo com os blocos **Adicionado / Alterado / Removido**.
2. **Memória Versionada (`.agents/memory/CHANGELOG.md`):**
   - Registre também a entrada correspondente com contexto, arquivos, impacto de RAM/CPU e notas de *Rollback*.
3. **Contexto Vivo (`changelog/CONTEXTO_APRENDIZADO.md`):**
   - Se houver nova descoberta técnica (ex.: comportamento do kernel NT, layout binário de sensor), resuma no tópico adequado.
4. **Mapa de Arquitetura (`AGENTS.md`):**
   - Se novos arquivos ou rotas de CLI forem criados, atualize o mapa de módulos e verifique se algum guardrail precisa ser atualizado.

---

## 3. Checklist Final de Validação (Obrigatória)

Execute em PowerShell:

```powershell
git check-ignore -v changelog/CHANGELOG.md; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; uv run python -m unittest discover -s tests -v; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; uv run .agents/skills/update-manual/scripts/check_manual_sync.py; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench
```

Confirme:
- [ ] `changelog/` está ignorado pelo `.gitignore` (`git check-ignore -v`).
- [ ] Todos os testes (`tests/`) passam.
- [ ] `check_manual_sync.py` retorna `STATUS: OK`.
- [ ] `check_guardrails.py --bench` retorna `STATUS FINAL: PASS` (`RAM < 40,0 MB`, `CPU < 0,50%`).
