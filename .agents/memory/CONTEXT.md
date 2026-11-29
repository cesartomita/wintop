# Memória de Contexto e Decisões Arquiteturais (`CONTEXT.md`)

Este diretório (`.agents/memory/`) funciona como a **memória persistente (Long-Term Memory & Decision Log)** para agentes de IA que atuam neste repositório (`wintop`).

## Como os Agentes de IA Devem Usar Esta Pasta
1. **Antes de iniciar alterações estruturais, de coleta ou de interface**: Consulte este arquivo (`CONTEXT.md`) e o [`CHANGELOG.md`](./CHANGELOG.md) para entender o histórico de decisões, o que já foi testado/descartado no Windows e como o estado atual de baixíssimo consumo (**~16,7 MB RAM** e **~0,34% CPU**) foi construído.
2. **Após concluir qualquer alteração relevante**: Registre uma nova entrada no topo da seção cronológica do [`CHANGELOG.md`](./CHANGELOG.md) documentando:
   - Data e título da mudança;
   - Contexto / motivação;
   - Arquivos modificados;
   - Impacto medido no orçamento de recursos (`RAM RSS < 40 MB` e `CPU < 0,5%`);
   - Notas de reversão (*Rollback*) caso o usuário queira desfazer a alteração no futuro.

---

## Decisões Arquiteturais Consolidadas (ADR)

> [!IMPORTANT]
> A documentação oficial, completa e versionada de todos os **Architecture Decision Records** no formato Michael Nygard reside em **[`docs/adr/README.md`](../../docs/adr/README.md)** (**ADR-0001** a **ADR-0008**). Abaixo está o resumo operacional rápido para agentes de IA:

- **ADR-0001 ([`0001-...md`](../../docs/adr/0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md))**: Escopo exclusivo Windows 10/11, monitor **somente-leitura para sempre**, orçamento rígido (`< 40,0 MB RAM`, `< 0,50% CPU`), zero WMI e zero `subprocess`.
- **ADR-0002 ([`0002-...md`](../../docs/adr/0002-filtro-rapido-de-permissao-e-cache-de-processos.md))**: Filtro rápido `_can_open_process_fast` (`0,002 ms`), `_denied_pids`, cache `_proc_cache`, I/O de disco por processo via `_psw.cext.proc_io_counters` e Top-K via `heapq.nlargest`.
- **ADR-0003 ([`0003-...md`](../../docs/adr/0003-descoberta-seletiva-de-servicos-protegidos-na-watchlist.md))**: Descoberta via `psutil.win_service_iter()` (SCM) habilitando `use_oneshot=True` apenas nos 1–2 PIDs protegidos da `watchlist`.
- **ADR-0004 ([`0004-...md`](../../docs/adr/0004-telemetria-de-gpu-nvidia-via-nvml-e-motores-wddm-via-pdh.md))**: Telemetria NVIDIA via `ctypes.WinDLL("nvml.dll")` + motores WDDM (`3D`, `Copy`, `V.Dec`, `V.Enc`) via `pdh.dll`; AMD/Intel registrados como *Proposto / Futuro*.
- **ADR-0005 ([`0005-...md`](../../docs/adr/0005-gestao-de-memoria-slots-deques-e-trim-de-working-set.md))**: `@dataclass(slots=True)` obrigatório, `deque(maxlen=N)`, limpeza de PIDs mortos e `_trim_working_set()` (`EmptyWorkingSet`) pós-warm-up + `finally: close()`.
- **ADR-0006 ([`0006-...md`](../../docs/adr/0006-leitura-de-temperatura-da-cpu-em-user-space-sem-driver-ring0.md))**: Zero driver *Ring-0* próprio; cascata de 6 fontes em User-Space (`.sensor`, Core Temp Ex, HWiNFO64 `b"SiWH"`, MSI Afterburner `b"MHAM"` offset `1320`, AIDA64 e ACPI PDH) + `--diag-temp`.
- **ADR-0007 ([`0007-...md`](../../docs/adr/0007-tui-passiva-sem-threads-estilos-truecolor-e-configuracao-toml.md))**: `Live(auto_refresh=False)`, sleep fatiado `80 ms` com `msvcrt.kbhit()`, parser `tomllib`, 7 temas TrueColor (`#f59e0b`, `ubuntu`) e 6 estilos de barra.
- **ADR-0008 ([`0008-...md`](../../docs/adr/0008-governanca-automatizada-quality-gate-e-sincronizacao-de-manual.md))**: Governança via skills `.agents/skills/` (`performance-guardrails`, `update-manual`, `preparador-open-source`) e memória persistente em `.agents/memory/`.

---

## Geração Reprodutível de Screenshots e GIF (`docs/assets/`)

Sempre que o layout da TUI (`ui.py`), cabeçalho ou temas mudarem, regenere os 4 PNGs e o `wintop-demo.gif` do `README.md` com:

```powershell
uv run --no-sync python .agents/skills/update-manual/scripts/generate_assets.py
```

- **Pipeline:** `DashboardRenderer` + Rich `Console(width=218, height=45, record=True)` → SVG sem moldura (`Cascadia Mono`) → HTML com barra autêntica do **Windows 11 Windows Terminal** (`wintop — Windows PowerShell`) → Chrome/Edge `--headless=new --screenshot` (`2677×1151 px`) → `ffmpeg` 2 passagens (`framerate=2.5`, `scale=1200:-1:flags=lanczos`, `palettegen=stats_mode=diff`).
- **Por que `218` colunas:** Garante que `VRAM: ... (3.5 GB/12.0 GB)`, `Memória` e `Procs: 250` caibam em linha única com folga.
- **Regra de privacidade:** O script usa exclusivamente dados sintéticos sanitizados (`workstation-01`, `NVIDIA GeForce RTX 4070`, processos genéricos), sem expor hostname ou aplicativos privados do usuário.
