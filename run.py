#!/usr/bin/env python3
"""Zero-install launcher for mcu-yolo-training-monitor (Windows, Linux, macOS)."""

from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap() -> None:
    src_dir = str(Path(__file__).resolve().parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


if __name__ == "__main__":
    _bootstrap()
    from mcu_yolo_monitor.cli import main

    raise SystemExit(main())
