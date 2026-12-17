"""Procedurally generated pixel art, fonts and sound effects.

The game deliberately ships without binary assets: every sprite and sound in
this module is created at startup.  That keeps the project self-contained and
makes the pixel look easy to tweak.
"""

from __future__ import annotations

import array
import math
import random
from pathlib import Path
from typing import Iterable

import pygame

from . import device
from . import settings as S


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------
# Bundled so Android (which has none of the desktop fonts) keeps the crisp
# monospace look and full Cyrillic coverage.
BUNDLED_FONT = Path(__file__).resolve().parent / "fonts" / "DejaVuSansMono.ttf"


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Return a crisp (non-antialiased) monospace font with Cyrillic glyphs."""
    # On Android pygame would shell out to `fc-list` for every system font
    # lookup, and the phone fonts have no Cyrillic glyphs anyway, so the
    # bundled face is both faster and the only complete one.
    if not device.IS_ANDROID:
        for name in ("consolas", "couriernew", "dejavusansmono", "liberationmono"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                font = pygame.font.Font(path, size)
                font.set_bold(bold)
                return font
    if BUNDLED_FONT.is_file():
        try:
            font = pygame.font.Font(str(BUNDLED_FONT), size)
            font.set_bold(bold)
            return font
        except (OSError, pygame.error):
            pass
    font = pygame.font.Font(None, size)
    font.set_bold(bold)
    return font


class Fonts:
    def __init__(self) -> None:
        self.tiny = load_font(9)
        self.small = load_font(12)
        self.medium = load_font(16)
        self.large = load_font(26, bold=True)
        self.title = load_font(52, bold=True)
        self.huge = load_font(70, bold=True)


# ---------------------------------------------------------------------------
# Pixel drawing helpers
# ---------------------------------------------------------------------------
def _pixel_ellipse(
    surface: pygame.Surface,
    colour: tuple[int, int, int],
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    step: int = 2,
) -> None:
    """Draw a chunky, pixel-grid aligned ellipse."""
    for y in range(int(-ry), int(ry) + 1, step):
        for x in range(int(-rx), int(rx) + 1, step):
            if (x * x) / (rx * rx) + (y * y) / (ry * ry) <= 1.0:
                surface.fill(colour, (int(cx + x), int(cy + y), step, step))


def _outlined_rect(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] = S.BLACK,
) -> None:
    pygame.draw.rect(surface, outline, rect.inflate(2, 2))
    pygame.draw.rect(surface, fill, rect)


def _make_player_frame(step: int) -> pygame.Surface:
    """Top-down survivor, facing right.  ``step`` animates the legs."""
    surf = pygame.Surface((30, 30), pygame.SRCALPHA)
    outline = (25, 29, 36)
    pants = (43, 49, 68)
    pants_hi = (64, 73, 96)
    shirt = (57, 91, 117)
    shirt_hi = (85, 127, 153)
    shirt_dark = (40, 67, 89)
    skin = (226, 174, 126)
    skin_hi = (245, 200, 152)
    skin_dark = (184, 132, 92)
    hair = (69, 43, 33)
    scarf = (181, 65, 52)
    gun = (49, 54, 64)
    gun_hi = (126, 133, 143)
    boot = (28, 30, 37)

    # Legs and boots peek out behind the torso.
    leg_y = 10 if step % 2 == 0 else 11
    for y in (leg_y, leg_y + 8):
        _outlined_rect(surf, pygame.Rect(6, y, 8, 3), pants, outline)
        surf.fill(pants_hi, (7, y, 4, 1))
        surf.fill(boot, (5, y, 3, 3))
        surf.fill(outline, (4, y + 2, 4, 1))

    # Shoulders / torso.  Keeping it oval makes the rotation readable.
    _pixel_ellipse(surf, outline, 14, 15, 8.4, 9.6)
    _pixel_ellipse(surf, shirt, 14, 15, 7.0, 8.2)
    surf.fill(shirt_hi, (11, 8, 6, 2))
    surf.fill(shirt_hi, (9, 11, 2, 4))
    surf.fill(shirt_dark, (9, 20, 9, 2))
    surf.fill(shirt_dark, (17, 10, 2, 3))
    surf.fill(scarf, (16, 9, 4, 2))
    surf.fill((211, 88, 68), (16, 9, 2, 1))
    surf.fill((156, 53, 47), (16, 21, 4, 2))

    # Head (from above), pushed slightly forward.
    _pixel_ellipse(surf, outline, 17, 15, 5.6, 5.3)
    _pixel_ellipse(surf, skin, 17, 15, 4.4, 4.1)
    surf.fill(skin_hi, (16, 11, 3, 2))
    surf.fill(hair, (12, 11, 4, 8))
    surf.fill((91, 58, 42), (13, 12, 2, 6))
    surf.fill((198, 143, 101), (17, 18, 3, 1))
    surf.fill((58, 42, 35), (20, 13, 1, 1))
    surf.fill((58, 42, 35), (20, 16, 1, 1))

    # Arms and hands reaching toward the weapon.
    arm_y = 10 if step % 2 == 0 else 11
    _outlined_rect(surf, pygame.Rect(16, arm_y, 6, 3), shirt_dark, outline)
    _outlined_rect(surf, pygame.Rect(16, arm_y + 8, 6, 3), shirt_dark, outline)
    surf.fill(shirt_hi, (17, arm_y, 3, 1))
    surf.fill(shirt_hi, (17, arm_y + 8, 3, 1))
    _outlined_rect(surf, pygame.Rect(21, arm_y + 1, 4, 3), skin, outline)
    _outlined_rect(surf, pygame.Rect(21, arm_y + 9, 4, 3), skin, outline)
    surf.fill(skin_hi, (22, arm_y + 1, 2, 1))
    surf.fill(skin_hi, (22, arm_y + 9, 2, 1))
    surf.fill(skin_dark, (21, arm_y + 3, 3, 1))
    surf.fill(skin_dark, (21, arm_y + 11, 3, 1))

    # Pistol with a bright top edge so its direction stays legible.
    _outlined_rect(surf, pygame.Rect(23, 13, 7, 4), gun, outline)
    surf.fill(gun_hi, (24, 13, 6, 1))
    surf.fill((29, 32, 39), (28, 13, 2, 2))
    surf.fill((35, 39, 48), (23, 17, 3, 2))
    surf.fill((22, 25, 31), (29, 14, 1, 2))
    surf.fill(skin, (23, 15, 2, 2))
    surf.fill(skin_dark, (23, 17, 2, 1))

    return surf


def _make_zombie_frame(kind: str, step: int) -> pygame.Surface:
    palette = S.ZOMBIE_TYPES[kind]
    sizes = {"brute": 32, "giant": 56, "runner": 28, "elite": 32, "darter": 30, "bomber": 36, "witch": 32}
    scales = {"brute": 1.34, "giant": 1.8, "runner": 0.94, "elite": 1.15, "darter": 0.94, "bomber": 1.15, "witch": 1.15}
    size = sizes.get(kind, 24)
    scale = scales.get(kind, 1.0)
    c = size / 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    outline = (28, 32, 29)
    body = palette["body"]
    body_dark = tuple(max(0, v - 30) for v in body)
    body_light = tuple(min(255, v + 24) for v in body)
    shirt = palette["shirt"]
    shirt_dark = tuple(max(0, v - 26) for v in shirt)
    eye = palette["eye"]
    blood = (112, 37, 42)
    bone = (211, 202, 168)

    torso_rx = 6.7 * scale
    torso_ry = 8.1 * scale
    head_r = 4.5 * scale

    # Shambling legs behind the body.
    leg_y = 7 + (step % 2) * 2
    leg_len = 8.0 * scale
    for y in (leg_y, leg_y + int(6 * scale)):
        _outlined_rect(
            surf,
            pygame.Rect(int(c - leg_len - 1), y, int(leg_len), max(2, int(3 * scale))),
            (57, 56, 50),
            outline,
        )
        surf.fill((30, 31, 30), (int(c - leg_len) - 2, y, 2, max(2, int(2 * scale))))

    body_cx = c - 1.4
    _pixel_ellipse(surf, outline, body_cx, c, torso_rx + 1.2, torso_ry + 1.2)
    _pixel_ellipse(surf, body, body_cx, c, torso_rx, torso_ry)
    surf.fill(body_light, (int(body_cx - torso_rx * 0.8), int(c - torso_ry * 0.8), 3, 2))

    # Ragged shirt, deliberately not covering the green shoulders.
    _pixel_ellipse(surf, shirt, body_cx - 0.4, c + 1.2, torso_rx * 0.78, torso_ry * 0.68)
    surf.fill(shirt_dark, (int(body_cx - torso_rx * 0.5), int(c + torso_ry * 0.35), int(torso_rx * 1.1), 2))
    if kind == "witch":
        # Long dark-purple robe.  It is wide enough to swallow both arms,
        # leaving only sealed sleeves where the hands would be.
        robe_dark = tuple(max(0, v - 22) for v in shirt)
        robe_hi = tuple(min(255, v + 28) for v in shirt)
        _pixel_ellipse(surf, (28, 17, 42), body_cx, c + 1.5, torso_rx + 3.4, torso_ry + 1.7)
        _pixel_ellipse(surf, shirt, body_cx, c + 0.6, torso_rx + 2.4, torso_ry + 1.1)
        # Sealed sleeves: the witch's hands never leave the robe.
        for sleeve_y in (c - torso_ry * 0.55, c + torso_ry * 0.45):
            sx0 = int(body_cx + torso_rx * 0.35)
            sy0 = int(sleeve_y)
            sw = max(4, int(9.5 * scale))
            sh = max(3, int(4.0 * scale))
            pygame.draw.rect(surf, (28, 17, 42), (sx0, sy0, sw, sh))
            surf.fill(shirt, (sx0, sy0, sw - 1, sh - 1))
            surf.fill(robe_hi, (sx0 + 1, sy0, max(2, sw - 4), 1))
            surf.fill(
                (22, 14, 32),
                (sx0 + sw - max(2, int(2.5 * scale)), sy0 + 1, max(1, int(2 * scale)), max(1, sh - 2)),
            )
        # Hem and a couple of vertical folds.
        surf.fill(robe_dark, (int(body_cx - torso_rx * 0.9), int(c + torso_ry * 0.75), int(torso_rx * 1.8), 2))
        surf.fill(robe_hi, (int(body_cx - torso_rx * 0.45), int(c - torso_ry * 0.35), 2, int(torso_ry * 0.9)))
        surf.fill(robe_dark, (int(body_cx + torso_rx * 0.2), int(c - torso_ry * 0.1), 2, int(torso_ry * 1.0)))
    # Torn fabric holes.
    surf.fill(body_dark, (int(body_cx - 3), int(c - 3), 2, 2))
    surf.fill(body, (int(body_cx + 2), int(c + 4), 2, 2))
    if kind in ("walker", "brute", "elite", "darter", "bomber", "witch"):
        surf.fill(blood, (int(body_cx + 1), int(c), 2, 3))
        surf.fill(blood, (int(body_cx - 3), int(c + 4), 2, 1))
    if kind == "runner":
        surf.fill(blood, (int(body_cx + 2), int(c - 2), 2, 1))

    # Head pushed forward so the facing direction reads at a glance.
    head_cx = c + 2.5 * scale
    head_cy = c - 0.5
    if kind == "witch":
        # Purple hood around the head; the green face peeks out of it.
        _pixel_ellipse(surf, (28, 17, 42), head_cx, head_cy, head_r + 2.4, head_r + 2.2)
        _pixel_ellipse(surf, shirt, head_cx, head_cy, head_r + 1.6, head_r + 1.5)
        surf.fill(
            tuple(min(255, v + 30) for v in shirt),
            (int(head_cx - head_r * 0.5), int(head_cy - head_r - 1), 3, 1),
        )
    _pixel_ellipse(surf, outline, head_cx, head_cy, head_r + 1.2, head_r + 1.1)
    _pixel_ellipse(surf, body, head_cx, head_cy, head_r, head_r * 0.95)
    surf.fill(body_light, (int(head_cx - head_r * 0.7), int(head_cy - head_r), 2, 2))
    surf.fill(body_dark, (int(head_cx + 1), int(head_cy + head_r - 1), 3, 1))
    # Greasy hair on the back and a little fringe.
    if kind != "witch":
        surf.fill((55, 45, 34), (int(head_cx - head_r), int(head_cy - head_r + 1), max(2, int(3 * scale)), 2))
        surf.fill((73, 58, 40), (int(head_cx - head_r + 1), int(head_cy - head_r + 2), max(2, int(2 * scale)), 1))
    # Eyes and broken jaw.
    surf.fill(eye, (int(head_cx + 1), int(head_cy - 2), 2, 2))
    if kind != "runner":
        surf.fill(eye, (int(head_cx + 1), int(head_cy + 1), 2, 2))
    else:
        surf.fill((76, 48, 35), (int(head_cx + 1), int(head_cy + 1), 3, 2))
    surf.fill((25, 24, 22), (int(head_cx + 2), int(head_cy + 3), 3, 1))
    surf.fill(blood, (int(head_cx + 2), int(head_cy + 4), 2, 1))

    # Reaching arms / claws.  The witch keeps her hands inside the robe.
    arm_y = 5 if step % 2 == 0 else 4
    if kind != "witch":
        for index, y in enumerate((arm_y, arm_y + int(10 * scale))):
            arm_x = int(c + 4 * scale)
            arm_w = int(7 * scale)
            _outlined_rect(
                surf,
                pygame.Rect(arm_x, y, arm_w, max(2, int(2.6 * scale))),
                body,
                outline,
            )
            surf.fill(body_light, (arm_x + 1, y, max(2, int(3 * scale)), 1))
            # Torn sleeve on the upper arm.
            if kind != "runner" or index == 0:
                surf.fill(shirt_dark, (arm_x, y, max(1, int(2 * scale)), max(2, int(2 * scale))))
            surf.fill(bone, (int(c + 10 * scale), y, 2, max(2, int(2 * scale))))
            pygame.draw.rect(surf, (235, 226, 188), (int(c + 11 * scale), y, 1, 1))

    if kind == "brute":
        # Exposed ribs and a nasty scar.
        surf.fill((197, 183, 149), (int(body_cx - 5), int(c + 2), 4, 1))
        surf.fill((197, 183, 149), (int(body_cx - 4), int(c + 4), 3, 1))
        surf.fill((93, 42, 39), (int(head_cx + 2), int(head_cy - 4), 1, 4))
        surf.fill(shirt, (int(body_cx - torso_rx), int(c - 2), int(2 * scale), int(4 * scale)))
    if kind == "runner":
        # Red bandana trailing behind.
        surf.fill((151, 51, 48), (int(c - 10), int(c - 1), 5, 2))
        surf.fill((181, 70, 61), (int(c - 12), int(c), 3, 1))
        # Short throwing spear held forward in the lower hand.
        shaft_start = int(c + 3 * scale)
        tip_x = int(c + 12 * scale)
        spear_y = arm_y + int(10 * scale)
        pygame.draw.line(surf, outline, (shaft_start, spear_y), (tip_x, spear_y), 4)
        pygame.draw.line(
            surf, (171, 120, 66), (shaft_start, spear_y), (tip_x - 1, spear_y), 2
        )
        surf.fill((214, 166, 98), (shaft_start + 2, spear_y - 1, max(2, tip_x - shaft_start - 3), 1))
        surf.fill((78, 47, 34), (tip_x - 5, spear_y - 1, 2, 3))
        surf.fill((192, 198, 196), (tip_x, spear_y - 2, 2, 5))
        surf.fill((238, 241, 228), (tip_x + 1, spear_y - 1, 1, 3))
    if kind == "elite":
        # Sickly yellow pustules and glowing infection spots.
        surf.fill((238, 219, 96), (int(body_cx - 4), int(c - 2), 2, 2))
        surf.fill((238, 219, 96), (int(body_cx + 3), int(c + 3), 2, 1))
        surf.fill((154, 132, 40), (int(body_cx - 2), int(c + 5), 2, 1))
        surf.fill((255, 196, 74), (int(head_cx - 2), int(head_cy - 3), 2, 1))
        surf.fill((255, 220, 120), (int(head_cx + 2), int(head_cy - 2), 1, 1))
        # Same pistol as the survivor, held in the lower hand.
        gun = (49, 54, 64)
        gun_hi = (126, 133, 143)
        gun_x = int(c + 7 * scale)
        gun_y = arm_y + int(10 * scale)
        _outlined_rect(surf, pygame.Rect(gun_x, gun_y, 7, 4), gun, outline)
        surf.fill(gun_hi, (gun_x + 1, gun_y, 6, 1))
        surf.fill((29, 32, 39), (gun_x + 5, gun_y, 2, 2))
        surf.fill((35, 39, 48), (gun_x, gun_y + 4, 3, 2))
    if kind == "darter":
        # Green venom sacs and purple infection spots.
        surf.fill((188, 242, 120), (int(body_cx - 4), int(c - 2), 2, 2))
        surf.fill((111, 168, 94), (int(body_cx + 3), int(c + 3), 2, 1))
        surf.fill((91, 56, 112), (int(body_cx - 2), int(c + 5), 2, 1))
        surf.fill((177, 116, 214), (int(head_cx - 2), int(head_cy - 3), 2, 1))
        # Blowpipe held in the lower hand.
        tube = (67, 122, 60)
        tube_hi = (108, 166, 88)
        mouth = (122, 67, 156)
        tube_x = int(c + 7 * scale)
        tube_y = arm_y + int(9 * scale)
        pygame.draw.rect(surf, outline, (tube_x, tube_y, 8, 3))
        surf.fill(tube, (tube_x + 1, tube_y + 1, 6, 1))
        surf.fill(tube_hi, (tube_x + 1, tube_y + 1, 3, 1))
        surf.fill(mouth, (tube_x + 5, tube_y, 3, 2))
    if kind == "bomber":
        # Dark-green sapper holding a lit bomb in the lower hand.
        surf.fill((36, 62, 38), (int(body_cx - 4), int(c - 1), 2, 2))
        surf.fill((92, 138, 84), (int(body_cx + 3), int(c + 3), 2, 1))
        surf.fill((26, 44, 28), (int(body_cx - 2), int(c + 5), 3, 1))
        bomb_cx = int(c + 8 * scale)
        bomb_cy = arm_y + int(9 * scale)
        pygame.draw.circle(surf, outline, (bomb_cx + 2, bomb_cy + 2), 4)
        pygame.draw.circle(surf, (33, 36, 34), (bomb_cx + 2, bomb_cy + 2), 3)
        surf.fill((84, 89, 79), (bomb_cx + 1, bomb_cy, 1, 1))
        pygame.draw.line(surf, (143, 112, 62), (bomb_cx + 2, bomb_cy - 1), (bomb_cx + 4, bomb_cy - 5), 1)
        surf.fill((255, 177, 71), (bomb_cx + 4, bomb_cy - 6, 2, 2))
        surf.fill((255, 235, 158), (bomb_cx + 4, bomb_cy - 6, 1, 1))
    if kind == "giant":
        # Scrap shoulder plates, scars and a huge two-handed hammer held out
        # in front (the sprite rotates toward the facing angle).
        surf.fill((132, 128, 118), (int(body_cx - 5), int(c - 2), 5, 2))
        surf.fill((178, 172, 158), (int(body_cx - 4), int(c - 3), 3, 1))
        surf.fill((107, 67, 49), (int(body_cx - 3), int(c + 4), 5, 2))
        surf.fill((93, 42, 39), (int(head_cx + 3), int(head_cy - 4), 1, 5))
        sway = step % 2
        hand_x = int(c + 5 * scale)
        hand_y = arm_y + int(10 * scale) + sway
        head_x = int(c + 12 * scale)
        head_y = 3 + sway
        pygame.draw.line(surf, outline, (hand_x, hand_y), (head_x + 1, head_y + 14), 5)
        pygame.draw.line(surf, (121, 88, 52), (hand_x, hand_y), (head_x + 1, head_y + 14), 3)
        pygame.draw.line(surf, (171, 128, 78), (hand_x + 1, hand_y - 1), (head_x, head_y + 12), 1)
        _outlined_rect(
            surf,
            pygame.Rect(head_x, head_y, 6, 28),
            (76, 80, 92),
            outline,
        )
        surf.fill((126, 133, 146), (head_x + 1, head_y + 2, 2, 17))
        surf.fill((176, 183, 196), (head_x + 1, head_y + 3, 2, 3))
        surf.fill((46, 49, 57), (head_x + 4, head_y + 3, 1, 22))
        surf.fill((46, 49, 57), (head_x, head_y + 7, 5, 1))
        surf.fill((46, 49, 57), (head_x, head_y + 20, 5, 1))
    if kind == "witch":
        # Sickly green skin and glowing purple eyes peeking from the hood.
        surf.fill((227, 172, 252), (int(head_cx + 2), int(head_cy - 2), 1, 1))
        # Small glowing runes stitched into the robe.
        rune = (150, 92, 196)
        surf.fill(rune, (int(body_cx - 4), int(c + 2), 2, 1))
        surf.fill(rune, (int(body_cx + 2), int(c - 1), 1, 2))
        surf.fill((196, 142, 230), (int(body_cx - 3), int(c - 3), 1, 1))
    if kind == "walker":
        surf.fill((27, 29, 26), (int(head_cx - 1), int(head_cy - 5), 3, 1))

    return surf


def _make_flash(sprite: pygame.Surface) -> pygame.Surface:
    flash = sprite.copy()
    flash.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return flash


def _make_rage(sprite: pygame.Surface) -> pygame.Surface:
    """Red-hot version of a sprite used by enraged zombies."""
    hot = sprite.copy()
    hot.fill((104, 30, 0), special_flags=pygame.BLEND_RGB_ADD)
    return hot


def _make_rock(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    surf = pygame.Surface((34, 26), pygame.SRCALPHA)
    cx, base_y = 17, 23

    points: list[tuple[int, int]] = []
    count = 8
    for i in range(count):
        angle = -math.pi + (math.pi * i / (count - 1))
        x = cx + math.cos(angle) * rng.uniform(11.5, 15.0)
        y = base_y - 4 + math.sin(angle) * rng.uniform(5.0, 7.3)
        points.append((int(x), int(y)))
    points.append((cx + 12, base_y - 1))
    points.append((cx - 13, base_y - 1))

    shadow = pygame.Surface((34, 26), pygame.SRCALPHA)
    _pixel_ellipse(shadow, (24, 55, 40, 115), cx, base_y - 1, 15, 5)
    surf.blit(shadow, (0, 0))

    pygame.draw.polygon(surf, (56, 59, 66), points)
    inner = [(cx + int((x - cx) * 0.86), base_y - 2 + int((y - (base_y - 2)) * 0.72)) for x, y in points]
    pygame.draw.polygon(surf, S.ROCK, inner)
    pygame.draw.polygon(
        surf,
        S.ROCK_DARK,
        [(cx - 12, base_y - 6), (cx - 8, base_y - 13), (cx - 2, base_y - 15), (cx + 1, base_y - 8), (cx - 4, base_y - 4)],
    )
    pygame.draw.polygon(
        surf,
        S.ROCK_LIGHT,
        [(cx + 1, base_y - 14), (cx + 9, base_y - 13), (cx + 13, base_y - 7), (cx + 6, base_y - 8)],
    )
    pygame.draw.polygon(
        surf,
        S.ROCK_HI,
        [(cx - 3, base_y - 14), (cx + 3, base_y - 15), (cx + 7, base_y - 12), (cx, base_y - 10)],
    )
    pygame.draw.line(surf, S.ROCK_DARK, (cx - 3, base_y - 7), (cx + 5, base_y - 5), 1)
    surf.fill((86, 120, 68), (cx + 8, base_y - 5, 2, 1))
    surf.fill((103, 139, 75), (cx + 10, base_y - 6, 2, 1))
    return surf


def _make_tree(seed: int) -> pygame.Surface:
    """A leafy tree seen from above, anchored at the trunk base."""
    rng = random.Random(seed)
    surf = pygame.Surface((78, 92), pygame.SRCALPHA)
    cx, base_y = 39, 88

    shadow = pygame.Surface((78, 92), pygame.SRCALPHA)
    _pixel_ellipse(shadow, (24, 56, 40, 105), cx + 3, base_y - 3, 27, 8)
    surf.blit(shadow, (0, 0))

    # Trunk, visible below the canopy.
    _outlined_rect(surf, pygame.Rect(cx - 5, 55, 10, 31), S.TREE_TRUNK, S.TREE_TRUNK_DARK)
    surf.fill(S.TREE_TRUNK_LIGHT, (cx - 3, 57, 3, 27))
    surf.fill(S.TREE_TRUNK_DARK, (cx + 2, 57, 2, 27))
    surf.fill((77, 53, 39), (cx - 5, 80, 11, 4))
    surf.fill((112, 78, 52), (cx - 8, 77, 4, 3))
    surf.fill((97, 68, 46), (cx + 5, 78, 5, 3))

    def blobs(cy: int, scale: float, seed_offset: int) -> None:
        rng2 = random.Random(seed * 31 + seed_offset)
        clusters = [
            (-17, 2, 13), (0, -6, 16), (16, 1, 12),
            (-8, -15, 12), (9, -14, 11), (0, 8, 14),
            (-20, -9, 9), (20, -9, 9),
        ]
        for ox, oy, radius in clusters:
            rx = radius * scale * rng2.uniform(0.9, 1.08)
            ry = radius * scale * rng2.uniform(0.85, 1.04)
            _pixel_ellipse(surf, S.TREE_GREEN_DARK, cx + ox, cy + oy + 3, rx, ry)
        for ox, oy, radius in clusters:
            rx = radius * scale * rng2.uniform(0.85, 1.0)
            ry = radius * scale * rng2.uniform(0.8, 0.98)
            _pixel_ellipse(surf, S.TREE_GREEN, cx + ox, cy + oy, rx, ry)

    blobs(41, 1.0, 1)
    blobs(37, 0.76, 2)

    # Light patches and individual leaves.
    for _ in range(46):
        angle = rng.uniform(0, math.tau)
        distance = rng.uniform(3, 29)
        x = int(cx + math.cos(angle) * distance)
        y = int(37 + math.sin(angle) * distance * 0.8)
        colour = rng.choice((S.TREE_GREEN_LIGHT, S.TREE_GREEN_HI, S.TREE_GREEN))
        surf.fill(colour, (x, y, 2 if rng.random() < 0.75 else 1, 2))
    for _ in range(22):
        x = int(cx + rng.uniform(-26, 26))
        y = int(34 + rng.uniform(-22, 22))
        surf.fill(S.TREE_GREEN_LIGHT, (x, y, 2, 1))

    # A couple of tiny flowers in the canopy.
    for _ in range(2):
        x = int(cx + rng.uniform(-18, 18))
        y = int(32 + rng.uniform(-12, 12))
        surf.fill(S.FLOWER_WHITE, (x, y, 2, 2))
        surf.fill(S.FLOWER_YELLOW, (x + 2, y, 1, 1))

    return surf


def make_medkit() -> pygame.Surface:
    surf = pygame.Surface((18, 18), pygame.SRCALPHA)
    _outlined_rect(surf, pygame.Rect(2, 5, 14, 11), (223, 218, 193), (49, 52, 50))
    surf.fill((250, 247, 223), (3, 6, 12, 2))
    surf.fill((64, 70, 65), (6, 3, 6, 2))
    pygame.draw.rect(surf, (207, 60, 56), (8, 7, 4, 8))
    pygame.draw.rect(surf, (207, 60, 56), (5, 9, 10, 4))
    surf.fill((238, 92, 79), (8, 8, 2, 2))
    surf.fill((111, 82, 61), (2, 15, 14, 1))
    return surf


def make_artifact_rage() -> pygame.Surface:
    """A fiery red crystal that grants fury."""
    surf = pygame.Surface((18, 18), pygame.SRCALPHA)
    outer = [(9, 0), (17, 5), (14, 14), (9, 18), (4, 14), (1, 5)]
    inner = [(9, 2), (15, 6), (12, 13), (9, 16), (6, 13), (3, 6)]
    pygame.draw.polygon(surf, (48, 17, 20), outer)
    pygame.draw.polygon(surf, (205, 63, 48), inner)
    surf.fill((245, 120, 64), (8, 4, 3, 4))
    surf.fill((255, 198, 104), (9, 5, 2, 3))
    surf.fill((135, 32, 38), (5, 9, 3, 2))
    return surf


def make_artifact_bomb() -> pygame.Surface:
    """A round black bomb with a lit fuse."""
    surf = pygame.Surface((18, 18), pygame.SRCALPHA)
    pygame.draw.line(surf, (117, 92, 55), (11, 6), (14, 3), 2)
    surf.fill((255, 164, 62), (14, 1, 2, 2))
    surf.fill((255, 232, 144), (15, 2, 1, 1))
    pygame.draw.circle(surf, (20, 21, 26), (8, 11), 7)
    pygame.draw.circle(surf, (52, 54, 63), (8, 11), 5)
    surf.fill((95, 98, 110), (5, 8, 2, 2))
    surf.fill((90, 72, 48), (9, 4, 3, 2))
    surf.fill((14, 15, 19), (8, 17, 4, 1))
    return surf


def make_artifact_shield() -> pygame.Surface:
    """A blue energy shield."""
    surf = pygame.Surface((18, 18), pygame.SRCALPHA)
    outer = [(9, 0), (17, 3), (16, 10), (9, 17), (2, 10), (1, 3)]
    inner = [(9, 2), (15, 4), (14, 9), (9, 15), (4, 9), (3, 4)]
    pygame.draw.polygon(surf, (18, 37, 50), outer)
    pygame.draw.polygon(surf, (64, 155, 196), inner)
    core = [(9, 4), (13, 5), (12, 9), (9, 13), (6, 9), (5, 5)]
    pygame.draw.polygon(surf, (126, 210, 238), core)
    surf.fill((214, 246, 255), (7, 4, 2, 4))
    return surf


def make_crosshair() -> pygame.Surface:
    surf = pygame.Surface((17, 17), pygame.SRCALPHA)
    colour = (246, 241, 213)
    dark = (31, 38, 33)
    for x0, y0, x1, y1 in (
        (8, 0, 8, 5), (8, 11, 8, 16), (0, 8, 5, 8), (11, 8, 16, 8),
    ):
        pygame.draw.line(surf, dark, (x0 - 1, y0), (x1 - 1, y1), 2)
        pygame.draw.line(surf, colour, (x0, y0), (x1, y1))
    surf.fill(dark, (7, 5, 3, 3))
    surf.fill((211, 76, 63), (8, 8, 1, 1))
    return surf


def make_icon() -> pygame.Surface:
    icon = pygame.Surface((32, 32))
    icon.fill((61, 124, 57))
    pygame.draw.circle(icon, (77, 145, 62), (8, 7), 6)
    pygame.draw.circle(icon, (95, 160, 71), (24, 24), 8)
    zombie = _make_zombie_frame("walker", 0)
    zombie = pygame.transform.scale(zombie, (24, 24))
    icon.blit(zombie, (4, 4))
    return icon


# ---------------------------------------------------------------------------
# Sprite banks
# ---------------------------------------------------------------------------
class Sprites:
    def __init__(self) -> None:
        self.player = [_make_player_frame(step) for step in range(2)]
        self.player_flash = [_make_flash(s) for s in self.player]
        self.zombies: dict[str, list[pygame.Surface]] = {}
        self.zombie_flash: dict[str, list[pygame.Surface]] = {}
        self.zombie_rage: dict[str, list[pygame.Surface]] = {}
        for kind in S.ZOMBIE_TYPES:
            frames = [_make_zombie_frame(kind, step) for step in range(2)]
            self.zombies[kind] = frames
            self.zombie_flash[kind] = [_make_flash(f) for f in frames]
            self.zombie_rage[kind] = [_make_rage(f) for f in frames]
        self.rocks = [_make_rock(seed) for seed in range(5)]
        self.trees = [_make_tree(seed) for seed in range(4)]
        self.medkit = make_medkit()
        self.artifacts = {
            "rage": make_artifact_rage(),
            "bomb": make_artifact_bomb(),
            "shield": make_artifact_shield(),
        }
        self.crosshair = make_crosshair()


# ---------------------------------------------------------------------------
# Sound
# ---------------------------------------------------------------------------
_RATE = 22050


def _synth(
    duration: float,
    volume: float,
    start_freq: float,
    end_freq: float | None = None,
    noise: float = 0.0,
    shape: str = "square",
    seed: int = 0,
) -> pygame.mixer.Sound:
    count = max(1, int(_RATE * duration))
    data = array.array("h")
    rng = random.Random(seed)
    phase = 0.0
    end_freq = start_freq if end_freq is None else end_freq
    for i in range(count):
        t = i / count
        freq = start_freq + (end_freq - start_freq) * t
        phase += freq / _RATE
        if shape == "square":
            wave = 1.0 if (phase % 1.0) < 0.5 else -1.0
        elif shape == "saw":
            wave = 2.0 * (phase % 1.0) - 1.0
        else:
            wave = math.sin(phase * math.tau)
        n = rng.uniform(-1.0, 1.0) * noise
        envelope = (1.0 - t) ** 1.4
        sample = (wave * (1.0 - noise) + n) * volume * envelope
        data.append(max(-32767, min(32767, int(sample * 32767))))
    return pygame.mixer.Sound(buffer=data.tobytes())


class SoundBank:
    def __init__(self) -> None:
        self.enabled = True
        self.master = 0.55
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(_RATE, -16, 1, 256)
            pygame.mixer.set_num_channels(32)
            self.sounds = {
                "shoot": _synth(0.075, 0.30, 780, 190, noise=0.48, seed=1),
                "empty": _synth(0.035, 0.20, 300, 180, noise=0.2, seed=2),
                "reload": _synth(0.13, 0.17, 210, 120, noise=0.32, seed=3),
                "dash": _synth(0.16, 0.16, 520, 170, noise=0.85, shape="sine", seed=4),
                "tree_hit": _synth(0.11, 0.34, 165, 72, noise=0.6, seed=5),
                "tree_break": _synth(0.34, 0.42, 150, 42, noise=0.86, seed=6),
                "rock_hit": _synth(0.055, 0.18, 1200, 640, noise=0.4, seed=7),
                "zombie_hit": _synth(0.075, 0.28, 210, 105, noise=0.63, seed=8),
                "zombie_die": _synth(0.26, 0.33, 190, 47, noise=0.52, shape="saw", seed=9),
                "elite_shoot": _synth(0.09, 0.26, 520, 130, noise=0.5, seed=14),
                "artifact": _synth(0.32, 0.24, 330, 1320, noise=0.0, shape="sine", seed=15),
                "throw": _synth(0.2, 0.16, 600, 240, noise=0.8, shape="sine", seed=16),
                "dart": _synth(0.12, 0.18, 420, 170, noise=0.8, shape="sine", seed=18),
                "spear": _synth(0.16, 0.24, 330, 92, noise=0.72, shape="saw", seed=22),
                "potion": _synth(0.24, 0.26, 820, 180, noise=0.7, shape="sine", seed=20),
                "explosion": _synth(0.55, 0.45, 110, 30, noise=0.75, shape="saw", seed=17),
                "hammer": _synth(0.38, 0.55, 82, 26, noise=0.78, shape="saw", seed=21),
                "hurt": _synth(0.21, 0.36, 145, 58, noise=0.2, shape="saw", seed=10),
                "pickup": _synth(0.18, 0.24, 440, 880, noise=0.0, shape="sine", seed=11),
                "wave": _synth(0.45, 0.30, 110, 175, noise=0.05, shape="saw", seed=12),
                "victory": _synth(0.9, 0.26, 220, 880, noise=0.0, shape="sine", seed=19),
                "game_over": _synth(0.8, 0.38, 180, 43, noise=0.1, shape="saw", seed=13),
            }
        except pygame.error:
            self.enabled = False

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.enabled or not self.sounds:
            return
        sound = self.sounds.get(name)
        if sound is not None:
            sound.set_volume(max(0.0, min(1.0, self.master * volume)))
            sound.play()

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        return self.enabled


# ---------------------------------------------------------------------------
# Small public helpers
# ---------------------------------------------------------------------------
def tint(surface: pygame.Surface, colour: tuple[int, int, int]) -> pygame.Surface:
    copy = surface.copy()
    copy.fill(colour, special_flags=pygame.BLEND_RGB_MULT)
    return copy


def shadow_ellipse(
    canvas: pygame.Surface,
    x: int,
    y: int,
    rx: int,
    ry: int,
    alpha: int = 105,
) -> None:
    surf = pygame.Surface((rx * 2 + 2, ry * 2 + 2), pygame.SRCALPHA)
    _pixel_ellipse(surf, (21, 52, 40, alpha), rx + 1, ry + 1, rx, ry)
    canvas.blit(surf, (x - rx - 1, y - ry - 1))


def iter_chunks(items: Iterable, size: int):
    chunk = []
    for item in items:
        chunk.append(item)
        if len(chunk) == size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk
