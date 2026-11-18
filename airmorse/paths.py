"""Locations for bundled assets and per-user files."""

import os
import sys
from pathlib import Path

APP_NAME = "AirMorse"


def package_root() -> Path:
    return Path(__file__).resolve().parent


def project_root() -> Path:
    return package_root().parent


def user_data_dir() -> Path:
    """Writable folder for settings and downloads; the install folder may be read-only."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming"
        return Path(base) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / APP_NAME.lower()
