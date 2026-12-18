from __future__ import annotations

import io
import unittest
from collections import deque

from rich.cells import cell_len
from rich.console import Console

from collectors import (
    CpuSnapshot,
    DiskPartitionSnapshot,
    DiskSnapshot,
    GpuSnapshot,
    MemorySnapshot,
    NetworkSnapshot,
    ProcessEntry,
    SelfTelemetry,
    SystemSnapshot,
    WatchlistEntry,
)
from config import BAR_STYLES, AppConfig, PanelsConfig, ThemeConfig
from ui import (
    DashboardRenderer,
    fmt_bytes,
    fmt_latency_ms,
    fmt_uptime,
    render_bar,
    render_sparkline,
    style_for_disk_latency,
    style_for_disk_rate,
)


def _sample_snapshot() -> SystemSnapshot:
    return SystemSnapshot(
        hostname="test-host",
        uptime_sec=3661.0,
        tick_count=1,
        cpu=CpuSnapshot(
            total_pct=25.0,
            per_core_pct=[20.0, 30.0, 25.0, 25.0],
            freq_current_mhz=3600.0,
            freq_max_mhz=4200.0,
            logical_cores=4,
            physical_cores=2,
            temp_c=55.0,
        ),
        memory=MemorySnapshot(
            ram_used_bytes=8 * 1024**3,
            ram_avail_bytes=8 * 1024**3,
            ram_total_bytes=16 * 1024**3,
            ram_pct=50.0,
            swap_used_bytes=512 * 1024**2,
            swap_total_bytes=4 * 1024**3,
            swap_pct=12.5,
        ),
        disks=DiskSnapshot(
            partitions=[
                DiskPartitionSnapshot("C:\\", "NTFS", 100 * 1024**3, 200 * 1024**3, 50.0)
            ],
            read_bytes_per_sec=1024.0,
            write_bytes_per_sec=2048.0,
        ),
        network=NetworkSnapshot(1024.0, 512.0, 100_000, 50_000),
        gpu=GpuSnapshot(available=False, devices=[]),
        top_processes=[
            ProcessEntry(1234, "python.exe", 12.5, 50 * 1024**2, 0.3, 4096.0),
        ],
        watchlist=[
            WatchlistEntry("python.exe", 1, 12.5, 50 * 1024**2, 0.3, True, 4096.0),
            WatchlistEntry("sqlservr.exe", 0, 0.0, 0, 0.0, False, 0.0),
        ],
        total_processes=100,
        self_telemetry=SelfTelemetry(pid=100, rss_mb=18.5, cpu_pct=0.25),
        cpu_history=deque([10.0, 25.0], maxlen=45),
        mem_history=deque([50.0], maxlen=45),
        net_recv_history=deque([1024.0], maxlen=45),
        net_sent_history=deque([512.0], maxlen=45),
        disk_read_history=deque([1024.0], maxlen=45),
        disk_write_history=deque([2048.0], maxlen=45),
        gpu_history=deque([0.0], maxlen=45),
    )


class TestUI(unittest.TestCase):
    def test_fmt_bytes_and_fmt_uptime(self) -> None:
        self.assertEqual(fmt_bytes(0), "0 B")
        self.assertEqual(fmt_bytes(-50), "0 B")
        self.assertEqual(fmt_bytes(512), "512 B")
        self.assertEqual(fmt_bytes(1536), "1.5 KB")
        self.assertEqual(fmt_bytes(2 * 1024 * 1024, "B/s"), "2.0 MB/s")

        self.assertEqual(fmt_uptime(3661), "01:01:01")
        self.assertEqual(fmt_uptime(90061), "1d 01:01:01")

    def test_render_sparkline(self) -> None:
        empty_hist: deque[float] = deque(maxlen=10)
        self.assertEqual(render_sparkline(empty_hist, width=8), "▁" * 8)

        hist = deque([0.0, 50.0, 100.0], maxlen=10)
        sp = render_sparkline(hist, width=10, max_val=100.0)
        self.assertEqual(len(sp), 10)
        self.assertTrue(sp.endswith("█"))

        auto_sp = render_sparkline(deque([5.0, 10.0], maxlen=5), width=5, max_val=None)
        self.assertEqual(len(auto_sp), 5)

    def test_render_bar_all_styles(self) -> None:
        for style_name in BAR_STYLES:
            thm = ThemeConfig(bar_style=style_name)
            for pct in (0.0, 50.0, 100.0):
                bar = render_bar(pct, 20, thm)
                self.assertEqual(len(bar.plain), 20)
                self.assertEqual(cell_len(bar.plain), 20)

    def test_style_for_disk_rate(self) -> None:
        thm = ThemeConfig(accent="cyan", warn="yellow", crit="red", muted="grey50")
        self.assertEqual(style_for_disk_rate(0.0, thm), "grey50")
        self.assertEqual(style_for_disk_rate(1024.0, thm), "bold cyan")
        self.assertEqual(style_for_disk_rate(15.0 * 1024**2, thm), "bold yellow")
        self.assertEqual(style_for_disk_rate(60.0 * 1024**2, thm), "bold red")

    def test_fmt_latency_ms_and_style_for_disk_latency(self) -> None:
        self.assertEqual(fmt_latency_ms(None), "N/D")
        self.assertEqual(fmt_latency_ms(0.0), "0.0 ms")
        self.assertEqual(fmt_latency_ms(2.34), "2.3 ms")
        self.assertEqual(fmt_latency_ms(14.8), "15 ms")

        thm = ThemeConfig(ok="green", warn="yellow", crit="red", muted="grey50")
        self.assertEqual(style_for_disk_latency(None, thm), "grey50")
        self.assertEqual(style_for_disk_latency(0.0, thm), "grey50")
        self.assertEqual(style_for_disk_latency(2.5, thm), "bold green")
        self.assertEqual(style_for_disk_latency(12.0, thm), "bold yellow")
        self.assertEqual(style_for_disk_latency(55.0, thm), "bold red")

    def test_disks_panel_compact_vs_detailed_mode(self) -> None:
        snap = _sample_snapshot()
        snap.disks = DiskSnapshot(
            partitions=[
                DiskPartitionSnapshot(
                    f"{drv}:\\",
                    "NTFS",
                    100 * 1024**3,
                    200 * 1024**3,
                    50.0,
                    active_pct=18.0,
                    read_bytes_per_sec=12 * 1024**2,
                    write_bytes_per_sec=4 * 1024**2,
                    avg_response_ms=3.4,
                )
                for drv in ("C", "D", "E", "F", "G", "H")
            ],
            read_bytes_per_sec=12 * 1024**2,
            write_bytes_per_sec=4 * 1024**2,
            total_active_pct=24.0,
        )

        buf = io.StringIO()
        console = Console(file=buf, width=190, height=45)

        compact_renderer = DashboardRenderer(AppConfig(disk_detailed=False))
        console.print(compact_renderer.render(snap))
        compact_out = buf.getvalue()
        self.assertIn("Ativ.%", compact_out)
        self.assertIn("FS", compact_out)
        self.assertIn("[d]Disco", compact_out)
        self.assertNotIn("[d]Disco+", compact_out)
        self.assertNotIn("Gravação", compact_out)
        self.assertNotIn("H:\\", compact_out)

        buf.seek(0)
        buf.truncate(0)
        detailed_renderer = DashboardRenderer(AppConfig(disk_detailed=True))
        console.print(detailed_renderer.render(snap))
        detailed_out = buf.getvalue()
        self.assertIn("Discos & I/O (Detalhado)", detailed_out)
        self.assertIn("Leitura", detailed_out)
        self.assertIn("Gravação", detailed_out)
        self.assertIn("Resp.", detailed_out)
        self.assertIn("[d]Disco+", detailed_out)
        self.assertIn("H:\\", detailed_out)
        self.assertNotIn("FS", detailed_out)

    def test_dashboard_renderer_full_and_all_panels_disabled(self) -> None:
        snap = _sample_snapshot()
        buf = io.StringIO()
        console = Console(file=buf, width=140, height=40)

        renderer = DashboardRenderer(AppConfig())
        console.print(renderer.render(snap))
        full_out = buf.getvalue()
        self.assertIn("wintop", full_out)
        self.assertIn("python.exe", full_out)
        self.assertIn("55°C", full_out)
        self.assertNotIn("🌡", full_out)

        buf.seek(0)
        buf.truncate(0)
        disabled_cfg = AppConfig(
            panels=PanelsConfig(False, False, False, False, False, False, False)
        )
        renderer.update_config(disabled_cfg)
        console.print(renderer.render(snap))
        disabled_out = buf.getvalue()
        self.assertIn("Todos os painéis estão desativados", disabled_out)


if __name__ == "__main__":
    unittest.main()
