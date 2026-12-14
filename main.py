"""Entry point for Zombie Outbreak."""

from __future__ import annotations

import sys


def main() -> None:
    try:
        from zombie_outbreak.game import Game
    except ImportError as exc:
        if exc.name == "pygame":
            print("Для запуска игры нужен pygame. Установите зависимости:")
            print("    python -m pip install -r requirements.txt")
            raise SystemExit(1)
        raise

    Game().run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
