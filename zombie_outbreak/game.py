"""Game loop, wave director, state machine and pixel HUD."""

from __future__ import annotations

import json
import math
import os
import random

import pygame

from . import assets
from . import device
from . import diagnostics
from . import settings as S
from .entities import (
    Artifact,
    BomberBomb,
    Bullet,
    EnemyBullet,
    EnemyDart,
    EnemySpear,
    Explosion,
    Medkit,
    ParticleSystem,
    Player,
    PoisonCloud,
    ThrownBomb,
    WitchPotion,
    Zombie,
    make_blood_decal,
)
from .world import Camera, World


class Game:
    STATE_MENU = "menu"
    STATE_PLAYING = "playing"
    STATE_PAUSED = "paused"
    STATE_GAME_OVER = "game_over"
    STATE_VICTORY = "victory"

    def __init__(self) -> None:
        # Touch screens report separate FINGER events; without this flag SDL
        # would also fake a single mouse pointer and both joysticks could not
        # be held at the same time.
        os.environ.setdefault("SDL_TOUCH_MOUSE_EVENTS", "0")
        diagnostics.stage("pygame.init")
        pygame.mixer.pre_init(22050, -16, 1, 256)
        pygame.init()
        pygame.display.set_caption(S.GAME_TITLE)
        self.screen = self._open_display()
        # The game always renders at 1280x720 and is letterboxed into the real
        # display, so phones with unusual aspect ratios keep the right shape.
        self.display_rect = self._fit_display(self.screen.get_size())
        diagnostics.info(
            "display",
            f"{self.screen.get_size()} driver={pygame.display.get_driver()}",
        )
        diagnostics.info("mixer", pygame.mixer.get_init())
        diagnostics.stage("display", self.screen)
        self.startup_report = (
            diagnostics.previous_failure() if diagnostics.DIAGNOSTIC_MODE else None
        )
        diagnostics.show_previous(self.screen)
        self.canvas = pygame.Surface((S.VIEW_W, S.VIEW_H))
        self.clock = pygame.time.Clock()
        self.fonts = assets.Fonts()
        diagnostics.stage("fonts", self.screen)
        self.sprites = assets.Sprites()
        diagnostics.stage("sprites", self.screen)
        self.sounds = assets.SoundBank()
        diagnostics.stage("sounds", self.screen)
        try:
            pygame.display.set_icon(assets.make_icon())
        except pygame.error:
            pass
        if not device.IS_ANDROID:
            pygame.mouse.set_visible(False)

        self.running = True
        self.state = self.STATE_MENU
        self.elapsed = 0.0
        self.mouse_screen = pygame.Vector2(S.VIEW_W / 2, S.VIEW_H / 2)
        self.mouse_world = pygame.Vector2()
        self.rng = random.Random()
        self.save_path = device.save_path()
        diagnostics.info("save", self.save_path)
        # When the previous session died without reaching a clean exit (native
        # crash, OOM kill) this carries the last recorded stage to the menu.
        self.best_score = 0
        self.best_wave = 0
        self._load_save()
        diagnostics.stage("save", self.screen)

        self.world: World
        self.player: Player
        self.camera = Camera()
        self.particles = ParticleSystem()
        self.bullets: list[Bullet] = []
        self.enemy_bullets: list[EnemyBullet] = []
        self.darts: list[EnemyDart] = []
        self.spears: list[EnemySpear] = []
        self.zombies: list[Zombie] = []
        self.medkits: list[Medkit] = []
        self.artifacts: list[Artifact] = []
        self.bombs: list[ThrownBomb] = []
        self.enemy_bombs: list[BomberBomb] = []
        self.witch_potions: list[WitchPotion] = []
        self.poison_clouds: list[PoisonCloud] = []
        self.explosions: list[Explosion] = []
        self.notifications: list[dict] = []
        self.score = 0
        self.kills = 0
        self.wave = S.START_WAVE - 1
        self.wave_phase = "intermission"
        self.wave_timer = 3.0
        self.wave_total = 0
        self.to_spawn = 0
        self.spawn_timer = 0.0
        self.spawn_interval = 0.8
        self.wave_banner_text = ""
        self.wave_banner_timer = 0.0
        self.wave_banner_duration = 1.0
        self.damage_flash = 0.0
        self.rage_flash = 0.0
        self.poison_flash = 0.0
        self.game_over_timer = 0.0
        self.victory_timer = 0.0
        self.paused_from = self.STATE_PLAYING
        self.menu_button = pygame.Rect(160, 303, 320, 24)
        self.settings_button = pygame.Rect(10, 8, 30, 30)
        # Fixed-size modal: the "Экономная стрельба" slot stays between
        # mobile controls and sound, so toggling mobile controls never
        # resizes or reflows the window.
        self.settings_panel = pygame.Rect(150, 19, 340, 322)
        self.settings_mobile_rect = pygame.Rect(174, 83, 292, 62)
        self.settings_target_rect = pygame.Rect(174, 154, 292, 62)
        self.settings_sound_rect = pygame.Rect(174, 154, 292, 62)
        self.settings_close_button = pygame.Rect(262, 301, 116, 26)
        self.settings_open = False
        self.victory_button = pygame.Rect(170, 228, 300, 30)
        self.game_over_retry_button = pygame.Rect(152, 270, 162, 26)
        self.game_over_menu_button = pygame.Rect(326, 270, 162, 26)
        self.pause_button = pygame.Rect(S.VIEW_W // 2 + 54, 4, 26, 22)
        self.pause_resume_button = pygame.Rect(220, 150, 200, 26)
        self.pause_menu_button = pygame.Rect(220, 182, 200, 26)
        self.pause_settings_button = pygame.Rect(220, 214, 200, 26)
        # Phones have no keyboard, so the on-screen sticks start enabled there.
        self.mobile_controls = device.IS_ANDROID
        # When set, the mobile fire stick shoots only while the weapon
        # reticle points at a zombie or a tree.  The row is only shown in
        # the settings panel while mobile controls are enabled.
        self.mobile_fire_requires_target = False
        self._sync_settings_rows()
        self.left_stick_centre = pygame.Vector2(S.MOBILE_LEFT_STICK)
        self.right_stick_centre = pygame.Vector2(S.MOBILE_RIGHT_STICK)
        self.mobile_dash_centre = pygame.Vector2(S.MOBILE_DASH_BUTTON)
        self.mobile_bomb_centre = pygame.Vector2(S.MOBILE_BOMB_BUTTON)
        self.mobile_reload_rect = pygame.Rect(0, 0, *S.MOBILE_RELOAD_SIZE)
        self.mobile_reload_rect.center = S.MOBILE_RELOAD_BUTTON
        self.move_stick_active = False
        self.aim_stick_active = False
        self.move_stick_owner: int | None = None
        self.aim_stick_owner: int | None = None
        self.move_stick_offset = pygame.Vector2()
        self.aim_stick_offset = pygame.Vector2()
        self.move_stick_vec = pygame.Vector2()
        self.aim_stick_vec = pygame.Vector2()
        self._build_overlays()
        diagnostics.stage("overlays", self.screen)
        self._reset_scene()
        diagnostics.stage("world", self.screen)

    # ------------------------------------------------------------------
    # Setup / persistence
    # ------------------------------------------------------------------
    @staticmethod
    def _open_display() -> pygame.Surface:
        """Open a windowed desktop screen or a fullscreen phone screen."""
        if device.IS_ANDROID:
            try:
                screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                # Some drivers report a 0x0 surface when the requested mode is
                # unsupported; fall back instead of letterboxing into nothing.
                if screen.get_width() > 0 and screen.get_height() > 0:
                    return screen
            except pygame.error:
                pass
        return pygame.display.set_mode((S.WINDOW_W, S.WINDOW_H))

    @staticmethod
    def _fit_display(size: tuple[int, int]) -> pygame.Rect:
        """Largest 16:9 rectangle centred inside *size* (letterboxing)."""
        width, height = size
        scale = min(width / S.WINDOW_W, height / S.WINDOW_H)
        scaled_w = max(1, min(width, int(S.WINDOW_W * scale)))
        scaled_h = max(1, min(height, S.WINDOW_H * scale))
        return pygame.Rect(
            (width - scaled_w) // 2,
            (height - scaled_h) // 2,
            scaled_w,
            scaled_h,
        )

    def _build_overlays(self) -> None:
        self.vignette = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        for i in range(28):
            alpha = int(56 * (1.0 - i / 28.0) ** 1.6)
            pygame.draw.rect(
                self.vignette,
                (5, 13, 8, alpha),
                (i, i, S.VIEW_W - i * 2, S.VIEW_H - i * 2),
                1,
            )
        self.damage_overlay = pygame.Surface((S.VIEW_W, S.VIEW_H))
        self.damage_overlay.fill((155, 24, 24))
        self.poison_overlay = pygame.Surface((S.VIEW_W, S.VIEW_H))
        self.poison_overlay.fill((104, 44, 148))
        self.rage_overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        self.rage_overlay.fill((241, 118, 62))

    def _load_save(self) -> None:
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
            self.best_score = int(data.get("best_score", 0))
            self.best_wave = int(data.get("best_wave", 0))
        except (OSError, ValueError, TypeError):
            self.best_score = 0
            self.best_wave = 0

    def _save_best(self) -> None:
        if self.score <= self.best_score and self.wave <= self.best_wave:
            return
        self.best_score = max(self.best_score, self.score)
        self.best_wave = max(self.best_wave, self.wave)
        try:
            self.save_path.write_text(
                json.dumps(
                    {"best_score": self.best_score, "best_wave": self.best_wave},
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _reset_scene(self) -> None:
        seed = self.rng.randrange(1, 2**31 - 1)
        self.world = World(self.sprites, seed=seed)
        self.player = Player(self.world.spawn_point)
        self.camera = Camera()
        self.camera.center_on(self.player.pos.x, self.player.pos.y)
        self.particles = ParticleSystem()
        self.bullets = []
        self.enemy_bullets = []
        self.darts = []
        self.spears = []
        self.zombies = []
        self.medkits = []
        self.artifacts = []
        self.bombs = []
        self.enemy_bombs = []
        self.witch_potions = []
        self.poison_clouds = []
        self.explosions = []
        self.notifications = []
        self.score = 0
        self.kills = 0
        self.wave = S.START_WAVE - 1
        self.wave_phase = "intermission"
        self.wave_timer = 2.8
        self.wave_total = 0
        self.to_spawn = 0
        self.spawn_timer = 0.0
        self.spawn_interval = 0.85
        self.wave_banner_text = ""
        self.wave_banner_timer = 0.0
        self.wave_rage_timer = 0.0
        self.wave_rage_duration = S.WAVE_RAGE_TIME
        self.wave_rage_active = False
        self.damage_flash = 0.0
        self.rage_flash = 0.0
        self.poison_flash = 0.0
        self.game_over_timer = 0.0
        self.victory_timer = 0.0
        self.start_fire_lock_timer = S.PLAYER_START_FIRE_LOCK
        self.mouse_world = self.player.pos.copy()
        self._reset_mobile_sticks()

    def new_game(self) -> None:
        self._reset_scene()
        self.settings_open = False
        self.state = self.STATE_PLAYING
        if self.mobile_controls:
            self.notify(
                "СИНИЙ ДЖОЙСТИК — ХОДЬБА   •   КРАСНЫЙ — ОГОНЬ   •   КНОПКИ — ПЕРЕЗАРЯДКА, РЫВОК, БОМБА",
                4.0,
                (225, 218, 176),
            )
        else:
            self.notify("WASD — ДВИЖЕНИЕ   •   ЛКМ — ОГОНЬ   •   SPACE — РЫВОК", 4.0, (225, 218, 176))
        self._show_banner("ПРИГОТОВЬСЯ", 1.8)
        self.sounds.play("wave", 0.6)

    def _go_to_menu(self) -> None:
        self._save_best()
        self._reset_scene()
        self.settings_open = False
        self.state = self.STATE_MENU

    def _pause_game(self) -> None:
        if self.state == self.STATE_PLAYING:
            self.paused_from = self.STATE_PLAYING
            self.state = self.STATE_PAUSED
            self.settings_open = False
            self._reset_mobile_sticks()

    def _pause_click(self, pos: pygame.Vector2) -> None:
        if self.pause_resume_button.collidepoint(pos):
            self.state = self.paused_from
        elif self.pause_menu_button.collidepoint(pos):
            self._go_to_menu()
        elif self.pause_settings_button.collidepoint(pos):
            self.settings_open = True

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        diagnostics.stage("running", self.screen)
        try:
            while self.running:
                dt = min(0.05, self.clock.tick(S.FPS) / 1000.0)
                self.elapsed += dt
                self._handle_events()
                self._update_mouse()
                self.update(dt)
                self.render()
                pygame.display.flip()
        finally:
            self._save_best()
            pygame.quit()

    def update(self, dt: float) -> None:
        if self.state == self.STATE_PLAYING:
            self._update_playing(dt)
        elif self.state == self.STATE_PAUSED:
            self.camera.trauma = max(0.0, self.camera.trauma - dt * 2.4)
            self.particles.update(dt)
        elif self.state == self.STATE_GAME_OVER:
            self.game_over_timer += dt
            self.particles.update(dt)
            self.camera.trauma = max(0.0, self.camera.trauma - dt * 2.4)
            self.damage_flash = max(0.0, self.damage_flash - dt)
            for note in self.notifications:
                note["timer"] -= dt * 0.35
        elif self.state == self.STATE_VICTORY:
            self.victory_timer += dt
            self.particles.update(dt)
            self.camera.trauma = max(0.0, self.camera.trauma - dt * 2.4)
            for note in self.notifications:
                note["timer"] -= dt * 0.35
        elif self.state == self.STATE_MENU:
            self.camera.update(
                dt,
                self.player.pos.x + math.sin(self.elapsed * 0.25) * 10,
                self.player.pos.y + math.cos(self.elapsed * 0.2) * 6,
                0,
                0,
            )
            self.particles.update(dt)

    def _update_playing(self, dt: float) -> None:
        self.start_fire_lock_timer = max(0.0, self.start_fire_lock_timer - dt)
        if self.mobile_controls:
            self._update_mobile_sticks()
            move = self.move_stick_vec.copy()
            firing = False
            if self.aim_stick_active and self.aim_stick_vec.length_squared() > 0.0:
                aim_dir = self.aim_stick_vec.normalize()
                aim_world = self.player.pos + aim_dir * 120
                firing = (
                    not self.mobile_fire_requires_target
                    or self._aim_hits_target(self.player.pos, aim_dir)
                )
            elif self.move_stick_active and move.length_squared() > 0.0:
                # Walking with the blue stick turns the hero toward it when
                # the fire stick is idle.  An active fire stick (checked
                # above) always takes priority for facing.
                move_dir = move.normalize()
                aim_world = self.player.pos + move_dir * 120
            else:
                # Keep the current facing when both sticks are idle.
                aim_world = self.player.pos + pygame.Vector2(
                    math.cos(self.player.angle), math.sin(self.player.angle)
                ) * 120
        else:
            keys = pygame.key.get_pressed()
            move = pygame.Vector2(
                (keys[pygame.K_d] or keys[pygame.K_RIGHT])
                - (keys[pygame.K_a] or keys[pygame.K_LEFT]),
                (keys[pygame.K_s] or keys[pygame.K_DOWN])
                - (keys[pygame.K_w] or keys[pygame.K_UP]),
            )
            firing = pygame.mouse.get_pressed(3)[0]
            aim_world = self.mouse_world
        if self.start_fire_lock_timer > 0:
            firing = False
        self.player.update(dt, self, move, aim_world, firing)
        if self.state != self.STATE_PLAYING:
            return

        for bullet in self.bullets:
            bullet.update(dt, self)
        self.bullets = [bullet for bullet in self.bullets if bullet.alive]

        for bullet in self.enemy_bullets:
            bullet.update(dt, self)
        self.enemy_bullets = [bullet for bullet in self.enemy_bullets if bullet.alive]

        for dart in self.darts:
            dart.update(dt, self)
        self.darts = [dart for dart in self.darts if dart.alive]

        for spear in self.spears:
            spear.update(dt, self)
        self.spears = [spear for spear in self.spears if spear.alive]

        for bomb in self.bombs:
            bomb.update(dt, self)
        self.bombs = [bomb for bomb in self.bombs if bomb.alive]

        for enemy_bomb in self.enemy_bombs:
            enemy_bomb.update(dt, self)
        self.enemy_bombs = [enemy_bomb for enemy_bomb in self.enemy_bombs if enemy_bomb.alive]

        for potion in self.witch_potions:
            potion.update(dt, self)
        self.witch_potions = [potion for potion in self.witch_potions if potion.alive]

        for cloud in self.poison_clouds:
            cloud.update(dt, self)
        self.poison_clouds = [cloud for cloud in self.poison_clouds if cloud.alive]
        if self.state != self.STATE_PLAYING:
            return

        for zombie in self.zombies:
            zombie.update(dt, self)
        self.zombies = [zombie for zombie in self.zombies if zombie.alive]

        for medkit in self.medkits:
            medkit.update(dt, self)
        self.medkits = [medkit for medkit in self.medkits if medkit.alive]

        for artifact in self.artifacts:
            artifact.update(dt, self)
        self.artifacts = [artifact for artifact in self.artifacts if artifact.alive]

        for explosion in self.explosions:
            explosion.update(dt)
        self.explosions = [explosion for explosion in self.explosions if explosion.alive]

        self.world.update(dt)
        self.particles.update(dt)
        self.damage_flash = max(0.0, self.damage_flash - dt)
        self.poison_flash = max(0.0, self.poison_flash - dt)
        self.rage_flash = max(0.0, self.rage_flash - dt)
        if self.wave_banner_timer > 0:
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)
        for note in self.notifications:
            note["timer"] -= dt
        self.notifications = [note for note in self.notifications if note["timer"] > 0]

        self._update_waves(dt)
        if self.state == self.STATE_PLAYING:
            self._update_wave_rage(dt)

        aim_delta = self.mouse_world - self.player.pos
        self.camera.update(dt, self.player.pos.x, self.player.pos.y, aim_delta.x, aim_delta.y)

        if self.state == self.STATE_PLAYING and self.player.health <= 30:
            self.damage_flash = max(self.damage_flash, 0.055 + 0.025 * math.sin(self.elapsed * 7.0))

    # ------------------------------------------------------------------
    # Waves
    # ------------------------------------------------------------------
    def _update_waves(self, dt: float) -> None:
        if self.wave_phase == "intermission":
            self.wave_timer -= dt
            if self.wave_timer <= 0:
                self._begin_wave()
            return

        self.spawn_timer -= dt
        max_alive = min(S.ZOMBIE_MAX_ALIVE, 7 + self.wave * 2)
        if self.to_spawn > 0 and self.spawn_timer <= 0 and len(self.zombies) < max_alive:
            self._spawn_zombie()
            self.to_spawn -= 1
            self.spawn_timer = self.spawn_interval

        if self.to_spawn == 0 and not self.zombies:
            self._complete_wave()

    def _update_wave_rage(self, dt: float) -> None:
        """One-minute countdown that ends in a horde-wide rage buff."""
        if self.wave_rage_active or self.wave_rage_timer <= 0.0:
            return
        if self.wave_phase != "spawning":
            return
        self.wave_rage_timer = max(0.0, self.wave_rage_timer - dt)
        if self.wave_rage_timer <= 0.0:
            self._enrage_horde()

    def _enrage_horde(self) -> None:
        self.wave_rage_active = True
        for zombie in self.zombies:
            zombie.enrage()
        self.rage_flash = 0.7
        self._show_banner("ЯРОСТЬ ЗОМБИ", 2.4, (241, 118, 62))
        self.notify("ЗОМБИ В ЯРОСТИ: УРОН ×2.5, СКОРОСТЬ ×1.5", 3.0, (241, 118, 62))
        self.camera.add_shake(4.0)
        self.sounds.play("artifact", 0.9)

    def _begin_wave(self) -> None:
        self.world.regenerate_trees()
        self.wave += 1
        self.wave_total = 4 + self.wave * 3
        self.to_spawn = self.wave_total
        self.spawn_interval = max(0.22, 0.88 - self.wave * 0.045)
        self.spawn_timer = 0.05
        self.wave_phase = "spawning"
        self.wave_rage_active = False
        if self.wave >= S.WAVE_RAGE_START_WAVE:
            self.wave_rage_timer = S.WAVE_RAGE_TIME
            self.notify(
                f"ЯРОСТЬ ЗОМБИ ЧЕРЕЗ {int(S.WAVE_RAGE_TIME)} СЕК",
                3.2,
                (241, 118, 62),
            )
        else:
            self.wave_rage_timer = 0.0
        self._show_banner(f"ВОЛНА {self.wave}", 2.0)
        self.sounds.play("wave", 0.8)
        self.camera.add_shake(2.0)

    def _complete_wave(self) -> None:
        bonus = 20 + self.wave * 10
        self.score += bonus
        self.player.health = min(self.player.max_health, self.player.health + 6)
        if self.wave >= S.WIN_WAVE:
            self._win_game()
            return
        self.wave_phase = "intermission"
        self.wave_timer = 3.4
        self._show_banner(f"ВОЛНА {self.wave} ЗАЧИЩЕНА", 2.1, S.UI_GREEN)
        self.notify(f"БОНУС +{bonus}   •   +6 HP", 2.5, S.UI_GREEN)
        self.sounds.play("pickup", 0.9)
        if self.wave % 2 == 0:
            self._drop_medkit(self.player.pos + pygame.Vector2(self.rng.uniform(-28, 28), self.rng.uniform(-24, 24)))

    def _win_game(self) -> None:
        if self.state != self.STATE_PLAYING:
            return
        self.state = self.STATE_VICTORY
        self.victory_timer = 0.0
        self.camera.add_shake(3.5)
        self.sounds.play("victory", 1.0)
        self._save_best()

    def _choose_zombie_kind(self) -> str:
        roll = self.rng.random()
        giant_chance = 0.0 if self.wave < S.GIANT_START_WAVE else min(
            S.GIANT_CHANCE_MAX,
            S.GIANT_CHANCE_BASE + (self.wave - S.GIANT_START_WAVE) * S.GIANT_CHANCE_PER_WAVE,
        )
        elite_chance = 0.0 if self.wave < 3 else min(0.20, 0.05 + (self.wave - 3) * 0.025)
        darter_chance = 0.0 if self.wave < S.DART_START_WAVE else min(0.24, 0.08 + (self.wave - S.DART_START_WAVE) * 0.02)
        bomber_chance = 0.0 if self.wave < S.BOMBER_START_WAVE else min(0.20, 0.05 + (self.wave - S.BOMBER_START_WAVE) * 0.015)
        witch_chance = 0.0 if self.wave < S.WITCH_START_WAVE else min(0.18, 0.05 + (self.wave - S.WITCH_START_WAVE) * 0.015)
        brute_chance = 0.0 if self.wave < 3 else min(0.24, 0.06 + (self.wave - 3) * 0.03)
        runner_chance = 0.0 if self.wave < 2 else min(0.38, 0.16 + self.wave * 0.025)
        if roll < giant_chance:
            return "giant"
        roll -= giant_chance
        if roll < elite_chance:
            return "elite"
        if roll < elite_chance + darter_chance:
            return "darter"
        if roll < elite_chance + darter_chance + bomber_chance:
            return "bomber"
        if roll < elite_chance + darter_chance + bomber_chance + witch_chance:
            return "witch"
        if roll < elite_chance + darter_chance + bomber_chance + witch_chance + brute_chance:
            return "brute"
        if roll < elite_chance + darter_chance + bomber_chance + witch_chance + brute_chance + runner_chance:
            return "runner"
        return "walker"

    def _spawn_zombie(self) -> None:
        kind = self._choose_zombie_kind()
        radius = S.ZOMBIE_TYPES[kind]["radius"]
        pos = self.player.pos.copy()
        for _attempt in range(60):
            angle = self.rng.uniform(0, math.tau)
            distance = self.rng.uniform(285, 390)
            candidate = self.player.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * distance
            candidate.x = max(24, min(S.WORLD_W - 24, candidate.x))
            candidate.y = max(24, min(S.WORLD_H - 24, candidate.y))
            if self.world.is_clear(candidate, radius, 5):
                pos = candidate
                break
        direction = self.player.pos - pos
        angle_to_player = math.atan2(direction.y, direction.x) if direction.length_squared() else 0.0
        self.zombies.append(
            Zombie(kind, pos, self.wave, angle_to_player, enraged=self.wave_rage_active)
        )

    def _drop_medkit(self, pos: pygame.Vector2) -> None:
        pos = pos.copy()
        pos.x = max(20, min(S.WORLD_W - 20, pos.x))
        pos.y = max(20, min(S.WORLD_H - 20, pos.y))
        # Nudge the pickup out of a trunk/rock if it landed inside one.
        if not self.world.is_clear(pos, 8, 0):
            for angle in range(0, 360, 45):
                offset = pygame.Vector2(math.cos(math.radians(angle)), math.sin(math.radians(angle))) * 24
                candidate = pos + offset
                if self.world.is_clear(candidate, 8, 0):
                    pos = candidate
                    break
        self.medkits.append(Medkit(pos))

    def _drop_artifact(self, pos: pygame.Vector2) -> None:
        kind = self.rng.choice(("rage", "bomb", "shield"))
        pos = pos.copy()
        pos.x = max(20, min(S.WORLD_W - 20, pos.x))
        pos.y = max(20, min(S.WORLD_H - 20, pos.y))
        if not self.world.is_clear(pos, 10, 0):
            for angle in range(0, 360, 45):
                offset = pygame.Vector2(math.cos(math.radians(angle)), math.sin(math.radians(angle))) * 24
                candidate = pos + offset
                if self.world.is_clear(candidate, 10, 0):
                    pos = candidate
                    break
        self.artifacts.append(Artifact(kind, pos))

    # ------------------------------------------------------------------
    # Events / callbacks
    # ------------------------------------------------------------------
    def on_zombie_killed(self, zombie: Zombie) -> None:
        self.kills += 1
        self.score += zombie.score
        self.particles.emit_zombie_chunks(zombie.pos)
        self.world.add_decal(zombie.pos, make_blood_decal())
        self.camera.add_shake(2.2)
        self.sounds.play("zombie_die", 0.55)
        if zombie.kind == "giant":
            drop_chance = 0.5
        elif zombie.kind == "brute":
            drop_chance = 0.24
        elif zombie.kind in ("elite", "witch"):
            drop_chance = 0.20
        else:
            drop_chance = 0.12
        if self.rng.random() < drop_chance:
            self._drop_medkit(zombie.pos)
        if self.wave >= S.ARTIFACT_DROP_START_WAVE and self.rng.random() < S.ARTIFACT_DROP_CHANCE:
            self._drop_artifact(zombie.pos)

    def apply_artifact(self, kind: str) -> None:
        colours = {
            "rage": (241, 118, 62),
            "bomb": (244, 190, 82),
            "shield": (103, 205, 238),
        }
        colour = colours.get(kind, S.WHITE)
        if kind == "rage":
            self.player.rage_timer = S.ARTIFACT_RAGE_TIME
            self.notify("ЯРОСТЬ: УРОН ×2.5, СКОРОСТЬ ×1.5", 2.6, colour)
        elif kind == "bomb":
            self.player.bomb_timer = S.ARTIFACT_BOMB_LIFETIME
            self.notify("БОМБА: ПКМ — БРОСИТЬ (20 СЕК)", 2.6, colour)
        elif kind == "shield":
            self.player.shield_timer = S.ARTIFACT_SHIELD_TIME
            self.notify("ЩИТ: УРОН −70% НА 10 СЕК", 2.6, colour)
        self.score += 15
        self.particles.emit_artifact(self.player.pos, colour)
        self.sounds.play("artifact", 0.9)

    def explode_bomb(self, pos: pygame.Vector2) -> None:
        self.particles.emit_explosion(pos)
        self.explosions.append(Explosion(pos, S.ARTIFACT_BOMB_RADIUS))
        self.camera.add_shake(11.0)
        self.sounds.play("explosion", 1.0)
        radius_sq = S.ARTIFACT_BOMB_RADIUS ** 2
        for zombie in self.zombies:
            if not zombie.alive or zombie.spawn_timer > 0:
                continue
            delta = zombie.pos - pos
            if delta.length_squared() <= radius_sq:
                direction = delta.normalize() if delta.length_squared() > 0.001 else pygame.Vector2(1, 0)
                zombie.take_damage(S.ARTIFACT_BOMB_DAMAGE, direction, self)

    def explode_enemy_bomb(self, pos: pygame.Vector2) -> None:
        self.particles.emit_explosion(pos, 0.62)
        self.explosions.append(Explosion(pos, S.BOMBER_BOMB_RADIUS))
        self.camera.add_shake(7.0)
        self.sounds.play("explosion", 0.8)
        player = self.player
        if not player.alive:
            return
        hit_radius = S.BOMBER_BOMB_RADIUS + player.radius
        if player.pos.distance_squared_to(pos) <= hit_radius ** 2:
            player.take_damage(S.BOMBER_BOMB_DAMAGE, pos, self)

    def giant_hammer_slam(self, pos: pygame.Vector2, damage: int, radius: float) -> None:
        """Resolve the giant's hammer blow at the marked point."""
        self.particles.emit_hammer_impact(pos)
        self.explosions.append(
            Explosion(
                pos,
                radius,
                flash_colour=(206, 164, 100),
                ring_colour=(255, 232, 184),
                inner_colour=(232, 190, 122),
            )
        )
        self.camera.add_shake(8.0)
        self.sounds.play("hammer", 1.0)
        player = self.player
        if not player.alive:
            return
        hit_radius = radius + player.radius
        if player.pos.distance_squared_to(pos) <= hit_radius ** 2:
            player.take_damage(damage, pos, self)

    def break_witch_potion(self, pos: pygame.Vector2) -> None:
        """A witch potion lands: one burst of damage and a lingering fog."""
        self.particles.emit_potion_splash(pos)
        self.sounds.play("potion", 0.9)
        self.camera.add_shake(1.8)
        player = self.player
        if (
            player.alive
            and player.pos.distance_squared_to(pos)
            <= (S.WITCH_POTION_IMPACT_RADIUS + player.radius) ** 2
        ):
            player.take_damage(S.WITCH_POTION_DAMAGE, pos, self)
        self.poison_clouds.append(PoisonCloud(pos))

    def on_tree_destroyed(self, tree) -> None:
        if tree in self.world.trees:
            self.world.trees.remove(tree)
        self.score += 2
        self.camera.add_shake(4.0)
        self.notify("ДЕРЕВО СЛОМАНО  +2", 1.3, (223, 206, 133))

    def on_player_death(self) -> None:
        if self.state != self.STATE_PLAYING:
            return
        self.state = self.STATE_GAME_OVER
        self.game_over_timer = 0.0
        self.damage_flash = 0.55
        self.particles.emit_zombie_chunks(self.player.pos)
        self.world.add_decal(self.player.pos, make_blood_decal())
        self.camera.add_shake(9.0)
        self.sounds.play("game_over", 1.0)
        self._save_best()

    def notify(self, text: str, duration: float = 1.8, colour: tuple[int, int, int] = S.WHITE) -> None:
        self.notifications.append({"text": text, "timer": duration, "max": duration, "colour": colour})
        self.notifications = self.notifications[-4:]

    def _show_banner(self, text: str, duration: float, colour: tuple[int, int, int] = (234, 197, 105)) -> None:
        self.wave_banner_text = text
        self.wave_banner_timer = duration
        self.wave_banner_duration = duration
        self.wave_banner_colour = colour

    def _toggle_sound(self) -> None:
        enabled = self.sounds.toggle()
        self.notify("ЗВУК ВКЛЮЧЁН" if enabled else "ЗВУК ВЫКЛЮЧЕН", 1.0, S.UI_MUTED)

    def _toggle_mobile_fire_requires_target(self) -> None:
        self.mobile_fire_requires_target = not self.mobile_fire_requires_target
        if self.mobile_fire_requires_target:
            self.notify("ЭКОНОМНАЯ СТРЕЛЬБА ВКЛЮЧЕНА", 1.6, (238, 144, 104))
        else:
            self.notify("ЭКОНОМНАЯ СТРЕЛЬБА ВЫКЛЮЧЕНА", 1.6, S.UI_MUTED)

    def _settings_click(self, pos: pygame.Vector2) -> None:
        """Handle clicks inside the settings overlay."""
        if self.settings_close_button.collidepoint(pos):
            self.settings_open = False
        elif self.settings_mobile_rect.collidepoint(pos):
            self._toggle_mobile_controls()
        elif self.settings_sound_rect.collidepoint(pos):
            self._toggle_sound()
        elif self.mobile_controls and self.settings_target_rect.collidepoint(pos):
            self._toggle_mobile_fire_requires_target()
        elif not self.settings_panel.collidepoint(pos):
            # Tapping the dimmed backdrop closes the panel, like a modal.
            self.settings_open = False

    def _sync_settings_rows(self) -> None:
        """Keep the sound row packed under the visible rows.

        The modal itself has a fixed size; the "Экономная стрельба" slot
        sits just below mobile controls and pushes sound one row down only
        while it is visible.
        """
        self.settings_sound_rect.y = 225 if self.mobile_controls else 154

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.WINDOWFOCUSLOST and self.state == self.STATE_PLAYING:
                self._pause_game()
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == self.STATE_MENU:
                    click_pos = self._view_pos(event.pos)
                    if self.settings_open:
                        self._settings_click(click_pos)
                    elif self.settings_button.collidepoint(click_pos):
                        self.settings_open = True
                    elif self.menu_button.collidepoint(click_pos):
                        self.new_game()
                elif self.state == self.STATE_PLAYING:
                    click_pos = self._view_pos(event.pos)
                    if self.mobile_controls and self.pause_button.collidepoint(click_pos):
                        self._pause_game()
                    elif self.mobile_controls:
                        self._mobile_pointer_down(click_pos)
                elif self.state == self.STATE_PAUSED:
                    click_pos = self._view_pos(event.pos)
                    if self.settings_open:
                        self._settings_click(click_pos)
                    else:
                        self._pause_click(click_pos)
                elif self.state == self.STATE_GAME_OVER:
                    click_pos = self._view_pos(event.pos)
                    if self.game_over_retry_button.collidepoint(click_pos):
                        self.new_game()
                    elif self.game_over_menu_button.collidepoint(click_pos):
                        self._go_to_menu()
                elif self.state == self.STATE_VICTORY:
                    click_pos = self._view_pos(event.pos)
                    if self.victory_button.collidepoint(click_pos):
                        self._go_to_menu()
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._mobile_pointer_up(-1)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if self.state == self.STATE_PLAYING and not self.mobile_controls:
                    self.player.throw_bomb(self)
            elif event.type == pygame.FINGERDOWN:
                pos = self._finger_pos(event)
                if self.state == self.STATE_MENU:
                    if self.settings_open:
                        self._settings_click(pos)
                    elif self.settings_button.collidepoint(pos):
                        self.settings_open = True
                    elif self.menu_button.collidepoint(pos):
                        self.new_game()
                elif self.state == self.STATE_PLAYING:
                    if self.mobile_controls and self.pause_button.collidepoint(pos):
                        self._pause_game()
                    elif self.mobile_controls:
                        self._mobile_pointer_down(pos, event.finger_id)
                elif self.state == self.STATE_PAUSED:
                    if self.settings_open:
                        self._settings_click(pos)
                    else:
                        self._pause_click(pos)
                elif self.state == self.STATE_GAME_OVER:
                    if self.game_over_retry_button.collidepoint(pos):
                        self.new_game()
                    elif self.game_over_menu_button.collidepoint(pos):
                        self._go_to_menu()
                elif self.state == self.STATE_VICTORY:
                    if self.victory_button.collidepoint(pos):
                        self._go_to_menu()
            elif event.type == pygame.FINGERMOTION:
                if self.state == self.STATE_PLAYING and self.mobile_controls:
                    self._mobile_pointer_move(self._finger_pos(event), event.finger_id)
            elif event.type == pygame.FINGERUP:
                self._mobile_pointer_up(event.finger_id)

    @staticmethod
    def _is_back_key(key: int) -> bool:
        """Esc on desktop, the hardware back button on Android."""
        return key == pygame.K_ESCAPE or key == getattr(pygame, "K_AC_BACK", -1)

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_m:
            self._toggle_sound()
            return

        if self.state == self.STATE_MENU:
            if self.settings_open:
                if self._is_back_key(key) or key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self.settings_open = False
                return
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.new_game()
            elif self._is_back_key(key):
                self.running = False
        elif self.state == self.STATE_PLAYING:
            if key == pygame.K_p or self._is_back_key(key):
                self._pause_game()
            elif self.mobile_controls:
                # Keyboard combat controls are off while the on-screen
                # joysticks are enabled.
                return
            elif key == pygame.K_r:
                self.player.start_reload(self)
            elif key == pygame.K_SPACE:
                keys = pygame.key.get_pressed()
                move = pygame.Vector2(
                    (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]),
                    (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP]),
                )
                self.player.start_dash(self, move)
        elif self.state == self.STATE_PAUSED:
            if self.settings_open:
                if self._is_back_key(key) or key in (
                    pygame.K_p,
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self.settings_open = False
                return
            if key == pygame.K_p or self._is_back_key(key):
                self.state = self.paused_from
            elif key == pygame.K_q:
                self._go_to_menu()
        elif self.state == self.STATE_GAME_OVER:
            if self.game_over_timer > 0.7 and key in (
                pygame.K_r,
                pygame.K_RETURN,
                pygame.K_KP_ENTER,
                pygame.K_SPACE,
            ):
                self.new_game()
            elif self._is_back_key(key):
                self._go_to_menu()
        elif self.state == self.STATE_VICTORY:
            if self._is_back_key(key) or key in (
                pygame.K_RETURN,
                pygame.K_KP_ENTER,
                pygame.K_SPACE,
            ):
                self._go_to_menu()

    def _update_mouse(self) -> None:
        self.mouse_screen.update(self._view_pos(pygame.mouse.get_pos()))
        self.mouse_screen.x = max(0, min(S.VIEW_W - 1, self.mouse_screen.x))
        self.mouse_screen.y = max(0, min(S.VIEW_H - 1, self.mouse_screen.y))
        self.mouse_world = self.camera.screen_to_world(self.mouse_screen.x, self.mouse_screen.y)

    # ------------------------------------------------------------------
    # On-screen (mobile) controls
    # ------------------------------------------------------------------
    def _view_pos(self, window_pos: tuple[int, int]) -> pygame.Vector2:
        """Convert display pixels to the 640x360 game view, honouring bars."""
        rect = self.display_rect
        return pygame.Vector2(
            (window_pos[0] - rect.x) * S.VIEW_W / max(1, rect.width),
            (window_pos[1] - rect.y) * S.VIEW_H / max(1, rect.height),
        )

    def _finger_pos(self, event: pygame.event.Event) -> pygame.Vector2:
        """Normalised touch coordinates -> 640x360 game view coordinates."""
        width, height = self.screen.get_size()
        return self._view_pos((event.x * width, event.y * height))

    def _reset_mobile_sticks(self) -> None:
        self.move_stick_active = False
        self.aim_stick_active = False
        self.move_stick_owner = None
        self.aim_stick_owner = None
        self.move_stick_offset.update(0, 0)
        self.aim_stick_offset.update(0, 0)
        self.move_stick_vec.update(0, 0)
        self.aim_stick_vec.update(0, 0)

    def _set_stick(self, which: str, pos: pygame.Vector2) -> None:
        centre = self.left_stick_centre if which == "move" else self.right_stick_centre
        offset = pos - centre
        if offset.length() > S.MOBILE_STICK_RADIUS:
            offset.scale_to_length(S.MOBILE_STICK_RADIUS)
        if offset.length() < S.MOBILE_STICK_DEADZONE:
            vec = pygame.Vector2()
        else:
            vec = offset / S.MOBILE_STICK_RADIUS
        if which == "move":
            self.move_stick_offset = offset
            self.move_stick_vec = vec
        else:
            self.aim_stick_offset = offset
            self.aim_stick_vec = vec

    def _aim_hits_target(self, origin: pygame.Vector2, direction: pygame.Vector2) -> bool:
        """True while the weapon reticle points at a live zombie or a tree."""
        tolerance = S.MOBILE_AIM_TARGET_TOLERANCE
        for zombie in self.zombies:
            if not zombie.alive or zombie.spawn_timer > 0:
                continue
            if self._ray_hits_circle(
                origin, direction, zombie.pos, zombie.radius + tolerance
            ):
                return True
        tree_range_sq = S.ECONOMY_TREE_MAX_DISTANCE * S.ECONOMY_TREE_MAX_DISTANCE
        for tree in self.world.trees:
            if tree.health <= 0:
                continue
            if tree.pos.distance_squared_to(origin) > tree_range_sq:
                continue
            if self._ray_hits_circle(
                origin, direction, tree.pos, S.TREE_HIT_RADIUS + tolerance
            ):
                return True
            canopy = tree.pos + pygame.Vector2(0, -50)
            if self._ray_hits_circle(origin, direction, canopy, 24 + tolerance):
                return True
        return False

    @staticmethod
    def _ray_hits_circle(
        origin: pygame.Vector2,
        direction: pygame.Vector2,
        centre: pygame.Vector2,
        radius: float,
    ) -> bool:
        offset = centre - origin
        offset_sq = offset.length_squared()
        if offset_sq <= radius * radius:
            return True
        along = offset.dot(direction)
        if along <= 0.0:
            return False
        perpendicular_sq = offset_sq - along * along
        return perpendicular_sq <= radius * radius

    def _update_mobile_sticks(self) -> None:
        # Touch sticks are driven by FINGERMOTION events, the mouse one is
        # polled from the current cursor position.
        if self.move_stick_active and self.move_stick_owner == -1:
            self._set_stick("move", self.mouse_screen)
        if self.aim_stick_active and self.aim_stick_owner == -1:
            self._set_stick("aim", self.mouse_screen)

    def _toggle_mobile_controls(self) -> None:
        self.mobile_controls = not self.mobile_controls
        self._reset_mobile_sticks()
        self._sync_settings_rows()
        pygame.mouse.set_visible(self.mobile_controls)
        if self.mobile_controls:
            self.notify("МОБИЛЬНОЕ УПРАВЛЕНИЕ ВКЛЮЧЕНО", 1.8, (120, 184, 238))
        else:
            self.notify("МОБИЛЬНОЕ УПРАВЛЕНИЕ ВЫКЛЮЧЕНО", 1.8, S.UI_MUTED)

    def _mobile_pointer_down(self, pos: pygame.Vector2, owner: int = -1) -> None:
        if pos.distance_to(self.left_stick_centre) <= S.MOBILE_STICK_RADIUS * 1.3:
            self.move_stick_active = True
            self.move_stick_owner = owner
            self._set_stick("move", pos)
        elif pos.distance_to(self.right_stick_centre) <= S.MOBILE_STICK_RADIUS * 1.3:
            self.aim_stick_active = True
            self.aim_stick_owner = owner
            self._set_stick("aim", pos)
        elif self.mobile_reload_rect.collidepoint(pos):
            self._mobile_reload()
        elif pos.distance_to(self.mobile_dash_centre) <= S.MOBILE_BUTTON_RADIUS * 1.15:
            self._mobile_dash()
        elif pos.distance_to(self.mobile_bomb_centre) <= S.MOBILE_BUTTON_RADIUS * 1.15:
            self._mobile_bomb()

    def _mobile_pointer_move(self, pos: pygame.Vector2, owner: int) -> None:
        if self.move_stick_active and self.move_stick_owner == owner:
            self._set_stick("move", pos)
        elif self.aim_stick_active and self.aim_stick_owner == owner:
            self._set_stick("aim", pos)

    def _mobile_pointer_up(self, owner: int = -1) -> None:
        if self.move_stick_owner == owner:
            self.move_stick_active = False
            self.move_stick_owner = None
            self.move_stick_offset.update(0, 0)
            self.move_stick_vec.update(0, 0)
        if self.aim_stick_owner == owner:
            self.aim_stick_active = False
            self.aim_stick_owner = None
            self.aim_stick_offset.update(0, 0)
            self.aim_stick_vec.update(0, 0)

    def _mobile_reload(self) -> None:
        if self.state == self.STATE_PLAYING:
            self.player.start_reload(self)

    def _mobile_dash(self) -> None:
        if self.state == self.STATE_PLAYING:
            self.player.start_dash(self, self.move_stick_vec.copy())

    def _mobile_bomb(self) -> None:
        if self.state == self.STATE_PLAYING:
            self.player.throw_bomb(self)

    # ------------------------------------------------------------------
    # Render
    # ------------------------------------------------------------------
    def render(self) -> None:
        self.canvas.fill((33, 60, 38))
        if self.state == self.STATE_MENU:
            self._draw_scene()
            self._draw_menu()
            if self.settings_open:
                self._draw_settings()
                # Keep the custom crosshair above the modal backdrop so the
                # pointer never disappears while the settings panel is open.
                self._draw_crosshair()
        else:
            self._draw_scene()
            if self.state == self.STATE_PLAYING:
                if self.mobile_controls:
                    self._draw_aim_line()
                self._draw_hud()
                self._draw_offscreen_enemies()
                self._draw_notifications()
                if self.mobile_controls:
                    self._draw_mobile_controls()
            elif self.state == self.STATE_PAUSED:
                self._draw_pause()
                if self.settings_open:
                    self._draw_settings()
                    self._draw_crosshair()
            elif self.state == self.STATE_GAME_OVER:
                self._draw_game_over()
            elif self.state == self.STATE_VICTORY:
                self._draw_victory()

        self.canvas.blit(self.vignette, (0, 0))
        if self.poison_flash > 0.001:
            poison_alpha = 64 + 8 * max(0, self.player.poison_level - 1)
            self.poison_overlay.set_alpha(int(min(1.0, self.poison_flash / 0.4) * poison_alpha))
            self.canvas.blit(self.poison_overlay, (0, 0))
        if self.damage_flash > 0.001:
            self.damage_overlay.set_alpha(int(min(1.0, self.damage_flash / 0.5) * 105))
            self.canvas.blit(self.damage_overlay, (0, 0))
        if self.rage_flash > 0.001:
            self.rage_overlay.set_alpha(int(min(1.0, self.rage_flash / 0.7) * 72))
            self.canvas.blit(self.rage_overlay, (0, 0))
        if (
            self.state in (self.STATE_PLAYING, self.STATE_PAUSED, self.STATE_GAME_OVER, self.STATE_VICTORY)
            and not self.mobile_controls
            and not (self.state == self.STATE_PAUSED and self.settings_open)
        ):
            self._draw_crosshair()
        if self.display_rect.size != self.screen.get_size():
            self.screen.fill((0, 0, 0))
        pygame.transform.scale(self.canvas, self.display_rect.size, self.screen.subsurface(self.display_rect))

    def _draw_scene(self) -> None:
        self.world.draw_ground(self.canvas, self.camera)
        self.world.draw_decals(self.canvas, self.camera)
        # Fog hugs the ground, so actors stay readable while standing in it.
        for cloud in self.poison_clouds:
            cloud.draw(self.canvas, self.camera)
        self._draw_giant_warnings()

        drawables: list = [*self.world.trees, *self.world.rocks, self.player, *self.zombies, *self.medkits, *self.artifacts]
        drawables.sort(key=lambda item: item.sort_y)
        for item in drawables:
            if isinstance(item, Player):
                item.draw(self.canvas, self.camera, self.sprites)
            elif isinstance(item, Zombie):
                item.draw(self.canvas, self.camera, self.sprites)
            elif isinstance(item, Medkit):
                item.draw(self.canvas, self.camera, self.sprites)
            elif isinstance(item, Artifact):
                item.draw(self.canvas, self.camera, self.sprites)
            else:
                item.draw(self.canvas, self.camera)

        for bullet in self.bullets:
            bullet.draw(self.canvas, self.camera)
        for bullet in self.enemy_bullets:
            bullet.draw(self.canvas, self.camera)
        for dart in self.darts:
            dart.draw(self.canvas, self.camera)
        for spear in self.spears:
            spear.draw(self.canvas, self.camera)
        for bomb in self.bombs:
            bomb.draw(self.canvas, self.camera)
        for enemy_bomb in self.enemy_bombs:
            enemy_bomb.draw(self.canvas, self.camera)
        for potion in self.witch_potions:
            potion.draw(self.canvas, self.camera)
        self.particles.draw(self.canvas, self.camera)
        for explosion in self.explosions:
            explosion.draw(self.canvas, self.camera)

    # ------------------------------------------------------------------
    # HUD helpers
    # ------------------------------------------------------------------
    def _text(
        self,
        text: str,
        font: pygame.font.Font,
        colour: tuple[int, int, int],
        pos: tuple[float, float],
        anchor: str = "topleft",
        shadow: bool = True,
        shadow_colour: tuple[int, int, int] = (20, 24, 20),
        alpha: int = 255,
    ) -> pygame.Rect:
        main = font.render(text, False, colour)
        rect = main.get_rect()
        setattr(rect, anchor, (int(pos[0]), int(pos[1])))
        if shadow:
            back = font.render(text, False, shadow_colour)
            self.canvas.blit(back, (rect.x + 1, rect.y + 2))
        if alpha < 255:
            main.set_alpha(alpha)
        self.canvas.blit(main, rect)
        return rect

    def _draw_panel(
        self,
        rect: pygame.Rect,
        fill: tuple[int, int, int] = (17, 25, 21),
        border: tuple[int, int, int] = (73, 88, 69),
        alpha: int = 255,
    ) -> None:
        if alpha < 255:
            panel = pygame.Surface(rect.size, pygame.SRCALPHA)
            panel.fill((*fill, alpha))
            pygame.draw.rect(panel, (*border, min(255, alpha + 35)), panel.get_rect(), 1)
            self.canvas.blit(panel, rect.topleft)
        else:
            pygame.draw.rect(self.canvas, fill, rect)
            pygame.draw.rect(self.canvas, border, rect, 1)
            self.canvas.fill(border, (rect.x + 3, rect.y, 5, 1))
            self.canvas.fill(border, (rect.right - 8, rect.y, 5, 1))

    def _draw_heart(self, x: int, y: int, colour: tuple[int, int, int]) -> None:
        pixels = (
            (1, 0), (2, 0), (5, 0), (6, 0),
            (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1), (7, 1),
            (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2), (6, 2), (7, 2),
            (1, 3), (2, 3), (3, 3), (4, 3), (5, 3), (6, 3),
            (2, 4), (3, 4), (4, 4), (5, 4),
            (3, 5), (4, 5),
        )
        for px, py in pixels:
            self.canvas.fill(colour, (x + px, y + py, 1, 1))

    def _draw_status_effects(self) -> None:
        player = self.player
        entries: list[tuple[str, float, tuple[int, int, int]]] = []
        if player.rage_timer > 0:
            entries.append(("ЯРОСТЬ", player.rage_timer, (241, 118, 62)))
        if player.shield_timer > 0:
            entries.append(("ЩИТ", player.shield_timer, (103, 205, 238)))
        if player.poison_timer > 0:
            entries.append((f"ЯД {player.poison_level} УР.", player.poison_timer, (186, 125, 222)))
        if player.bomb_timer > 0:
            label = "БОМБА — КНОПКА" if self.mobile_controls else "БОМБА — ПКМ"
            entries.append((label, player.bomb_timer, (244, 190, 82)))
        y = 57
        for label, timer, colour in entries:
            self.canvas.fill(colour, (13, y + 2, 4, 4))
            self._text(f"{label}  {max(0.0, timer):4.1f}с", self.fonts.tiny, colour, (22, y))
            y += 13

    def _draw_pause_hud_button(self) -> None:
        """Small pause button next to the wave/enemy counter in the HUD."""
        rect = self.pause_button
        hover = rect.collidepoint(self.mouse_screen)
        fill = (36, 48, 38) if hover else (20, 28, 23)
        border = (124, 146, 112) if hover else (76, 92, 72)
        self._draw_panel(rect, fill=fill, border=border, alpha=240)
        colour = (226, 234, 206) if hover else (196, 206, 178)
        top = rect.centery - 5
        pygame.draw.rect(self.canvas, colour, (rect.centerx - 5, top, 3, 10))
        pygame.draw.rect(self.canvas, colour, (rect.centerx + 2, top, 3, 10))

    def _draw_rage_timer(self) -> None:
        """Show the horde rage countdown in the top-right corner."""
        panel = pygame.Rect(S.VIEW_W - 146, 52, 132, 28)
        active = self.wave_rage_active
        fill = (34, 19, 15) if active else (21, 20, 17)
        border = (168, 86, 60) if active else (94, 77, 62)
        self._draw_panel(panel, fill=fill, border=border, alpha=238)
        self._text("ЯРОСТЬ ЗОМБИ", self.fonts.tiny, S.UI_MUTED, (panel.x + 8, panel.y + 4))
        if active:
            pulse = (247, 133, 76) if int(self.elapsed * 4) % 2 == 0 else (255, 196, 120)
            self._text("АКТИВНА", self.fonts.small, pulse, (panel.right - 8, panel.y + 3), "topright")
        else:
            remaining = max(0, int(math.ceil(self.wave_rage_timer)))
            self._text(
                f"{remaining // 60}:{remaining % 60:02d}",
                self.fonts.medium,
                (238, 152, 92),
                (panel.right - 8, panel.y + 1),
                "topright",
            )
        bar = pygame.Rect(panel.x + 8, panel.bottom - 7, panel.width - 16, 3)
        pygame.draw.rect(self.canvas, (52, 38, 33), bar)
        ratio = 1.0 if active else max(0.0, min(1.0, self.wave_rage_timer / max(0.001, self.wave_rage_duration)))
        colour = (241, 118, 62) if active else (200, 108, 74)
        pygame.draw.rect(self.canvas, colour, (bar.x, bar.y, int(bar.width * ratio), bar.height))

    def _draw_hud(self) -> None:
        player = self.player

        # Health panel -------------------------------------------------
        panel = pygame.Rect(10, 10, 200, 40)
        self._draw_panel(panel)
        self._text("ЗДОРОВЬЕ", self.fonts.tiny, S.UI_MUTED, (18, 14))
        health_colour = S.UI_GREEN
        if player.poison_timer > 0:
            health_colour = (183, 112, 221) if int(self.elapsed * 6) % 2 == 0 else (139, 86, 177)
        elif player.health <= 30:
            health_colour = (226, 76, 70) if int(self.elapsed * 5) % 2 == 0 else (245, 157, 91)
        elif player.health <= 60:
            health_colour = (221, 191, 83)
        self._draw_heart(18, 25, (205, 72, 69) if player.health > 0 else (87, 58, 57))
        bar = pygame.Rect(33, 26, 132, 9)
        pygame.draw.rect(self.canvas, (31, 34, 32), bar.inflate(2, 2))
        pygame.draw.rect(self.canvas, (66, 43, 43), bar)
        fill_w = int(bar.width * player.health / player.max_health)
        if fill_w > 0:
            pygame.draw.rect(self.canvas, health_colour, (bar.x, bar.y, fill_w, bar.height))
            self.canvas.fill((*tuple(min(255, c + 36) for c in health_colour),), (bar.x, bar.y, fill_w, 2))
        for i in range(1, 5):
            self.canvas.fill((48, 39, 37), (bar.x + i * bar.width // 5, bar.y, 1, bar.height))
        self._text(f"{player.health}", self.fonts.small, S.WHITE, (171, 22))

        self._draw_status_effects()

        # Wave / enemies ----------------------------------------------
        if self.wave_phase == "intermission":
            if self.wave < S.START_WAVE:
                title = "ПОДГОТОВЬСЯ"
                sub = f"ПЕРВАЯ ВОЛНА: {max(0.0, self.wave_timer):.1f}"
            else:
                remaining = self.to_spawn + len(self.zombies)
                title = f"ВОЛНА {self.wave}"
                sub = f"СЛЕДУЮЩАЯ: {max(0.0, self.wave_timer):.1f}"
                if remaining:
                    sub += f"   ВРАГОВ: {remaining}"
        else:
            title = f"ВОЛНА {self.wave}"
            sub = f"ВРАГОВ: {self.to_spawn + len(self.zombies)}"
        self._text(title, self.fonts.medium, (229, 221, 193), (S.VIEW_W / 2, 8), "midtop")
        self._text(sub, self.fonts.tiny, (193, 194, 161), (S.VIEW_W / 2, 27), "midtop")
        if self.mobile_controls:
            self._draw_pause_hud_button()

        # Score --------------------------------------------------------
        self._text("СЧЁТ", self.fonts.tiny, S.UI_MUTED, (S.VIEW_W - 14, 11), "topright")
        self._text(f"{self.score:06d}", self.fonts.large, (238, 225, 181), (S.VIEW_W - 14, 21), "topright")
        if self.wave >= S.WAVE_RAGE_START_WAVE and self.wave_phase == "spawning":
            self._draw_rage_timer()

        # Ammo ---------------------------------------------------------
        if self.mobile_controls:
            # Keep the bottom-right corner free for the fire joystick.
            ammo_panel = pygame.Rect(S.VIEW_W // 2 - 66, S.VIEW_H - 52, 132, 38)
        else:
            ammo_panel = pygame.Rect(S.VIEW_W - 146, S.VIEW_H - 52, 132, 38)
        self._draw_panel(ammo_panel)
        self._text("ПАТРОНЫ", self.fonts.tiny, S.UI_MUTED, (ammo_panel.x + 9, ammo_panel.y + 6))
        ammo_colour = (244, 208, 103)
        if player.ammo <= 3:
            ammo_colour = (229, 91, 79) if int(self.elapsed * 8) % 2 == 0 else (245, 208, 103)
        self._text(f"{player.ammo:02d}", self.fonts.large, ammo_colour, (ammo_panel.x + 8, ammo_panel.y + 17))
        self._text(f"/ {player.magazine}", self.fonts.small, S.UI_MUTED, (ammo_panel.x + 49, ammo_panel.y + 25))
        if player.reloading:
            self._text("ПЕРЕЗАРЯДКА", self.fonts.tiny, (231, 196, 105), (ammo_panel.right - 8, ammo_panel.y + 6), "topright")
            bar = pygame.Rect(ammo_panel.x + 8, ammo_panel.bottom - 7, ammo_panel.width - 16, 3)
            pygame.draw.rect(self.canvas, (52, 53, 45), bar)
            pygame.draw.rect(self.canvas, (229, 191, 95), (bar.x, bar.y, int(bar.width * player.reload_progress), bar.height))
        else:
            ticks = 6
            for i in range(ticks):
                lit = i < max(1, round(player.ammo / player.magazine * ticks))
                self.canvas.fill(
                    ammo_colour if lit else (64, 66, 57),
                    (ammo_panel.right - 10 - i * 7, ammo_panel.y + 23, 4, 5),
                )

        # Dash ---------------------------------------------------------
        # With the on-screen controls the dash cooldown is shown right on the
        # dash button instead, and the keyboard hint is pointless.
        if not self.mobile_controls:
            dash_ready = player.dash_cooldown <= 0 and player.dash_timer <= 0
            dash_colour = (150, 209, 126) if dash_ready else (122, 129, 108)
            self._text("РЫВОК", self.fonts.tiny, dash_colour, (16, S.VIEW_H - 29))
            dash_bar = pygame.Rect(16, S.VIEW_H - 16, 76, 4)
            pygame.draw.rect(self.canvas, (35, 41, 35), dash_bar.inflate(2, 2))
            ratio = 1.0 if dash_ready else 1.0 - player.dash_cooldown / S.PLAYER_DASH_COOLDOWN
            if player.dash_timer > 0:
                ratio = 1.0
            pygame.draw.rect(self.canvas, dash_colour, (dash_bar.x, dash_bar.y, int(dash_bar.width * max(0.0, min(1.0, ratio))), dash_bar.height))
            self._text("SPACE", self.fonts.tiny, (127, 139, 116), (100, S.VIEW_H - 24))

        # Banner -------------------------------------------------------
        if self.wave_banner_timer > 0:
            t = self.wave_banner_timer
            total = self.wave_banner_duration
            fade_in = min(1.0, (total - t) / 0.18 + 0.1)
            fade_out = min(1.0, t / 0.4)
            alpha = int(255 * max(0.0, min(fade_in, fade_out)))
            self._text(
                self.wave_banner_text,
                self.fonts.large,
                getattr(self, "wave_banner_colour", (234, 197, 105)),
                (S.VIEW_W / 2, 63),
                "midtop",
                shadow=True,
                alpha=alpha,
            )

    def _draw_notifications(self) -> None:
        y = 101
        for note in self.notifications:
            ratio = note["timer"] / note["max"]
            alpha = 255 if ratio > 0.2 else int(255 * ratio / 0.2)
            text = note["text"]
            font = self.fonts.small
            width = font.size(text)[0] + 16
            rect = pygame.Rect(int(S.VIEW_W / 2 - width / 2), y, width, 17)
            panel = pygame.Surface(rect.size, pygame.SRCALPHA)
            panel.fill((15, 22, 18, int(190 * alpha / 255)))
            pygame.draw.rect(panel, (65, 80, 61, int(210 * alpha / 255)), panel.get_rect(), 1)
            self.canvas.blit(panel, rect.topleft)
            self._text(text, font, note["colour"], (S.VIEW_W / 2, y + 3), "midtop", alpha=alpha)
            y += 20

    def _draw_giant_warnings(self) -> None:
        """Paint the hammer's exact impact circle while the giant winds up."""
        for zombie in self.zombies:
            if (
                zombie.kind != "giant"
                or zombie.hammer_timer <= 0.0
                or zombie.hammer_target is None
            ):
                continue
            sx, sy = self.camera.world_to_screen(
                zombie.hammer_target.x, zombie.hammer_target.y
            )
            radius = S.GIANT_HAMMER_RADIUS
            if not self.camera.visible(sx, sy, radius + 12):
                continue
            progress = 1.0 - max(0.0, zombie.hammer_timer) / max(
                0.001, S.GIANT_HAMMER_WINDUP
            )
            size = int(radius * 2 + 8)
            layer = pygame.Surface((size, size), pygame.SRCALPHA)
            centre = size // 2
            r = int(radius)
            # Outer ring marks the full damage zone; the brighter inner disc
            # fills as the hammer falls, like the bomb blast.
            pygame.draw.circle(layer, (190, 52, 42, 46), (centre, centre), r)
            pygame.draw.circle(
                layer, (255, 144, 62, 94), (centre, centre), int(r * max(0.15, progress))
            )
            pygame.draw.circle(layer, (255, 198, 122, 238), (centre, centre), r, 2)
            pygame.draw.circle(
                layer, (255, 236, 188, 185), (centre, centre), max(2, int(r * 0.55)), 1
            )
            pygame.draw.line(
                layer, (255, 230, 186, 215), (centre - 5, centre), (centre + 5, centre), 1
            )
            pygame.draw.line(
                layer, (255, 230, 186, 215), (centre, centre - 5), (centre, centre + 5), 1
            )
            self.canvas.blit(layer, (int(sx) - centre, int(sy) - centre))

    def _draw_offscreen_enemies(self) -> None:
        centre = self.camera.world_to_screen(self.player.pos.x, self.player.pos.y)
        margin = 13
        for zombie in self.zombies:
            if zombie.spawn_timer > 0:
                continue
            sx, sy = self.camera.world_to_screen(zombie.pos.x, zombie.pos.y)
            if 0 <= sx <= S.VIEW_W and 0 <= sy <= S.VIEW_H:
                continue
            direction = zombie.pos - self.player.pos
            if direction.length_squared() < 0.1:
                continue
            direction = direction.normalize()
            # Find where the ray exits the safe rectangle.
            scale = min(
                (S.VIEW_W - margin * 2) / max(0.001, abs(direction.x) * 2),
                (S.VIEW_H - margin * 2) / max(0.001, abs(direction.y) * 2),
            )
            point = pygame.Vector2(centre) + direction * scale
            point.x = max(margin, min(S.VIEW_W - margin, point.x))
            point.y = max(margin, min(S.VIEW_H - margin, point.y))
            perp = pygame.Vector2(-direction.y, direction.x)
            tip = point + direction * 7
            base = point - direction * 3
            poly = [
                (int(tip.x), int(tip.y)),
                (int(base.x + perp.x * 4), int(base.y + perp.y * 4)),
                (int(base.x - perp.x * 4), int(base.y - perp.y * 4)),
            ]
            pygame.draw.polygon(self.canvas, (39, 28, 25), poly)
            inner = [
                (int(tip.x), int(tip.y)),
                (int(base.x + perp.x * 2.5), int(base.y + perp.y * 2.5)),
                (int(base.x - perp.x * 2.5), int(base.y - perp.y * 2.5)),
            ]
            pulse = (197, 61, 58) if int(self.elapsed * 4) % 2 == 0 else (243, 117, 93)
            pygame.draw.polygon(self.canvas, pulse, inner)

    def _draw_crosshair(self) -> None:
        x = int(self.mouse_screen.x - 8)
        y = int(self.mouse_screen.y - 8)
        self.canvas.blit(self.sprites.crosshair, (x, y))

    # ------------------------------------------------------------------
    # On-screen controls drawing
    # ------------------------------------------------------------------
    def _draw_settings_button(self) -> None:
        """Square settings button in the top-left corner of the main menu."""
        rect = self.settings_button
        hover = rect.collidepoint(self.mouse_screen)
        if self.settings_open:
            fill, border = (34, 51, 39), (185, 205, 158)
        elif hover:
            fill, border = (31, 46, 35), (157, 181, 140)
        else:
            fill, border = (17, 26, 21), (80, 99, 78)
        self._draw_panel(rect, fill=fill, border=border, alpha=246)
        cx, cy = rect.center
        tooth = (198, 214, 173) if (hover or self.settings_open) else (146, 166, 134)
        # Pixel-art gear: eight teeth around a small ring and dark hub.
        for dx, dy in (
            (0, -9), (0, 9), (-9, 0), (9, 0),
            (-6, -6), (6, -6), (-6, 6), (6, 6),
        ):
            self.canvas.fill(tooth, (cx + dx - 1, cy + dy - 1, 3, 3))
        pygame.draw.circle(self.canvas, (39, 55, 41), (cx, cy), 8)
        pygame.draw.circle(self.canvas, tooth, (cx, cy), 7)
        pygame.draw.circle(self.canvas, (22, 32, 25), (cx, cy), 3)

    def _draw_aim_line(self) -> None:
        """Faint dashed laser sight shown only with the on-screen controls."""
        player = self.player
        if not player.alive:
            return
        if self.aim_stick_active and self.aim_stick_vec.length_squared() > 0.0:
            direction = self.aim_stick_vec.normalize()
        else:
            direction = pygame.Vector2(math.cos(player.angle), math.sin(player.angle))
        sx, sy = self.camera.world_to_screen(player.pos.x, player.pos.y)
        start = pygame.Vector2(sx, sy)
        margin = 12.0
        limits: list[float] = []
        if direction.x > 0.001:
            limits.append((S.VIEW_W - margin - start.x) / direction.x)
        elif direction.x < -0.001:
            limits.append((margin - start.x) / direction.x)
        if direction.y > 0.001:
            limits.append((S.VIEW_H - margin - start.y) / direction.y)
        elif direction.y < -0.001:
            limits.append((margin - start.y) / direction.y)
        positive = [value for value in limits if value > 0.0]
        length = max(14.0, min(positive) if positive else 260.0)

        # Dashes get fainter toward the far end so they guide the eye without
        # hiding zombies on the line.
        layer = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        step = 9.0
        dash = 5.0
        travelled = 10.0
        while travelled < length:
            end = min(length, travelled + dash)
            a = start + direction * travelled
            b = start + direction * end
            alpha = int(55 + 100 * (1.0 - travelled / length))
            pygame.draw.line(
                layer,
                (255, 142, 120, alpha),
                (int(a.x), int(a.y)),
                (int(b.x), int(b.y)),
                1,
            )
            travelled += step
        tip = start + direction * length
        pygame.draw.circle(layer, (255, 176, 156, 170), (int(tip.x), int(tip.y)), 2)
        self.canvas.blit(layer, (0, 0))

    def _draw_mobile_controls(self) -> None:
        left, right = self.left_stick_centre, self.right_stick_centre
        radius = S.MOBILE_STICK_RADIUS
        self._text(
            "ХОДЬБА",
            self.fonts.tiny,
            (140, 196, 244),
            (left.x, left.y - radius - 13),
            "midtop",
        )
        self._text(
            "ОГОНЬ",
            self.fonts.tiny,
            (246, 150, 140),
            (right.x, right.y - radius - 13),
            "midtop",
        )
        self._draw_stick(
            left,
            self.move_stick_offset,
            (52, 122, 208),
            (150, 206, 255),
            (126, 188, 246),
        )
        self._draw_stick(
            right,
            self.aim_stick_offset,
            (198, 58, 54),
            (255, 166, 148),
            (250, 112, 100),
        )

        player = self.player
        # Reload button: shows progress while reloading, current ammo
        # otherwise and greys out when the magazine is already full.
        reload_available = player.reloading or player.ammo < player.magazine
        if reload_available:
            reload_colours = ((74, 62, 26), (226, 188, 92), (250, 226, 150))
        else:
            reload_colours = ((38, 36, 34), (86, 80, 74), (126, 120, 110))
        if player.reloading:
            reload_sub = f"{int(player.reload_progress * 100)}%"
        else:
            reload_sub = f"{player.ammo}/{player.magazine}"
        self._draw_mobile_pill(
            self.mobile_reload_rect, "ПЕРЕЗАРЯДКА", reload_sub, *reload_colours,
        )
        dash_ready = player.dash_cooldown <= 0 and player.dash_timer <= 0
        if dash_ready:
            self._draw_mobile_button(
                self.mobile_dash_centre, "РЫВОК", "",
                (42, 86, 52), (150, 214, 132), (224, 246, 212),
            )
        else:
            self._draw_mobile_button(
                self.mobile_dash_centre, "РЫВОК", f"{player.dash_cooldown:.1f}",
                (40, 44, 40), (98, 104, 92), (152, 158, 142),
            )
        # The bomb button is inert and greyed out until the bomb artifact
        # is picked up.
        if player.bomb_timer > 0:
            self._draw_mobile_button(
                self.mobile_bomb_centre, "БОМБА", f"{int(math.ceil(player.bomb_timer))}с",
                (98, 70, 26), (246, 196, 96), (255, 228, 156),
            )
        else:
            self._draw_mobile_button(
                self.mobile_bomb_centre, "БОМБА", "НЕТ",
                (38, 36, 34), (86, 80, 74), (126, 120, 110),
            )

    def _draw_stick(
        self,
        centre: pygame.Vector2,
        offset: pygame.Vector2,
        base: tuple[int, int, int],
        border: tuple[int, int, int],
        knob: tuple[int, int, int],
    ) -> None:
        radius = S.MOBILE_STICK_RADIUS
        size = radius * 2 + 8
        pad = size // 2
        layer = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(layer, (*base, 96), (pad, pad), radius)
        pygame.draw.circle(layer, (*border, 220), (pad, pad), radius, 2)
        for deg in range(0, 360, 90):
            dx, dy = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            pygame.draw.line(
                layer,
                (*border, 180),
                (pad + dx * (radius - 8), pad + dy * (radius - 8)),
                (pad + dx * (radius - 3), pad + dy * (radius - 3)),
                2,
            )
        pygame.draw.circle(layer, (*border, 120), (pad, pad), S.MOBILE_STICK_DEADZONE, 1)
        self.canvas.blit(layer, (int(centre.x - pad), int(centre.y - pad)))

        kx = int(centre.x + offset.x)
        ky = int(centre.y + offset.y)
        kr = S.MOBILE_STICK_KNOB_RADIUS
        pygame.draw.circle(self.canvas, (16, 22, 26), (kx, ky), kr + 2)
        pygame.draw.circle(self.canvas, knob, (kx, ky), kr)
        pygame.draw.circle(self.canvas, border, (kx, ky), kr, 2)
        pygame.draw.circle(
            self.canvas,
            tuple(min(255, c + 50) for c in knob),
            (kx - kr // 3, ky - kr // 3),
            max(2, kr // 4),
        )

    def _draw_mobile_pill(
        self,
        rect: pygame.Rect,
        label: str,
        sub: str,
        fill: tuple[int, int, int],
        border: tuple[int, int, int],
        text_colour: tuple[int, int, int],
    ) -> None:
        """Wide rounded button used for the reload control."""
        pygame.draw.rect(self.canvas, (14, 19, 20), rect.inflate(4, 4), border_radius=8)
        pygame.draw.rect(self.canvas, fill, rect, border_radius=6)
        pygame.draw.rect(self.canvas, border, rect, 2, border_radius=7)
        if sub:
            self._text(label, self.fonts.tiny, text_colour, (rect.centerx, rect.y + 3), "midtop")
            self._text(sub, self.fonts.tiny, text_colour, (rect.centerx, rect.y + 13), "midtop")
        else:
            self._text(label, self.fonts.tiny, text_colour, rect.center, "center")

    def _draw_mobile_button(
        self,
        centre: pygame.Vector2,
        label: str,
        sub: str,
        fill: tuple[int, int, int],
        border: tuple[int, int, int],
        text_colour: tuple[int, int, int],
    ) -> None:
        r = S.MOBILE_BUTTON_RADIUS
        cx, cy = int(centre.x), int(centre.y)
        pygame.draw.circle(self.canvas, (14, 19, 20), (cx, cy), r + 2)
        pygame.draw.circle(self.canvas, fill, (cx, cy), r)
        pygame.draw.circle(self.canvas, border, (cx, cy), r, 2)
        if sub:
            self._text(label, self.fonts.tiny, text_colour, (centre.x, centre.y - 10), "midtop")
            self._text(sub, self.fonts.tiny, text_colour, (centre.x, centre.y + 1), "midtop")
        else:
            self._text(label, self.fonts.tiny, text_colour, (centre.x, centre.y - 5), "midtop")

    # ------------------------------------------------------------------
    # Menus / overlays
    # ------------------------------------------------------------------
    def _draw_menu(self) -> None:
        overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        overlay.fill((7, 17, 11, 158))
        self.canvas.blit(overlay, (0, 0))

        self._text("ZOMBIE", self.fonts.title, (125, 192, 91), (S.VIEW_W / 2, 27), "midtop", shadow_colour=(30, 48, 28))
        self._text(
            "OUTBREAK",
            self.fonts.title,
            (236, 231, 199),
            (S.VIEW_W / 2, 76),
            "midtop",
            shadow_colour=(121, 46, 42),
        )
        self._text(
            "ПЕРЕЖИВИ ВОЛНЫ ЗОМБИ. БЕРЕГИ ПАТРОНЫ. СТРЕЛЯЙ В ДЕРЕВЬЯ.",
            self.fonts.tiny,
            (170, 189, 160),
            (S.VIEW_W / 2, 137),
            "midtop",
        )

        panel = pygame.Rect(92, 158, 456, 100)
        self._draw_panel(panel, fill=(14, 22, 18), border=(82, 101, 79), alpha=232)
        self._text("УПРАВЛЕНИЕ", self.fonts.small, (218, 214, 180), (S.VIEW_W / 2, 166), "midtop")
        if self.mobile_controls:
            controls_left = (
                "СИНИЙ ДЖОЙСТИК   ХОДЬБА",
                "КРАСНЫЙ ДЖОЙСТИК ОГОНЬ",
                "ПЕРЕЗАРЯДКА      КНОПКА",
            )
            controls_right = (
                "РЫВОК / БОМБА    КНОПКИ",
                "ПАУЗА            КНОПКА",
                "НАЗАД            ПАУЗА",
            )
        else:
            controls_left = (
                "WASD / СТРЕЛКИ   ДВИЖЕНИЕ",
                "МЫШЬ             ПРИЦЕЛ",
                "ЛКМ              СТРЕЛЬБА",
            )
            controls_right = (
                "R                 ПЕРЕЗАРЯДКА",
                "SPACE             РЫВОК",
                "P / ESC           ПАУЗА",
            )
        for i, line in enumerate(controls_left):
            self._text(line, self.fonts.small, (194, 198, 170), (panel.x + 27, 190 + i * 24))
        for i, line in enumerate(controls_right):
            self._text(line, self.fonts.small, (194, 198, 170), (panel.x + 244, 190 + i * 24))

        pulse = (233, 201, 105) if int(self.elapsed * 2.4) % 2 == 0 else (194, 176, 123)
        start_hint = "КОСНИСЬ ЭКРАНА — НАЧАТЬ ИГРУ" if self.mobile_controls else "ENTER / ЛКМ — НАЧАТЬ ИГРУ"
        self._text(start_hint, self.fonts.medium, pulse, (S.VIEW_W / 2, 302), "midtop")
        pygame.draw.rect(self.canvas, (84, 98, 72), self.menu_button, 1)
        self._text(
            f"РЕКОРД: {self.best_score:06d}   •   ЛУЧШАЯ ВОЛНА: {self.best_wave}",
            self.fonts.tiny,
            (154, 169, 142),
            (S.VIEW_W / 2, 332),
            "midtop",
        )
        self._draw_settings_button()
        self._text(
            f"version {S.GAME_VERSION}",
            self.fonts.tiny,
            (127, 143, 122),
            (S.VIEW_W - 10, S.VIEW_H - 10),
            "bottomright",
        )
        if self.startup_report:
            self._text(
                self.startup_report[:118],
                self.fonts.tiny,
                (236, 122, 100),
                (10, S.VIEW_H - 10),
                "bottomleft",
            )
        if not self.mobile_controls and not self.settings_open:
            self._draw_crosshair()

    def _draw_settings(self) -> None:
        """Modal settings panel opened from the main menu or pause screen."""
        overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        overlay.fill((4, 10, 7, 194))
        self.canvas.blit(overlay, (0, 0))

        panel = self.settings_panel
        pygame.draw.rect(self.canvas, (6, 11, 8), panel.move(3, 4))
        self._draw_panel(panel, fill=(16, 24, 20), border=(94, 118, 88), alpha=250)
        self.canvas.fill((110, 143, 99), (panel.x + 1, panel.y + 1, panel.width - 2, 1))
        self._text(
            "НАСТРОЙКИ",
            self.fonts.large,
            (236, 229, 199),
            (panel.centerx, panel.y + 7),
            "midtop",
        )
        self._text(
            "ИГРОВОЙ ИНТЕРФЕЙС",
            self.fonts.tiny,
            (143, 160, 133),
            (panel.centerx, panel.y + 36),
            "midtop",
        )
        pygame.draw.line(
            self.canvas,
            (56, 72, 58),
            (panel.x + 24, panel.y + 53),
            (panel.right - 24, panel.y + 53),
        )
        self._draw_settings_row(
            self.settings_mobile_rect,
            "МОБИЛЬНОЕ УПРАВЛЕНИЕ",
            "ЭКРАННЫЕ ДЖОЙСТИКИ",
            self.mobile_controls,
            (120, 184, 238),
        )
        if self.mobile_controls:
            self._draw_settings_row(
                self.settings_target_rect,
                "ЭКОНОМНАЯ СТРЕЛЬБА",
                "ДЕРЕВЬЯ ДО 100, ВРАГИ ВСЕГДА",
                self.mobile_fire_requires_target,
                (238, 144, 104),
            )
        self._draw_settings_row(
            self.settings_sound_rect,
            "ЗВУК",
            "ЗВУКОВЫЕ ЭФФЕКТЫ",
            self.sounds.enabled,
            (233, 201, 105),
        )
        self._draw_pause_menu_button(self.settings_close_button, "НАЗАД", (164, 190, 142))

    def _draw_settings_row(
        self,
        rect: pygame.Rect,
        title: str,
        subtitle: str,
        enabled: bool,
        accent: tuple[int, int, int],
    ) -> None:
        hover = rect.collidepoint(self.mouse_screen)
        fill = (28, 43, 32) if hover else (21, 31, 25)
        border = accent if hover else (62, 80, 64)
        pygame.draw.rect(self.canvas, (8, 14, 10), rect.inflate(4, 4), border_radius=6)
        pygame.draw.rect(self.canvas, fill, rect, border_radius=5)
        pygame.draw.rect(self.canvas, border, rect, 1, border_radius=5)
        accent_colour = accent if enabled else (82, 92, 78)
        self.canvas.fill(accent_colour, (rect.x + 1, rect.y + 8, 3, rect.height - 16))
        self._text(
            title,
            self.fonts.small,
            (229, 233, 207) if enabled else (185, 190, 168),
            (rect.x + 15, rect.y + 11),
        )
        self._text(
            subtitle,
            self.fonts.tiny,
            (134, 151, 128),
            (rect.x + 15, rect.y + 31),
        )
        switch = pygame.Rect(rect.right - 58, rect.centery - 9, 42, 18)
        self._text(
            "ВКЛ" if enabled else "ВЫКЛ",
            self.fonts.tiny,
            accent if enabled else (131, 138, 120),
            (switch.x - 8, switch.centery),
            "midright",
        )
        pygame.draw.rect(self.canvas, (8, 14, 10), switch.inflate(2, 2), border_radius=10)
        pygame.draw.rect(
            self.canvas,
            accent if enabled else (54, 65, 55),
            switch,
            border_radius=9,
        )
        knob_x = switch.right - 9 if enabled else switch.x + 9
        pygame.draw.circle(
            self.canvas,
            (247, 246, 220) if enabled else (175, 181, 163),
            (knob_x, switch.centery),
            7,
        )

    def _draw_pause(self) -> None:
        overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        overlay.fill((5, 12, 8, 165))
        self.canvas.blit(overlay, (0, 0))
        panel = pygame.Rect(188, 104, 264, 154)
        self._draw_panel(panel, fill=(15, 23, 19), border=(91, 108, 85), alpha=240)
        self._text("ПАУЗА", self.fonts.large, (231, 222, 191), (S.VIEW_W / 2, 116), "midtop")
        self._draw_pause_menu_button(self.pause_resume_button, "ПРОДОЛЖИТЬ", S.UI_GREEN)
        self._draw_pause_menu_button(self.pause_menu_button, "В ГЛАВНОЕ МЕНЮ", (222, 196, 120))
        self._draw_pause_menu_button(self.pause_settings_button, "НАСТРОЙКИ", (164, 190, 142))

    def _draw_pause_menu_button(
        self,
        rect: pygame.Rect,
        label: str,
        accent: tuple[int, int, int],
    ) -> None:
        hover = rect.collidepoint(self.mouse_screen)
        fill = (34, 54, 38) if hover else (24, 34, 27)
        border = accent if hover else (86, 100, 80)
        pygame.draw.rect(self.canvas, fill, rect)
        pygame.draw.rect(self.canvas, border, rect, 1)
        self.canvas.fill(border, (rect.x + 3, rect.y, 6, 1))
        self.canvas.fill(border, (rect.right - 9, rect.y, 6, 1))
        colour = (238, 244, 220) if hover else (208, 216, 190)
        self._text(label, self.fonts.small, colour, rect.center, "center")

    def _draw_game_over(self) -> None:
        overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        alpha = 135 + min(55, int(self.game_over_timer * 90))
        overlay.fill((18, 8, 9, min(215, alpha)))
        self.canvas.blit(overlay, (0, 0))
        panel = pygame.Rect(132, 55, 376, 255)
        self._draw_panel(panel, fill=(20, 20, 18), border=(119, 74, 64), alpha=236)
        self._text(
            "ТЫ НЕ ВЫЖИЛ",
            self.fonts.title,
            (213, 75, 65),
            (S.VIEW_W / 2, 69),
            "midtop",
            shadow_colour=(65, 24, 28),
        )
        self._text(
            "Орда оказалась сильнее.",
            self.fonts.small,
            (189, 174, 154),
            (S.VIEW_W / 2, 137),
            "midtop",
        )
        # Divider.
        pygame.draw.line(self.canvas, (80, 72, 62), (panel.x + 44, 159), (panel.right - 44, 159))
        lines = (
            ("ВОЛНА", f"{self.wave}"),
            ("ЗОМБИ УНИЧТОЖЕНО", f"{self.kills}"),
            ("СЧЁТ", f"{self.score}"),
            ("РЕКОРД", f"{max(self.best_score, self.score)}"),
        )
        for i, (label, value) in enumerate(lines):
            y = 172 + i * 24
            self._text(label, self.fonts.small, (149, 159, 137), (panel.x + 50, y))
            self._text(value, self.fonts.medium, (230, 221, 190), (panel.right - 50, y - 2), "topright")
        self._draw_pause_menu_button(self.game_over_retry_button, "ЕЩЁ РАЗ", S.UI_GREEN)
        self._draw_pause_menu_button(
            self.game_over_menu_button,
            "В ГЛАВНОЕ МЕНЮ",
            (222, 196, 120),
        )

    def _draw_victory(self) -> None:
        overlay = pygame.Surface((S.VIEW_W, S.VIEW_H), pygame.SRCALPHA)
        alpha = 125 + min(60, int(self.victory_timer * 80))
        overlay.fill((8, 16, 10, min(205, alpha)))
        self.canvas.blit(overlay, (0, 0))

        panel = pygame.Rect(84, 46, 472, 262)
        self._draw_panel(panel, fill=(18, 26, 20), border=(97, 139, 92), alpha=238)

        self._text(
            "Вы прошли игру!",
            self.fonts.title,
            (240, 224, 138),
            (S.VIEW_W / 2, 56),
            "midtop",
            shadow_colour=(88, 64, 22),
        )
        self._text(
            f"Волна {S.WIN_WAVE} зачищена — город выстоял.",
            self.fonts.small,
            (173, 198, 162),
            (S.VIEW_W / 2, 114),
            "midtop",
        )
        pygame.draw.line(self.canvas, (72, 94, 68), (panel.x + 44, 140), (panel.right - 44, 140))

        lines = (
            ("ЗОМБИ УНИЧТОЖЕНО", f"{self.kills}"),
            ("СЧЁТ", f"{self.score}"),
            ("РЕКОРД", f"{max(self.best_score, self.score)}"),
        )
        for i, (label, value) in enumerate(lines):
            y = 152 + i * 22
            self._text(label, self.fonts.small, (149, 165, 137), (panel.x + 50, y))
            self._text(value, self.fonts.medium, (232, 226, 194), (panel.right - 50, y - 2), "topright")

        hover = self.victory_button.collidepoint(self.mouse_screen)
        fill = (52, 96, 56) if hover else (28, 48, 32)
        border = (170, 222, 132) if hover else (96, 136, 88)
        pygame.draw.rect(self.canvas, fill, self.victory_button)
        pygame.draw.rect(self.canvas, border, self.victory_button, 1)
        self.canvas.fill(border, (self.victory_button.x + 3, self.victory_button.y, 6, 1))
        self.canvas.fill(border, (self.victory_button.right - 9, self.victory_button.y, 6, 1))
        self._text(
            "В ГЛАВНОЕ МЕНЮ",
            self.fonts.medium,
            (240, 246, 214) if hover else (196, 212, 174),
            self.victory_button.center,
            "center",
        )
        self._text(
            "ESC / ENTER — В МЕНЮ",
            self.fonts.tiny,
            (137, 155, 130),
            (S.VIEW_W / 2, 280),
            "midtop",
        )
