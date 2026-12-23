"""Locate Qt Designer assets in source, installed and frozen layouts."""
import os
import sys
from pathlib import Path

SYSTEM_UI_DIR = Path("/usr/share/p2pp")


def find_ui(filename):
    candidates = [
        Path(sys.argv[0]).resolve().parent,
        Path(__file__).resolve().parent.parent,
        Path(sys.prefix) / "share" / "p2pp",
        Path(sys.executable).resolve().parent.parent / "Resources",
        SYSTEM_UI_DIR,
        Path.cwd(),
    ]
    for directory in candidates:
        candidate = directory / filename
        if candidate.is_file():
            return os.fspath(candidate)
    raise FileNotFoundError(f"P2PP UI asset not found: {filename}")
