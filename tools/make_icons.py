"""Render FORGE's application icons from the painted logo."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.ui import theme  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv[:1])
    theme.load_fonts(ROOT / "assets")
    icons = ROOT / "assets" / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    theme.app_logo(256).save(str(icons / "icon.png"), "PNG")
    theme.app_logo(256).save(str(icons / "icon.ico"), "ICO")
    for size in (16, 32, 64, 128, 256, 512):
        theme.app_logo(size).save(str(icons / f"icon-{size}.png"), "PNG")
    app.quit()
    print(f"icons written to {icons}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
