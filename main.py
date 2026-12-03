#!/usr/bin/env python3
"""FORGE — entry point.

Run ``python main.py`` for the desktop application, ``--benchmark`` for measured
performance numbers and ``--screenshot PATH`` for a headless capture.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
