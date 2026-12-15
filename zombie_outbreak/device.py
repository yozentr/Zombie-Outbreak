"""Runtime environment helpers shared by the desktop and Android builds."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_android() -> bool:
    """Return True when the game runs inside a python-for-android APK.

    ``ZOMBIE_FORCE_ANDROID=1`` lets desktop builds exercise the mobile code
    path (fullscreen layout, on-screen controls on by default).
    """
    if os.environ.get("ZOMBIE_FORCE_ANDROID") == "1":
        return True
    return (
        "ANDROID_ARGUMENT" in os.environ
        or "ANDROID_PRIVATE" in os.environ
        or sys.platform == "android"
    )


IS_ANDROID = is_android()


def save_path() -> Path:
    """Return a writable location for ``save.json``.

    Inside an APK the application directory is read-only, so records go to
    the app-private storage directory python-for-android provides.
    """
    if IS_ANDROID:
        base = os.environ.get("ANDROID_PRIVATE") or os.environ.get("HOME") or "."
        return Path(base) / "save.json"
    return Path(__file__).resolve().parent.parent / "save.json"
