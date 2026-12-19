"""Tuning values and the shared colour palette."""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Display / simulation
# ---------------------------------------------------------------------------
GAME_TITLE = "Zombie Outbreak"
GAME_VERSION = "1.1"
WINDOW_W = 1280
WINDOW_H = 720
SCALE = 2                    # every game pixel is drawn as 2x2 screen pixels
VIEW_W = WINDOW_W // SCALE   # 640
VIEW_H = WINDOW_H // SCALE   # 360
FPS = 60

WORLD_W = 2200
WORLD_H = 1500

# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------
PLAYER_MAX_HEALTH = 100
PLAYER_RADIUS = 7
PLAYER_SPEED = 132.0
PLAYER_FIRE_RATE = 0.105
PLAYER_MAGAZINE = 15
PLAYER_RELOAD_TIME = 1.05
PLAYER_BULLET_SPEED = 560.0
PLAYER_BULLET_DAMAGE = 18
PLAYER_DASH_SPEED = 390.0
PLAYER_DASH_TIME = 0.16
PLAYER_DASH_COOLDOWN = 2
# No shooting during the opening seconds of a new run.
PLAYER_START_FIRE_LOCK = 2.0

# ---------------------------------------------------------------------------
# Zombies
# ---------------------------------------------------------------------------
ZOMBIE_TYPES = {
    "walker": {
        "health": 36,
        "speed": 44.0,
        "damage": 10,
        "radius": 7,
        "score": 10,
        "body": (83, 125, 67),
        "shirt": (91, 74, 94),
        "eye": (255, 89, 78),
    },
    # Runner: fast ranged zombie that stops at 80 px and throws small spears
    # at the survivor from up to 100 px instead of biting in melee.
    "runner": {
        "health": 24,
        "speed": 82.0,
        "damage": 7,
        "radius": 6,
        "score": 15,
        "body": (126, 144, 75),
        "shirt": (126, 62, 54),
        "eye": (255, 213, 77),
    },
    # Runner-sized ranged zombie: purple body, green clothes, blowpipe.
    "darter": {
        "health": 40,
        "speed": 78.0,
        "damage": 8,
        "radius": 6,
        "score": 20,
        "body": (135, 86, 163),
        "shirt": (73, 128, 68),
        "eye": (198, 250, 120),
    },
    # Elite-sized dark-green sapper that lobs bombs at the player.
    "bomber": {
        "health": 90,
        "speed": 38.0,
        "damage": 12,
        "radius": 9,
        "score": 40,
        "body": (58, 104, 60),
        "shirt": (54, 66, 46),
        "eye": (170, 255, 126),
    },
    # Elite-sized dark-green witch in a dark-purple robe.  Her hands stay
    # hidden inside the robe; she lobs bottles of purple poison instead.
    "witch": {
        "health": 68,
        "speed": 38.0,
        "damage": 12,
        "radius": 9,
        "score": 34,
        "body": (47, 87, 52),
        "shirt": (62, 38, 88),
        "eye": (205, 145, 245),
    },
    "brute": {
        "health": 110,
        "speed": 33.0,
        "damage": 20,
        "radius": 11,
        "score": 35,
        "body": (75, 111, 77),
        "shirt": (63, 58, 85),
        "eye": (255, 74, 74),
    },
    # Huge boss-like zombie carrying a giant hammer: fixed 400 HP, speed 30
    # and radius 15 (no wave scaling), cracks the ground in a small radius.
    "giant": {
        "health": 400,
        "speed": 30.0,
        "damage": 30,
        "radius": 15,
        "score": 150,
        "body": (88, 112, 79),
        "shirt": (96, 62, 45),
        "eye": (255, 132, 52),
    },
    # Yellow elite: 1.5x walker damage, 2x walker health, a bit larger.
    "elite": {
        "health": 72,
        "speed": 40.0,
        "damage": 15,
        "radius": 9,
        "score": 26,
        "body": (201, 181, 63),
        "shirt": (139, 112, 44),
        "eye": (255, 104, 52),
    },
}

ZOMBIE_CONTACT_COOLDOWN = 0.85
ZOMBIE_SPAWN_TIME = 0.65
ZOMBIE_MAX_ALIVE = 34

# Clearing this wave wins the run.
WIN_WAVE = 15
# Number of the first wave of a new run (set to e.g. 7 to start from wave 7).
START_WAVE = 1

# Yellow elites carry the same pistol as the survivor.
ELITE_SHOOT_INTERVAL = 1.0
ELITE_SHOOT_HIT_CHANCE = 0.7
ELITE_SHOOT_RANGE = 200.0
ELITE_BULLET_SPEED = 330.0
ELITE_BULLET_DAMAGE = 15
ELITE_BULLET_LIFE = 1.4

# Fast runner zombies hurl small spears instead of fighting in melee.  They
# advance to RUNNER_KEEP_DISTANCE and can strike from RUNNER_THROW_RANGE.
RUNNER_THROW_RANGE = 100.0
RUNNER_KEEP_DISTANCE = 80.0
RUNNER_THROW_INTERVAL = 1.2
RUNNER_SPEAR_SPEED = 260.0
RUNNER_SPEAR_LIFE = 1.2

# Purple/green dart zombies with a blowpipe.
DART_START_WAVE = 9
DART_SHOOT_INTERVAL = 1.0
DART_SHOOT_RANGE = 280.0
# The darter stops approaching once it is inside its firing range.
DART_KEEP_DISTANCE = 180.0
DART_SPEED = 250.0
DART_DAMAGE = 7
DART_LIFE = 2.0
DART_POISON_DURATION = 5.0
DART_POISON_DAMAGE = 1
DART_POISON_INTERVAL = 1.0
DART_POISON_MAX_LEVEL = 5

# Giant hammer zombie.  It approaches to 50 px and slams its hammer every
# 3 seconds; the impact point is marked for GIANT_HAMMER_WINDUP seconds and
# deals damage inside GIANT_HAMMER_RADIUS, like the bomb's blast.
GIANT_START_WAVE = 6
GIANT_CHANCE_BASE = 0.03
GIANT_CHANCE_PER_WAVE = 0.005
GIANT_CHANCE_MAX = 0.07
GIANT_ATTACK_INTERVAL = 3.0
GIANT_ATTACK_RANGE = 60.0
GIANT_KEEP_DISTANCE = 50.0
GIANT_HAMMER_WINDUP = 0.3
GIANT_HAMMER_RADIUS = 34.0

# Dark-green bomber zombies that keep their distance and lob bombs.
BOMBER_START_WAVE = 7
BOMBER_THROW_INTERVAL = 3.0
BOMBER_THROW_RANGE = 140
BOMBER_KEEP_DISTANCE = 130
BOMBER_BOMB_DAMAGE = 35
BOMBER_BOMB_RADIUS = 70.0
BOMBER_BOMB_FLIGHT_TIME = 1.15

# Robed witch zombies that keep their distance and throw poison potions.
WITCH_START_WAVE = 11
WITCH_THROW_INTERVAL = 3.0
WITCH_THROW_RANGE = 160.0
WITCH_KEEP_DISTANCE = 130.0
WITCH_POTION_FLIGHT_TIME = 0.7
WITCH_POTION_DAMAGE = 25
WITCH_POTION_IMPACT_RADIUS = 26.0
WITCH_SMOKE_RADIUS = 44.0
WITCH_SMOKE_DURATION = 5.0
WITCH_SMOKE_TICK_INTERVAL = 0.5
WITCH_SMOKE_TICK_DAMAGE = 1          # 1 HP every 0.5 s -> 2 HP per second
WITCH_SMOKE_POISON_INTERVAL = 1.0    # re-applies / renews poison while inside

# ---------------------------------------------------------------------------
# Artifacts (drops from zombies after wave 6)
# ---------------------------------------------------------------------------
ARTIFACT_DROP_START_WAVE = 7
ARTIFACT_DROP_CHANCE = 0.08
ARTIFACT_GROUND_LIFE = 30.0

ARTIFACT_RAGE_TIME = 12
ARTIFACT_RAGE_DAMAGE_MULT = 2.5
ARTIFACT_RAGE_SPEED_MULT = 1.5

ARTIFACT_BOMB_LIFETIME = 20.0
ARTIFACT_BOMB_DAMAGE = 100
ARTIFACT_BOMB_RADIUS = 150.0
ARTIFACT_BOMB_THROW_SPEED = 300.0
ARTIFACT_BOMB_FLIGHT_TIME = 1.4

ARTIFACT_SHIELD_TIME = 10.0
ARTIFACT_SHIELD_REDUCTION = 0.7

# ---------------------------------------------------------------------------
# Zombie behaviour / horde rage
# ---------------------------------------------------------------------------
# Zombies aim where the player is heading instead of where they are now.
ZOMBIE_LEAD_TIME = 0.55          # seconds of player movement to predict
ZOMBIE_LEAD_MAX = 90.0           # cap so a dash does not overshoot the map
# Each zombie keeps its own approach sector, which turns a conga line into
# an encirclement.  The offset fades out near melee range.
ZOMBIE_FLANK_FROM = 80.0
ZOMBIE_FLANK_TO = 260.0
ZOMBIE_FLANK_MAX = 120.0

# From this wave a one-minute timer starts with every wave.  When it runs out
# the whole horde enrages with the same buff as the player's rage artifact.
WAVE_RAGE_START_WAVE = 7
WAVE_RAGE_TIME = 60.0
ZOMBIE_RAGE_SPEED_MULT = 1.5
ZOMBIE_RAGE_DAMAGE_MULT = 2.5

# ---------------------------------------------------------------------------
# On-screen (mobile) controls
# ---------------------------------------------------------------------------
# Toggled by the "МОБИЛЬНОЕ УПРАВЛЕНИЕ" button in the top-left corner of the
# in-game HUD.  While it is on, keyboard and mouse combat controls are off and
# the on-screen joysticks and buttons take over.
MOBILE_STICK_RADIUS = 42
MOBILE_STICK_KNOB_RADIUS = 16
MOBILE_STICK_DEADZONE = 6
MOBILE_BUTTON_RADIUS = 21
MOBILE_LEFT_STICK = (78, 286)
MOBILE_RIGHT_STICK = (540, 250)
# Pill to the lower-right of the fire stick so the full word fits.
MOBILE_RELOAD_BUTTON = (600, 318)
MOBILE_RELOAD_SIZE = (74, 26)
MOBILE_DASH_BUTTON = (450, 258)
MOBILE_BOMB_BUTTON = (450, 310)
# Forgiveness around the reticle ray when the "ОГОНЬ ПО ЦЕЛИ" setting only
# lets the fire stick shoot at a zombie or a tree.
MOBILE_AIM_TARGET_TOLERANCE = 4.0
# Economy mode only auto-fires at trees within this distance of the player.
ECONOMY_TREE_MAX_DISTANCE = 100.0

# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------
TREE_COUNT = 42
ROCK_COUNT = 30
TREE_MAX_HEALTH = 5
TREE_HIT_RADIUS = 13
ROCK_HIT_RADIUS = 12

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
GRASS = (85, 157, 70)
GRASS_LIGHT = (102, 176, 80)
GRASS_DARK = (70, 137, 59)
GRASS_DEEP = (59, 120, 52)
GRASS_DRY = (143, 173, 84)
FLOWER_WHITE = (235, 236, 202)
FLOWER_YELLOW = (243, 209, 91)
DIRT = (129, 101, 67)
DIRT_DARK = (102, 78, 53)

TREE_TRUNK = (91, 64, 45)
TREE_TRUNK_DARK = (65, 45, 34)
TREE_TRUNK_LIGHT = (120, 86, 56)
TREE_GREEN_DARK = (40, 96, 48)
TREE_GREEN = (55, 126, 58)
TREE_GREEN_LIGHT = (86, 157, 70)
TREE_GREEN_HI = (124, 186, 89)

ROCK_DARK = (75, 79, 88)
ROCK = (109, 115, 124)
ROCK_LIGHT = (143, 148, 155)
ROCK_HI = (181, 184, 187)

RED = (224, 63, 63)
RED_DARK = (125, 36, 48)
YELLOW = (247, 210, 83)
ORANGE = (235, 137, 62)
WHITE = (244, 243, 227)
BLACK = (25, 25, 31)
SHADOW = (26, 72, 45)

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
UI_BG = (18, 24, 25)
UI_BORDER = (196, 204, 172)
UI_GREEN = (116, 196, 104)
UI_MUTED = (142, 155, 136)
UI_RED = (222, 76, 70)
