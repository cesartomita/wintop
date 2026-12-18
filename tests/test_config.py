from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from config import (
    BAR_STYLES,
    THEME_PRESETS,
    AppConfig,
    PanelsConfig,
    ThemeConfig,
    _normalize_exe_key,
    load_config,
)


class TestConfig(unittest.TestCase):
    def test_defaults_and_catalogs(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.refresh_rate_sec, 1.0)
        self.assertEqual(cfg.history_size, 45)
        self.assertEqual(cfg.process_every_n_ticks, 2)
        self.assertEqual(cfg.top_processes_count, 20)
        self.assertEqual(cfg.sort_by, "cpu")
        self.assertFalse(cfg.show_empty_gpu)
        self.assertFalse(cfg.auto_start_msi_afterburner)
        self.assertFalse(cfg.disk_detailed)
        self.assertFalse(cfg.disk_detailed)

        self.assertEqual(len(THEME_PRESETS), 9)
        self.assertEqual(len(BAR_STYLES), 7)
        self.assertIn("tokyo_night", THEME_PRESETS)
        self.assertIn("solarized", THEME_PRESETS)
        self.assertEqual(THEME_PRESETS["ubuntu"]["bar_style"], "dot")
        self.assertEqual(BAR_STYLES["dot"], ("●", "○"))

    def test_normalize_exe_key_and_watchlist_lookup(self) -> None:
        self.assertEqual(_normalize_exe_key("  SQLSERVR.EXE "), "sqlservr")
        self.assertEqual(_normalize_exe_key("vmmemWSL"), "vmmemwsl")

        cfg = AppConfig(
            watchlist=(
                "Docker Desktop.exe",
                "com.docker.backend.exe",
                "vmmemWSL",
                "VMMEMWSL.EXE",
                "   ",
            )
        )
        self.assertEqual(
            cfg.watchlist,
            ("Docker Desktop.exe", "com.docker.backend.exe", "vmmemWSL.exe"),
        )
        self.assertEqual(cfg.watchlist_lookup["docker desktop"], "Docker Desktop.exe")
        self.assertEqual(
            cfg.watchlist_lookup["com.docker.backend"], "com.docker.backend.exe"
        )
        self.assertEqual(cfg.watchlist_lookup["vmmemwsl"], "vmmemWSL.exe")

    def test_load_config_missing_and_corrupted_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = Path(tmp) / "nao_existe.toml"
            cfg_missing = load_config(missing_path)
            self.assertEqual(cfg_missing.top_processes_count, 20)
            self.assertFalse(cfg_missing.auto_start_msi_afterburner)

            broken_path = Path(tmp) / "broken.toml"
            broken_path.write_bytes(b"[general\nbroken = ")
            cfg_broken = load_config(broken_path)
            self.assertEqual(cfg_broken.refresh_rate_sec, 1.0)
            self.assertEqual(cfg_broken.sort_by, "cpu")

    def test_load_config_clamping_and_aliases(self) -> None:
        toml_body = """
[general]
refresh_rate_sec = 0.01
history_size = 999
process_every_n_ticks = 0
top_processes_count = 500
sort_by = "ram"
show_empty_gpu = true
auto_start_msi_afterburner = true
disk_detailed = true

[panels]
gpu = false

[theme]
preset = "ubuntu"
warn_threshold = 85.0
crit_threshold = 70.0
"""
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "custom.toml"
            cfg_path.write_text(toml_body, encoding="utf-8")
            cfg = load_config(cfg_path)

            self.assertEqual(cfg.refresh_rate_sec, 0.25)
            self.assertEqual(cfg.history_size, 240)
            self.assertEqual(cfg.process_every_n_ticks, 1)
            self.assertEqual(cfg.top_processes_count, 50)
            self.assertEqual(cfg.sort_by, "memory")
            self.assertTrue(cfg.show_empty_gpu)
            self.assertTrue(cfg.auto_start_msi_afterburner)
            self.assertTrue(cfg.disk_detailed)
            self.assertFalse(cfg.panels.gpu)
            self.assertEqual(cfg.theme.warn_threshold, 85.0)
            self.assertEqual(cfg.theme.crit_threshold, 85.0)
            self.assertEqual(cfg.theme.bar_style, "dot")

            cfg_path.write_text('[general]\nsort_by = "io"\n', encoding="utf-8")
            self.assertEqual(load_config(cfg_path).sort_by, "disk")

            cfg_path.write_text('[general]\nsort_by = "invalid"\n', encoding="utf-8")
            self.assertEqual(load_config(cfg_path).sort_by, "cpu")

    def test_interactive_cycles_and_thresholds(self) -> None:
        cfg = AppConfig(panels=PanelsConfig(), theme=ThemeConfig())
        self.assertEqual(cfg.toggle_sort_by(), "memory")
        self.assertEqual(cfg.toggle_sort_by(), "disk")
        self.assertEqual(cfg.toggle_sort_by(), "cpu")

        self.assertTrue(cfg.toggle_disk_detailed())
        self.assertTrue(cfg.disk_detailed)
        self.assertFalse(cfg.toggle_disk_detailed())
        self.assertFalse(cfg.disk_detailed)
        self.assertTrue(cfg.toggle_disk_detailed())
        self.assertTrue(cfg.disk_detailed)
        self.assertFalse(cfg.toggle_disk_detailed())
        self.assertFalse(cfg.disk_detailed)

        seen_themes = {cfg.theme.name}
        for _ in range(len(THEME_PRESETS) - 1):
            cfg.cycle_theme()
            seen_themes.add(cfg.theme.name)
        self.assertEqual(seen_themes, set(THEME_PRESETS.keys()))

        seen_bars = {cfg.theme.bar_style}
        for _ in range(len(BAR_STYLES) - 1):
            cfg.cycle_bar_style()
            seen_bars.add(cfg.theme.bar_style)
        self.assertEqual(seen_bars, set(BAR_STYLES.keys()))

        thm = ThemeConfig(ok="green", warn="yellow", crit="red")
        self.assertEqual(thm.color_for_percent(50.0), "green")
        self.assertEqual(thm.color_for_percent(75.0), "yellow")
        self.assertEqual(thm.color_for_percent(90.0), "red")


if __name__ == "__main__":
    unittest.main()
