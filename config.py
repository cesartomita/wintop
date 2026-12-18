from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_WATCHLIST: tuple[str, ...] = (
    "sqlservr.exe",
    "dockerd.exe",
    "python.exe",
    "code.exe",
    "wt.exe",
)

# Catálogo de estilos de barra de uso: nome -> (caractere_preenchido, caractere_vazio)
BAR_STYLES: dict[str, tuple[str, str]] = {
    "block": ("█", "░"),
    "line": ("━", "─"),
    "square": ("■", "·"),
    "braille": ("⣿", "·"),
    "shaded": ("▓", "░"),
    "pipe": ("┃", "·"),
    "dot": ("●", "○"),
}

BAR_STYLE_ORDER: tuple[str, ...] = tuple(BAR_STYLES.keys())

# Catálogo de temas integrados (alternáveis ao vivo com a tecla 't')
THEME_PRESETS: dict[str, dict[str, str]] = {
    "default": {
        "ok": "bright_green",
        "warn": "#f59e0b",
        "crit": "bright_red",
        "accent": "bright_cyan",
        "border": "cyan",
        "muted": "grey50",
        "bar_style": "block",
    },
    "btop_line": {
        "ok": "#10b981",
        "warn": "#f59e0b",
        "crit": "#f43f5e",
        "accent": "#38bdf8",
        "border": "#0284c7",
        "muted": "grey50",
        "bar_style": "line",
    },
    "cyberpunk": {
        "ok": "#00ff9f",
        "warn": "#fcee09",
        "crit": "#ff0055",
        "accent": "#00f0ff",
        "border": "#7928ca",
        "muted": "grey50",
        "bar_style": "square",
    },
    "nord": {
        "ok": "#a3be8c",
        "warn": "#ebcb8b",
        "crit": "#bf616a",
        "accent": "#88c0d0",
        "border": "#5e81ac",
        "muted": "grey54",
        "bar_style": "braille",
    },
    "dracula": {
        "ok": "#50fa7b",
        "warn": "#ffb86c",
        "crit": "#ff5555",
        "accent": "#ff79c6",
        "border": "#bd93f9",
        "muted": "grey50",
        "bar_style": "shaded",
    },
    "matrix": {
        "ok": "#00ff41",
        "warn": "#eab308",
        "crit": "#ef4444",
        "accent": "#4ade80",
        "border": "#15803d",
        "muted": "grey42",
        "bar_style": "pipe",
    },
    "ubuntu": {
        "ok": "#38b44a",
        "warn": "#f99b11",
        "crit": "#ef2929",
        "accent": "#e95420",
        "border": "#924d8b",
        "muted": "#8c7f89",
        "bar_style": "dot",
    },
    "tokyo_night": {
        "ok": "#9ece6a",
        "warn": "#e0af68",
        "crit": "#f7768e",
        "accent": "#7dcfff",
        "border": "#7aa2f7",
        "muted": "#565f89",
        "bar_style": "line",
    },
    "solarized": {
        "ok": "#859900",
        "warn": "#b58900",
        "crit": "#dc322f",
        "accent": "#2aa198",
        "border": "#268bd2",
        "muted": "#839496",
        "bar_style": "shaded",
    },
}

THEME_ORDER: tuple[str, ...] = tuple(THEME_PRESETS.keys())


@dataclass(slots=True)
class PanelsConfig:
    cpu: bool = True
    memory: bool = True
    disks: bool = True
    network: bool = True
    gpu: bool = True
    top_processes: bool = True
    watchlist: bool = True


@dataclass(slots=True)
class ThemeConfig:
    name: str = "default"
    ok: str = "bright_green"
    warn: str = "#f59e0b"
    crit: str = "bright_red"
    accent: str = "bright_cyan"
    border: str = "cyan"
    muted: str = "grey50"
    warn_threshold: float = 75.0
    crit_threshold: float = 90.0
    bar_style: str = "block"
    bar_fill: str = "█"
    bar_empty: str = "░"

    def __post_init__(self) -> None:
        self.set_bar_style(self.bar_style)

    def set_bar_style(self, style_name: str) -> None:
        key = style_name.strip().lower()
        if key not in BAR_STYLES:
            key = "block"
        self.bar_style = key
        self.bar_fill, self.bar_empty = BAR_STYLES[key]

    def apply_preset(self, preset_name: str) -> None:
        key = preset_name.strip().lower()
        data = THEME_PRESETS.get(key)
        if data is None:
            return
        self.name = key
        self.ok = data["ok"]
        self.warn = data["warn"]
        self.crit = data["crit"]
        self.accent = data["accent"]
        self.border = data["border"]
        self.muted = data["muted"]
        self.set_bar_style(data["bar_style"])

    def color_for_percent(self, pct: float) -> str:
        if pct >= self.crit_threshold:
            return self.crit
        if pct >= self.warn_threshold:
            return self.warn
        return self.ok


@dataclass(slots=True)
class AppConfig:
    refresh_rate_sec: float = 1.0
    history_size: int = 45
    process_every_n_ticks: int = 2
    top_processes_count: int = 20
    sort_by: str = "cpu"  # "cpu" | "memory" | "disk"
    show_empty_gpu: bool = False
    cpu_temp_file: str = ""
    auto_start_msi_afterburner: bool = False
    disk_detailed: bool = False
    panels: PanelsConfig = field(default_factory=PanelsConfig)
    theme: ThemeConfig = field(default_factory=ThemeConfig)
    watchlist: tuple[str, ...] = DEFAULT_WATCHLIST
    watchlist_lookup: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._rebuild_watchlist_lookup()

    def _rebuild_watchlist_lookup(self) -> None:
        lookup: dict[str, str] = {}
        cleaned: list[str] = []
        for raw in self.watchlist:
            item = str(raw).strip()
            if not item:
                continue
            key = _normalize_exe_key(item)
            if key not in lookup:
                display = item if item.lower().endswith(".exe") else f"{item}.exe"
                lookup[key] = display
                cleaned.append(display)
        self.watchlist = tuple(cleaned)
        self.watchlist_lookup = lookup

    def toggle_disk_detailed(self) -> bool:
        self.disk_detailed = not self.disk_detailed
        return self.disk_detailed

    def toggle_sort_by(self) -> str:
        order = ("cpu", "memory", "disk")
        try:
            idx = (order.index(self.sort_by) + 1) % len(order)
        except ValueError:
            idx = 0
        self.sort_by = order[idx]
        return self.sort_by

    def cycle_theme(self) -> str:
        cur = self.theme.name
        try:
            idx = (THEME_ORDER.index(cur) + 1) % len(THEME_ORDER)
        except ValueError:
            idx = 0
        next_name = THEME_ORDER[idx]
        self.theme.apply_preset(next_name)
        return f"{self.theme.name} [{self.theme.bar_fill}{self.theme.bar_empty}]"

    def cycle_bar_style(self) -> str:
        cur = self.theme.bar_style
        try:
            idx = (BAR_STYLE_ORDER.index(cur) + 1) % len(BAR_STYLE_ORDER)
        except ValueError:
            idx = 0
        next_style = BAR_STYLE_ORDER[idx]
        self.theme.set_bar_style(next_style)
        return f"{self.theme.bar_style} [{self.theme.bar_fill}{self.theme.bar_empty}]"


def _normalize_exe_key(name: str) -> str:
    lowered = name.strip().lower()
    if lowered.endswith(".exe"):
        return lowered[:-4]
    return lowered


def _as_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    return default


def _as_float(val: Any, default: float, min_val: float, max_val: float) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return max(min_val, min(max_val, float(val)))
    return default


def _as_int(val: Any, default: int, min_val: int, max_val: int) -> int:
    if isinstance(val, int) and not isinstance(val, bool):
        return max(min_val, min(max_val, val))
    return default


def _as_str(val: Any, default: str) -> str:
    if isinstance(val, str) and val.strip():
        return val.strip()
    return default


def load_config(path: Path | str = "config.toml") -> AppConfig:
    cfg_path = Path(path)
    if not cfg_path.is_file():
        return AppConfig()

    try:
        with cfg_path.open("rb") as f:
            raw: dict[str, Any] = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return AppConfig()

    gen = raw.get("general") if isinstance(raw.get("general"), dict) else {}
    pan = raw.get("panels") if isinstance(raw.get("panels"), dict) else {}
    thm = raw.get("theme") if isinstance(raw.get("theme"), dict) else {}
    wtc = raw.get("watchlist") if isinstance(raw.get("watchlist"), dict) else {}

    refresh_rate = _as_float(
        gen.get("refresh_rate_sec", raw.get("refresh_rate_sec")), 1.0, 0.25, 30.0
    )
    history_size = _as_int(
        gen.get("history_size", raw.get("history_size")), 45, 10, 240
    )
    process_every_n_ticks = _as_int(
        gen.get("process_every_n_ticks", raw.get("process_every_n_ticks")), 2, 1, 20
    )
    top_count = _as_int(
        gen.get("top_processes_count", raw.get("top_processes_count")), 20, 3, 50
    )
    sort_raw = _as_str(gen.get("sort_by", raw.get("sort_by")), "cpu").lower()
    if sort_raw in ("memory", "mem", "ram"):
        sort_by = "memory"
    elif sort_raw in ("disk", "disco", "io"):
        sort_by = "disk"
    else:
        sort_by = "cpu"
    show_empty_gpu = _as_bool(
        gen.get("show_empty_gpu", raw.get("show_empty_gpu")), False
    )
    cpu_temp_file = _as_str(
        gen.get("cpu_temp_file", raw.get("cpu_temp_file")), ""
    )
    auto_start_msi_afterburner = _as_bool(
        gen.get("auto_start_msi_afterburner", raw.get("auto_start_msi_afterburner")),
        False,
    )
    disk_detailed = _as_bool(
        gen.get("disk_detailed", raw.get("disk_detailed")),
        False,
    )

    panels = PanelsConfig(
        cpu=_as_bool(pan.get("cpu"), True),
        memory=_as_bool(pan.get("memory"), True),
        disks=_as_bool(pan.get("disks"), True),
        network=_as_bool(pan.get("network"), True),
        gpu=_as_bool(pan.get("gpu"), True),
        top_processes=_as_bool(pan.get("top_processes"), True),
        watchlist=_as_bool(pan.get("watchlist"), True),
    )

    preset_raw = _as_str(thm.get("preset"), "default").lower()
    base_preset = THEME_PRESETS.get(preset_raw, THEME_PRESETS["default"])

    warn_t = _as_float(thm.get("warn_threshold"), 75.0, 1.0, 99.0)
    crit_t = _as_float(thm.get("crit_threshold"), 90.0, warn_t, 100.0)
    bar_style = _as_str(thm.get("bar_style"), base_preset["bar_style"]).lower()

    theme = ThemeConfig(
        name=preset_raw if preset_raw in THEME_PRESETS else "default",
        ok=_as_str(thm.get("ok"), base_preset["ok"]),
        warn=_as_str(thm.get("warn"), base_preset["warn"]),
        crit=_as_str(thm.get("crit"), base_preset["crit"]),
        accent=_as_str(thm.get("accent"), base_preset["accent"]),
        border=_as_str(thm.get("border"), base_preset["border"]),
        muted=_as_str(thm.get("muted"), base_preset["muted"]),
        warn_threshold=warn_t,
        crit_threshold=crit_t,
        bar_style=bar_style,
    )

    raw_targets = wtc.get("targets", raw.get("watchlist"))
    if isinstance(raw_targets, list):
        targets = tuple(str(x) for x in raw_targets if str(x).strip())
    else:
        targets = DEFAULT_WATCHLIST

    return AppConfig(
        refresh_rate_sec=refresh_rate,
        history_size=history_size,
        process_every_n_ticks=process_every_n_ticks,
        top_processes_count=top_count,
        sort_by=sort_by,
        show_empty_gpu=show_empty_gpu,
        cpu_temp_file=cpu_temp_file,
        auto_start_msi_afterburner=auto_start_msi_afterburner,
        disk_detailed=disk_detailed,
        panels=panels,
        theme=theme,
        watchlist=targets,
    )
