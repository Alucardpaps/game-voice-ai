"""Kaynak ve yazılabilir dizinler — kaynak kod ve .exe için."""
from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """config.json burada durur (exe yanındaki klasör veya proje kökü)."""
    if is_frozen():
        exe_parent = Path(sys.executable).resolve().parent
        if (exe_parent / "config.json").exists():
            return exe_parent
        if (exe_parent.parent / "config.json").exists():
            return exe_parent.parent
        return exe_parent
    return Path(__file__).resolve().parent


def resource_dir() -> Path:
    """static/ gibi paketlenmiş dosyalar."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        exe_parent = Path(sys.executable).resolve().parent
        internal = exe_parent / "_internal"
        if (internal / "static").exists():
            return internal
        if (exe_parent / "static").exists():
            return exe_parent
        return exe_parent
    return Path(__file__).resolve().parent
