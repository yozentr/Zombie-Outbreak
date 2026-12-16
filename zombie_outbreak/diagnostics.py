"""Startup checkpoints and crash reporting for builds without a console.

An Android phone has no terminal, so when the game dies right after the splash
there is no traceback to read and no clue which subsystem failed.  This module
records every startup stage to ``zombie_diagnostics.log`` next to the save file
(the same text is mirrored to the external app directory and to stdout, which
``adb logcat`` shows), and while ``DIAGNOSTIC_MODE`` is on it also paints the
stage name on screen and holds it for a moment.  If a native library crashes
the process, the last painted stage stays on screen just long enough to be
read, which narrows the failure down to one init step.

The module is deliberately import-safe before ``pygame`` is available: only the
standard library and :mod:`zombie_outbreak.device` are used at import time.
"""

from __future__ import annotations

import faulthandler
import os
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import IO

from . import device

# Temporary switch for the 1.0.1 Android startup investigation.  Turn it off
# once the launch crash is understood: only the log file stays useful then.
DIAGNOSTIC_MODE = device.IS_ANDROID

# How long each painted stage stays visible.  Long enough to read, short enough
# that a healthy start is not annoying.
CHECKPOINT_SECONDS = 0.35

LOG_NAME = "zombie_diagnostics.log"

_PRIMARY: IO[str] | None = None
_EXTRA: list[Path] = []
_INSTALLED = False
_PREVIOUS: str | None = None


# ---------------------------------------------------------------------------
# Log plumbing
# ---------------------------------------------------------------------------
def _candidate_dirs() -> list[Path]:
    """Return the directories that may accept the diagnostic log."""
    dirs: list[Path] = []
    try:
        dirs.append(device.save_path().parent)
    except OSError:
        pass

    # /sdcard/Android/data/<package>/files is reachable over USB without
    # root, unlike the private data directory, so mirror the log there.
    private = os.environ.get("ANDROID_PRIVATE")
    if private:
        for part in Path(private).parts:
            if part.count(".") >= 2:
                dirs.append(Path("/storage/emulated/0/Android/data") / part / "files")
                break

    try:
        dirs.append(Path.cwd())
    except OSError:
        pass
    return dirs


def _prepare() -> None:
    """Open the primary log and remember the mirror locations."""
    global _PRIMARY, _EXTRA
    if _PRIMARY is not None or _EXTRA:
        return
    paths: list[Path] = []
    for directory in _candidate_dirs():
        path = directory / LOG_NAME
        if path in paths:
            continue
        paths.append(path)
    for path in paths:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = path.open("w", encoding="utf-8")
        except OSError:
            continue
        handle.write(f"# Zombie Outbreak diagnostics, pid {os.getpid()}\n")
        handle.flush()
        _PRIMARY = handle
        _EXTRA = [other for other in paths if other != path]
        return


def _write(level: str, text: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {level} {text}\n"
    print(f"[zombie] {line.rstrip()}", flush=True)
    _prepare()
    if _PRIMARY is not None:
        try:
            _PRIMARY.write(line)
            _PRIMARY.flush()
            os.fsync(_PRIMARY.fileno())
        except (OSError, ValueError):
            pass
    for path in _EXTRA:
        try:
            with path.open("a", encoding="utf-8") as mirror:
                mirror.write(line)
        except OSError:
            pass


def log_location() -> str:
    """Return the primary log path for the crash screen."""
    _prepare()
    if _PRIMARY is not None:
        return str(_PRIMARY.name)
    return "(log file is not writable)"


def _log_path() -> Path:
    return device.save_path().parent / LOG_NAME


def _scan_previous() -> str | None:
    """Summarise the previous session if it never reached a clean exit.

    A hard crash (native code, out-of-memory kill) cannot paint anything, so
    the stage recorded just before the process died is carried over to the next
    launch and shown on the main menu.
    """
    try:
        text = _log_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    events: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not (line[:2].isdigit() and line[2:3] == ":"):
            continue
        parts = line.split(" ", 2)
        if len(parts) == 3:
            events.append((parts[1], parts[2]))
    if not events:
        return None
    if any(level == "EXIT" for level, _ in events[-2:]):
        return None

    stage_name = "?"
    error = ""
    for level, message in events:
        if level == "STAGE" and message.strip():
            stage_name = message.strip()
        elif level in ("CRASH", "UNCAUGHT", "THREAD") and message.strip():
            error = message.strip().splitlines()[-1].strip()
    report = f"прошлый запуск: {stage_name}"
    if error:
        report += f" | {error}"
    return report


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def install() -> None:
    """Route uncaught exceptions and hard crashes into the log."""
    global _INSTALLED, _PREVIOUS
    if _INSTALLED:
        return
    _INSTALLED = True
    # Read the leftovers before _prepare() truncates the file.
    _PREVIOUS = _scan_previous()
    _prepare()
    if _PRIMARY is not None:
        try:
            faulthandler.enable(file=_PRIMARY, all_threads=True)
        except (AttributeError, ValueError, OSError):
            pass
    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook
    _write("START", f"python {sys.version.split()[0]} on {sys.platform}")
    if _PREVIOUS:
        _write("PREVIOUS", _PREVIOUS)


def previous_failure() -> str | None:
    """Return the summary of an unclean previous session, if there was one."""
    return _PREVIOUS


def clean_exit() -> None:
    """Mark the session as finished so the next launch is not flagged."""
    _write("EXIT", "clean")


def stage(name: str, surface=None) -> None:
    """Record a startup checkpoint, optionally painting it on *surface*."""
    _write("STAGE", name)
    if not DIAGNOSTIC_MODE or surface is None:
        return
    try:
        import pygame

        width, height = surface.get_size()
        strip_height = max(18, height // 14)
        strip = pygame.Surface((width, strip_height))
        strip.fill((10, 12, 10))
        pygame.draw.line(
            strip, (196, 60, 48), (0, strip_height - 1), (width, strip_height - 1)
        )
        font = pygame.font.Font(None, max(14, strip_height - 6))
        label = font.render(name, True, (238, 238, 222))
        strip.blit(label, (6, (strip_height - label.get_height()) // 2))
        surface.blit(strip, (0, 0))
        pygame.display.flip()
        pygame.time.wait(int(CHECKPOINT_SECONDS * 1000))
    except Exception:  # noqa: BLE001 - diagnostics must never break the game
        pass


def show_previous(surface=None, seconds: float = 1.5) -> None:
    """Paint the previous-session report before any risky init stage.

    If the game dies again while loading fonts, sprites or sounds, the main
    menu is never drawn; showing the report right after the display opens
    keeps the last recorded stage visible on the next launch.
    """
    report = _PREVIOUS
    if not DIAGNOSTIC_MODE or not report or surface is None:
        return
    try:
        import pygame

        width, height = surface.get_size()
        surface.fill((12, 14, 12))
        font = pygame.font.Font(None, max(18, height // 18))
        small = pygame.font.Font(None, max(14, height // 28))
        title = font.render("прошлый запуск не завершился", True, (255, 210, 190))
        surface.blit(title, (16, height // 2 - 40))
        label = small.render(report, True, (238, 238, 222))
        surface.blit(label, (16, height // 2))
        pygame.display.flip()
        pygame.time.wait(int(seconds * 1000))
    except Exception:  # noqa: BLE001 - diagnostics must never break the game
        pass


def info(label: str, value: object) -> None:
    """Log a one-off environment fact (versions, display size, drivers)."""
    _write("INFO", f"{label}: {value}")


def handle_fatal() -> None:
    """Log the active exception and keep it on screen until the user taps."""
    text = traceback.format_exc()
    _write("CRASH", text)
    try:
        show_crash(text)
    except Exception:  # noqa: BLE001 - never mask the original failure
        pass


def _excepthook(exc_type, exc_value, exc_tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    _write("UNCAUGHT", text)


def _thread_excepthook(args) -> None:
    text = "".join(
        traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
    )
    _write("THREAD", f"{args.thread.name if args.thread else '?'}\n{text}")


# ---------------------------------------------------------------------------
# Crash screen
# ---------------------------------------------------------------------------
def show_crash(text: str, min_seconds: float = 1.0) -> None:
    """Render *text* fullscreen so the failure can be photographed or read."""
    import pygame

    pygame.display.init()
    pygame.font.init()
    screen, size = _crash_display()
    if screen is None:
        return

    font_size = max(12, size[1] // 42)
    try:
        from . import assets

        font = assets.load_font(font_size)
    except Exception:  # noqa: BLE001 - the crash screen must never depend on assets
        font = pygame.font.Font(None, font_size)
    line_height = font.get_linesize()
    char_width = max(1, font.size("M")[0])
    usable = size[0] - 24
    per_line = max(24, usable // char_width)

    wrapped: list[str] = []
    for raw in text.splitlines() or ["(empty traceback)"]:
        line = raw.expandtabs(4)
        while line:
            wrapped.append(line[:per_line])
            line = line[per_line:]
        if not raw:
            wrapped.append("")
    wrapped.append("")
    wrapped.append("Tap the screen to close.")
    wrapped.append(f"log: {log_location()}")

    clock = pygame.time.Clock()
    started = time.monotonic()
    running = True
    offset = 0
    max_visible = max(1, (size[1] - line_height * 3) // line_height)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type in (
                pygame.KEYDOWN,
                pygame.MOUSEBUTTONDOWN,
                pygame.FINGERDOWN,
            ):
                if time.monotonic() - started > min_seconds:
                    if event.type == pygame.KEYDOWN and event.key in (
                        pygame.K_DOWN,
                        pygame.K_RIGHT,
                    ):
                        offset = min(max(0, len(wrapped) - max_visible), offset + max_visible)
                    elif event.type == pygame.KEYDOWN and event.key in (
                        pygame.K_UP,
                        pygame.K_LEFT,
                    ):
                        offset = max(0, offset - max_visible)
                    elif event.type != pygame.KEYDOWN:
                        running = False
        screen.fill((8, 10, 9))
        pygame.draw.rect(screen, (196, 60, 48), (0, 0, size[0], line_height * 2))
        title = font.render("ZOMBIE OUTBREAK - startup error", True, (255, 240, 232))
        screen.blit(title, (12, (line_height * 2 - title.get_height()) // 2))
        for index, line in enumerate(wrapped[offset : offset + max_visible]):
            surface = font.render(line or " ", True, (226, 228, 214))
            screen.blit(surface, (12, line_height * 2 + 6 + index * line_height))
        pygame.display.flip()
        clock.tick(30)


def _crash_display():
    """Open a fullscreen crash screen, falling back to a plain window."""
    import pygame

    try:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        if screen.get_width() > 0 and screen.get_height() > 0:
            return screen, screen.get_size()
    except pygame.error:
        pass
    try:
        screen = pygame.display.set_mode((960, 540))
        return screen, screen.get_size()
    except pygame.error:
        return None, (0, 0)
