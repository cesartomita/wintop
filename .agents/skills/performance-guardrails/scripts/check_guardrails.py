"""
Quality Gate automático dos 4 pilares de Performance e Guardrails do `wintop`.

Uso:
    uv run .agents/skills/performance-guardrails/scripts/check_guardrails.py [--bench] [RAIZ_DO_REPO]

Pilares auditados:
  1. Orçamento de CPU e Polling (anti-subprocess/WMI, auto_refresh=False, fast-probe, heapq.nlargest)
  2. Gestão e Vazamento de Memória (deque(maxlen=N), @dataclass(slots=True), try...finally close)
  3. Guardrails de Resiliência e Fallbacks (psutil exceptions, TOMLDecodeError, screen=True, KeyboardInterrupt)
  4. Segurança e Limites Operacionais (zero caminhos/IPs/tokens hardcoded, pid <= 4, proteção contra kill irrestrito)
"""
from __future__ import annotations

import argparse
import ast
import io
import re
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]

CRITICAL_WIN_PROCS = {
    "csrss.exe",
    "wininit.exe",
    "lsass.exe",
    "services.exe",
    "smss.exe",
    "winlogon.exe",
}

SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "Caminho local Windows com usuário",
        re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!Public\b|Default\b|<)[^\\/\s\"'`<>]+", re.I),
    ),
    (
        "Caminho local Unix com usuário",
        re.compile(r"/(?:home|Users)/(?!runner\b|user\b|<)[a-z0-9._-]+/", re.I),
    ),
    (
        "IP privado hardcoded",
        re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"),
    ),
    (
        "Possível token/segredo hardcoded",
        re.compile(r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"),
    ),
    (
        "Atribuição de credencial literal",
        re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']"),
    ),
]


def _attr_chain(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _attr_chain(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _parse_ast(path: Path) -> ast.Module | None:
    if not path.is_file():
        return None
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _check_dataclass_slots(tree: ast.Module, rel_name: str, failures: list[str]) -> int:
    checked = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for dec in node.decorator_list:
            is_dc = False
            has_slots = False
            if isinstance(dec, ast.Name) and dec.id == "dataclass":
                is_dc = True
            elif isinstance(dec, ast.Call):
                fn = _attr_chain(dec.func)
                if fn == "dataclass" or fn.endswith(".dataclass"):
                    is_dc = True
                    for kw in dec.keywords:
                        if (
                            kw.arg == "slots"
                            and isinstance(kw.value, ast.Constant)
                            and kw.value.value is True
                        ):
                            has_slots = True
            if is_dc:
                checked += 1
                if not has_slots:
                    failures.append(
                        f"[Pilar 2] {rel_name}:{node.lineno} — classe `{node.name}` usa @dataclass sem `slots=True`"
                    )
    return checked


def _check_deque_maxlen(tree: ast.Module, rel_name: str, failures: list[str]) -> int:
    checked = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = _attr_chain(node.func)
        if fn == "deque" or fn.endswith(".deque"):
            checked += 1
            has_maxlen = any(kw.arg == "maxlen" for kw in node.keywords) or len(node.args) >= 2
            if not has_maxlen:
                failures.append(
                    f"[Pilar 2] {rel_name}:{node.lineno} — chamada `deque(...)` sem limite `maxlen=N`"
                )
    return checked


def _find_live_calls(tree: ast.Module) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = _attr_chain(node.func)
        if fn == "Live" or fn.endswith(".Live"):
            calls.append(node)
    return calls


def audit_static(repo_root: Path) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Executa auditoria estática nos 4 pilares e retorna (failures, notes)."""
    failures: dict[str, list[str]] = {
        "Pilar 1 (CPU & Polling)": [],
        "Pilar 2 (Memória & Recursos)": [],
        "Pilar 3 (Resiliência & Fallbacks)": [],
        "Pilar 4 (Segurança & Limites)": [],
    }
    notes: dict[str, list[str]] = {k: [] for k in failures}

    py_files = [
        p
        for p in sorted(repo_root.glob("*.py"))
        if p.is_file()
    ]
    if not py_files:
        failures["Pilar 1 (CPU & Polling)"].append(
            f"Nenhum arquivo .py encontrado na raiz {repo_root}"
        )
        return failures, notes

    trees: dict[str, ast.Module] = {}
    sources: dict[str, str] = {}
    for p in py_files:
        sources[p.name] = p.read_text(encoding="utf-8")
        tree = _parse_ast(p)
        if tree is not None:
            trees[p.name] = tree

    # ------------------------------------------------------------------
    # PILAR 1: Orçamento de CPU e Polling
    # ------------------------------------------------------------------
    p1 = failures["Pilar 1 (CPU & Polling)"]
    forbidden_modules = {"subprocess", "wmi", "win32com"}
    forbidden_calls = {"os.system", "os.popen", "subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output"}

    for fname, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in forbidden_modules:
                        p1.append(f"{fname}:{node.lineno} — import proibido `{alias.name}`")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top in forbidden_modules:
                    p1.append(f"{fname}:{node.lineno} — import proibido `from {node.module}`")
            elif isinstance(node, ast.Call):
                chain = _attr_chain(node.func)
                if chain in forbidden_calls or chain.startswith("subprocess."):
                    p1.append(f"{fname}:{node.lineno} — chamada proibida `{chain}()`")

    # Verificar Live(auto_refresh=False) em main.py
    main_tree = trees.get("main.py")
    if main_tree is None:
        p1.append("Arquivo obrigatório `main.py` não encontrado.")
    else:
        live_calls = _find_live_calls(main_tree)
        if not live_calls:
            p1.append("main.py — nenhuma instância de `rich.live.Live` encontrada.")
        for call in live_calls:
            kw_map = {kw.arg: kw.value for kw in call.keywords if kw.arg}
            ar = kw_map.get("auto_refresh")
            if not (isinstance(ar, ast.Constant) and ar.value is False):
                p1.append(
                    f"main.py:{call.lineno} — `Live(...)` deve definir explicitamente `auto_refresh=False`."
                )

    # Verificar fast-probe + heapq.nlargest + _proc_cache em collectors.py
    col_tree = trees.get("collectors.py")
    col_src = sources.get("collectors.py", "")
    if col_tree is None:
        p1.append("Arquivo obrigatório `collectors.py` não encontrado.")
    else:
        fn_defs = {n.name for n in ast.walk(col_tree) if isinstance(n, ast.FunctionDef)}
        if "_can_open_process_fast" not in fn_defs:
            p1.append("collectors.py — filtro `_can_open_process_fast` ausente (risco de fallback NtQuerySystemInformation).")
        if "_denied_pids" not in col_src or "_proc_cache" not in col_src:
            p1.append("collectors.py — cache `_proc_cache` ou conjunto `_denied_pids` ausente.")
        uses_nlargest = any(
            isinstance(n, ast.Call) and _attr_chain(n.func) == "heapq.nlargest"
            for n in ast.walk(col_tree)
        )
        if not uses_nlargest:
            p1.append("collectors.py — Top-K deve usar `heapq.nlargest` em vez de ordenação completa.")
        notes["Pilar 1 (CPU & Polling)"].append(
            "Zero imports subprocess/WMI; Live(auto_refresh=False); fast-probe `_can_open_process_fast` e `heapq.nlargest` presentes."
        )

    # ------------------------------------------------------------------
    # PILAR 2: Gestão e Vazamento de Memória
    # ------------------------------------------------------------------
    p2 = failures["Pilar 2 (Memória & Recursos)"]
    dc_count = 0
    dq_count = 0
    for fname, tree in trees.items():
        dc_count += _check_dataclass_slots(tree, fname, p2)
        dq_count += _check_deque_maxlen(tree, fname, p2)

    if dc_count == 0:
        p2.append("Nenhuma estrutura `@dataclass(slots=True)` encontrada.")
    if dq_count == 0:
        p2.append("Nenhum buffer `deque(maxlen=N)` encontrado.")

    # Verificar collector.close() dentro de try...finally no main.py
    if main_tree is not None:
        has_finally_close = False
        for node in ast.walk(main_tree):
            if isinstance(node, ast.Try) and node.finalbody:
                for sub in node.finalbody:
                    for call in ast.walk(sub):
                        if isinstance(call, ast.Call) and _attr_chain(call.func).endswith(".close"):
                            has_finally_close = True
        if not has_finally_close:
            p2.append("main.py — `collector.close()` deve estar dentro de bloco `try...finally`.")

    # Verificar close/trim em collectors.py
    if col_src:
        for symbol in ("EmptyWorkingSet", "nvmlShutdown", "PdhCloseQuery", "CloseHandle", "UnmapViewOfFile"):
            if symbol not in col_src:
                p2.append(f"collectors.py — chamada de ciclo de vida/memória `{symbol}` não encontrada.")
        notes["Pilar 2 (Memória & Recursos)"].append(
            f"{dc_count} dataclasses com `slots=True`; {dq_count} buffers `deque(maxlen=N)`; cleanup em `finally` e handles nativos fechados."
        )

    # ------------------------------------------------------------------
    # PILAR 3: Guardrails de Resiliência e Fallbacks
    # ------------------------------------------------------------------
    p3 = failures["Pilar 3 (Resiliência & Fallbacks)"]
    if col_src:
        for exc_name in ("NoSuchProcess", "AccessDenied", "ZombieProcess"):
            if exc_name not in col_src:
                p3.append(f"collectors.py — tratamento de `{exc_name}` ausente na coleta de processos.")

    cfg_src = sources.get("config.py", "")
    if not cfg_src:
        p3.append("Arquivo obrigatório `config.py` não encontrado.")
    else:
        for token in ("TOMLDecodeError", "OSError", "_as_bool", "_as_float", "_as_int", "_as_str"):
            if token not in cfg_src:
                p3.append(f"config.py — validação defensiva `{token}` ausente.")

    if main_tree is not None:
        main_src = sources.get("main.py", "")
        if "KeyboardInterrupt" not in main_src:
            p3.append("main.py — captura explícita de `KeyboardInterrupt` ausente.")
        for call in _find_live_calls(main_tree):
            kw_map = {kw.arg: kw.value for kw in call.keywords if kw.arg}
            scr = kw_map.get("screen")
            if not (isinstance(scr, ast.Constant) and scr.value is True):
                p3.append(f"main.py:{call.lineno} — `Live(...)` deve definir `screen=True` para restaurar o terminal.")
        notes["Pilar 3 (Resiliência & Fallbacks)"].append(
            "Exceções de processo tratadas; validação TOML com fallback; proteção de terminal (`screen=True` + `KeyboardInterrupt`)."
        )

    # ------------------------------------------------------------------
    # PILAR 4: Segurança e Limites Operacionais
    # ------------------------------------------------------------------
    p4 = failures["Pilar 4 (Segurança & Limites)"]
    scan_targets = py_files + ([repo_root / "config.toml"] if (repo_root / "config.toml").is_file() else [])
    for path in scan_targets:
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in SENSITIVE_PATTERNS:
                if pat.search(line):
                    p4.append(f"{path.name}:{lineno} — {label} detectado.")

    if col_src and "pid <= 4" not in col_src:
        p4.append("collectors.py — guarda de processos críticos do kernel (`pid <= 4`) ausente.")

    # Se houver código futuro de encerramento de processo, exigir proteção de processos críticos
    kill_calls: list[tuple[str, int, str]] = []
    for fname, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                chain = _attr_chain(node.func)
                if chain in ("os.kill", "TerminateProcess") or chain.endswith((".kill", ".terminate")):
                    kill_calls.append((fname, node.lineno, chain))

    if kill_calls:
        combined_src = "\n".join(sources.values()).lower()
        missing_guards = [proc for proc in sorted(CRITICAL_WIN_PROCS) if proc not in combined_src]
        if missing_guards:
            locs = ", ".join(f"{f}:{ln} ({c})" for f, ln, c in kill_calls)
            p4.append(
                f"Ações de encerramento ({locs}) exigem lista de bloqueio para processos críticos Windows (ausentes: {', '.join(missing_guards)})."
            )
    else:
        notes["Pilar 4 (Segurança & Limites)"].append(
            "Zero caminhos/IPs/tokens hardcoded; guarda `pid <= 4` ativa; modo somente-leitura (sem ações destrutivas)."
        )

    return failures, notes


def run_runtime_benchmark(repo_root: Path) -> tuple[bool, str]:
    """Executa 4 ciclos de 1.0s (1 warmup + 3 medidos) validando RSS < 40 MB e CPU < 0.50%."""
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from rich.console import Console  # noqa: PLC0415
    from collectors import SystemCollector  # noqa: PLC0415
    from config import load_config  # noqa: PLC0415
    from ui import DashboardRenderer  # noqa: PLC0415

    cfg = load_config(repo_root / "config.toml")
    collector = SystemCollector(cfg)
    renderer = DashboardRenderer(cfg)
    sink = io.StringIO()
    console = Console(width=145, height=40, file=sink)

    rss_samples: list[float] = []
    cpu_samples: list[float] = []
    try:
        for idx in range(4):
            t0 = time.perf_counter()
            snap = collector.collect()
            console.print(renderer.render(snap))
            sink.seek(0)
            sink.truncate(0)
            if idx >= 1:
                rss_samples.append(snap.self_telemetry.rss_mb)
                cpu_samples.append(snap.self_telemetry.cpu_pct)
            elapsed = time.perf_counter() - t0
            time.sleep(max(0.0, 1.0 - elapsed))
    finally:
        collector.close()
        sink.close()

    avg_rss = sum(rss_samples) / len(rss_samples)
    max_rss = max(rss_samples)
    avg_cpu = sum(cpu_samples) / len(cpu_samples)
    max_cpu = max(cpu_samples)
    passed = avg_rss < 40.0 and avg_cpu < 0.50
    summary = (
        f"RAM média={avg_rss:.2f} MB (pico {max_rss:.2f} MB | teto < 40.0 MB) | "
        f"CPU média={avg_cpu:.3f}% (pico {max_cpu:.3f}% | teto < 0.50%)"
    )
    return passed, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditoria Quality Gate (4 pilares) do wintop.")
    parser.add_argument("repo", nargs="?", type=Path, default=ROOT_DIR, help="Raiz do repositório")
    parser.add_argument("--bench", action="store_true", help="Executa benchmark rápido de RSS/CPU (4s)")
    args = parser.parse_args()

    repo_root = args.repo.resolve()
    print(f"# Quality Gate — Performance & Guardrails: {repo_root}\n")

    failures, notes = audit_static(repo_root)
    any_fail = False
    for pillar, errs in failures.items():
        if errs:
            any_fail = True
            print(f"[FAIL] {pillar}")
            for err in errs:
                print(f"  - {err}")
        else:
            detail = "; ".join(notes[pillar]) if notes[pillar] else "OK"
            print(f"[PASS] {pillar}: {detail}")

    if args.bench:
        ok_bench, bench_msg = run_runtime_benchmark(repo_root)
        status = "PASS" if ok_bench else "FAIL"
        print(f"[{status}] Benchmark Runtime (3 amostras pós-warmup): {bench_msg}")
        if not ok_bench:
            any_fail = True

    print("\nSTATUS FINAL:", "FAIL" if any_fail else "PASS (todos os guardrails aprovados)")
    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
