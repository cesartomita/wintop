"""
Gerador portátil de screenshots PNG e GIF animado (`docs/assets/`) para o `wintop`.

Uso:
    uv run --no-sync python .agents/skills/update-manual/scripts/generate_assets.py

Pré-requisitos no Windows:
  - Google Chrome ou Microsoft Edge instalado (headless screenshot)
  - `ffmpeg` disponível no PATH (compilação do GIF em 2 passagens)

Características garantidas:
  - Telemetria 100% sanitizada (`workstation-01`, processos e GPU genéricos)
  - Console 218×45 (evita quebra de linha em `VRAM` e `Procs`)
  - Chrome visual autêntico do Windows Terminal (Windows 11) + fonte `Cascadia Mono`
"""
from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from rich.console import Console
from rich.terminal_theme import TerminalTheme

REPO_ROOT = Path(__file__).resolve().parents[4]
ASSETS_DIR = REPO_ROOT / "docs" / "assets"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from collectors import (  # noqa: E402
    CpuSnapshot,
    DiskPartitionSnapshot,
    DiskSnapshot,
    GpuDeviceSnapshot,
    GpuSnapshot,
    MemorySnapshot,
    NetworkSnapshot,
    ProcessEntry,
    SelfTelemetry,
    SystemSnapshot,
    WatchlistEntry,
)
from config import AppConfig  # noqa: E402
from ui import DashboardRenderer  # noqa: E402

WINDOWS_TERMINAL_THEME = TerminalTheme(
    background=(12, 12, 12),
    foreground=(229, 231, 235),
    normal=[
        (12, 12, 12),
        (197, 15, 31),
        (19, 161, 14),
        (193, 156, 0),
        (0, 55, 218),
        (136, 23, 152),
        (58, 150, 221),
        (204, 204, 204),
    ],
    bright=[
        (118, 118, 118),
        (231, 72, 86),
        (22, 198, 12),
        (249, 241, 165),
        (59, 120, 255),
        (180, 0, 158),
        (97, 214, 214),
        (242, 242, 242),
    ],
)

THEME_SCHEDULE: list[tuple[int, int, str, str]] = [
    (0, 4, "default", ""),
    (5, 9, "btop_line", "Tema: btop_line [━─]"),
    (10, 14, "ubuntu", "Tema: ubuntu [●○]"),
    (15, 19, "tokyo_night", "Tema: tokyo_night [━─]"),
    (20, 24, "cyberpunk", "Tema: cyberpunk [■·]"),
    (25, 29, "dracula", "Tema: dracula [▓░]"),
]

FRAMELESS_SVG_FORMAT = """<svg class="rich-terminal" viewBox="0 0 {terminal_width} {terminal_height}" xmlns="http://www.w3.org/2000/svg">
    <style>
    .{unique_id}-matrix {{
        font-family: "Cascadia Mono", "Consolas", "Segoe UI Symbol", monospace;
        font-size: {char_height}px;
        line-height: {line_height}px;
        font-variant-east-asian: full-width;
    }}
    {styles}
    </style>
    <defs>
    <clipPath id="{unique_id}-clip-terminal">
      <rect x="0" y="0" width="{terminal_width}" height="{terminal_height}" />
    </clipPath>
    {lines}
    </defs>
    <rect x="0" y="0" width="{terminal_width}" height="{terminal_height}" fill="#0c0c0c" />
    <g clip-path="url(#{unique_id}-clip-terminal)">
    {backgrounds}
    <g class="{unique_id}-matrix">
    {matrix}
    </g>
    </g>
</svg>
"""

WIN11_TERMINAL_HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #0c0c0c;
    overflow: hidden;
    font-family: "Segoe UI", system-ui, sans-serif;
  }}
  .wt-window {{
    width: {win_w}px;
    height: {win_h}px;
    background: #0c0c0c;
    border: 1px solid #3c3c3c;
    border-radius: 8px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .wt-titlebar {{
    height: 40px;
    background: #2c2c2c;
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    user-select: none;
  }}
  .wt-tabs {{
    display: flex;
    align-items: flex-end;
    height: 100%;
    padding-left: 8px;
  }}
  .wt-tab {{
    height: 32px;
    min-width: 280px;
    background: #0c0c0c;
    border-radius: 8px 8px 0 0;
    padding: 0 12px;
    display: flex;
    align-items: center;
    gap: 10px;
    color: #f3f3f3;
    font-size: 13px;
    font-weight: 500;
  }}
  .wt-tab-close {{
    margin-left: auto;
    color: #c8c8c8;
    display: flex;
    align-items: center;
  }}
  .wt-newtab {{
    height: 32px;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 0 10px;
    color: #e5e5e5;
  }}
  .wt-divider {{
    width: 1px;
    height: 16px;
    background: #444444;
    margin: 0 2px;
  }}
  .wt-controls {{
    display: flex;
    height: 40px;
  }}
  .wt-btn {{
    width: 46px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #e5e5e5;
  }}
  .wt-body {{
    padding: 6px 8px;
    background: #0c0c0c;
  }}
  svg.rich-terminal {{
    display: block;
  }}
</style>
</head>
<body>
  <div class="wt-window">
    <div class="wt-titlebar">
      <div class="wt-tabs">
        <div class="wt-tab">
          <svg width="16" height="16" viewBox="0 0 16 16">
            <rect x="1" y="2" width="14" height="12" rx="2" fill="#1b6ec2"/>
            <path d="M4.5 5.5 L7.5 8 L4.5 10.5" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
            <line x1="8.5" y1="10.5" x2="11.5" y2="10.5" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
          <span>wintop — Windows PowerShell</span>
          <span class="wt-tab-close">
            <svg width="10" height="10" viewBox="0 0 10 10">
              <path d="M2 2 L8 8 M8 2 L2 8" stroke="#c8c8c8" stroke-width="1.2" stroke-linecap="round"/>
            </svg>
          </span>
        </div>
        <div class="wt-newtab">
          <svg width="12" height="12" viewBox="0 0 12 12">
            <path d="M6 1.5 V10.5 M1.5 6 H10.5" stroke="#e5e5e5" stroke-width="1.3" stroke-linecap="round"/>
          </svg>
          <div class="wt-divider"></div>
          <svg width="10" height="10" viewBox="0 0 10 10">
            <path d="M2.5 3.8 L5 6.3 L7.5 3.8" fill="none" stroke="#c8c8c8" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
      </div>
      <div class="wt-controls">
        <div class="wt-btn">
          <svg width="10" height="10" viewBox="0 0 10 10">
            <line x1="0" y1="5" x2="10" y2="5" stroke="#e5e5e5" stroke-width="1"/>
          </svg>
        </div>
        <div class="wt-btn">
          <svg width="10" height="10" viewBox="0 0 10 10">
            <rect x="0.5" y="0.5" width="9" height="9" fill="none" stroke="#e5e5e5" stroke-width="1"/>
          </svg>
        </div>
        <div class="wt-btn">
          <svg width="10" height="10" viewBox="0 0 10 10">
            <path d="M0.5 0.5 L9.5 9.5 M9.5 0.5 L0.5 9.5" stroke="#e5e5e5" stroke-width="1.1"/>
          </svg>
        </div>
      </div>
    </div>
    <div class="wt-body">
      {svg}
    </div>
  </div>
</body>
</html>
"""


def _find_browser_exe() -> Path:
    candidates: list[Path] = []
    for env_key in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env_key)
        if not base:
            continue
        root = Path(base)
        candidates.append(root / "Google" / "Chrome" / "Application" / "chrome.exe")
        candidates.append(root / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    for name in ("chrome", "msedge"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "Google Chrome ou Microsoft Edge não encontrado para captura headless."
    )


def _make_snapshots(num_frames: int = 30) -> list[SystemSnapshot]:
    cpu_hist: deque[float] = deque(
        [24.0 + 10.0 * math.sin(i * 0.35) for i in range(45)], maxlen=45
    )
    mem_hist: deque[float] = deque(
        [45.5 + 1.4 * math.sin(i * 0.15) for i in range(45)], maxlen=45
    )
    net_rx_hist: deque[float] = deque(
        [3_200_000.0 + 2_400_000.0 * abs(math.sin(i * 0.4)) for i in range(45)],
        maxlen=45,
    )
    net_tx_hist: deque[float] = deque(
        [620_000.0 + 480_000.0 * abs(math.cos(i * 0.35)) for i in range(45)],
        maxlen=45,
    )
    dsk_r_hist: deque[float] = deque(
        [12_000_000.0 + 18_000_000.0 * abs(math.sin(i * 0.3)) for i in range(45)],
        maxlen=45,
    )
    dsk_w_hist: deque[float] = deque(
        [6_500_000.0 + 9_500_000.0 * abs(math.cos(i * 0.25)) for i in range(45)],
        maxlen=45,
    )
    gpu_hist: deque[float] = deque(
        [34.0 + 14.0 * math.sin(i * 0.3) for i in range(45)], maxlen=45
    )

    gb = 1024**3
    mb = 1024**2
    snaps: list[SystemSnapshot] = []
    total_rx = 18 * gb + 420 * mb
    total_tx = 4 * gb + 150 * mb

    for t in range(num_frames):
        phase = t * 0.42
        per_core = [
            round(
                min(
                    96.0,
                    max(
                        4.0,
                        28.0
                        + 22.0 * math.sin(phase + c * 0.55)
                        + (18.0 if c in (0, 2, 5, 9) else 0.0),
                    ),
                ),
                1,
            )
            for c in range(16)
        ]
        total_cpu = round(sum(per_core) / len(per_core), 1)
        cpu_temp = round(58.0 + 4.5 * math.sin(phase * 0.6), 1)
        cpu_hist.append(total_cpu)

        ram_pct = round(46.2 + 2.1 * math.sin(phase * 0.4), 1)
        ram_total = 32 * gb
        ram_used = int(ram_total * (ram_pct / 100.0))
        ram_avail = ram_total - ram_used
        mem_hist.append(ram_pct)

        d_read = round(14.0 * mb + 24.0 * mb * abs(math.sin(phase * 0.7)), 1)
        d_write = round(5.5 * mb + 11.0 * mb * abs(math.cos(phase * 0.55)), 1)
        dsk_r_hist.append(d_read)
        dsk_w_hist.append(d_write)

        rx = round(2.8 * mb + 5.6 * mb * abs(math.sin(phase * 0.85)), 1)
        tx = round(0.55 * mb + 1.2 * mb * abs(math.cos(phase * 0.7)), 1)
        total_rx += int(rx)
        total_tx += int(tx)
        net_rx_hist.append(rx)
        net_tx_hist.append(tx)

        eng_3d = round(36.0 + 18.0 * math.sin(phase * 0.65), 1)
        eng_copy = round(8.0 + 7.0 * abs(math.sin(phase * 0.9)), 1)
        eng_vdec = round(14.0 + 9.0 * abs(math.cos(phase * 0.5)), 1)
        eng_venc = round(4.0 + 4.0 * abs(math.sin(phase * 0.4)), 1)
        gpu_load = max(eng_3d, eng_copy, eng_vdec, eng_venc)
        gpu_hist.append(gpu_load)

        gpu_dev = GpuDeviceSnapshot(
            index=0,
            name="NVIDIA GeForce RTX 4070",
            load_pct=gpu_load,
            mem_used_bytes=int(3.4 * gb + (t % 5) * 48 * mb),
            mem_total_bytes=12 * gb,
            mem_pct=round(28.3 + (t % 5) * 0.4, 1),
            temp_c=52 + int(2.5 * math.sin(phase * 0.5)),
            fan_pct=41 + (t % 4),
            power_watts=76.0 + 16.0 * abs(math.sin(phase * 0.6)),
            eng_3d_pct=eng_3d,
            eng_copy_pct=eng_copy,
            eng_vdec_pct=eng_vdec,
            eng_venc_pct=eng_venc,
            mem_ctrl_pct=21.0 + 5.0 * abs(math.sin(phase * 0.5)),
        )

        top_procs = [
            ProcessEntry(4120, "python.exe", round(14.2 + 3.2 * math.sin(phase), 1), int(410 * mb), 1.3, round(12.4 * mb * abs(math.sin(phase)), 1)),
            ProcessEntry(8844, "Docker Desktop.exe", round(7.8 + 1.8 * math.cos(phase), 1), int(1.85 * gb), 5.8, round(4.2 * mb * abs(math.cos(phase)), 1)),
            ProcessEntry(6312, "vmmemWSL.exe", round(6.5 + 2.4 * math.sin(phase * 0.7), 1), int(4.60 * gb), 14.4, round(18.5 * mb * abs(math.sin(phase * 0.5)), 1)),
            ProcessEntry(12040, "Code.exe", round(4.9 + 1.6 * math.sin(phase + 1.0), 1), int(2.15 * gb), 6.7, round(680 * 1024 * abs(math.sin(phase)), 1)),
            ProcessEntry(5528, "chrome.exe", round(4.1 + 1.5 * math.cos(phase + 0.5), 1), int(3.40 * gb), 10.6, round(1.9 * mb * abs(math.cos(phase)), 1)),
            ProcessEntry(3316, "sqlservr.exe", round(3.4 + 1.1 * math.sin(phase * 0.8), 1), int(1.25 * gb), 3.9, round(6.1 * mb * abs(math.sin(phase)), 1)),
            ProcessEntry(9412, "com.docker.backend.exe", round(2.2 + 0.8 * math.cos(phase), 1), int(312 * mb), 1.0, round(920 * 1024 * abs(math.sin(phase)), 1)),
            ProcessEntry(14208, "node.exe", round(1.9 + 0.7 * math.sin(phase * 1.1), 1), int(485 * mb), 1.5, 145_000.0),
            ProcessEntry(2980, "wt.exe", round(1.1 + 0.3 * math.sin(phase), 1), int(142 * mb), 0.4, 0.0),
            ProcessEntry(7712, "powershell.exe", 0.8, int(118 * mb), 0.4, 0.0),
            ProcessEntry(1940, "explorer.exe", 0.6, int(235 * mb), 0.7, 32_000.0),
            ProcessEntry(1024, "dwm.exe", 0.5, int(164 * mb), 0.5, 0.0),
        ]

        watchlist = [
            WatchlistEntry("sqlservr.exe", 1, round(3.4 + 1.1 * math.sin(phase * 0.8), 1), int(1.25 * gb), 3.9, True, round(6.1 * mb * abs(math.sin(phase)), 1)),
            WatchlistEntry("Docker Desktop.exe", 4, round(7.8 + 1.8 * math.cos(phase), 1), int(1.85 * gb), 5.8, True, round(4.2 * mb * abs(math.cos(phase)), 1)),
            WatchlistEntry("com.docker.backend.exe", 2, round(2.2 + 0.8 * math.cos(phase), 1), int(312 * mb), 1.0, True, round(920 * 1024 * abs(math.sin(phase)), 1)),
            WatchlistEntry("vmmemWSL.exe", 1, round(6.5 + 2.4 * math.sin(phase * 0.7), 1), int(4.60 * gb), 14.4, True, round(18.5 * mb * abs(math.sin(phase * 0.5)), 1)),
            WatchlistEntry("python.exe", 3, round(14.8 + 3.2 * math.sin(phase), 1), int(465 * mb), 1.5, True, round(12.4 * mb * abs(math.sin(phase)), 1)),
            WatchlistEntry("chrome.exe", 24, round(4.1 + 1.5 * math.cos(phase + 0.5), 1), int(3.40 * gb), 10.6, True, round(1.9 * mb * abs(math.cos(phase)), 1)),
            WatchlistEntry("Code.exe", 11, round(4.9 + 1.6 * math.sin(phase + 1.0), 1), int(2.15 * gb), 6.7, True, round(680 * 1024 * abs(math.sin(phase)), 1)),
            WatchlistEntry("wt.exe", 2, round(1.1 + 0.3 * math.sin(phase), 1), int(142 * mb), 0.4, True, 0.0),
        ]

        snaps.append(
            SystemSnapshot(
                hostname="workstation-01",
                uptime_sec=3 * 86400 + 14 * 3600 + 22 * 60 + t,
                tick_count=t + 1,
                cpu=CpuSnapshot(
                    total_pct=total_cpu,
                    per_core_pct=per_core,
                    freq_current_mhz=4200.0,
                    freq_max_mhz=5100.0,
                    logical_cores=16,
                    physical_cores=8,
                    temp_c=cpu_temp,
                ),
                memory=MemorySnapshot(
                    ram_used_bytes=ram_used,
                    ram_avail_bytes=ram_avail,
                    ram_total_bytes=ram_total,
                    ram_pct=ram_pct,
                    swap_used_bytes=int(1.1 * gb),
                    swap_total_bytes=8 * gb,
                    swap_pct=13.8,
                ),
                disks=DiskSnapshot(
                    partitions=[
                        DiskPartitionSnapshot("C:\\", "NTFS", int(450 * gb), int(930 * gb), 48.4),
                        DiskPartitionSnapshot("D:\\", "NTFS", int(1140 * gb), int(1863 * gb), 61.2),
                        DiskPartitionSnapshot("E:\\", "NTFS", int(758 * gb), int(930 * gb), 81.5),
                    ],
                    read_bytes_per_sec=d_read,
                    write_bytes_per_sec=d_write,
                ),
                network=NetworkSnapshot(
                    recv_bytes_per_sec=rx,
                    sent_bytes_per_sec=tx,
                    total_recv_bytes=total_rx,
                    total_sent_bytes=total_tx,
                ),
                gpu=GpuSnapshot(available=True, devices=[gpu_dev]),
                top_processes=top_procs,
                watchlist=watchlist,
                total_processes=248 + (t % 5),
                self_telemetry=SelfTelemetry(
                    pid=10420,
                    rss_mb=round(18.3 + 0.1 * (t % 4), 1),
                    cpu_pct=round(0.28 + 0.02 * (t % 4), 2),
                ),
                cpu_history=deque(cpu_hist, maxlen=45),
                mem_history=deque(mem_hist, maxlen=45),
                net_recv_history=deque(net_rx_hist, maxlen=45),
                net_sent_history=deque(net_tx_hist, maxlen=45),
                disk_read_history=deque(dsk_r_hist, maxlen=45),
                disk_write_history=deque(dsk_w_hist, maxlen=45),
                gpu_history=deque(gpu_hist, maxlen=45),
            )
        )
    return snaps


def _patch_svg(svg_text: str) -> tuple[str, int, int]:
    m = re.search(r'viewBox="0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)"', svg_text)
    if not m:
        raise RuntimeError("viewBox não encontrado no SVG gerado pelo Rich")
    w = math.ceil(float(m.group(1)))
    h = math.ceil(float(m.group(2)))
    svg_text = svg_text.replace("<svg ", f'<svg width="{w}" height="{h}" ', 1)
    return svg_text, w, h


def _render_html_to_png(args: tuple[Path, Path, Path, int, int]) -> None:
    browser_exe, html_path, png_path, w, h = args
    cmd = [
        str(browser_exe),
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        f"--window-size={w},{h}",
        f"--screenshot={png_path}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not png_path.is_file():
        raise RuntimeError(
            f"Captura falhou em {html_path.name}: rc={res.returncode} {res.stderr}"
        )


def main() -> int:
    browser_exe = _find_browser_exe()
    if not shutil.which("ffmpeg"):
        raise FileNotFoundError("`ffmpeg` não encontrado no PATH.")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    snaps = _make_snapshots(30)

    with tempfile.TemporaryDirectory(prefix="wintop_assets_") as tmp_str:
        frames_dir = Path(tmp_str)
        tasks: list[tuple[Path, Path, Path, int, int]] = []

        for idx, snap in enumerate(snaps):
            theme_name = "default"
            toast = ""
            for start, end, t_name, t_toast in THEME_SCHEDULE:
                if start <= idx <= end:
                    theme_name = t_name
                    toast = t_toast if idx in (start, start + 1) else ""
                    break

            cfg = AppConfig(top_processes_count=12)
            cfg.theme.apply_preset(theme_name)
            renderer = DashboardRenderer(cfg)
            renderer.status_message = toast

            console = Console(width=218, height=45, record=True, legacy_windows=False)
            console.print(renderer.render(snap), end="")
            svg_raw = console.export_svg(
                title="wintop — Windows PowerShell",
                theme=WINDOWS_TERMINAL_THEME,
                code_format=FRAMELESS_SVG_FORMAT,
            )
            svg_patched, svg_w, svg_h = _patch_svg(svg_raw)
            win_w = svg_w + 18
            win_h = svg_h + 54

            html_path = frames_dir / f"frame_{idx:02d}.html"
            png_path = frames_dir / f"frame_{idx:02d}.png"
            html_path.write_text(
                WIN11_TERMINAL_HTML.format(win_w=win_w, win_h=win_h, svg=svg_patched),
                encoding="utf-8",
            )
            tasks.append((browser_exe, html_path, png_path, win_w, win_h))

        print(f"Renderizando {len(tasks)} frames PNG ({tasks[0][3]}x{tasks[0][4]})...")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(_render_html_to_png, tasks))

        static_map = {
            2: ASSETS_DIR / "wintop-default.png",
            12: ASSETS_DIR / "wintop-ubuntu.png",
            17: ASSETS_DIR / "wintop-tokyo-night.png",
            22: ASSETS_DIR / "wintop-cyberpunk.png",
        }
        for frame_idx, dest in static_map.items():
            shutil.copyfile(frames_dir / f"frame_{frame_idx:02d}.png", dest)

        palette_path = frames_dir / "palette.png"
        gif_path = ASSETS_DIR / "wintop-demo.gif"
        input_pattern = str(frames_dir / "frame_%02d.png")

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "2.5",
                "-i",
                input_pattern,
                "-vf",
                "scale=1200:-1:flags=lanczos,palettegen=stats_mode=diff",
                str(palette_path),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "2.5",
                "-i",
                input_pattern,
                "-i",
                str(palette_path),
                "-lavfi",
                "scale=1200:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3",
                str(gif_path),
            ],
            check=True,
            capture_output=True,
        )

    for p in sorted(ASSETS_DIR.iterdir()):
        print(f"GENERATED: {p.relative_to(REPO_ROOT)} ({p.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
