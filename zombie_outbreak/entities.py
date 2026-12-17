"""Dynamic entities: the survivor, zombies, bullets, pickups and particles."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

from . import assets
from . import settings as S
from .world import Camera

if TYPE_CHECKING:
    from .game import Game


# ---------------------------------------------------------------------------
# Particles
# ---------------------------------------------------------------------------
@dataclass
class Particle:
    pos: pygame.Vector2
    vel: pygame.Vector2
    colour: tuple[int, int, int]
    life: float
    max_life: float
    size: int
    drag: float = 2.0
    gravity: float = 0.0

    def update(self, dt: float) -> None:
        self.life -= dt
        self.pos += self.vel * dt
        self.vel.y += self.gravity * dt
        self.vel *= max(0.0, 1.0 - self.drag * dt)


class ParticleSystem:
    def __init__(self) -> None:
        self.items: list[Particle] = []
        self._rng = random.Random()

    def add(
        self,
        pos: pygame.Vector2,
        vel: pygame.Vector2,
        colour: tuple[int, int, int],
        life: float,
        size: int = 1,
        drag: float = 2.0,
        gravity: float = 0.0,
    ) -> None:
        if len(self.items) > 700:
            del self.items[:100]
        self.items.append(Particle(pos.copy(), vel.copy(), colour, life, life, size, drag, gravity))

    def update(self, dt: float) -> None:
        for particle in self.items:
            particle.update(dt)
        self.items = [p for p in self.items if p.life > 0]

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        for particle in self.items:
            sx, sy = camera.world_to_screen(particle.pos.x, particle.pos.y)
            if not camera.visible(sx, sy, 8):
                continue
            ratio = particle.life / particle.max_life
            size = particle.size if ratio > 0.28 else max(1, particle.size - 1)
            canvas.fill(particle.colour, (int(sx), int(sy), size, size))

    # -- particle recipes ------------------------------------------------
    def emit_blood(self, pos: pygame.Vector2, direction: pygame.Vector2, count: int = 8) -> None:
        for _ in range(count):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(25, 115)
            vel = pygame.Vector2(math.cos(angle), math.sin(angle)) * speed + direction * self._rng.uniform(8, 40)
            colour = self._rng.choice(((143, 38, 44), (112, 30, 38), (176, 52, 48)))
            self.add(pos + pygame.Vector2(0, -2), vel, colour, self._rng.uniform(0.26, 0.75), 2, 3.2)

    def emit_zombie_chunks(self, pos: pygame.Vector2) -> None:
        for _ in range(13):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(30, 155)
            colour = self._rng.choice(((113, 36, 41), (78, 123, 65), (94, 86, 80), (142, 46, 48)))
            self.add(
                pos + pygame.Vector2(0, -3),
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed,
                colour,
                self._rng.uniform(0.35, 0.95),
                self._rng.choice((1, 2, 2, 3)),
                2.8,
            )

    def emit_leaves(self, pos: pygame.Vector2, count: int = 6) -> None:
        for _ in range(count):
            vel = pygame.Vector2(self._rng.uniform(-40, 40), self._rng.uniform(-34, 24))
            colour = self._rng.choice((S.TREE_GREEN, S.TREE_GREEN_LIGHT, S.TREE_GREEN_HI, S.TREE_GREEN_DARK))
            self.add(pos + pygame.Vector2(self._rng.uniform(-12, 12), self._rng.uniform(-8, 8)), vel, colour, self._rng.uniform(0.6, 1.5), 2, 1.9)

    def emit_tree_break(self, pos: pygame.Vector2) -> None:
        for _ in range(34):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(45, 185)
            colour = self._rng.choice(
                (S.TREE_GREEN, S.TREE_GREEN_DARK, S.TREE_GREEN_LIGHT, S.TREE_TRUNK, S.TREE_TRUNK_LIGHT)
            )
            size = self._rng.choice((1, 2, 2, 3))
            self.add(pos, pygame.Vector2(math.cos(angle), math.sin(angle)) * speed, colour, self._rng.uniform(0.5, 1.5), size, 2.2)
        for _ in range(7):
            self.add(
                pos + pygame.Vector2(self._rng.uniform(-15, 15), self._rng.uniform(-8, 8)),
                pygame.Vector2(self._rng.uniform(-20, 20), self._rng.uniform(-40, -10)),
                S.DIRT,
                self._rng.uniform(0.5, 1.1),
                2,
                1.2,
            )

    def emit_wood(self, pos: pygame.Vector2, count: int = 4) -> None:
        for _ in range(count):
            angle = self._rng.uniform(0, math.tau)
            self.add(
                pos,
                pygame.Vector2(math.cos(angle), math.sin(angle)) * self._rng.uniform(20, 70),
                self._rng.choice((S.TREE_TRUNK, S.TREE_TRUNK_LIGHT, (156, 119, 75))),
                self._rng.uniform(0.25, 0.55),
                self._rng.choice((1, 2)),
                2.8,
            )

    def emit_sparks(self, pos: pygame.Vector2, count: int = 4) -> None:
        for _ in range(count):
            angle = self._rng.uniform(-math.pi, 0)
            self.add(
                pos,
                pygame.Vector2(math.cos(angle), math.sin(angle)) * self._rng.uniform(50, 140),
                self._rng.choice(((255, 225, 131), (255, 244, 197), (208, 205, 184))),
                self._rng.uniform(0.1, 0.28),
                1,
                4.0,
            )

    def emit_muzzle(self, pos: pygame.Vector2, direction: pygame.Vector2) -> None:
        for _ in range(4):
            spread = pygame.Vector2(-direction.y, direction.x) * self._rng.uniform(-13, 13)
            self.add(
                pos,
                direction * self._rng.uniform(80, 220) + spread,
                self._rng.choice((S.YELLOW, (255, 243, 180), S.ORANGE)),
                self._rng.uniform(0.04, 0.11),
                self._rng.choice((1, 2)),
                8.0,
            )

    def emit_shell(self, pos: pygame.Vector2, direction: pygame.Vector2) -> None:
        side = pygame.Vector2(-direction.y, direction.x)
        self.add(
            pos,
            -direction * self._rng.uniform(20, 55) + side * self._rng.uniform(25, 60),
            self._rng.choice(((197, 157, 70), (218, 178, 82), (165, 129, 55))),
            self._rng.uniform(0.35, 0.65),
            1,
            2.2,
            gravity=110,
        )

    def emit_dust(self, pos: pygame.Vector2, count: int = 2) -> None:
        for _ in range(count):
            self.add(
                pos + pygame.Vector2(self._rng.uniform(-3, 3), 0),
                pygame.Vector2(self._rng.uniform(-18, 18), self._rng.uniform(-8, 8)),
                self._rng.choice((S.GRASS_LIGHT, S.GRASS_DRY, (130, 162, 92))),
                self._rng.uniform(0.2, 0.4),
                1,
                3.0,
            )

    def emit_dash(self, pos: pygame.Vector2, direction: pygame.Vector2) -> None:
        side = pygame.Vector2(-direction.y, direction.x)
        for _ in range(2):
            self.add(
                pos + side * self._rng.uniform(-4, 4),
                -direction * self._rng.uniform(20, 60) + side * self._rng.uniform(-12, 12),
                self._rng.choice((S.GRASS_LIGHT, (182, 194, 142), S.GRASS_DRY)),
                self._rng.uniform(0.15, 0.3),
                1,
                4.0,
            )

    def emit_heal(self, pos: pygame.Vector2) -> None:
        for _ in range(12):
            angle = self._rng.uniform(0, math.tau)
            self.add(
                pos + pygame.Vector2(0, 2),
                pygame.Vector2(math.cos(angle) * 20, math.sin(angle) * 12 - self._rng.uniform(15, 50)),
                self._rng.choice(((139, 224, 128), (207, 246, 176), (99, 186, 105))),
                self._rng.uniform(0.35, 0.8),
                1,
                2.0,
            )

    def emit_artifact(self, pos: pygame.Vector2, colour: tuple[int, int, int]) -> None:
        lights = ((255, 255, 255), tuple(min(255, c + 55) for c in colour))
        for _ in range(20):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(20, 115)
            self.add(
                pos + pygame.Vector2(0, 2),
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed + pygame.Vector2(0, -24),
                self._rng.choice(lights),
                self._rng.uniform(0.4, 0.95),
                self._rng.choice((1, 2)),
                2.2,
            )

    def emit_explosion(self, pos: pygame.Vector2, strength: float = 1.0) -> None:
        strength = max(0.2, strength)
        for _ in range(max(1, int(52 * strength))):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(45, 265) * (0.55 + 0.45 * strength)
            colour = self._rng.choice(((255, 228, 141), (255, 170, 61), (233, 103, 47), (126, 54, 38)))
            self.add(
                pos,
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed,
                colour,
                self._rng.uniform(0.35, 1.05),
                self._rng.choice((2, 2, 3, 4)),
                2.6,
            )
        for _ in range(max(1, int(16 * strength))):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(18, 85) * (0.6 + 0.4 * strength)
            self.add(
                pos,
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed + pygame.Vector2(0, -18),
                self._rng.choice(((70, 67, 62), (43, 42, 40), (96, 91, 82))),
                self._rng.uniform(0.5, 1.25),
                3,
                1.4,
            )

    def emit_hammer_impact(self, pos: pygame.Vector2) -> None:
        """Dirt and gravel thrown up by the giant's hammer slam."""
        for _ in range(20):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(35, 160)
            colour = self._rng.choice(
                (S.DIRT, S.DIRT_DARK, (165, 132, 88), (110, 101, 90), (180, 170, 150))
            )
            self.add(
                pos,
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed,
                colour,
                self._rng.uniform(0.25, 0.7),
                self._rng.choice((1, 2, 3)),
                3.0,
                gravity=70.0,
            )

    def emit_poison(self, pos: pygame.Vector2, strength: int = 1) -> None:
        for _ in range(1 + max(1, strength)):
            self.add(
                pos + pygame.Vector2(self._rng.uniform(-5, 5), self._rng.uniform(-9, -1)),
                pygame.Vector2(self._rng.uniform(-11, 11), self._rng.uniform(-25, -7)),
                self._rng.choice(((139, 86, 177), (172, 112, 208), (98, 71, 133), (196, 158, 224))),
                self._rng.uniform(0.35, 0.75),
                1,
                1.2,
            )

    def emit_dart_muzzle(self, pos: pygame.Vector2, direction: pygame.Vector2) -> None:
        for _ in range(3):
            spread = pygame.Vector2(-direction.y, direction.x) * self._rng.uniform(-5, 5)
            self.add(
                pos,
                direction * self._rng.uniform(25, 65) + spread,
                self._rng.choice(((187, 245, 124), (116, 177, 96), (162, 103, 200))),
                self._rng.uniform(0.08, 0.2),
                1,
                5.0,
            )

    def emit_potion_splash(self, pos: pygame.Vector2) -> None:
        """Glass shards and purple droplets from a shattered witch potion."""
        for _ in range(20):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(25, 145)
            colour = self._rng.choice(
                ((96, 50, 132), (144, 86, 184), (188, 132, 220), (68, 36, 96), (211, 166, 234))
            )
            self.add(
                pos + pygame.Vector2(0, -2),
                pygame.Vector2(math.cos(angle), math.sin(angle)) * speed + pygame.Vector2(0, -18),
                colour,
                self._rng.uniform(0.28, 0.8),
                self._rng.choice((1, 1, 2)),
                2.6,
                gravity=150,
            )


def make_blood_decal() -> pygame.Surface:
    rng = random.Random()
    surf = pygame.Surface((22, 16), pygame.SRCALPHA)
    for _ in range(10):
        x = rng.randrange(2, 20)
        y = rng.randrange(2, 14)
        w = rng.choice((1, 2, 2, 3))
        h = rng.choice((1, 1, 2))
        alpha = rng.randrange(55, 135)
        surf.fill((109, 27, 36, alpha), (x, y, w, h))
    return surf


# ---------------------------------------------------------------------------
# Bullets
# ---------------------------------------------------------------------------
class Bullet:
    def __init__(self, pos: pygame.Vector2, velocity: pygame.Vector2, damage: int) -> None:
        self.pos = pos.copy()
        self.prev_pos = pos.copy()
        self.velocity = velocity.copy()
        self.damage = damage
        self.life = 1.15
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.prev_pos = self.pos.copy()
        self.pos += self.velocity * dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        if not (0 <= self.pos.x <= S.WORLD_W and 0 <= self.pos.y <= S.WORLD_H):
            self.alive = False
            return

        # Trees can be shot in the trunk or the canopy.
        for tree in game.world.trees:
            if tree.health <= 0:
                continue
            if tree.pos.distance_squared_to(self.pos) < (S.TREE_HIT_RADIUS + 2) ** 2:
                tree.hit(game)
                self.alive = False
                return
            canopy_centre = tree.pos + pygame.Vector2(0, -50)
            if canopy_centre.distance_squared_to(self.pos) < (24 + 2) ** 2:
                tree.hit(game)
                self.alive = False
                return

        for rock in game.world.rocks:
            if rock.pos.distance_squared_to(self.pos) < (rock.radius + 2) ** 2:
                rock.hit(game)
                self.alive = False
                return

        for zombie in game.zombies:
            if zombie.spawn_timer > 0 or not zombie.alive:
                continue
            if zombie.pos.distance_squared_to(self.pos) < (zombie.radius + 3) ** 2:
                direction = self.velocity.normalize() if self.velocity.length_squared() else pygame.Vector2(1, 0)
                zombie.take_damage(self.damage, direction, game)
                self.alive = False
                return

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 10):
            return
        tail = self.velocity.normalize() * 6.0
        pygame.draw.line(
            canvas,
            (255, 232, 143),
            (int(sx - tail.x), int(sy - tail.y)),
            (int(sx), int(sy)),
            2,
        )
        pygame.draw.line(
            canvas,
            (255, 250, 220),
            (int(sx - tail.x * 0.5), int(sy - tail.y * 0.5)),
            (int(sx), int(sy)),
            1,
        )


# ---------------------------------------------------------------------------
# Enemy bullets
# ---------------------------------------------------------------------------
class EnemyBullet:
    """Pistol round fired by a yellow elite."""

    def __init__(self, pos: pygame.Vector2, velocity: pygame.Vector2, damage: int, can_hit: bool) -> None:
        self.pos = pos.copy()
        self.prev_pos = pos.copy()
        self.velocity = velocity.copy()
        self.damage = damage
        self.can_hit = can_hit
        self.life = S.ELITE_BULLET_LIFE
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.prev_pos = self.pos.copy()
        self.pos += self.velocity * dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        if not (0 <= self.pos.x <= S.WORLD_W and 0 <= self.pos.y <= S.WORLD_H):
            self.alive = False
            return

        # Cover stops enemy fire, but does not damage the scenery.
        for tree in game.world.trees:
            if tree.health <= 0:
                continue
            if tree.pos.distance_squared_to(self.pos) < (S.TREE_HIT_RADIUS + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return
            canopy_centre = tree.pos + pygame.Vector2(0, -50)
            if canopy_centre.distance_squared_to(self.pos) < (24 + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return

        for rock in game.world.rocks:
            if rock.pos.distance_squared_to(self.pos) < (rock.radius + 2) ** 2:
                game.particles.emit_sparks(self.pos, 3)
                self.alive = False
                return

        player = game.player
        if player.alive and player.pos.distance_squared_to(self.pos) < (player.radius + 2) ** 2:
            self.alive = False
            if self.can_hit:
                player.take_damage(self.damage, self.prev_pos, game)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 10):
            return
        tail = self.velocity.normalize() * 6.0
        pygame.draw.line(
            canvas,
            (255, 121, 54),
            (int(sx - tail.x), int(sy - tail.y)),
            (int(sx), int(sy)),
            2,
        )
        pygame.draw.line(
            canvas,
            (255, 228, 154),
            (int(sx - tail.x * 0.5), int(sy - tail.y * 0.5)),
            (int(sx), int(sy)),
            1,
        )


# ---------------------------------------------------------------------------
# Poison darts
# ---------------------------------------------------------------------------
class EnemyDart:
    def __init__(self, pos: pygame.Vector2, velocity: pygame.Vector2) -> None:
        self.pos = pos.copy()
        self.prev_pos = pos.copy()
        self.velocity = velocity.copy()
        self.life = S.DART_LIFE
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.prev_pos = self.pos.copy()
        self.pos += self.velocity * dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        if not (0 <= self.pos.x <= S.WORLD_W and 0 <= self.pos.y <= S.WORLD_H):
            self.alive = False
            return

        for tree in game.world.trees:
            if tree.health <= 0:
                continue
            if tree.pos.distance_squared_to(self.pos) < (S.TREE_HIT_RADIUS + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return
            canopy_centre = tree.pos + pygame.Vector2(0, -50)
            if canopy_centre.distance_squared_to(self.pos) < (24 + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return

        for rock in game.world.rocks:
            if rock.pos.distance_squared_to(self.pos) < (rock.radius + 2) ** 2:
                game.particles.emit_sparks(self.pos, 3)
                self.alive = False
                return

        player = game.player
        if player.alive and player.pos.distance_squared_to(self.pos) < (player.radius + 2) ** 2:
            self.alive = False
            if player.take_damage(S.DART_DAMAGE, self.prev_pos, game):
                player.apply_poison(game)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 10):
            return
        tail = self.velocity.normalize() * 7.0
        pygame.draw.line(
            canvas,
            (92, 58, 126),
            (int(sx - tail.x), int(sy - tail.y)),
            (int(sx), int(sy)),
            2,
        )
        pygame.draw.line(
            canvas,
            (171, 113, 209),
            (int(sx - tail.x * 0.6), int(sy - tail.y * 0.6)),
            (int(sx), int(sy)),
            1,
        )
        canvas.fill((196, 248, 125), (int(sx) - 1, int(sy) - 1, 2, 2))


class EnemySpear:
    """A short spear thrown by runner zombies; unlike darts it has no poison."""

    def __init__(
        self, pos: pygame.Vector2, velocity: pygame.Vector2, damage: int
    ) -> None:
        self.pos = pos.copy()
        self.prev_pos = pos.copy()
        self.velocity = velocity.copy()
        self.damage = damage
        self.life = S.RUNNER_SPEAR_LIFE
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.prev_pos = self.pos.copy()
        self.pos += self.velocity * dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        if not (0 <= self.pos.x <= S.WORLD_W and 0 <= self.pos.y <= S.WORLD_H):
            self.alive = False
            return

        for tree in game.world.trees:
            if tree.health <= 0:
                continue
            if tree.pos.distance_squared_to(self.pos) < (S.TREE_HIT_RADIUS + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return
            canopy_centre = tree.pos + pygame.Vector2(0, -50)
            if canopy_centre.distance_squared_to(self.pos) < (24 + 2) ** 2:
                game.particles.emit_leaves(self.pos, 2)
                self.alive = False
                return

        for rock in game.world.rocks:
            if rock.pos.distance_squared_to(self.pos) < (rock.radius + 2) ** 2:
                game.particles.emit_sparks(self.pos, 3)
                self.alive = False
                return

        player = game.player
        if player.alive and player.pos.distance_squared_to(self.pos) < (player.radius + 2) ** 2:
            self.alive = False
            player.take_damage(self.damage, self.prev_pos, game)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 14):
            return
        direction = self.velocity.normalize()
        side = pygame.Vector2(-direction.y, direction.x)
        # Shaft, dark iron head and a bright glint so the spear reads as a
        # chunky projectile at a glance, distinct from the purple blowdarts.
        tail = pygame.Vector2(sx, sy) - direction * 7
        head = pygame.Vector2(sx, sy) + direction * 5
        pygame.draw.line(
            canvas,
            (42, 32, 25),
            (int(tail.x), int(tail.y)),
            (int(head.x), int(head.y)),
            4,
        )
        pygame.draw.line(
            canvas,
            (165, 116, 66),
            (int(tail.x), int(tail.y)),
            (int(head.x), int(head.y)),
            2,
        )
        pygame.draw.line(
            canvas,
            (207, 159, 97),
            (int(tail.x + side.x), int(tail.y + side.y)),
            (int(head.x + side.x), int(head.y + side.y)),
            1,
        )
        tip = head + direction * 5
        tip_left = head + side * 3
        tip_right = head - side * 3
        pygame.draw.polygon(
            canvas,
            (52, 51, 54),
            [
                (int(tip.x + direction.x * 1), int(tip.y + direction.y * 1)),
                (int(tip_left.x - direction.x), int(tip_left.y - direction.y)),
                (int(tip_right.x - direction.x), int(tip_right.y - direction.y)),
            ],
        )
        pygame.draw.polygon(
            canvas,
            (192, 198, 196),
            [
                (int(tip.x), int(tip.y)),
                (int(tip_left.x), int(tip_left.y)),
                (int(tip_right.x), int(tip_right.y)),
            ],
        )
        canvas.fill(
            (238, 241, 228),
            (int(tip.x) - 1, int(tip.y) - 1, 2, 2),
        )


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------
class Player:
    def __init__(self, pos: pygame.Vector2) -> None:
        self.pos = pos.copy()
        self.radius = S.PLAYER_RADIUS
        self.health = S.PLAYER_MAX_HEALTH
        self.max_health = S.PLAYER_MAX_HEALTH
        self.ammo = S.PLAYER_MAGAZINE
        self.magazine = S.PLAYER_MAGAZINE
        self.reload_timer = 0.0
        self.fire_cooldown = 0.0
        self.angle = 0.0
        self.aim_world = self.pos.copy()
        self.velocity = pygame.Vector2()
        self.dash_timer = 0.0
        self.dash_cooldown = 0.0
        self.dash_dir = pygame.Vector2(1, 0)
        self.invuln_timer = S.PLAYER_SPAWN_GRACE
        self.hurt_flash = 0.0
        self.muzzle_timer = 0.0
        self.recoil = 0.0
        self.walk_phase = 0.0
        self.footstep_timer = 0.0
        self.dash_trail_timer = 0.0
        self.rage_timer = 0.0
        self.shield_timer = 0.0
        self.bomb_timer = 0.0
        self.poison_timer = 0.0
        self.poison_tick_timer = 0.0
        self.poison_smoke_timer = 0.0
        self.poison_level = 0
        self.moving = False
        self.sort_y = pos.y
        self.alive = True

    @property
    def reloading(self) -> bool:
        return self.reload_timer > 0

    @property
    def reload_progress(self) -> float:
        if self.reload_timer <= 0:
            return 1.0
        return 1.0 - self.reload_timer / S.PLAYER_RELOAD_TIME

    def start_dash(self, game: Game, move_vec: pygame.Vector2) -> None:
        if self.dash_cooldown > 0 or self.dash_timer > 0 or not self.alive:
            return
        if move_vec.length_squared() > 0:
            self.dash_dir = move_vec.normalize()
        else:
            self.dash_dir = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        self.dash_timer = S.PLAYER_DASH_TIME
        self.dash_cooldown = S.PLAYER_DASH_COOLDOWN
        self.invuln_timer = max(self.invuln_timer, S.PLAYER_DASH_TIME + 0.04)
        game.sounds.play("dash", 0.75)
        game.particles.emit_dust(self.pos + pygame.Vector2(0, 5), 5)

    def start_reload(self, game: Game) -> None:
        if self.reloading or self.ammo >= self.magazine or not self.alive:
            return
        self.reload_timer = S.PLAYER_RELOAD_TIME
        game.sounds.play("reload", 0.75)

    def throw_bomb(self, game: Game) -> None:
        if self.bomb_timer <= 0 or not self.alive:
            return
        self.bomb_timer = 0.0
        direction = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        start = self.pos + direction * 12
        game.bombs.append(ThrownBomb(start, direction * S.ARTIFACT_BOMB_THROW_SPEED))
        game.particles.emit_dust(start, 3)
        game.sounds.play("throw", 0.8)

    def apply_poison(self, game: Game) -> None:
        self.poison_level = min(S.DART_POISON_MAX_LEVEL, self.poison_level + 1)
        if self.poison_timer <= 0:
            self.poison_tick_timer = S.DART_POISON_INTERVAL
        self.poison_timer = S.DART_POISON_DURATION
        game.particles.emit_poison(self.pos, self.poison_level)

    def _update_poison(self, dt: float, game: Game) -> None:
        if self.poison_timer <= 0:
            self.poison_level = 0
            return
        self.poison_timer = max(0.0, self.poison_timer - dt)
        self.poison_tick_timer -= dt
        self.poison_smoke_timer -= dt
        if self.poison_smoke_timer <= 0:
            self.poison_smoke_timer = 0.13
            game.particles.emit_poison(self.pos, self.poison_level)
        if self.poison_tick_timer <= 0:
            self.poison_tick_timer += S.DART_POISON_INTERVAL
            damage = S.DART_POISON_DAMAGE * max(1, self.poison_level)
            self.health = max(0, self.health - damage)
            game.poison_flash = max(game.poison_flash, 0.34)
            game.particles.emit_poison(self.pos, self.poison_level)
            if self.health <= 0:
                self.alive = False
                game.on_player_death()
                return
        if self.poison_timer <= 0:
            self.poison_tick_timer = 0.0
            self.poison_level = 0

    def shoot(self, game: Game) -> None:
        if self.reloading or self.fire_cooldown > 0 or not self.alive:
            return
        if self.ammo <= 0:
            self.start_reload(game)
            return
        self.ammo -= 1
        self.fire_cooldown = S.PLAYER_FIRE_RATE
        self.muzzle_timer = 0.055
        self.recoil = 1.0
        direction = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        spread = random.uniform(-0.035, 0.035)
        direction = direction.rotate_rad(spread)
        muzzle = self.pos + direction * 17 + pygame.Vector2(0, -1)
        damage = S.PLAYER_BULLET_DAMAGE
        if self.rage_timer > 0:
            damage = int(round(damage * S.ARTIFACT_RAGE_DAMAGE_MULT))
        game.bullets.append(
            Bullet(muzzle, direction * S.PLAYER_BULLET_SPEED, damage)
        )
        game.particles.emit_muzzle(muzzle, direction)
        game.particles.emit_shell(self.pos + direction * 5, direction)
        game.camera.add_shake(1.6)
        game.sounds.play("shoot", 0.8)
        if self.ammo <= 0:
            self.start_reload(game)

    def update(
        self,
        dt: float,
        game: Game,
        move: pygame.Vector2,
        aim_world: pygame.Vector2,
        firing: bool,
    ) -> None:
        if not self.alive:
            return
        self.aim_world = aim_world
        self.angle = math.atan2(aim_world.y - self.pos.y, aim_world.x - self.pos.x)

        self.fire_cooldown = max(0.0, self.fire_cooldown - dt)
        self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.hurt_flash = max(0.0, self.hurt_flash - dt)
        self.muzzle_timer = max(0.0, self.muzzle_timer - dt)
        self.recoil = max(0.0, self.recoil - dt * 13.0)
        self.rage_timer = max(0.0, self.rage_timer - dt)
        self.shield_timer = max(0.0, self.shield_timer - dt)
        self.bomb_timer = max(0.0, self.bomb_timer - dt)

        self._update_poison(dt, game)
        if not self.alive:
            return

        if self.reloading:
            self.reload_timer -= dt
            if self.reload_timer <= 0:
                self.reload_timer = 0.0
                self.ammo = self.magazine

        move_input = move.copy()
        if move_input.length_squared() > 1:
            move_input = move_input.normalize()

        if self.dash_timer > 0:
            self.dash_timer -= dt
            velocity = self.dash_dir * S.PLAYER_DASH_SPEED
            self.dash_trail_timer -= dt
            if self.dash_trail_timer <= 0:
                self.dash_trail_timer = 0.025
                game.particles.emit_dash(self.pos, self.dash_dir)
        else:
            speed = S.PLAYER_SPEED
            if self.rage_timer > 0:
                speed *= S.ARTIFACT_RAGE_SPEED_MULT
            velocity = move_input * speed

        self.velocity = velocity.copy()
        self.moving = velocity.length_squared() > 1
        if self.moving and self.dash_timer <= 0:
            self.walk_phase += dt * 10.0
            self.footstep_timer -= dt
            if self.footstep_timer <= 0:
                self.footstep_timer = 0.18
                game.particles.emit_dust(self.pos + pygame.Vector2(0, 5), 1)
        else:
            self.walk_phase = 0.0

        game.world.move_circle(self.pos, velocity.x * dt, velocity.y * dt, self.radius)
        self.sort_y = self.pos.y

        if firing:
            self.shoot(game)

    def take_damage(
        self,
        amount: int,
        source: pygame.Vector2,
        game: Game,
        ignore_cooldown: bool = False,
    ) -> bool:
        if not self.alive or self.dash_timer > 0:
            return False
        if self.invuln_timer > 0 and not ignore_cooldown:
            return False
        if self.shield_timer > 0:
            reduced = amount * (1.0 - S.ARTIFACT_SHIELD_REDUCTION)
            amount = max(1, int(math.ceil(reduced - 1e-9)))
        self.health = max(0, self.health - amount)
        self.hurt_flash = 0.22
        if not ignore_cooldown:
            # Explosions (bombs) never grant the post-hit invulnerability,
            # so every bomb in a volley keeps dealing damage.
            self.invuln_timer = S.PLAYER_DAMAGE_COOLDOWN
        direction = self.pos - source
        if direction.length_squared() < 0.001:
            direction = pygame.Vector2(1, 0)
        direction = direction.normalize()
        game.world.move_circle(self.pos, direction.x * 13, direction.y * 13, self.radius)
        self.sort_y = self.pos.y
        game.particles.emit_blood(self.pos, direction, 10)
        game.camera.add_shake(6.0)
        game.damage_flash = 0.32
        game.sounds.play("hurt", 0.95)
        if self.health <= 0:
            self.alive = False
            game.on_player_death()
        return True

    def draw(self, canvas: pygame.Surface, camera: Camera, sprites: assets.Sprites) -> None:
        if not self.alive:
            sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
            if not camera.visible(sx, sy):
                return
            assets.shadow_ellipse(canvas, int(sx), int(sy + 7), 11, 4, 110)
            corpse = sprites.player[0].copy()
            corpse.fill((105, 99, 92), special_flags=pygame.BLEND_RGB_MULT)
            rotated = pygame.transform.rotate(corpse, -math.degrees(self.angle) + 95)
            canvas.blit(
                rotated,
                (int(sx - rotated.get_width() / 2), int(sy - rotated.get_height() / 2 + 2)),
            )
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy):
            return

        assets.shadow_ellipse(canvas, int(sx), int(sy + 7), 9, 4, 120)

        t = pygame.time.get_ticks() / 1000.0
        if self.rage_timer > 0:
            pulse = 1.5 + math.sin(t * 13.0) * 1.5
            pygame.draw.circle(canvas, (236, 92, 52), (int(sx), int(sy)), int(12 + pulse), 1)
            pygame.draw.circle(canvas, (255, 171, 78), (int(sx), int(sy)), int(10 + pulse), 1)
        if self.shield_timer > 0:
            pulse = 1.0 + math.sin(t * 9.0) * 1.0
            pygame.draw.circle(canvas, (74, 168, 216), (int(sx), int(sy)), int(14 + pulse), 1)
            pygame.draw.circle(canvas, (168, 233, 250), (int(sx), int(sy)), int(12 + pulse), 1)
        if self.poison_timer > 0:
            # Bubbling venom rising around the survivor plus drips running
            # down.  Its intensity grows with the poison stack level.
            level = max(1, self.poison_level)
            for index in range(3 + level):
                offset = index * 0.73
                bx = math.sin(index * 2.1) * (4 + index % 3)
                by = math.cos(index * 1.7) * 3
                speed = 1.6 + (index % 3) * 0.45
                phase = (t * speed + offset) % 1.0
                px = int(sx + bx + math.sin(t * 3.4 + offset) * 1.6)
                py = int(sy + by - phase * (9 + level * 2))
                if phase < 0.7:
                    pygame.draw.circle(canvas, (143, 84, 184), (px, py), 2)
                    canvas.fill((214, 168, 236), (px, py - 1, 1, 1))
                else:
                    pygame.draw.circle(canvas, (100, 57, 133), (px, py), 1)
            for index in range(2 + level // 2):
                offset = index * 0.37
                speed = 1.4 + (index % 3) * 0.4
                phase = (t * speed + offset) % 1.0
                px = int(sx + math.sin(index * 2.7) * 4)
                py = int(sy - 2 + phase * 14)
                canvas.fill((110, 62, 146), (px, py, 1, 2))

        frame = int(self.walk_phase) % 2 if self.moving else 0
        sprite = sprites.player[frame]
        if self.hurt_flash > 0:
            sprite = sprites.player_flash[frame]
        rotated = pygame.transform.rotate(sprite, -math.degrees(self.angle))
        recoil_x = math.cos(self.angle) * self.recoil * -2
        recoil_y = math.sin(self.angle) * self.recoil * -2
        canvas.blit(
            rotated,
            (int(sx - rotated.get_width() / 2 + recoil_x), int(sy - rotated.get_height() / 2 + recoil_y)),
        )

        if self.muzzle_timer > 0:
            mx = sx + math.cos(self.angle) * 17
            my = sy + math.sin(self.angle) * 17
            pygame.draw.rect(canvas, S.ORANGE, (int(mx) - 3, int(my) - 3, 7, 7))
            pygame.draw.rect(canvas, S.YELLOW, (int(mx) - 2, int(my) - 2, 5, 5))
            pygame.draw.rect(canvas, (255, 250, 218), (int(mx) - 1, int(my) - 1, 3, 3))
            dx = math.cos(self.angle)
            dy = math.sin(self.angle)
            pygame.draw.line(
                canvas,
                S.YELLOW,
                (int(mx + dx * 5), int(my + dy * 5)),
                (int(mx + dx * 9), int(my + dy * 9)),
                1,
            )

        if self.reloading:
            width = 16
            x = int(sx - width / 2)
            y = int(sy - 20)
            pygame.draw.rect(canvas, (25, 30, 27), (x - 1, y - 1, width + 2, 4))
            pygame.draw.rect(canvas, (55, 60, 54), (x, y, width, 2))
            pygame.draw.rect(
                canvas,
                (238, 202, 94),
                (x, y, int(width * self.reload_progress), 2),
            )


# ---------------------------------------------------------------------------
# Zombies
# ---------------------------------------------------------------------------
class Zombie:
    def __init__(
        self,
        kind: str,
        pos: pygame.Vector2,
        wave: int,
        angle: float,
        enraged: bool = False,
    ) -> None:
        cfg = S.ZOMBIE_TYPES[kind]
        self.kind = kind
        health_scale = 1.0 + max(0, wave - 1) * 0.045
        speed_scale = 1.0 + max(0, wave - 1) * 0.018
        if kind == "giant":
            # The giant's 400 HP and speed 30 are fixed by design instead of
            # growing with the wave number.
            self.max_health = int(cfg["health"])
            self.base_speed = cfg["speed"]
        else:
            self.max_health = int(cfg["health"] * health_scale)
            self.base_speed = cfg["speed"] * min(1.38, speed_scale)
        self.health = self.max_health
        self.base_damage = cfg["damage"]
        self.enraged = enraged
        self.speed = self.base_speed * (S.ZOMBIE_RAGE_SPEED_MULT if enraged else 1.0)
        self.damage = int(round(self.base_damage * (S.ZOMBIE_RAGE_DAMAGE_MULT if enraged else 1.0)))
        self.radius = cfg["radius"]
        self.score = cfg["score"]
        self.pos = pos.copy()
        self.angle = angle
        # The side of the player this zombie prefers to approach from.
        self.approach_angle = angle + math.pi + random.uniform(-0.4, 0.4)
        self.spawn_timer = S.ZOMBIE_SPAWN_TIME
        self.attack_timer = 0.45
        self.hit_flash = 0.0
        self.lunge_timer = 0.0
        self.shoot_timer = random.uniform(0.5, 1.0)
        self.gun_flash = 0.0
        self.hammer_timer = 0.0
        self.hammer_target: pygame.Vector2 | None = None
        self.walk_phase = random.uniform(0, 10)
        self.alive = True
        self.sort_y = pos.y

    def enrage(self) -> None:
        """Apply the same buff as the player's rage artifact."""
        if self.enraged:
            return
        self.enraged = True
        self.speed = self.base_speed * S.ZOMBIE_RAGE_SPEED_MULT
        self.damage = int(round(self.base_damage * S.ZOMBIE_RAGE_DAMAGE_MULT))

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.lunge_timer = max(0.0, self.lunge_timer - dt)
        self.gun_flash = max(0.0, self.gun_flash - dt)

        if self.spawn_timer > 0:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                game.particles.emit_dust(self.pos + pygame.Vector2(0, 5), 5)
            return

        self.attack_timer = max(0.0, self.attack_timer - dt)
        player = game.player
        if not player.alive:
            return

        if self.kind == "giant" and self.hammer_timer > 0.0:
            # Mid-swing: hold still, track the marked impact point, then slam.
            self.hammer_timer -= dt
            target = self.hammer_target
            if target is not None:
                to_target = target - self.pos
                if to_target.length_squared() > 0.001:
                    self.angle = math.atan2(to_target.y, to_target.x)
            if self.hammer_timer <= 0.0:
                self._slam_hammer(game)
            return

        to_player = player.pos - self.pos
        distance = to_player.length()
        if distance > 0.001:
            self.angle = math.atan2(to_player.y, to_player.x)
            direct = to_player / distance
        else:
            direct = pygame.Vector2(1, 0)

        contact_distance = self.radius + player.radius + 1
        if self.kind == "darter":
            # Ranged darters hold position at their firing range instead of
            # walking into melee contact like the rest of the horde.
            desired_distance = max(contact_distance, S.DART_KEEP_DISTANCE)
        elif self.kind == "runner":
            # Runners keep their distance and throw spears from range.
            desired_distance = max(contact_distance, S.RUNNER_KEEP_DISTANCE)
        elif self.kind == "bomber":
            # Bombers also stop at throwing distance.
            desired_distance = max(contact_distance, S.BOMBER_KEEP_DISTANCE)
        elif self.kind == "witch":
            # Witches stay just inside their potion-throwing range.
            desired_distance = max(contact_distance, S.WITCH_KEEP_DISTANCE)
        elif self.kind == "giant":
            # The giant walks in until the player is comfortably in hammer
            # reach, then waits there for its next swing.
            desired_distance = max(contact_distance, S.GIANT_KEEP_DISTANCE)
        else:
            desired_distance = contact_distance

        # Aim at a predicted position so running away in a straight line no
        # longer works, then bias the approach toward this zombie's own
        # sector.  The bias fades out near melee range, where everyone
        # converges on the survivor.
        lead_time = min(S.ZOMBIE_LEAD_TIME, distance / 240.0)
        lead = player.velocity * lead_time
        if lead.length_squared() > S.ZOMBIE_LEAD_MAX ** 2:
            lead.scale_to_length(S.ZOMBIE_LEAD_MAX)
        aim_point = player.pos + lead
        flank_weight = max(
            0.0,
            min(1.0, (distance - S.ZOMBIE_FLANK_FROM) / (S.ZOMBIE_FLANK_TO - S.ZOMBIE_FLANK_FROM)),
        )
        if flank_weight > 0.0:
            flank_radius = min(S.ZOMBIE_FLANK_MAX, 40.0 + distance * 0.22) * flank_weight
            aim_point += pygame.Vector2(
                math.cos(self.approach_angle), math.sin(self.approach_angle)
            ) * flank_radius
        to_aim = aim_point - self.pos
        if to_aim.length_squared() > 0.001:
            aim_direct = to_aim.normalize()
        else:
            aim_direct = direct

        if (
            self.kind == "giant"
            and distance <= S.GIANT_ATTACK_RANGE
            and self.attack_timer <= 0.0
        ):
            # Start the 0.7 s wind-up.  The impact is locked to the point where
            # the player stood, so stepping or dashing out of the marked circle
            # avoids the blow.
            self.hammer_timer = S.GIANT_HAMMER_WINDUP
            self.hammer_target = player.pos.copy()
            self.attack_timer = S.GIANT_ATTACK_INTERVAL
            self.lunge_timer = 0.3
            game.sounds.play("throw", 0.65)
            return

        if distance > desired_distance:
            steer = aim_direct.copy()
            # Face the path we are actually taking, so flanking and cutting
            # the corner are visible instead of every zombie staring at the
            # player while sliding sideways.
            self.angle = math.atan2(aim_direct.y, aim_direct.x)

            # Separation keeps a horde from collapsing into one pixel.
            for other in game.zombies:
                if other is self or not other.alive or other.spawn_timer > 0:
                    continue
                away = self.pos - other.pos
                d = away.length()
                limit = self.radius + other.radius + 8
                if 0.001 < d < limit:
                    steer += away / d * (1.8 * (1.0 - d / limit))

            # Steer around tree trunks and rocks.  The tangent vector is
            # chosen so the zombie slides toward the intended path.
            for obstacle in game.world.obstacles:
                away = self.pos - obstacle.pos
                d = away.length()
                limit = self.radius + obstacle.radius + 23
                if 0.001 < d < limit:
                    to_obstacle = (obstacle.pos - self.pos) / max(d, 0.001)
                    if aim_direct.dot(to_obstacle) > 0.05:
                        away_norm = away / d
                        tangent = pygame.Vector2(-away_norm.y, away_norm.x)
                        if tangent.dot(aim_direct) < 0:
                            tangent = -tangent
                        strength = 1.0 - d / limit
                        steer += away_norm * strength * 2.0 + tangent * strength * 1.7

            if steer.length_squared() > 0.001:
                steer = steer.normalize()
            velocity = steer * self.speed
            game.world.move_circle(self.pos, velocity.x * dt, velocity.y * dt, self.radius)
            self.walk_phase += dt * (self.speed / 7.0)
            self.sort_y = self.pos.y

        if (
            self.kind not in ("giant", "runner")
            and distance <= contact_distance + 3
            and self.attack_timer <= 0
        ):
            direction = direct
            damaged = player.take_damage(self.damage, self.pos, game)
            self.attack_timer = S.ZOMBIE_CONTACT_COOLDOWN if damaged else 0.26
            self.lunge_timer = 0.2
            if damaged:
                game.world.move_circle(self.pos, -direction.x * 5, -direction.y * 5, self.radius)
                self.sort_y = self.pos.y
                game.particles.emit_blood(player.pos, -direction, 5)

        if self.kind in ("elite", "darter", "runner", "bomber", "witch"):
            self.shoot_timer -= dt
            if self.kind == "elite":
                if self.shoot_timer <= 0 and distance <= S.ELITE_SHOOT_RANGE:
                    self._shoot(game, direct)
                    self.shoot_timer = S.ELITE_SHOOT_INTERVAL
            elif self.kind == "darter":
                if self.shoot_timer <= 0 and distance <= S.DART_SHOOT_RANGE:
                    self._shoot_dart(game, direct)
                    self.shoot_timer = S.DART_SHOOT_INTERVAL
            elif self.kind == "runner":
                if self.shoot_timer <= 0 and distance <= S.RUNNER_THROW_RANGE:
                    self._throw_spear(game, direct)
                    self.shoot_timer = S.RUNNER_THROW_INTERVAL
            elif self.kind == "bomber":
                if self.shoot_timer <= 0 and distance <= S.BOMBER_THROW_RANGE:
                    self._throw_bomb(game, direct)
                    self.shoot_timer = S.BOMBER_THROW_INTERVAL
            elif self.shoot_timer <= 0 and distance <= S.WITCH_THROW_RANGE:
                self._throw_potion(game, direct)
                self.shoot_timer = S.WITCH_THROW_INTERVAL

    def _slam_hammer(self, game: Game) -> None:
        target = self.hammer_target
        self.hammer_timer = 0.0
        self.hammer_target = None
        if target is None:
            return
        self.lunge_timer = 0.3
        game.giant_hammer_slam(target, self.damage, S.GIANT_HAMMER_RADIUS)

    def _throw_potion(self, game: Game, direct: pygame.Vector2) -> None:
        target = game.player.pos.copy()
        target += pygame.Vector2(random.uniform(-10, 10), random.uniform(-10, 10))
        start = self.pos + direct * (self.radius + 4)
        game.witch_potions.append(
            WitchPotion(start, target, S.WITCH_POTION_FLIGHT_TIME)
        )
        game.particles.emit_poison(start, 1)
        game.sounds.play("throw", 0.5)
        self.lunge_timer = 0.2

    def _throw_bomb(self, game: Game, direct: pygame.Vector2) -> None:
        target = game.player.pos.copy()
        target += pygame.Vector2(random.uniform(-16, 16), random.uniform(-16, 16))
        start = self.pos + direct * (self.radius + 5)
        game.enemy_bombs.append(BomberBomb(start, target, S.BOMBER_BOMB_FLIGHT_TIME))
        game.particles.emit_dust(start, 3)
        game.sounds.play("throw", 0.55)
        self.lunge_timer = 0.2

    def _throw_spear(self, game: Game, direct: pygame.Vector2) -> None:
        direction = direct.rotate_rad(random.uniform(-0.035, 0.035))
        muzzle = self.pos + direction * (self.radius + 7)
        game.spears.append(
            EnemySpear(muzzle, direction * S.RUNNER_SPEAR_SPEED, self.damage)
        )
        game.particles.emit_dust(muzzle, 2)
        game.sounds.play("spear", 0.55)
        self.lunge_timer = 0.2

    def _shoot_dart(self, game: Game, direct: pygame.Vector2) -> None:
        direction = direct.rotate_rad(random.uniform(-0.03, 0.03))
        muzzle = self.pos + direction * (self.radius + 8)
        game.darts.append(EnemyDart(muzzle, direction * S.DART_SPEED))
        game.particles.emit_dart_muzzle(muzzle, direction)
        game.sounds.play("dart", 0.55)

    def _shoot(self, game: Game, direct: pygame.Vector2) -> None:
        """Fire the survivor's pistol at the player, sometimes missing."""
        hit = random.random() < S.ELITE_SHOOT_HIT_CHANCE
        direction = direct.copy()
        if hit:
            direction = direction.rotate_rad(random.uniform(-0.02, 0.02))
        else:
            direction = direction.rotate_rad(random.choice((-1.0, 1.0)) * random.uniform(0.18, 0.42))
        muzzle = self.pos + direction * (self.radius + 7)
        game.enemy_bullets.append(
            EnemyBullet(muzzle, direction * S.ELITE_BULLET_SPEED, S.ELITE_BULLET_DAMAGE, hit)
        )
        game.particles.emit_muzzle(muzzle, direction)
        game.sounds.play("elite_shoot", 0.55)
        self.gun_flash = 0.07

    def take_damage(self, amount: int, direction: pygame.Vector2, game: Game) -> None:
        if not self.alive:
            return
        self.health -= amount
        self.hit_flash = 0.1
        heavy = self.kind in ("elite", "witch")
        if self.kind == "giant":
            knock = 1
        elif self.kind == "brute":
            knock = 3
        else:
            knock = 4 if heavy else 7
        game.world.move_circle(self.pos, direction.x * knock, direction.y * knock, self.radius)
        self.sort_y = self.pos.y
        if self.kind == "giant":
            blood_count = 12
        elif self.kind == "brute":
            blood_count = 8
        else:
            blood_count = 7 if heavy else 5
        game.particles.emit_blood(self.pos, direction, blood_count)
        game.sounds.play("zombie_hit", 0.55)
        if self.health <= 0:
            self.alive = False
            game.on_zombie_killed(self)

    def draw(self, canvas: pygame.Surface, camera: Camera, sprites: assets.Sprites) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 30):
            return

        if self.spawn_timer > 0:
            phase = 1.0 - self.spawn_timer / S.ZOMBIE_SPAWN_TIME
            for i in range(3):
                radius = 5 + i * 4 + math.sin((phase * 6 + i) * 2) * 2
                pygame.draw.ellipse(
                    canvas,
                    (151, 72, 57) if i % 2 == 0 else (88, 128, 69),
                    (int(sx - radius), int(sy - radius * 0.55), int(radius * 2), int(radius * 1.1)),
                    1,
                )
            game_center = pygame.Vector2(sx, sy)
            for i in range(3):
                angle = phase * math.tau * 1.5 + i * 2.1
                canvas.fill(
                    (109, 88, 57),
                    (int(game_center.x + math.cos(angle) * 11), int(game_center.y + math.sin(angle) * 5), 2, 2),
                )
            return

        if self.kind == "giant":
            assets.shadow_ellipse(canvas, int(sx), int(sy + 7), 24, 7, 120)
        else:
            shadow_w = 12 if self.kind == "brute" else (10 if self.kind in ("elite", "witch") else 8)
            assets.shadow_ellipse(canvas, int(sx), int(sy + 6), shadow_w, 4, 105)

        if self.enraged:
            # Same fiery aura as the player's rage artifact, plus a red-hot
            # sprite so the buff is obvious even in a crowd.
            t = pygame.time.get_ticks() / 1000.0
            pulse = 1.5 + math.sin(t * 13.0) * 1.5
            aura = max(12, int(self.radius) + 5)
            pygame.draw.circle(canvas, (236, 92, 52), (int(sx), int(sy)), int(aura + pulse), 2)
            pygame.draw.circle(canvas, (255, 171, 78), (int(sx), int(sy)), int(aura - 3 + pulse), 1)

        frames = sprites.zombie_rage[self.kind] if self.enraged else sprites.zombies[self.kind]
        frame = int(self.walk_phase) % 2
        sprite = frames[frame]
        if self.hit_flash > 0:
            sprite = sprites.zombie_flash[self.kind][frame]
        rotated = pygame.transform.rotate(sprite, -math.degrees(self.angle))
        bob = math.sin(self.walk_phase * 1.6) * 1.0
        lunge = 2.0 if self.lunge_timer > 0 else 0.0
        draw_x = int(sx - rotated.get_width() / 2 + math.cos(self.angle) * lunge)
        draw_y = int(sy - rotated.get_height() / 2 + bob + math.sin(self.angle) * lunge)
        canvas.blit(rotated, (draw_x, draw_y))

        if self.kind == "elite" and self.gun_flash > 0:
            mx = sx + math.cos(self.angle) * 16
            my = sy + math.sin(self.angle) * 16
            pygame.draw.rect(canvas, S.ORANGE, (int(mx) - 3, int(my) - 3, 7, 7))
            pygame.draw.rect(canvas, S.YELLOW, (int(mx) - 2, int(my) - 2, 5, 5))
            pygame.draw.rect(canvas, (255, 250, 218), (int(mx) - 1, int(my) - 1, 3, 3))

        if self.health < self.max_health:
            width = 40 if self.kind == "giant" else (23 if self.kind == "brute" else (20 if self.kind in ("elite", "witch") else 17))
            x = int(sx - width / 2)
            y = draw_y - 4
            pygame.draw.rect(canvas, (24, 29, 25), (x - 1, y - 1, width + 2, 4))
            pygame.draw.rect(canvas, (59, 47, 42), (x, y, width, 2))
            pygame.draw.rect(
                canvas,
                (189, 65, 56),
                (x, y, max(1, int(width * self.health / self.max_health)), 2),
            )


# ---------------------------------------------------------------------------
# Thrown bomb and explosion
# ---------------------------------------------------------------------------
class ThrownBomb:
    def __init__(self, pos: pygame.Vector2, velocity: pygame.Vector2) -> None:
        self.pos = pos.copy()
        self.velocity = velocity.copy()
        self.life = S.ARTIFACT_BOMB_FLIGHT_TIME
        self.spin = 0.0
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.life -= dt
        self.spin += dt * 14.0
        self.pos += self.velocity * dt
        self.velocity *= max(0.0, 1.0 - 2.2 * dt)
        if self.life <= 0 or not (0 <= self.pos.x <= S.WORLD_W and 0 <= self.pos.y <= S.WORLD_H):
            self._explode(game)
            return
        for zombie in game.zombies:
            if not zombie.alive or zombie.spawn_timer > 0:
                continue
            if self.pos.distance_squared_to(zombie.pos) < (zombie.radius + 5) ** 2:
                self._explode(game)
                return

    def _explode(self, game: Game) -> None:
        self.alive = False
        game.explode_bomb(self.pos)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 14):
            return
        assets.shadow_ellipse(canvas, int(sx), int(sy + 4), 5, 2, 85)
        pygame.draw.circle(canvas, (20, 21, 26), (int(sx), int(sy)), 5)
        pygame.draw.circle(canvas, (52, 54, 63), (int(sx), int(sy)), 4)
        canvas.fill((95, 98, 110), (int(sx) - 2, int(sy) - 3, 2, 2))
        fuse_x = int(sx + math.cos(self.spin) * 3)
        fuse_y = int(sy - 6)
        pygame.draw.line(canvas, (117, 92, 55), (int(sx), int(sy) - 4), (fuse_x, fuse_y), 1)
        if int(self.spin * 2) % 2 == 0:
            canvas.fill((255, 164, 62), (fuse_x, fuse_y - 1, 2, 2))
            canvas.fill((255, 232, 144), (fuse_x, fuse_y - 1, 1, 1))


class BomberBomb:
    """Lobbed bomb that flies in an arc to a fixed target point."""

    def __init__(self, start: pygame.Vector2, target: pygame.Vector2, flight_time: float) -> None:
        self.start = start.copy()
        self.target = target.copy()
        self.pos = start.copy()
        self.total = max(0.05, flight_time)
        self.timer = self.total
        self.spin = random.uniform(0, math.tau)
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.timer -= dt
        self.spin += dt * 12.0
        progress = 1.0 - max(0.0, self.timer) / self.total
        self.pos = self.start.lerp(self.target, min(1.0, progress))
        if self.timer <= 0:
            self.alive = False
            game.explode_enemy_bomb(self.target)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 22):
            return
        progress = 1.0 - max(0.0, self.timer) / self.total
        arc = math.sin(min(1.0, progress) * math.pi) * 18.0
        bx = int(sx)
        by = int(sy - arc)
        assets.shadow_ellipse(canvas, int(sx), int(sy + 4), 5, 2, 85)
        pygame.draw.circle(canvas, (20, 21, 26), (bx, by), 5)
        pygame.draw.circle(canvas, (48, 51, 60), (bx, by), 4)
        canvas.fill((94, 98, 110), (bx - 2, by - 3, 2, 2))
        fuse_x = int(bx + math.cos(self.spin) * 3)
        fuse_y = by - 6
        pygame.draw.line(canvas, (117, 92, 55), (bx, by - 4), (fuse_x, fuse_y), 1)
        if int(self.spin * 2) % 2 == 0:
            canvas.fill((255, 164, 62), (fuse_x, fuse_y - 1, 2, 2))
            canvas.fill((255, 232, 144), (fuse_x, fuse_y - 1, 1, 1))


class WitchPotion:
    """Purple potion lobbed in an arc by a witch zombie."""

    def __init__(self, start: pygame.Vector2, target: pygame.Vector2, flight_time: float) -> None:
        self.start = start.copy()
        self.target = target.copy()
        self.pos = start.copy()
        self.total = max(0.05, flight_time)
        self.timer = self.total
        self.spin = random.uniform(0, math.tau)
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.timer -= dt
        self.spin += dt * 9.0
        progress = 1.0 - max(0.0, self.timer) / self.total
        self.pos = self.start.lerp(self.target, min(1.0, progress))
        if self.timer <= 0:
            self.alive = False
            game.break_witch_potion(self.target)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, 24):
            return
        progress = 1.0 - max(0.0, self.timer) / self.total
        arc = math.sin(min(1.0, progress) * math.pi) * 20.0
        bx = int(sx)
        by = int(sy - arc)
        assets.shadow_ellipse(canvas, int(sx), int(sy + 4), 4, 2, 80)
        pygame.draw.circle(canvas, (24, 16, 34), (bx, by), 5)
        pygame.draw.circle(canvas, (91, 43, 137), (bx, by), 4)
        pygame.draw.circle(canvas, (158, 98, 205), (bx - 1, by - 1), 2)
        canvas.fill((226, 190, 246), (bx - 2, by - 3, 1, 1))
        canvas.fill((70, 48, 84), (bx - 1, by - 8, 3, 3))
        canvas.fill((191, 149, 105), (bx - 1, by - 9, 3, 2))


class PoisonCloud:
    """Thick purple smoke left behind by a shattered witch potion."""

    def __init__(self, pos: pygame.Vector2) -> None:
        self.pos = pos.copy()
        self.radius = S.WITCH_SMOKE_RADIUS
        self.life = S.WITCH_SMOKE_DURATION
        self.max_life = self.life
        self.damage_timer = S.WITCH_SMOKE_TICK_INTERVAL
        self.poison_timer = 0.0
        self.emit_timer = 0.0
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        if not self.alive:
            return
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return

        self.emit_timer -= dt
        if self.emit_timer <= 0:
            self.emit_timer = 0.16
            puff = pygame.Vector2(
                random.uniform(-self.radius * 0.55, self.radius * 0.55),
                random.uniform(-self.radius * 0.35, self.radius * 0.35),
            )
            game.particles.emit_poison(self.pos + puff, 1)

        player = game.player
        if not player.alive or player.dash_timer > 0:
            return
        if player.pos.distance_squared_to(self.pos) > (self.radius + player.radius) ** 2:
            return

        self.damage_timer -= dt
        if self.damage_timer <= 0:
            self.damage_timer += S.WITCH_SMOKE_TICK_INTERVAL
            player.health = max(0, player.health - S.WITCH_SMOKE_TICK_DAMAGE)
            game.poison_flash = max(game.poison_flash, 0.3)
            game.particles.emit_poison(player.pos, 1)
            if player.health <= 0:
                player.alive = False
                game.on_player_death()
                return

        # Standing in the fog keeps renewing the poison and stacking its level.
        self.poison_timer -= dt
        if self.poison_timer <= 0:
            self.poison_timer += S.WITCH_SMOKE_POISON_INTERVAL
            player.apply_poison(game)

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        if not camera.visible(sx, sy, self.radius + 24):
            return
        t = pygame.time.get_ticks() / 1000.0
        fade = min(1.0, self.life / 0.7)
        fade *= min(1.0, (self.max_life - self.life) / 0.18 + 0.3)
        r = int(self.radius)
        surf = pygame.Surface((r * 2 + 6, r * 2 + 6), pygame.SRCALPHA)
        centre = r + 3
        # Paint the puffs opaque on the buffer and fade the whole cloud at
        # once, so the overlapping blobs really read as thick purple fog.
        pygame.draw.circle(surf, (76, 32, 104), (centre, centre), int(r * 0.95))
        for index in range(8):
            angle = index * 0.785 + t * 0.4 * (1 if index % 2 == 0 else -1)
            dist = r * (0.28 + 0.16 * (index % 3))
            bx = centre + math.cos(angle) * dist
            by = centre + math.sin(angle) * dist * 0.72
            radius = int(r * (0.42 + 0.13 * ((index * 5) % 3)))
            pygame.draw.circle(surf, (122, 56, 168), (int(bx), int(by)), radius)
        for index in range(5):
            angle = -index * 1.256 + t * 0.7
            bx = centre + math.cos(angle) * r * 0.34
            by = centre + math.sin(angle) * r * 0.3
            pygame.draw.circle(surf, (172, 104, 220), (int(bx), int(by)), int(r * 0.32))
        surf.set_alpha(int(150 * fade))
        canvas.blit(surf, (int(sx) - centre, int(sy) - centre))


class Explosion:
    def __init__(
        self,
        pos: pygame.Vector2,
        radius: float,
        flash_colour: tuple[int, int, int] = (255, 144, 54),
        ring_colour: tuple[int, int, int] = (255, 233, 154),
        inner_colour: tuple[int, int, int] = (255, 170, 70),
    ) -> None:
        self.pos = pos.copy()
        self.radius = radius
        self.flash_colour = flash_colour
        self.ring_colour = ring_colour
        self.inner_colour = inner_colour
        self.life = 0.38
        self.max_life = 0.38
        self.alive = True

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        if not self.alive:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        ratio = 1.0 - self.life / self.max_life
        radius = max(2, int(self.radius * (0.22 + 0.78 * ratio)))
        if not camera.visible(sx, sy, radius + 8):
            return
        flash = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        alpha = max(0, int(105 * (1.0 - ratio)))
        pygame.draw.circle(flash, (*self.flash_colour, alpha), (radius + 1, radius + 1), radius)
        canvas.blit(flash, (int(sx) - radius - 1, int(sy) - radius - 1))
        pygame.draw.circle(canvas, self.ring_colour, (int(sx), int(sy)), radius, 1)
        if radius > 8:
            pygame.draw.circle(canvas, self.inner_colour, (int(sx), int(sy)), int(radius * 0.65), 1)


# ---------------------------------------------------------------------------
# Pickups
# ---------------------------------------------------------------------------
class Medkit:
    def __init__(self, pos: pygame.Vector2) -> None:
        self.pos = pos.copy()
        self.life = 24.0
        self.bob = random.uniform(0, math.tau)
        self.sort_y = pos.y
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        self.life -= dt
        self.bob += dt * 3.0
        if self.life <= 0:
            self.alive = False
            return
        if not game.player.alive:
            return
        if self.pos.distance_squared_to(game.player.pos) < (game.player.radius + 12) ** 2:
            player = game.player
            if player.health < player.max_health:
                healed = min(30, player.max_health - player.health)
                player.health += healed
                self.alive = False
                game.score += 5
                game.particles.emit_heal(self.pos)
                game.sounds.play("pickup", 0.8)
                game.notify(f"+{healed} ЗДОРОВЬЯ", 1.2, (137, 222, 131))

    def draw(self, canvas: pygame.Surface, camera: Camera, sprites: assets.Sprites) -> None:
        if not self.alive:
            return
        if self.life < 4 and int(self.life * 7) % 2 == 0:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        bob = int(math.sin(self.bob) * 2)
        assets.shadow_ellipse(canvas, int(sx), int(sy + 5), 7, 3, 90)
        canvas.blit(sprites.medkit, (int(sx - 9), int(sy - 14 + bob)))


class Artifact:
    GLOW = {
        "rage": (236, 92, 52),
        "bomb": (244, 190, 82),
        "shield": (94, 196, 235),
    }

    def __init__(self, kind: str, pos: pygame.Vector2) -> None:
        self.kind = kind
        self.pos = pos.copy()
        self.life = S.ARTIFACT_GROUND_LIFE
        self.bob = random.uniform(0, math.tau)
        self.sort_y = pos.y
        self.alive = True

    def update(self, dt: float, game: Game) -> None:
        self.life -= dt
        self.bob += dt * 3.0
        if self.life <= 0:
            self.alive = False
            return
        if not game.player.alive:
            return
        if self.pos.distance_squared_to(game.player.pos) < (game.player.radius + 12) ** 2:
            self.alive = False
            game.apply_artifact(self.kind)

    def draw(self, canvas: pygame.Surface, camera: Camera, sprites: assets.Sprites) -> None:
        if not self.alive:
            return
        if self.life < 4 and int(self.life * 7) % 2 == 0:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        bob = int(math.sin(self.bob) * 2)
        glow = self.GLOW[self.kind]
        pulse = 10 + int(math.sin(self.bob * 1.7) * 2)
        pygame.draw.circle(canvas, glow, (int(sx), int(sy - 9 + bob)), pulse, 1)
        assets.shadow_ellipse(canvas, int(sx), int(sy + 5), 7, 3, 90)
        canvas.blit(sprites.artifacts[self.kind], (int(sx - 9), int(sy - 18 + bob)))
