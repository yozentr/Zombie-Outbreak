[app]

# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
title = Zombie Outbreak
package.name = zombieoutbreak
package.domain = org.zombieoutbreak

version = 1.0.0

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
source.dir = .
source.include_exts = py,png,jpg,json,ttf
# Nothing below is needed inside the APK.
source.exclude_dirs = .git,__pycache__,tools,bin,.buildozer
source.exclude_patterns = save.json,*.pyc,game*.png,menu_check.png,death_check.png,gameover_check.png,sprites_check.png,sprite_zoom*.png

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

icon.filename = %(source.dir)s/build_assets/icon.png
presplash.filename = %(source.dir)s/build_assets/presplash.png
android.presplash_color = #3D7C39

android.permissions = android.permission.WAKE_LOCK
android.api = 34
android.minapi = 24
android.ndk = 28c
android.ndk_api = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.debug_artifact = apk
android.release_artifact = aab
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
