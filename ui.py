"""Console set-up and colour, so the trace reads the same on Windows, macOS and Linux."""

from __future__ import annotations

import os
import sys

_COLOUR = False

CODES = {"red": "31", "green": "32", "yellow": "33", "cyan": "36",
         "bold": "1", "dim": "2", "redbold": "1;31", "greenbold": "1;32"}


def setup(colour: bool = True) -> None:
    """Make printing safe on any console, and turn on colour where it works."""
    global _COLOUR
    for stream in (sys.stdout, sys.stderr):
        try:
            # Older Windows consoles default to a code page without the
            # dash characters used in the trace; UTF-8 avoids a crash.
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if not colour or os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        _COLOUR = False
        return
    if os.name == "nt":
        # An empty system() call switches Windows 10+ consoles into the mode
        # that understands colour codes.
        os.system("")
    _COLOUR = True


def c(text: str, style: str) -> str:
    if not _COLOUR:
        return text
    return f"\033[{CODES[style]}m{text}\033[0m"


def origin(label: str) -> str:
    padded = f"{label:<9}"
    return c(padded, "yellow" if label == "EXTERNAL" else "cyan")
