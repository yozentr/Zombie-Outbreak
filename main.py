"""Entry point for Zombie Outbreak."""

from __future__ import annotations

import sys


def main() -> None:
    from zombie_outbreak import diagnostics

    diagnostics.install()
    diagnostics.stage("importing game")
    try:
        from zombie_outbreak.game import Game
    except ImportError as exc:
        if exc.name == "pygame":
            print("Для запуска игры нужен pygame. Установите зависимости:")
            print("    python -m pip install -r requirements.txt")
            raise SystemExit(1)
        raise

    diagnostics.stage("creating game")
    game = Game()
    diagnostics.stage("game loop", game.screen)
    game.run()
    diagnostics.clean_exit()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except BaseException:
        # A phone has no terminal, so keep the traceback on screen until the
        # player taps it away instead of letting the app vanish silently.
        try:
            from zombie_outbreak import diagnostics

            diagnostics.handle_fatal()
        except Exception:  # noqa: BLE001 - never mask the real failure
            pass
        raise
