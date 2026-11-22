# CLAUDE.md — Project Context for Claude Code (`wintop`)

Please read and strictly follow all architectural invariants and Windows performance rules in [AGENTS.md](./AGENTS.md).

## Quick Summary
- **Stack:** Python 3.12+, `psutil`, `rich`, optional `nvidia-ml-py` (`pynvml`), managed with Astral `uv`.
- **Strict Resource Budget:** `< 40 MB RAM (RSS)` and `< 0.5% average CPU in idle`.
- **Forbidden:** No WMI (`wmi`, `win32com`), no `subprocess`, no background threads (`Live(auto_refresh=False)` is required), and never remove `_can_open_process_fast(pid)` / `_denied_pids` in `collectors.py` (which prevents `psutil`'s silent 2000ms `NtQuerySystemInformation` fallback on protected Windows processes).
- **Run Command:** `uv run wintop` or `uv run main.py`.
