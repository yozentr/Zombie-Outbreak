"""Generate the Android launcher icon and splash screen.

Run from the project root:  python tools/make_android_assets.py
The PNG files are committed so the APK build does not need this step.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from zombie_outbreak import assets  # noqa: E402
from zombie_outbreak import settings as S  # noqa: E402

OUT = ROOT / "build_assets"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    pygame.init()

    icon = pygame.transform.scale(assets.make_icon(), (512, 512))
    pygame.image.save(icon, OUT / "icon.png")

    splash = pygame.Surface((S.WINDOW_W, S.WINDOW_H))
    splash.fill(S.GRASS)
    # Chunky grass speckles, matching the in-game field.
    rand = random.Random(7)
    for _ in range(420):
        x = rand.randrange(S.WINDOW_W)
        y = rand.randrange(S.WINDOW_H)
        colour = rand.choice((S.GRASS_LIGHT, S.GRASS_DARK, S.GRASS_DEEP))
        splash.fill(colour, (x, y, rand.choice((1, 1, 2)), 1))
    font = pygame.font.Font(str(assets.BUNDLED_FONT), 78)
    font.set_bold(True)
    title = font.render("ZOMBIE OUTBREAK", False, (238, 226, 181))
    splash.blit(title, title.get_rect(center=(S.WINDOW_W // 2, 316)))
    small = pygame.font.Font(str(assets.BUNDLED_FONT), 24)
    sub = small.render("ВЫЖИВИ В ОРДЕ", False, (168, 196, 140))
    splash.blit(sub, sub.get_rect(center=(S.WINDOW_W // 2, 382)))
    pygame.image.save(splash, OUT / "presplash.png")

    pygame.quit()
    print("wrote", OUT / "icon.png", "and", OUT / "presplash.png")


if __name__ == "__main__":
    main()
