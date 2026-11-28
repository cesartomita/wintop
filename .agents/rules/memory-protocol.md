# Protocolo de Memória Persistente e Changelog (`.agents/memory/`)

Sempre que atuar neste repositório (`wintop`), siga obrigatoriamente este protocolo:

1. **Leitura Prévia**: Antes de realizar mudanças arquiteturais, de coleta de métricas ou de layout, consulte `.agents/memory/CONTEXT.md` (ADRs consolidados) e `.agents/memory/CHANGELOG.md`.
2. **Registro Obrigatório de Mudanças**: Ao concluir qualquer modificação relevante no código ou na configuração do projeto, adicione uma nova entrada no topo de `.agents/memory/CHANGELOG.md` contendo:
   - Data (`[YYYY-MM-DD]`) e título/versão da alteração;
   - Contexto e motivação técnica;
   - Lista de arquivos criados/modificados/removidos;
   - Impacto no orçamento de performance (`< 40 MB RAM` e `< 0,5% CPU`);
   - Instruções claras de reversão (*Rollback*).
3. **Novas Decisões Arquiteturais**: Se uma mudança introduzir um novo padrão estrutural ou decisão de engenharia importante no Windows, adicione um novo bloco `ADR-XX` em `.agents/memory/CONTEXT.md`.
4. **Atualização Obrigatória do Manual (`update-manual`)**: Sempre que novas ações, atalhos de teclado, temas, estilos de barra, painéis, métricas ou opções do `config.toml` forem adicionados ou modificados, ative a skill [`.agents/skills/update-manual/SKILL.md`](../skills/update-manual/SKILL.md), atualize [`docs/MANUAL.md`](../../docs/MANUAL.md) e valide com `uv run .agents/skills/update-manual/scripts/check_manual_sync.py`.
5. **Quality Gate de Performance e Guardrails (`performance-guardrails`)**: Sempre que adicionar ou alterar coletores, sensores, painéis ou ações interativas, execute a skill [`.agents/skills/performance-guardrails/SKILL.md`](../skills/performance-guardrails/SKILL.md) e valide com `uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py --bench`.
6. **Revisão Pré-Commit (`revisor-pre-commit`)**: Quando o usuário pedir para commitar, revisar ou dar uma segunda opinião sobre as alterações, delegue ao subagente [`.agents/agents/revisor-pre-commit.md`](../agents/revisor-pre-commit.md) antes de sugerir ou executar o commit, e repasse ao usuário o veredito e os achados.
