from __future__ import annotations

import dataclasses
from pathlib import Path
import sys

# Adiciona a raiz do projeto ao sys.path para importar config.py
ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config  # noqa: E402


def main() -> int:
    manual_path = ROOT_DIR / "docs" / "MANUAL.md"
    if not manual_path.is_file():
        print(f"[ERRO] Arquivo {manual_path} não encontrado!")
        return 1

    content = manual_path.read_text(encoding="utf-8")
    missing: list[str] = []

    # 1. Verificar se todos os temas de THEME_PRESETS estão documentados no MANUAL.md
    for theme_name in config.THEME_PRESETS:
        if f"`{theme_name}`" not in content:
            missing.append(f"Tema ausente em docs/MANUAL.md: `{theme_name}`")

    # 2. Verificar se todos os estilos de barra de BAR_STYLES estão documentados no MANUAL.md
    for style_name, (fill_char, _empty_char) in config.BAR_STYLES.items():
        if f"`{style_name}`" not in content:
            missing.append(f"Estilo de barra ausente em docs/MANUAL.md: `{style_name}`")
        if fill_char not in content:
            missing.append(
                f"Caractere visual do estilo `{style_name}` ({fill_char!r}) ausente em docs/MANUAL.md"
            )

    # 3. Verificar se todas as chaves de configuração de AppConfig e PanelsConfig estão no MANUAL.md
    internal_fields = {
        "config_path",
        "panels",
        "theme",
        "watchlist",
        "watchlist_lookup",
        "name",
        "bar_fill",
        "bar_empty",
    }
    if "`preset`" not in content:
        missing.append("Opção [theme] ausente em docs/MANUAL.md: `preset`")
    if "`targets`" not in content:
        missing.append("Opção [watchlist] ausente em docs/MANUAL.md: `targets`")
    for field in dataclasses.fields(config.AppConfig):
        if field.name not in internal_fields and f"`{field.name}`" not in content:
            missing.append(f"Opção [general] ausente em docs/MANUAL.md: `{field.name}`")

    for field in dataclasses.fields(config.PanelsConfig):
        if f"`{field.name}`" not in content:
            missing.append(f"Opção [panels] ausente em docs/MANUAL.md: `{field.name}`")

    for field in dataclasses.fields(config.ThemeConfig):
        if field.name not in internal_fields and f"`{field.name}`" not in content:
            missing.append(f"Opção [theme] ausente em docs/MANUAL.md: `{field.name}`")

    # 4. Verificar se os atalhos interativos essenciais e colunas de processo estão documentados
    for token in ("[q]", "[r]", "[s]", "[t]", "[b]", "[d]", "DISCO", '"disk"', "--diag-temp"):
        if token not in content:
            missing.append(f"Item essencial ausente em docs/MANUAL.md: `{token}`")

    if missing:
        print("STATUS: FALHA NA SINCRONIZAÇÃO DO MANUAL")
        for item in missing:
            print(f"  - {item}")
        return 1

    print("STATUS: OK (docs/MANUAL.md 100% sincronizado com config.py e atalhos da TUI)")
    print(f"  - Temas verificados ({len(config.THEME_PRESETS)}): {', '.join(config.THEME_PRESETS)}")
    print(f"  - Estilos de barra verificados ({len(config.BAR_STYLES)}): {', '.join(config.BAR_STYLES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
