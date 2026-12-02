"""Small helper for source-tree and frozen-app resources."""
from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    if getattr(sys, "frozen", False):
        bases = [
            Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)),
            Path(sys.executable).resolve().parent,
            Path(sys.executable).resolve().parent.parent / "Resources",
        ]
        for base in bases:
            candidate = base / relative
            if candidate.exists():
                return candidate
        return bases[0] / relative
    else:
        base = Path(__file__).resolve().parents[3]
    return base / relative
