from __future__ import annotations

from collections import deque
from rich import box
from rich.align import Align
from rich.console import RenderableType
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from collectors import SystemSnapshot
from config import AppConfig, ThemeConfig

_SPARK_CHARS = "▁▂▃▄▅▆▇█"


def fmt_bytes(num_bytes: float, suffix: str = "B") -> str:
    """Formata bytes em unidade legível (KB, MB, GB, TB) com custo mínimo."""
    val = float(max(0.0, num_bytes))
    for unit in ("", "K", "M", "G", "T"):
        if val < 1024.0:
            if unit == "":
                return f"{int(val)} {suffix}"
            return f"{val:.1f} {unit}{suffix}"
        val /= 1024.0
    return f"{val:.1f} P{suffix}"


def fmt_uptime(seconds: float) -> str:
    total = int(max(0.0, seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours:02d}:{mins:02d}:{secs:02d}"
    return f"{hours:02d}:{mins:02d}:{secs:02d}"


def render_sparkline(
    history: deque[float], width: int = 30, max_val: float | None = 100.0
) -> str:
    if width <= 0:
        return ""
    if not history:
        return "▁" * width

    items = list(history)[-width:]
    ceil = max_val if (max_val is not None and max_val > 0) else max(items, default=1.0)
    if ceil <= 0:
        ceil = 1.0

    last_idx = len(_SPARK_CHARS) - 1
    chars = [
        _SPARK_CHARS[min(last_idx, max(0, int((v / ceil) * last_idx + 0.49)))]
        for v in items
    ]
    pad = width - len(chars)
    if pad > 0:
        return ("▁" * pad) + "".join(chars)
    return "".join(chars)


def render_bar(pct: float, width: int, theme: ThemeConfig) -> Text:
    clamped = min(100.0, max(0.0, pct))
    filled = int(round((clamped / 100.0) * width))
    empty = max(0, width - filled)
    color = theme.color_for_percent(clamped)
    empty_style = "grey30" if theme.bar_empty in ("─", "·") else theme.muted

    txt = Text()
    if filled:
        txt.append(theme.bar_fill * filled, style=f"bold {color}")
    if empty:
        txt.append(theme.bar_empty * empty, style=empty_style)
    return txt


def style_for_disk_rate(bps: float, theme: ThemeConfig) -> str:
    """Retorna estilo semântico para taxa de I/O de disco por processo."""
    if bps < 100.0:
        return theme.muted
    if bps >= 50.0 * 1024.0 * 1024.0:
        return f"bold {theme.crit}"
    if bps >= 10.0 * 1024.0 * 1024.0:
        return f"bold {theme.warn}"
    return f"bold {theme.accent}"


def fmt_latency_ms(ms: float | None) -> str:
    """Formata tempo médio de resposta de disco em milissegundos."""
    if ms is None:
        return "N/D"
    val = max(0.0, float(ms))
    if val < 10.0:
        return f"{val:.1f} ms"
    return f"{val:.0f} ms"


def style_for_disk_latency(ms: float | None, theme: ThemeConfig) -> str:
    """Retorna estilo semântico para tempo médio de resposta de disco (ms)."""
    if ms is None or ms < 0.05:
        return theme.muted
    if ms >= 50.0:
        return f"bold {theme.crit}"
    if ms >= 10.0:
        return f"bold {theme.warn}"
    return f"bold {theme.ok}"


class DashboardRenderer:
    """Constrói o layout Rich adaptativo conforme os painéis ativos no config.toml."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.status_message: str = ""

    def update_config(self, config: AppConfig) -> None:
        self.config = config

    def render(self, snap: SystemSnapshot) -> RenderableType:
        root = Layout(name="root")
        header = self._build_header(snap)

        p = self.config.panels
        show_gpu = p.gpu and (snap.gpu.available or self.config.show_empty_gpu)

        # Linha 1: CPU, Memória, GPU
        top_panels: list[Layout] = []
        if p.cpu:
            top_panels.append(Layout(self._build_cpu_panel(snap), name="cpu", ratio=3))
        if p.memory:
            top_panels.append(
                Layout(self._build_memory_panel(snap), name="memory", ratio=2)
            )
        if show_gpu:
            top_panels.append(Layout(self._build_gpu_panel(snap), name="gpu", ratio=2))

        # Linha 2: Discos, Rede
        mid_panels: list[Layout] = []
        disk_ratio = 7 if self.config.disk_detailed else 3
        net_ratio = 3 if self.config.disk_detailed else 2
        if p.disks:
            mid_panels.append(
                Layout(self._build_disks_panel(snap), name="disks", ratio=disk_ratio)
            )
        if p.network:
            mid_panels.append(
                Layout(self._build_network_panel(snap), name="network", ratio=net_ratio)
            )

        # Linha 3: Top Processos, Watchlist
        bot_panels: list[Layout] = []
        if p.top_processes:
            bot_panels.append(
                Layout(
                    self._build_top_processes_panel(snap),
                    name="top_processes",
                    ratio=3,
                )
            )
        if p.watchlist:
            bot_panels.append(
                Layout(self._build_watchlist_panel(snap), name="watchlist", ratio=2)
            )

        rows: list[Layout] = []
        if top_panels:
            row_top = Layout(name="row_top", ratio=3)
            row_top.split_row(*top_panels)
            rows.append(row_top)

        if mid_panels:
            row_mid = Layout(
                name="row_mid", ratio=3 if self.config.disk_detailed else 2
            )
            row_mid.split_row(*mid_panels)
            rows.append(row_mid)

        if bot_panels:
            row_bot = Layout(name="row_bot", ratio=4)
            row_bot.split_row(*bot_panels)
            rows.append(row_bot)

        if not rows:
            empty_msg = Panel(
                Align.center(
                    Text(
                        "Todos os painéis estão desativados no config.toml.\n"
                        "Habilite ao menos um painel em [panels] e pressione 'r' para recarregar.",
                        style=self.config.theme.warn,
                        justify="center",
                    ),
                    vertical="middle",
                ),
                title="[b]wintop[/b]",
                border_style=self.config.theme.border,
                box=box.ROUNDED,
            )
            root.split_column(
                Layout(header, name="header", size=3),
                Layout(empty_msg, name="body", ratio=1),
            )
            return root

        body = Layout(name="body", ratio=1)
        body.split_column(*rows)
        root.split_column(
            Layout(header, name="header", size=3),
            body,
        )
        return root

    def _build_header(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        grid = Table.grid(expand=True)
        grid.add_column(justify="left", ratio=2)
        grid.add_column(justify="center", ratio=3)
        grid.add_column(justify="right", ratio=2)

        left = Text()
        left.append("⚡ wintop ", style=f"bold {thm.accent}")
        left.append(f"│ {snap.hostname} ", style="bold white")
        left.append(f"│ Up: {fmt_uptime(snap.uptime_sec)} ", style=thm.muted)
        left.append(f"│ Procs: {snap.total_processes}", style=thm.muted)

        center = Text()
        if self.config.sort_by == "memory":
            sort_label = "RAM"
        elif self.config.sort_by == "disk":
            sort_label = "DISCO"
        else:
            sort_label = "CPU%"
        center.append("[q]", style=f"bold {thm.accent}")
        center.append("Sair ", style="white")
        center.append("[r]", style=f"bold {thm.accent}")
        center.append("Reload ", style="white")
        center.append("[s]", style=f"bold {thm.accent}")
        center.append(f"Sort:{sort_label} ", style="white")
        center.append("[t]", style=f"bold {thm.accent}")
        center.append(f"Tema:{thm.name} ", style="white")
        center.append("[b]", style=f"bold {thm.accent}")
        center.append(f"Barra:{thm.bar_fill}{thm.bar_empty}", style="white")
        center.append(" [d]", style=f"bold {thm.accent}")
        center.append(
            "Disco+" if self.config.disk_detailed else "Disco",
            style="white",
        )
        if self.status_message:
            center.append(f" • {self.status_message}", style=f"bold {thm.ok}")

        st = snap.self_telemetry
        ram_style = thm.ok if st.rss_mb < 40.0 else thm.warn
        cpu_style = thm.ok if st.cpu_pct < 0.5 else thm.warn
        right = Text()
        right.append("self: ", style=thm.muted)
        right.append(f"{st.rss_mb:.1f} MB", style=f"bold {ram_style}")
        right.append(" │ ", style=thm.muted)
        right.append(f"{st.cpu_pct:.2f}% CPU", style=f"bold {cpu_style}")

        grid.add_row(left, center, right)
        return Panel(
            grid,
            style="white",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_cpu_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        cpu = snap.cpu
        total_color = thm.color_for_percent(cpu.total_pct)

        tbl = Table.grid(expand=True, padding=(0, 1))
        tbl.add_column(ratio=1)

        # Linha 1: Uso Total + Barra + Frequência
        top_line = Table.grid(expand=True)
        top_line.add_column(justify="left", ratio=1)
        top_line.add_column(justify="right")

        head_left = Text("Total: ", style="bold white")
        head_left.append_text(render_bar(cpu.total_pct, 18, thm))
        head_left.append(f" {cpu.total_pct:5.1f}%", style=f"bold {total_color}")

        freq_str = (
            f"{cpu.freq_current_mhz / 1000.0:.2f} GHz"
            if cpu.freq_current_mhz > 0
            else "N/A"
        )
        head_right = Text(
            f"{cpu.physical_cores}C/{cpu.logical_cores}T │ {freq_str} │ ",
            style=thm.muted,
        )
        if cpu.temp_c is not None:
            t_col = thm.color_for_percent(cpu.temp_c)
            head_right.append(f"{cpu.temp_c:.0f}°C", style=f"bold {t_col}")
        else:
            head_right.append("N/D", style=thm.muted)

        top_line.add_row(head_left, head_right)
        tbl.add_row(top_line)

        # Linha 2: Sparkline histórico
        spark = render_sparkline(
            snap.cpu_history, width=min(45, self.config.history_size), max_val=100.0
        )
        spark_line = Text("Hist:  ", style=thm.muted)
        spark_line.append(spark, style=total_color)
        tbl.add_row(spark_line)

        # Grade compacta de núcleos lógicos
        cores = cpu.per_core_pct
        n_cores = len(cores)
        cols = 4 if n_cores >= 16 else (3 if n_cores >= 9 else 2)
        core_grid = Table.grid(expand=True, padding=(0, 1))
        for _ in range(cols):
            core_grid.add_column(ratio=1)

        row_cells: list[Text] = []
        bar_w = 5 if cols >= 4 else 7
        for idx, c_pct in enumerate(cores):
            c_col = thm.color_for_percent(c_pct)
            cell = Text(f"C{idx:02d} ", style=thm.muted)
            cell.append_text(render_bar(c_pct, bar_w, thm))
            cell.append(f" {c_pct:3.0f}%", style=c_col)
            row_cells.append(cell)
            if len(row_cells) == cols:
                core_grid.add_row(*row_cells)
                row_cells = []
        if row_cells:
            while len(row_cells) < cols:
                row_cells.append(Text(""))
            core_grid.add_row(*row_cells)

        tbl.add_row(core_grid)

        return Panel(
            tbl,
            title=f"[bold {thm.accent}]CPU[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_memory_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        mem = snap.memory
        ram_col = thm.color_for_percent(mem.ram_pct)
        swap_col = thm.color_for_percent(mem.swap_pct)

        tbl = Table.grid(expand=True, padding=(0, 0))
        tbl.add_column(ratio=1)

        ram_hdr = Text("RAM:  ", style="bold white")
        ram_hdr.append_text(render_bar(mem.ram_pct, 16, thm))
        ram_hdr.append(f" {mem.ram_pct:5.1f}%", style=f"bold {ram_col}")
        tbl.add_row(ram_hdr)

        tbl.add_row(
            Text(
                f"      Usado: {fmt_bytes(mem.ram_used_bytes)} / {fmt_bytes(mem.ram_total_bytes)} "
                f"(Livre: {fmt_bytes(mem.ram_avail_bytes)})",
                style=thm.muted,
            )
        )

        spark = render_sparkline(
            snap.mem_history, width=min(36, self.config.history_size), max_val=100.0
        )
        spark_line = Text("Hist: ", style=thm.muted)
        spark_line.append(spark, style=ram_col)
        tbl.add_row(spark_line)

        swap_hdr = Text("Swap: ", style="bold white")
        swap_hdr.append_text(render_bar(mem.swap_pct, 16, thm))
        swap_hdr.append(f" {mem.swap_pct:5.1f}%", style=f"bold {swap_col}")
        tbl.add_row(swap_hdr)

        tbl.add_row(
            Text(
                f"      Usado: {fmt_bytes(mem.swap_used_bytes)} / {fmt_bytes(mem.swap_total_bytes)}",
                style=thm.muted,
            )
        )

        return Panel(
            tbl,
            title=f"[bold {thm.accent}]Memória[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_gpu_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        gpu = snap.gpu
        if not gpu.available or not gpu.devices:
            return Panel(
                Text("GPU NVIDIA não detectada / pynvml ausente", style=thm.muted),
                title=f"[bold {thm.accent}]GPU[/]",
                border_style=thm.border,
                box=box.ROUNDED,
            )

        tbl = Table.grid(expand=True, padding=(0, 0))
        tbl.add_column(ratio=1)

        for dev in gpu.devices:
            m_col = thm.color_for_percent(dev.mem_pct)
            t_col = thm.color_for_percent(float(dev.temp_c))
            bus_col = thm.color_for_percent(dev.mem_ctrl_pct)

            hdr_line = Text(f"[{dev.index}] {dev.name}", style="bold white")
            tbl.add_row(hdr_line)

            tele_line = Text("Temp: ", style=thm.muted)
            tele_line.append(f"{dev.temp_c}°C", style=f"bold {t_col}")
            tele_line.append(" │ Fan: ", style=thm.muted)
            tele_line.append(f"{dev.fan_pct}%", style=f"bold {thm.accent}")
            tele_line.append(" │ Pwr: ", style=thm.muted)
            tele_line.append(f"{dev.power_watts:.0f}W", style="bold white")
            tele_line.append(" │ Bus: ", style=thm.muted)
            tele_line.append(f"{dev.mem_ctrl_pct:.0f}%", style=f"bold {bus_col}")
            tbl.add_row(tele_line)

            bar_w = 22
            for label, pct in (
                ("3D:", dev.eng_3d_pct),
                ("Copy:", dev.eng_copy_pct),
                ("V.Dec:", dev.eng_vdec_pct),
                ("V.Enc:", dev.eng_venc_pct),
            ):
                col = thm.color_for_percent(pct)
                row_txt = Text(f"{label:<7}", style=thm.muted)
                row_txt.append_text(render_bar(pct, bar_w, thm))
                row_txt.append(f" {pct:5.1f}%", style=f"bold {col}")
                tbl.add_row(row_txt)

            line_vram = Text("VRAM:  ", style=thm.muted)
            line_vram.append_text(render_bar(dev.mem_pct, bar_w, thm))
            line_vram.append(
                f" {dev.mem_pct:5.1f}% ({fmt_bytes(dev.mem_used_bytes)}/{fmt_bytes(dev.mem_total_bytes)})",
                style=m_col,
            )
            tbl.add_row(line_vram)

        spark = render_sparkline(
            snap.gpu_history, width=min(36, self.config.history_size), max_val=100.0
        )
        s_txt = Text("Hist:  ", style=thm.muted)
        s_txt.append(spark, style=thm.accent)
        tbl.add_row(s_txt)

        return Panel(
            tbl,
            title=f"[bold {thm.accent}]GPU NVIDIA[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_disks_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        dsk = snap.disks
        detailed = self.config.disk_detailed

        wrapper = Table.grid(expand=True, padding=(0, 1))
        wrapper.add_column(ratio=1)

        io_line = Text()
        io_line.append("I/O Leitura: ", style=thm.muted)
        io_line.append(
            f"{fmt_bytes(dsk.read_bytes_per_sec, 'B/s'):>10} ",
            style=f"bold {thm.ok}",
        )
        io_line.append(
            render_sparkline(snap.disk_read_history, width=14, max_val=None),
            style=thm.ok,
        )
        io_line.append("  │  Escrita: ", style=thm.muted)
        io_line.append(
            f"{fmt_bytes(dsk.write_bytes_per_sec, 'B/s'):>10} ",
            style=f"bold {thm.accent}",
        )
        io_line.append(
            render_sparkline(snap.disk_write_history, width=14, max_val=None),
            style=thm.accent,
        )
        io_line.append("  │  Ativ.: ", style=thm.muted)
        if dsk.total_active_pct is None:
            io_line.append("N/D", style=thm.muted)
        else:
            tot_style = (
                thm.muted
                if dsk.total_active_pct < 0.5
                else f"bold {thm.color_for_percent(dsk.total_active_pct)}"
            )
            io_line.append(f"{dsk.total_active_pct:3.0f}%", style=tot_style)
        wrapper.add_row(io_line)

        part_tbl = Table(
            box=None,
            expand=True,
            show_header=True,
            header_style=f"bold {thm.accent}",
            padding=(0, 1),
            collapse_padding=True,
            pad_edge=False,
        )
        if detailed:
            part_tbl.add_column("Unid.", width=5, no_wrap=True)
            part_tbl.add_column("Uso", width=11, no_wrap=True)
            part_tbl.add_column("%", justify="right", width=6, no_wrap=True)
            part_tbl.add_column("Usado / Total", justify="right", no_wrap=True)
            part_tbl.add_column("Ativ.%", justify="right", width=6, no_wrap=True)
            part_tbl.add_column("Leitura", justify="right", width=10, no_wrap=True)
            part_tbl.add_column("Gravação", justify="right", width=10, no_wrap=True)
            part_tbl.add_column("Resp.", justify="right", width=8, no_wrap=True)
            bar_w = 10
            max_rows = 8
            title = f"[bold {thm.accent}]Discos & I/O[/] [{thm.muted}](Detalhado)[/]"
        else:
            part_tbl.add_column("Unid.", width=6, no_wrap=True)
            part_tbl.add_column("FS", width=6, style=thm.muted, no_wrap=True)
            part_tbl.add_column("Uso", width=15, no_wrap=True)
            part_tbl.add_column("%", justify="right", width=6, no_wrap=True)
            part_tbl.add_column("Usado / Total", justify="right", no_wrap=True)
            part_tbl.add_column("Ativ.%", justify="right", width=6, no_wrap=True)
            bar_w = 14
            max_rows = 5
            title = f"[bold {thm.accent}]Discos & I/O[/]"

        for pt in dsk.partitions[:max_rows]:
            p_col = thm.color_for_percent(pt.pct)
            if pt.active_pct is None:
                act_cell = Text("N/D", style=thm.muted)
            elif pt.active_pct < 0.5:
                act_cell = Text("  0%", style=thm.muted)
            else:
                act_cell = Text(
                    f"{pt.active_pct:3.0f}%",
                    style=f"bold {thm.color_for_percent(pt.active_pct)}",
                )

            if detailed:
                part_tbl.add_row(
                    Text(pt.mountpoint, style="bold white"),
                    render_bar(pt.pct, bar_w, thm),
                    Text(f"{pt.pct:4.1f}%", style=f"bold {p_col}"),
                    Text(
                        f"{fmt_bytes(pt.used_bytes)} / {fmt_bytes(pt.total_bytes)}",
                        style=thm.muted,
                    ),
                    act_cell,
                    Text(
                        fmt_bytes(pt.read_bytes_per_sec, "B/s"),
                        style=style_for_disk_rate(pt.read_bytes_per_sec, thm),
                    ),
                    Text(
                        fmt_bytes(pt.write_bytes_per_sec, "B/s"),
                        style=style_for_disk_rate(pt.write_bytes_per_sec, thm),
                    ),
                    Text(
                        fmt_latency_ms(pt.avg_response_ms),
                        style=style_for_disk_latency(pt.avg_response_ms, thm),
                    ),
                )
            else:
                part_tbl.add_row(
                    Text(pt.mountpoint, style="bold white"),
                    pt.fstype,
                    render_bar(pt.pct, bar_w, thm),
                    Text(f"{pt.pct:4.1f}%", style=f"bold {p_col}"),
                    Text(
                        f"{fmt_bytes(pt.used_bytes)} / {fmt_bytes(pt.total_bytes)}",
                        style=thm.muted,
                    ),
                    act_cell,
                )

        wrapper.add_row(part_tbl)
        return Panel(
            wrapper,
            title=title,
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_network_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        net = snap.network

        tbl = Table.grid(expand=True, padding=(0, 0))
        tbl.add_column(ratio=1)

        dl_line = Text("▼ Download: ", style="bold white")
        dl_line.append(
            f"{fmt_bytes(net.recv_bytes_per_sec, 'B/s'):>11}",
            style=f"bold {thm.ok}",
        )
        dl_line.append(
            f"  (Total: {fmt_bytes(net.total_recv_bytes)})",
            style=thm.muted,
        )
        tbl.add_row(dl_line)

        dl_spark = Text("  ", style=thm.muted)
        dl_spark.append(
            render_sparkline(
                snap.net_recv_history,
                width=min(36, self.config.history_size),
                max_val=None,
            ),
            style=thm.ok,
        )
        tbl.add_row(dl_spark)

        ul_line = Text("▲ Upload:   ", style="bold white")
        ul_line.append(
            f"{fmt_bytes(net.sent_bytes_per_sec, 'B/s'):>11}",
            style=f"bold {thm.accent}",
        )
        ul_line.append(
            f"  (Total: {fmt_bytes(net.total_sent_bytes)})",
            style=thm.muted,
        )
        tbl.add_row(ul_line)

        ul_spark = Text("  ", style=thm.muted)
        ul_spark.append(
            render_sparkline(
                snap.net_sent_history,
                width=min(36, self.config.history_size),
                max_val=None,
            ),
            style=thm.accent,
        )
        tbl.add_row(ul_spark)

        return Panel(
            tbl,
            title=f"[bold {thm.accent}]Rede[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_top_processes_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        sort_mode = self.config.sort_by
        cpu_hdr = "CPU% ▼" if sort_mode == "cpu" else "CPU%"
        mem_hdr = "RAM ▼" if sort_mode == "memory" else "RAM"
        dsk_hdr = "DISCO ▼" if sort_mode == "disk" else "DISCO"

        tbl = Table(
            box=None,
            expand=True,
            show_header=True,
            header_style=f"bold {thm.accent}",
            padding=(0, 1),
        )
        tbl.add_column("PID", justify="right", width=7, style=thm.muted)
        tbl.add_column("Processo", ratio=1, no_wrap=True)
        tbl.add_column(cpu_hdr, justify="right", width=8)
        tbl.add_column(mem_hdr, justify="right", width=10)
        tbl.add_column("MEM%", justify="right", width=6)
        tbl.add_column(dsk_hdr, justify="right", width=11)

        for proc in snap.top_processes:
            c_col = thm.color_for_percent(proc.cpu_pct)
            m_col = thm.color_for_percent(proc.mem_pct)
            d_style = style_for_disk_rate(proc.disk_bytes_per_sec, thm)
            tbl.add_row(
                str(proc.pid),
                Text(proc.name, style="white"),
                Text(f"{proc.cpu_pct:5.1f}%", style=f"bold {c_col}"),
                Text(fmt_bytes(proc.rss_bytes), style=m_col),
                Text(f"{proc.mem_pct:4.1f}%", style=thm.muted),
                Text(fmt_bytes(proc.disk_bytes_per_sec, "B/s"), style=d_style),
            )

        cadence_s = self.config.refresh_rate_sec * self.config.process_every_n_ticks
        return Panel(
            tbl,
            title=f"[bold {thm.accent}]Top Processos[/] [{thm.muted}]({cadence_s:.0f}s)[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def _build_watchlist_panel(self, snap: SystemSnapshot) -> Panel:
        thm = self.config.theme
        tbl = Table(
            box=None,
            expand=True,
            show_header=True,
            header_style=f"bold {thm.accent}",
            padding=(0, 1),
            collapse_padding=True,
            pad_edge=False,
        )
        tbl.add_column("Aplicação", ratio=1, min_width=13, no_wrap=True)
        tbl.add_column("Inst.", justify="right", no_wrap=True)
        tbl.add_column("Σ CPU%", justify="right", no_wrap=True)
        tbl.add_column("Σ RAM", justify="right", no_wrap=True)
        tbl.add_column("Σ DISCO", justify="right", no_wrap=True)
        tbl.add_column("Status", justify="center", no_wrap=True)

        for item in snap.watchlist:
            if item.active:
                c_col = thm.color_for_percent(item.cpu_pct)
                m_col = thm.color_for_percent(item.mem_pct)
                d_style = style_for_disk_rate(item.disk_bytes_per_sec, thm)
                tbl.add_row(
                    Text(item.target_name, style="bold white"),
                    Text(f"[{item.instances}]", style=thm.accent),
                    Text(f"{item.cpu_pct:5.1f}%", style=f"bold {c_col}"),
                    Text(fmt_bytes(item.rss_bytes), style=m_col),
                    Text(fmt_bytes(item.disk_bytes_per_sec, "B/s"), style=d_style),
                    Text("ATIVO", style=f"bold {thm.ok}"),
                )
            else:
                tbl.add_row(
                    Text(item.target_name, style=thm.muted),
                    Text("[0]", style=thm.muted),
                    Text("  0.0%", style=thm.muted),
                    Text("0 B", style=thm.muted),
                    Text("0 B/s", style=thm.muted),
                    Text("INATIVO", style=thm.muted),
                )

        return Panel(
            tbl,
            title=f"[bold {thm.accent}]Watchlist (Soma por App)[/]",
            border_style=thm.border,
            box=box.ROUNDED,
            padding=(0, 1),
        )
