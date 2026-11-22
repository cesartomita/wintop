# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Auditoria pré-publicação de repositório (somente stdlib).

Uso:
    python audit_repo.py [CAMINHO_DO_REPO]

Relata: caminhos locais com nome de usuário, hostnames de máquina, IPs não-loopback,
e-mails, possíveis segredos, arquivos sensíveis, lacunas no .gitignore,
metadados ausentes no pyproject.toml e dependências declaradas vs. importadas.
Sai com código 1 se houver achados de severidade ALTA.
"""
from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

SKIP_DIRS = {
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".ruff_cache",
    ".mypy_cache", ".pytest_cache", "dist", "build", ".idea", ".eggs",
}
TEXT_EXT = {
    ".py", ".toml", ".md", ".txt", ".cfg", ".ini", ".json", ".yaml", ".yml",
    ".ps1", ".bat", ".cmd", ".sh", ".env", ".rst", ".html", ".js", ".ts", "",
}
MAX_BYTES = 2_000_000

PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("ALTA", "Caminho local Windows com usuário",
     re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!Public\b|Default\b|<)[^\\/\s\"'`<>]+", re.I)),
    ("ALTA", "Caminho local Unix com usuário",
     re.compile(r"/(?:home|Users)/(?!runner\b|user\b|<)[a-z0-9._-]+/", re.I)),
    ("MEDIA", "Hostname de máquina Windows", re.compile(r"\b(?:DESKTOP|LAPTOP|WIN)-[A-Z0-9]{5,}\b")),
    ("MEDIA", "Endereço IPv4 não-loopback",
     re.compile(r"\b(?!127\.)(?!0\.0\.0\.0)(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")),
    ("BAIXA", "Endereço de e-mail", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("ALTA", "Token GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("ALTA", "Chave AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("ALTA", "Chave OpenAI/Anthropic/Google", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35})\b")),
    ("ALTA", "Chave privada PEM", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("ALTA", "Atribuição de segredo",
     re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']")),
]
SENSITIVE_FILES = re.compile(r"(?i)(^\.env(\..+)?$|\.pem$|\.key$|\.pfx$|\.p12$|id_rsa|credentials)")
IGNORE_EMAIL_DOMAINS = ("example.com", "users.noreply.github.com", "email.com")

GITIGNORE_REQUIRED = [
    ".venv/", "venv/", "__pycache__/", "*.py[cod]", ".ruff_cache/", ".mypy_cache/",
    ".pytest_cache/", "dist/", "build/", "*.egg-info/", ".env",
]
PYPROJECT_REQUIRED = ["name", "version", "description", "readme", "requires-python", "dependencies", "license"]
PYPROJECT_RECOMMENDED = ["authors", "keywords", "classifiers", "urls"]

KNOWN_LICENSES = {
    "psutil": "BSD-3-Clause", "rich": "MIT", "textual": "MIT", "nvidia-ml-py": "BSD-3-Clause",
    "pynvml": "BSD-3-Clause", "tomli": "MIT", "pywin32": "PSF-2.0", "click": "BSD-3-Clause",
    "typer": "MIT", "requests": "Apache-2.0", "httpx": "BSD-3-Clause", "pydantic": "MIT",
    "pyqt5": "GPL-3.0 (copyleft!)", "pyqt6": "GPL-3.0 (copyleft!)", "pyside6": "LGPL-3.0 (copyleft fraco)",
}
IMPORT_TO_DIST = {"pynvml": "nvidia-ml-py", "win32api": "pywin32", "win32com": "pywin32", "yaml": "pyyaml"}


def iter_files(root: Path):
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            yield path


def scan_content(root: Path) -> list[tuple[str, str, str, int, str]]:
    findings = []
    for path in iter_files(root):
        if path.suffix.lower() not in TEXT_EXT or path.stat().st_size > MAX_BYTES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        for lineno, line in enumerate(text.splitlines(), 1):
            for sev, label, pat in PATTERNS:
                for m in pat.finditer(line):
                    val = m.group(0)
                    if label == "Endereço de e-mail" and val.lower().endswith(IGNORE_EMAIL_DOMAINS):
                        continue
                    if label == "Endereço IPv4 não-loopback" and _looks_like_version(line, m.start()):
                        continue
                    findings.append((sev, label, rel, lineno, val[:80]))
    return findings


def _looks_like_version(line: str, start: int) -> bool:
    prefix = line[max(0, start - 12):start].lower()
    return any(k in prefix for k in ("version", "v", ">=", "==", "~=", "python"))


def scan_sensitive_files(root: Path) -> list[str]:
    return [str(p.relative_to(root)) for p in iter_files(root)
            if SENSITIVE_FILES.search(p.name) and p.name != ".env.example"]


def check_gitignore(root: Path) -> tuple[bool, list[str]]:
    gi = root / ".gitignore"
    if not gi.is_file():
        return False, GITIGNORE_REQUIRED
    entries = {ln.strip() for ln in gi.read_text(encoding="utf-8", errors="ignore").splitlines()}
    normalized = {e.rstrip("/") for e in entries}
    missing = [r for r in GITIGNORE_REQUIRED if r not in entries and r.rstrip("/") not in normalized]
    return True, missing


def check_pyproject(root: Path) -> dict:
    pp = root / "pyproject.toml"
    if not pp.is_file():
        return {"exists": False}
    try:
        data = tomllib.loads(pp.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return {"exists": True, "error": str(exc)}
    proj = data.get("project", {})
    return {
        "exists": True,
        "missing": [k for k in PYPROJECT_REQUIRED if k not in proj],
        "recommended_missing": [k for k in PYPROJECT_RECOMMENDED if k not in proj],
        "scripts": proj.get("scripts", {}),
        "dependencies": proj.get("dependencies", []),
        "optional": proj.get("optional-dependencies", {}),
        "requires_python": proj.get("requires-python"),
        "license": proj.get("license"),
    }


def collect_imports(root: Path) -> set[str]:
    local = {p.stem for p in iter_files(root) if p.suffix == ".py"}
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    found: set[str] = set()
    for path in iter_files(root):
        if path.suffix != ".py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            for n in names:
                top = n.split(".")[0]
                if top not in stdlib and top not in local and not top.startswith("_"):
                    found.add(top)
    return found


def dist_name(req: str) -> str:
    return re.split(r"[<>=!~;\[ ]", req, maxsplit=1)[0].strip().lower()


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    print(f"# Auditoria pré-publicação: {root}\n")

    findings = scan_content(root)
    print(f"## 1. Dados sensíveis no conteúdo ({len(findings)} achados)")
    for sev in ("ALTA", "MEDIA", "BAIXA"):
        group = [f for f in findings if f[0] == sev]
        if not group:
            continue
        print(f"\n### Severidade {sev} ({len(group)})")
        for _, label, rel, ln, val in group[:60]:
            print(f"- [{label}] {rel}:{ln} -> {val}")
        if len(group) > 60:
            print(f"- ... (+{len(group) - 60} ocorrências)")

    sens = scan_sensitive_files(root)
    print(f"\n## 2. Arquivos sensíveis ({len(sens)})")
    for s in sens:
        print(f"- {s}")

    exists, missing_gi = check_gitignore(root)
    print("\n## 3. .gitignore")
    print("- Existe: " + ("sim" if exists else "NÃO"))
    print("- Entradas ausentes: " + (", ".join(missing_gi) if missing_gi else "nenhuma"))

    pp = check_pyproject(root)
    print("\n## 4. pyproject.toml")
    if not pp.get("exists"):
        print("- NÃO encontrado")
    elif "error" in pp:
        print(f"- Erro de parse: {pp['error']}")
    else:
        print("- Campos obrigatórios ausentes: " + (", ".join(pp["missing"]) or "nenhum"))
        print("- Campos recomendados ausentes: " + (", ".join(pp["recommended_missing"]) or "nenhum"))
        print(f"- requires-python: {pp['requires_python']}")
        print(f"- license: {pp['license']}")
        print(f"- [project.scripts]: {pp['scripts'] or 'AUSENTE'}")

    print("\n## 5. Dependências e licenças")
    declared = {dist_name(d) for d in (pp.get("dependencies") or [])}
    for extra in (pp.get("optional") or {}).values():
        declared |= {dist_name(d) for d in extra}
    req = root / "requirements.txt"
    if req.is_file():
        for ln in req.read_text(encoding="utf-8", errors="ignore").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith(("#", "-")):
                declared.add(dist_name(ln))
    imported = {IMPORT_TO_DIST.get(i, i).lower() for i in collect_imports(root)}
    for dep in sorted(declared | imported):
        lic = KNOWN_LICENSES.get(dep, "VERIFICAR MANUALMENTE")
        origin = []
        if dep in declared:
            origin.append("declarada")
        if dep in imported:
            origin.append("importada")
        print(f"- {dep}: {lic} ({', '.join(origin)})")
    undeclared = imported - declared
    if undeclared:
        print("- ⚠️ Importadas mas não declaradas: " + ", ".join(sorted(undeclared)))

    high = sum(1 for f in findings if f[0] == "ALTA") + len(sens)
    print(f"\n## Resumo: {high} achado(s) de severidade ALTA")
    return 1 if high else 0


if __name__ == "__main__":
    raise SystemExit(main())
