"""World generation, static obstacles and the following camera."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame

from . import assets
from . import settings as S

if TYPE_CHECKING:
    from .game import Game


class Camera:
    def __init__(self) -> None:
        self.view_w = S.VIEW_W
        self.view_h = S.VIEW_H
        self.x = 0.0
        self.y = 0.0
        self.trauma = 0.0
        self.shake_x = 0
        self.shake_y = 0
        self._rng = random.Random()

    def center_on(self, x: float, y: float) -> None:
        self.x = x - self.view_w / 2
        self.y = y - self.view_h / 2
        self._clamp()

    def update(self, dt: float, target_x: float, target_y: float, aim_dx: float, aim_dy: float) -> None:
        # Lead the camera very slightly toward the aim direction.
        length = math.hypot(aim_dx, aim_dy)
        lead_x = lead_y = 0.0
        if length > 1.0:
            lead_x = aim_dx / length * 18.0
            lead_y = aim_dy / length * 18.0
        desired_x = target_x + lead_x - self.view_w / 2
        desired_y = target_y + lead_y - self.view_h / 2
        smooth = 1.0 - math.exp(-8.5 * dt)
        self.x += (desired_x - self.x) * smooth
        self.y += (desired_y - self.y) * smooth
        self._clamp()

        self.trauma = max(0.0, self.trauma - dt * 2.4)
        if self.trauma > 0:
            amount = self.trauma * self.trauma * 9.0
            self.shake_x = round(self._rng.uniform(-amount, amount))
            self.shake_y = round(self._rng.uniform(-amount, amount))
        else:
            self.shake_x = self.shake_y = 0

    def _clamp(self) -> None:
        self.x = max(0.0, min(S.WORLD_W - self.view_w, self.x))
        self.y = max(0.0, min(S.WORLD_H - self.view_h, self.y))

    def add_shake(self, amount: float) -> None:
        self.trauma = min(1.0, self.trauma + amount / 10.0)

    def offset(self) -> tuple[int, int]:
        return int(self.x) + self.shake_x, int(self.y) + self.shake_y

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        ox, oy = self.offset()
        return x - ox, y - oy

    def screen_to_world(self, x: float, y: float) -> pygame.Vector2:
        ox, oy = self.offset()
        return pygame.Vector2(x + ox, y + oy)

    def visible(self, x: float, y: float, margin: float = 48.0) -> bool:
        return -margin <= x < self.view_w + margin and -margin <= y < self.view_h + margin


class Tree:
    def __init__(self, pos: pygame.Vector2, sprite: pygame.Surface) -> None:
        self.pos = pos
        self.sprite = sprite
        self.white = sprite.copy()
        self.white.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
        self.radius = S.TREE_HIT_RADIUS
        self.health = S.TREE_MAX_HEALTH
        self.max_health = S.TREE_MAX_HEALTH
        self.hit_flash = 0.0
        self.jitter_time = 0.0
        self.health_timer = 0.0
        self.sort_y = pos.y + 1
        self.alive = True

    def hit(self, game: Game) -> None:
        if not self.alive:
            return
        self.health -= 1
        self.hit_flash = 0.12
        self.jitter_time = 0.25
        self.health_timer = 2.1
        game.particles.emit_leaves(self.pos + pygame.Vector2(0, -42), 5)
        game.camera.add_shake(1.2)
        if self.health <= 0:
            game.sounds.play("tree_break", 0.9)
            game.particles.emit_tree_break(self.pos + pygame.Vector2(0, -38))
            game.on_tree_destroyed(self)
        else:
            game.sounds.play("tree_hit", 0.8)
            game.particles.emit_wood(self.pos + pygame.Vector2(0, -10), 3)

    def update(self, dt: float) -> None:
        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.jitter_time = max(0.0, self.jitter_time - dt)
        self.health_timer = max(0.0, self.health_timer - dt)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        dx = dy = 0
        if self.jitter_time > 0:
            strength = 1.0 if self.jitter_time > 0.1 else 0.4
            dx = random.choice((-1, 1)) * strength
            dy = random.choice((-1, 0, 0, 1)) * strength
        draw_x = int(sx - self.sprite.get_width() / 2 + dx)
        draw_y = int(sy - self.sprite.get_height() + 4 + dy)
        canvas.blit(self.sprite, (draw_x, draw_y))
        if self.hit_flash > 0:
            canvas.blit(self.white, (draw_x, draw_y))
        if self.health_timer > 0:
            self._draw_health(canvas, draw_x, draw_y)

    def _draw_health(self, canvas: pygame.Surface, draw_x: int, draw_y: int) -> None:
        width = 5 * 5 - 1
        x = draw_x + self.sprite.get_width() // 2 - width // 2
        y = draw_y + 8
        pygame.draw.rect(canvas, (29, 35, 28), (x - 1, y - 1, width + 2, 5))
        for i in range(self.max_health):
            colour = (106, 154, 78) if i < self.health else (63, 76, 55)
            canvas.fill(colour, (x + i * 5, y, 4, 3))


class Rock:
    def __init__(self, pos: pygame.Vector2, sprite: pygame.Surface) -> None:
        self.pos = pos
        self.sprite = sprite
        self.radius = S.ROCK_HIT_RADIUS
        self.sort_y = pos.y + 1

    def hit(self, game: Game) -> None:
        game.particles.emit_sparks(self.pos + pygame.Vector2(0, -7), 4)
        game.sounds.play("rock_hit", 0.55)
        game.camera.add_shake(0.6)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        canvas.blit(
            self.sprite,
            (int(sx - self.sprite.get_width() / 2), int(sy - self.sprite.get_height() + 4)),
        )


class World:
    def __init__(self, sprites: assets.Sprites, seed: int | None = None, spawn_point: pygame.Vector2 | None = None) -> None:
        self.rng = random.Random(seed)
        self.sprites = sprites
        self.spawn_point = spawn_point or pygame.Vector2(S.WORLD_W / 2, S.WORLD_H / 2)
        self.ground = self._build_ground()
        self.trees: list[Tree] = []
        self.rocks: list[Rock] = []
        self.decals: list[tuple[pygame.Vector2, pygame.Surface]] = []
        self._populate()

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    def _build_ground(self) -> pygame.Surface:
        rng = self.rng
        surf = pygame.Surface((S.WORLD_W, S.WORLD_H))
        surf.fill(S.GRASS)

        # Soft broad patches keep the meadow from looking like flat wallpaper.
        for _ in range(260):
            x = rng.randrange(0, S.WORLD_W, 4)
            y = rng.randrange(0, S.WORLD_H, 4)
            w = rng.randrange(12, 70)
            h = rng.randrange(8, 34)
            colour = rng.choice((S.GRASS_DARK, S.GRASS_LIGHT, S.GRASS_DEEP, S.GRASS_DRY))
            if colour == S.GRASS_DRY:
                alpha = 32
            else:
                alpha = 40
            patch = pygame.Surface((w, h), pygame.SRCALPHA)
            patch.fill((*colour, alpha))
            surf.blit(patch, (x - w // 2, y - h // 2))

        # Chunky mottling.
        for _ in range(6200):
            x = rng.randrange(0, S.WORLD_W)
            y = rng.randrange(0, S.WORLD_H)
            colour = rng.choice((S.GRASS_DARK, S.GRASS_LIGHT, S.GRASS_DEEP))
            surf.fill(colour, (x, y, rng.choice((2, 3, 4)), 1))

        # Grass blades: a dark root and a bright tip.
        for _ in range(5200):
            x = rng.randrange(2, S.WORLD_W - 2)
            y = rng.randrange(2, S.WORLD_H - 2)
            light = rng.choice((S.GRASS_LIGHT, S.GRASS_DRY, (115, 186, 84)))
            surf.fill((58, 123, 52), (x, y + 2, 1, 1))
            surf.fill(light, (x, y, 1, 2))
            if rng.random() < 0.32:
                surf.fill(light, (x + 1, y + 1, 1, 2))

        # Tiny flowers add landmarks without stealing focus.
        for _ in range(440):
            x = rng.randrange(6, S.WORLD_W - 6)
            y = rng.randrange(6, S.WORLD_H - 6)
            if rng.random() < 0.48:
                surf.fill(S.FLOWER_WHITE, (x, y, 1, 1))
                surf.fill(S.FLOWER_WHITE, (x + 1, y + 1, 1, 1))
                surf.fill(S.FLOWER_YELLOW, (x + 1, y, 1, 1))
            else:
                surf.fill(S.FLOWER_YELLOW, (x, y, 1, 1))
                surf.fill((216, 173, 64), (x + 1, y, 1, 1))

        # A few bare dirt spots.
        for _ in range(24):
            x = rng.randrange(60, S.WORLD_W - 60)
            y = rng.randrange(60, S.WORLD_H - 60)
            for _ in range(rng.randrange(5, 13)):
                dx = rng.randrange(-12, 13)
                dy = rng.randrange(-7, 8)
                surf.fill(rng.choice((S.DIRT, S.DIRT_DARK)), (x + dx, y + dy, rng.randrange(2, 5), 2))
        return surf

    def _populate(self) -> None:
        rng = self.rng
        margin = 80
        placed: list[pygame.Vector2] = []

        def is_clear(pos: pygame.Vector2, radius: float, extra: float = 0.0) -> bool:
            if pos.distance_to(self.spawn_point) < 130 + radius:
                return False
            for other_pos, other_radius in placed:
                if pos.distance_to(other_pos) < radius + other_radius + extra:
                    return False
            return True

        for _ in range(S.TREE_COUNT):
            for _attempt in range(80):
                pos = pygame.Vector2(
                    rng.uniform(margin, S.WORLD_W - margin),
                    rng.uniform(margin + 40, S.WORLD_H - margin),
                )
                radius = 15
                if is_clear(pos, radius, 28):
                    self.trees.append(Tree(pos, rng.choice(self.sprites.trees)))
                    placed.append((pos, radius))
                    break

        for _ in range(S.ROCK_COUNT):
            for _attempt in range(80):
                pos = pygame.Vector2(
                    rng.uniform(margin, S.WORLD_W - margin),
                    rng.uniform(margin, S.WORLD_H - margin),
                )
                radius = 12
                if is_clear(pos, radius, 18):
                    self.rocks.append(Rock(pos, rng.choice(self.sprites.rocks)))
                    placed.append((pos, radius))
                    break

    # ------------------------------------------------------------------
    # Tree regeneration
    # ------------------------------------------------------------------
    def regenerate_trees(self) -> None:
        """Replace all trees with new ones at random positions, keeping the same count."""
        self.trees = []
        rng = self.rng
        margin = 80
        placed: list[pygame.Vector2] = []

        def is_clear(pos: pygame.Vector2, radius: float, extra: float = 0.0) -> bool:
            if pos.distance_to(self.spawn_point) < 130 + radius:
                return False
            for other_pos, other_radius in placed:
                if pos.distance_to(other_pos) < radius + other_radius + extra:
                    return False
            return True

        for _ in range(S.TREE_COUNT):
            for _attempt in range(80):
                pos = pygame.Vector2(
                    rng.uniform(margin, S.WORLD_W - margin),
                    rng.uniform(margin + 40, S.WORLD_H - margin),
                )
                radius = 15
                if is_clear(pos, radius, 28):
                    self.trees.append(Tree(pos, rng.choice(self.sprites.trees)))
                    placed.append((pos, radius))
                    break

    # ------------------------------------------------------------------
    # Queries / collision
    # ------------------------------------------------------------------
    @property
    def obstacles(self) -> list[Tree | Rock]:
        return [*self.trees, *self.rocks]

    def update(self, dt: float) -> None:
        for tree in self.trees:
            tree.update(dt)

    def _resolve(self, pos: pygame.Vector2, radius: float) -> None:
        pos.x = max(radius, min(S.WORLD_W - radius, pos.x))
        pos.y = max(radius, min(S.WORLD_H - radius, pos.y))
        for obstacle in self.obstacles:
            delta = pos - obstacle.pos
            min_dist = radius + obstacle.radius
            dist_sq = delta.length_squared()
            if dist_sq < min_dist * min_dist:
                if dist_sq < 0.0001:
                    delta = pygame.Vector2(1, 0)
                    dist_sq = 1.0
                dist = math.sqrt(dist_sq)
                pos += delta / dist * (min_dist - dist)

    def move_circle(self, pos: pygame.Vector2, dx: float, dy: float, radius: float) -> None:
        """Move a circular actor and slide along trees and rocks."""
        if dx:
            pos.x += dx
            pos.x = max(radius, min(S.WORLD_W - radius, pos.x))
            self._resolve(pos, radius)
        if dy:
            pos.y += dy
            pos.y = max(radius, min(S.WORLD_H - radius, pos.y))
            self._resolve(pos, radius)

    def is_clear(self, pos: pygame.Vector2, radius: float, extra: float = 0.0) -> bool:
        if not (radius <= pos.x <= S.WORLD_W - radius and radius <= pos.y <= S.WORLD_H - radius):
            return False
        for obstacle in self.obstacles:
            if pos.distance_squared_to(obstacle.pos) < (radius + obstacle.radius + extra) ** 2:
                return False
        return True

    def add_decal(self, pos: pygame.Vector2, sprite: pygame.Surface) -> None:
        self.decals.append((pos.copy(), sprite))
        if len(self.decals) > 240:
            del self.decals[:40]

    def draw_ground(self, canvas: pygame.Surface, camera: Camera) -> None:
        ox, oy = camera.offset()
        canvas.blit(self.ground, (-ox, -oy))

    def draw_decals(self, canvas: pygame.Surface, camera: Camera) -> None:
        for pos, sprite in self.decals:
            sx, sy = camera.world_to_screen(pos.x, pos.y)
            if camera.visible(sx, sy, 40):
                canvas.blit(sprite, (int(sx - sprite.get_width() / 2), int(sy - sprite.get_height() / 2)))
