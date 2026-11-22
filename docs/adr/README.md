# 🏛️ Architecture Decision Records (ADR) — `wintop`

Este diretório reúne os **Architecture Decision Records (ADRs)** do **`wintop`**, documentando de forma estruturada todas as decisões arquiteturais, restrições de performance no Windows e regras de negócio que definem o projeto.

Os ADRs seguem o formato **Michael Nygard** (*Status*, *Contexto*, *Decisão*, *Alternativas Consideradas*, *Consequências* e *Referências no Código*).

---

## Mapa Arquitetural das Decisões

```mermaid
flowchart TD
    A01["ADR-0001: Escopo Windows Nativo,\nSomente-Leitura & Orçamento"] --> A02["ADR-0002: Fast-Probe, Cache &\nI/O Nativo de Processos"]
    A01 --> A04["ADR-0004: GPU NVIDIA (nvml.dll)\n& Motores WDDM (pdh.dll)"]
    A01 --> A05["ADR-0005: Gestão de Memória\n(slots, deques, EmptyWorkingSet)"]
    A01 --> A06["ADR-0006: Temperatura da CPU\nem User-Space sem Driver Ring-0"]
    A01 --> A07["ADR-0007: TUI Passiva sem Threads,\nTemas TrueColor & TOML"]
    A02 --> A03["ADR-0003: Descoberta Seletiva\nde Serviços na Watchlist (SCM)"]
    A01 --> A08["ADR-0008: Governança Automatizada,\nQuality Gate & Manual Sync"]
```

---

## Catálogo de ADRs

| ID | Título | Status | Área Principal |
| :--- | :--- | :---: | :--- |
| [**ADR-0001**](./0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md) | Escopo Windows Nativo, Somente-Leitura e Orçamento de Recursos | Aceito | Regras de Negócio & Arquitetura Base |
| [**ADR-0002**](./0002-filtro-rapido-de-permissao-e-cache-de-processos.md) | Filtro Rápido de Permissão, Cache Persistente e I/O Nativo de Processos | Aceito | Coleta de Processos (`collectors.py`) |
| [**ADR-0003**](./0003-descoberta-seletiva-de-servicos-protegidos-na-watchlist.md) | Descoberta Seletiva de Serviços Protegidos na Watchlist via SCM | Aceito | Watchlist & Permissões (`collectors.py`) |
| [**ADR-0004**](./0004-telemetria-de-gpu-nvidia-via-nvml-e-motores-wddm-via-pdh.md) | Telemetria de GPU NVIDIA via `nvml.dll` e Motores WDDM via `pdh.dll` | Aceito *(AMD/Intel: Proposto)* | GPU & Hardware (`collectors.py`, `ui.py`) |
| [**ADR-0005**](./0005-gestao-de-memoria-slots-deques-e-trim-de-working-set.md) | Gestão de Memória com `slots=True`, `deque(maxlen)` e `EmptyWorkingSet` | Aceito | Memória & Ciclo de Vida |
| [**ADR-0006**](./0006-leitura-de-temperatura-da-cpu-em-user-space-sem-driver-ring0.md) | Leitura de Temperatura da CPU em User-Space sem Driver Ring-0 Próprio | Aceito | Sensores Térmicos (`collectors.py`, `main.py`) |
| [**ADR-0007**](./0007-tui-passiva-sem-threads-estilos-truecolor-e-configuracao-toml.md) | TUI Passiva sem Threads, Temas TrueColor e Configuração TOML | Aceito | Interface & Configuração (`main.py`, `ui.py`, `config.py`) |
| [**ADR-0008**](./0008-governanca-automatizada-quality-gate-e-sincronizacao-de-manual.md) | Governança Automatizada via Quality Gate e Sincronização de Manual | Aceito | Engenharia Contínua (`.agents/`) |

---

## Como Propor um Novo ADR

1. Crie um arquivo numerado sequencialmente em `docs/adr/` (ex.: `0009-titulo-curto.md`).
2. Use a estrutura padrão abaixo:
   - **Metadados:** `Status` (`Proposto` | `Aceito` | `Substituído`), `Data`, `Decisores`.
   - **1. Contexto e Problema**
   - **2. Decisão**
   - **3. Alternativas Consideradas**
   - **4. Consequências (Positivas e Trade-offs)**
   - **5. Referências no Código**
3. Adicione o novo ADR na tabela e no diagrama deste índice e registre a alteração em [`.agents/memory/CHANGELOG.md`](../../.agents/memory/CHANGELOG.md).
