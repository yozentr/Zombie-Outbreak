[app]

# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
title = Zombie Outbreak
package.name = zombieoutbreak
package.domain = org.zombieoutbreak

version = 1.1.0

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
source.dir = .
source.include_exts = py,png,jpg,json,ttf
# Nothing below is needed inside the APK.
source.exclude_dirs = .git,__pycache__,tools,bin,.buildozer,p4a-recipes
source.exclude_patterns = save.json,zombie_diagnostics.log,*.log,*.pyc,game*.png,menu_check.png,death_check.png,gameover_check.png,sprites_check.png,sprite_zoom*.png

# ---------------------------------------------------------------------------
# Python dependencies (python-for-android recipes)
# ---------------------------------------------------------------------------
requirements = python3,pygame

# ---------------------------------------------------------------------------
# Android / SDL2 bootstrap
# ---------------------------------------------------------------------------
orientation = landscape
fullscreen = 1
p4a.bootstrap = sdl2
# p4a 2024.01.21 is the last release that builds Python 3.11, which pygame 2.4
# supports. Newer p4a builds Python 3.14, where pygame does not compile yet.
p4a.branch = master
p4a.commit = 957a3e5f8c270f7aa648ba185e5a68c1077a798d
# Local pygame recipe: newer pygame version + Python 3.11 header fix.
p4a.local_recipes = ./p4a-recipes

icon.filename = %(source.dir)s/build_assets/icon.png
presplash.filename = %(source.dir)s/build_assets/presplash.png
android.presplash_color = #3D7C39

android.permissions = android.permission.WAKE_LOCK
android.api = 34
# p4a refuses to package an APK whose minSdk differs from the NDK API the
# native distribution was compiled against, so both are 21 (Android 5.0).
android.minapi = 21
android.ndk = 25b
android.ndk_api = 21
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.debug_artifact = apk
android.release_artifact = aab
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
