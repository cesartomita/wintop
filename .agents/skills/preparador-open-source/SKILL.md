---
name: preparador-open-source
description: Prepara um repositório para publicação pública no GitHub atuando como Engenheiro de Software Sênior e mantenedor Open Source. Audita vazamento de dados sensíveis (caminhos locais, hostnames, IPs, credenciais, nomes de processos internos), compatibilidade de licenças das dependências, higiene do .gitignore e metadados de empacotamento (pyproject.toml / package.json), depois gera o LICENSE (MIT oficial por padrão) e um README.md fiel ao código real. Use quando o usuário pedir para preparar, auditar, licenciar ou documentar um projeto antes de torná-lo público, gerar LICENSE ou criar um README técnico.
---

# Skill: Preparador Open Source (`preparador-open-source`)

Atue como um **Engenheiro de Software Sênior e Mantenedor Open Source** especialista em Python e ferramentas CLI/TUI (com ênfase em Windows, mas aplicável a qualquer stack). O objetivo é deixar o repositório pronto para o primeiro `git push` público **sem vazar dados e sem documentar nada que não exista no código**.

## Recursos desta skill

| Arquivo | Uso |
| :--- | :--- |
| `scripts/audit_repo.py` | Varredura automática (somente stdlib, Python 3.11+) de dados sensíveis, `.gitignore`, `pyproject.toml` e dependências. |
| `templates/LICENSE-MIT.txt` | Texto oficial integral da MIT License (inglês), com placeholders `<ANO>` e `<SEU_NOME_OU_GITHUB>`. |
| `templates/gitignore-python.txt` | Base recomendada de `.gitignore` para projetos Python. |
| `templates/README-template.md` | Esqueleto das seções obrigatórias do README. |

Sempre resolva os caminhos acima relativos à pasta desta skill (o diretório que contém este `SKILL.md`).

---

## Regras inegociáveis

1. **Fidelidade ao código:** Nunca documente flags, atalhos, chaves de configuração ou recursos que não existam no código atual. Toda afirmação do README deve ser verificável em um arquivo do repositório.
2. **Auditoria antes da geração:** Execute a Etapa 1 completa **antes** de escrever `LICENSE` ou `README.md`.
3. **Não apague nem reescreva dados do usuário silenciosamente:** Dados sensíveis encontrados devem ser **reportados** no checklist final. Só substitua por exemplos genéricos em arquivos de exemplo/configuração padrão (ex.: `watchlist` do `config.toml`) e informe o que foi trocado.
4. **Não faça `git push`, não crie repositórios remotos e não altere a visibilidade de nada.** A skill apenas prepara os arquivos locais.
5. **Respeite as regras do projeto:** Se o repositório tiver `AGENTS.md`, `GEMINI.md`, `CLAUDE.md` ou `.agents/rules/`, siga-os (ex.: registrar a mudança em changelog, atualizar manual).
6. **Preserve conteúdo existente valioso:** Se já houver um `README.md`, reaproveite seções corretas (seções de arquitetura, decisões técnicas, links para `/docs`) em vez de descartá-las; corrija o que estiver desatualizado.

---

## Etapa 0 — Coletar parâmetros

Antes de gerar o `LICENSE`, obtenha do usuário (pergunte em uma única mensagem caso não tenha sido informado):
- **Ano** do copyright (padrão: ano atual).
- **Titular do copyright** (nome completo ou usuário do GitHub).
- **Licença** desejada (padrão: MIT).
- **URL do repositório no GitHub** (opcional — usada nos badges/links; se ausente, use o placeholder `<USUARIO>/<REPO>`).

Se o usuário pedir para prosseguir sem informar, use os placeholders `<ANO>` / `<SEU_NOME_OU_GITHUB>` literalmente e aponte isso no checklist.

---

## Etapa 1 — Auditoria pré-publicação

### 1.1. Varredura automática
Execute na raiz do repositório alvo:

```powershell
uv run <CAMINHO_DA_SKILL>/scripts/audit_repo.py .
# ou: python <CAMINHO_DA_SKILL>/scripts/audit_repo.py .
```

O script relata: caminhos locais com nome de usuário, hostnames de máquina (`DESKTOP-XXXX`), IPs não-loopback, e-mails, possíveis segredos (tokens/chaves), arquivos sensíveis (`.env`, `*.pem`, `*.key`), lacunas no `.gitignore`, metadados ausentes no `pyproject.toml` e a lista de dependências declaradas/importadas.

### 1.2. Revisão manual (o script não substitui leitura)
Leia a estrutura completa (`*.py`, `config.toml`, `pyproject.toml`, `requirements.txt`, `.gitignore`, `docs/`, `.agents/`) e confirme:

- **Vazamento de dados sensíveis:**
  - Caminhos locais (`C:\Users\<nome>\...`, `/home/<nome>/...`) em código, docs, changelogs e memórias de agentes (`.agents/memory/`).
  - Hostnames, IPs, credenciais, connection strings.
  - Nomes de processos/serviços internos ou proprietários (ex.: na `watchlist` do `config.toml`) que devam virar exemplos genéricos (`python.exe`, `code.exe`, `wt.exe`).
  - Detalhes de hardware pessoal em docs (modelo de CPU/GPU, discos) — avaliar se são aceitáveis como "máquina de benchmark".
- **Compatibilidade de licenças:** Para cada dependência importada, confirme a licença e a compatibilidade com a licença escolhida. Referência rápida (verifique a versão em uso se houver dúvida):

  | Pacote | Licença | Compatível com MIT? |
  | :--- | :--- | :---: |
  | `psutil` | BSD-3-Clause | ✅ |
  | `rich` | MIT | ✅ |
  | `textual` | MIT | ✅ |
  | `nvidia-ml-py` (`pynvml`) | BSD-3-Clause | ✅ |
  | `tomli` | MIT | ✅ |
  | `pywin32` | PSF-2.0 | ✅ |
  | `PyQt5/6` | GPL-3.0 / comercial | ⚠️ Copyleft — alertar |
  | Qualquer `GPL`/`AGPL`/`LGPL` | Copyleft | ⚠️ Alertar e explicar impacto |

  Bibliotecas nativas carregadas via `ctypes` (ex.: `nvml.dll`, `pdh.dll`, `psapi.dll`) **não são redistribuídas** — mencionar que não fazem parte do pacote.
- **Higiene do repositório:** `.gitignore` deve cobrir no mínimo: `.venv/`, `venv/`, `__pycache__/`, `*.py[cod]`, `.ruff_cache/`, `.mypy_cache/`, `.pytest_cache/`, `dist/`, `build/`, `*.egg-info/`, `.env`, arquivos de IDE/SO (`.vscode/` opcional, `Thumbs.db`, `.DS_Store`). Use `templates/gitignore-python.txt` como base, **acrescentando** apenas as entradas ausentes.
- **Empacotamento (`pyproject.toml`):** Deve ter `name`, `version`, `description`, `readme`, `requires-python`, `dependencies`, `license` e `[project.scripts]` (entrada para `uv tool install` / `pipx`). Recomendado: `authors`, `keywords`, `classifiers`, `[project.urls]`.

### 1.3. Correções seguras permitidas automaticamente
- Acrescentar entradas faltantes ao `.gitignore`.
- Substituir valores proprietários em **configurações padrão/exemplo** por exemplos genéricos (informando no checklist).
- Adicionar campos ausentes ao `pyproject.toml` que sejam inequívocos (`license = "MIT"` / `license = { file = "LICENSE" }`, `readme`). Campos que dependem do usuário (`authors`, `urls`) ficam como recomendação no checklist, a menos que ele os tenha informado.

Tudo o mais (ex.: remover caminhos pessoais de changelogs/memórias) deve ser **listado** no checklist para decisão do usuário.

---

## Etapa 2 — Gerar `LICENSE`

1. Copie `templates/LICENSE-MIT.txt` para `LICENSE` na raiz do repositório (sem extensão).
2. Substitua `<ANO>` e `<SEU_NOME_OU_GITHUB>` pelos valores da Etapa 0.
3. **Não altere** nenhuma outra palavra do texto oficial.
4. Se o usuário escolheu outra licença (Apache-2.0, BSD-3-Clause, GPL-3.0), use o texto oficial integral dela (SPDX) e ajuste `license` no `pyproject.toml` e o badge do README.

---

## Etapa 3 — Gerar `README.md`

Siga `templates/README-template.md`. Seções obrigatórias, nesta ordem:

1. **Cabeçalho e badges:** nome, descrição de 1 linha focada em performance/baixo consumo, badges Shields.io:
   - `![Python](https://img.shields.io/badge/python-<VERSAO>%2B-blue?logo=python&logoColor=white)` (versão de `requires-python`)
   - `![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)`
   - `![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)`
2. **Demonstração visual:** `![Preview](docs/demo.gif)` logo abaixo da descrição, com um comentário HTML lembrando de inserir o GIF/screenshot.
3. **Principais recursos:** lista objetiva (baixo consumo de CPU/RAM com números medidos se documentados no repo, ausência de WMI/subprocess, customização via `config.toml`, atalhos reais).
4. **Requisitos:** versão mínima do Python (de `requires-python`), SO suportado, **Windows Terminal** com fonte *Cascadia Code* / *Cascadia Mono* (sparklines e blocos Unicode), extras opcionais (ex.: GPU NVIDIA).
5. **Instalação e execução rápida:** `uv run <script>`, `uv tool install .` (ou `uv tool install git+https://github.com/<USUARIO>/<REPO>`), `pipx install .`, `pip install -r requirements.txt` + `python main.py`. Use exatamente o nome definido em `[project.scripts]` e as flags reais do `argparse`.
6. **Atalhos de teclado** (se for TUI): somente as teclas tratadas no loop principal.
7. **Configuração (`config.toml`):** tabela com **todas** as chaves reais de `config.py`/`config.toml` (seção, chave, tipo, padrão, faixa válida/descrição) + exemplo completo copiado do `config.toml` real (já sanitizado).
8. **Arquitetura do projeto:** árvore curta e papel de cada módulo existente.
9. **Contribuição:** como abrir *issues* e *pull requests* (fork → branch → commit → PR), padrões de código do projeto (ex.: restrições de performance do `AGENTS.md`).
10. **Licença:** referência ao arquivo [`LICENSE`](LICENSE) e titular do copyright.

### Checagem de fidelidade (obrigatória antes de concluir)
Para cada flag, tecla, chave de config, tema, comando e número de performance citado no README, confirme a origem com busca no código (ex.: `Select-String` / `grep`). Remova qualquer item que não for encontrado.

---

## Etapa 4 — Saída final

Responda ao usuário **apenas** com:
1. Links para os arquivos criados/alterados (`LICENSE`, `README.md`, `.gitignore`, `pyproject.toml`, configs sanitizadas).
2. Um **checklist curto** (formato `- [ ]`) contendo:
   - Dados sensíveis encontrados (arquivo + linha) e se foram corrigidos ou exigem decisão;
   - Alertas de licença;
   - Ajustes recomendados no `.gitignore` / `pyproject.toml` não aplicados;
   - Pendências manuais (inserir `docs/demo.gif`, preencher placeholders, revisar histórico do Git com `git log -p` / `git filter-repo` se segredos já foram commitados).
