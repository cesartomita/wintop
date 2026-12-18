# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "psutil>=5.9.8",
#     "rich>=13.7.0",
# ]
# ///
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from rich.console import Console
from rich.live import Live

from collectors import (
    SystemCollector,
    _WindowsCpuTempReader,
    ensure_msi_afterburner_running,
)
from config import AppConfig, load_config
from ui import DashboardRenderer

# Leitura não-bloqueante de teclado nativa do Windows (zero threads extras)
if sys.platform == "win32":
    import msvcrt
else:
    msvcrt = None  # type: ignore[assignment]


def _poll_key() -> str | None:
    """Lê tecla pressionada no console Windows sem bloquear e sem alocar threads."""
    if msvcrt is None or not msvcrt.kbhit():
        return None
    ch = msvcrt.getwch()
    # Teclas especiais (setas/função) enviam prefixo \x00 ou \xe0 seguido de outro código
    if ch in ("\x00", "\xe0"):
        if msvcrt.kbhit():
            msvcrt.getwch()
        return None
    if ch == "\x03":  # Ctrl+C
        raise KeyboardInterrupt
    return ch.lower()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="wintop",
        description="Monitor de recursos TUI ultra-leve (estilo btop) para Windows Terminal.",
    )
    default_cfg = Path(__file__).resolve().parent / "config.toml"
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=default_cfg,
        help="Caminho para o arquivo config.toml (padrão: ./config.toml)",
    )
    parser.add_argument(
        "--diag-temp",
        action="store_true",
        help="Diagnostica as 6 fontes de temperatura da CPU no Windows e encerra",
    )
    parser.add_argument(
        "--msi-afterburner",
        action="store_true",
        help="Inicia automaticamente o MSI Afterburner minimizado (/m) caso não esteja aberto",
    )
    return parser.parse_args()


def _run_temp_diagnostic(config: AppConfig, console: Console) -> int:
    from rich.table import Table  # noqa: PLC0415

    reader = _WindowsCpuTempReader()
    try:
        rows = reader.diagnose_sources(config.cpu_temp_file)
    finally:
        reader.close()

    tbl = Table(title="Diagnóstico de Temperatura da CPU (wintop)", show_lines=False)
    tbl.add_column("Fonte / Ordem de Prioridade", style="bold white")
    tbl.add_column("Estado", justify="center", width=8)
    tbl.add_column("Detalhe")

    active_found = False
    for source_name, ok, detail in rows:
        if ok:
            active_found = True
        badge = "[bold bright_green]ATIVO[/]" if ok else "[grey50]INATIVO[/]"
        style = "bright_green" if ok else "grey70"
        tbl.add_row(source_name, badge, f"[{style}]{detail}[/]")

    console.print(tbl)
    if not active_found:
        console.print(
            "\n[bold #f59e0b]Por que aparece 'N/D'?[/]\n"
            "  • O Windows bloqueia leitura direta de sensores AMD Ryzen / Intel MSR em modo usuário.\n"
            "  • Ative uma das opções abaixo em segundo plano (sem reiniciar o wintop):\n"
            "    1. [bold]MSI Afterburner[/]: abra-o e, em [italic]Configurações → Monitoramento[/], marque [bold]Temperatura da CPU[/].\n"
            "    2. [bold]HWiNFO64[/]: abra no modo [italic]Sensors-only[/] com [bold]Shared Memory Support[/] marcado nas configurações.\n"
            "    3. [bold]Core Temp[/] ou [bold]AIDA64[/]: abra minimizado na bandeja.\n"
            "    4. [bold]Permissão igual[/]: se o programa de monitoramento rodar como Administrador, rode o terminal também como Admin."
        )
    return 0


def main() -> int:
    args = parse_args()
    cfg_path: Path = args.config

    config = load_config(cfg_path)
    console = Console()
    msi_status_msg = ""
    if args.msi_afterburner or config.auto_start_msi_afterburner:
        console.print("[grey70]Verificando / iniciando MSI Afterburner (/m)...[/]")
        _ok, msi_status_msg = ensure_msi_afterburner_running()

    if args.diag_temp:
        if msi_status_msg:
            console.print(f"[bold bright_cyan]• {msi_status_msg}[/]")
        return _run_temp_diagnostic(config, console)

    collector = SystemCollector(config)
    renderer = DashboardRenderer(config)

    status_clear_at = 0.0
    if msi_status_msg:
        renderer.status_message = msi_status_msg
        status_clear_at = time.perf_counter() + 4.0

    try:
        # auto_refresh=False elimina a thread interna do Rich (que redesenharia a tela 4x/seg),
        # garantindo orçamento < 0.5% de CPU e < 40 MB de RAM.
        with Live(
            console=console,
            screen=True,
            auto_refresh=False,
            transient=True,
        ) as live:
            while True:
                cycle_start = time.perf_counter()

                if renderer.status_message and cycle_start >= status_clear_at:
                    renderer.status_message = ""

                snapshot = collector.collect()
                live.update(renderer.render(snapshot), refresh=True)
                last_size = console.size

                # Aguarda próximo ciclo em fatias leves para responder a teclas e resize imediatamente
                target_end = cycle_start + config.refresh_rate_sec
                while True:
                    now = time.perf_counter()
                    remaining = target_end - now
                    if remaining <= 0:
                        break

                    key = _poll_key()
                    if key == "q":
                        return 0
                    if key == "r":
                        config = load_config(cfg_path)
                        collector.update_config(config)
                        renderer.update_config(config)
                        renderer.status_message = "Config recarregado!"
                        status_clear_at = time.perf_counter() + 2.5
                        break
                    if key == "s":
                        new_sort = config.toggle_sort_by()
                        collector.resort_snapshot_processes(snapshot)
                        renderer.status_message = f"Ordenando por {new_sort.upper()}"
                        status_clear_at = time.perf_counter() + 2.0
                        live.update(renderer.render(snapshot), refresh=True)
                        continue
                    if key == "t":
                        theme_label = config.cycle_theme()
                        renderer.status_message = f"Tema: {theme_label}"
                        status_clear_at = time.perf_counter() + 2.5
                        live.update(renderer.render(snapshot), refresh=True)
                        continue
                    if key == "b":
                        bar_label = config.cycle_bar_style()
                        renderer.status_message = f"Barra: {bar_label}"
                        status_clear_at = time.perf_counter() + 2.5
                        live.update(renderer.render(snapshot), refresh=True)
                        continue
                    if key == "d":
                        detailed = config.toggle_disk_detailed()
                        renderer.status_message = (
                            "Discos: Detalhado" if detailed else "Discos: Compacto"
                        )
                        status_clear_at = time.perf_counter() + 2.5
                        live.update(renderer.render(snapshot), refresh=True)
                        continue

                    # Redesenha imediatamente se o usuário redimensionar o Windows Terminal
                    current_size = console.size
                    if current_size != last_size:
                        last_size = current_size
                        live.update(renderer.render(snapshot), refresh=True)

                    time.sleep(min(0.08, remaining))

    except KeyboardInterrupt:
        return 0
    finally:
        collector.close()


if __name__ == "__main__":
    raise SystemExit(main())
