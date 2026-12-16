"""pygame 2.4.0 recipe for Android.

Two bugs are patched here on top of the upstream tarball:

1. ``buildconfig/Setup.Android.SDL2.in`` omits the SIMD blitter sources from
   the ``surface`` extension. ``alphablit.c`` unconditionally references
   those symbols (NEON via sse2neon on arm64, stubs for AVX2), so the built
   ``surface.so`` has undefined symbols and Android's linker rejects it with
   ``dlopen failed: failed to link surface.so``. Every pygame module that
   touches a Surface then fails to import.

2. The C sources generated in pygame releases up to 2.4.0 include
   ``longintrepr.h`` directly, but CPython 3.11 moved that header to
   ``cpython/longintrepr.h``, so compilation aborts with::

       src_c/_sdl2/sdl2.c: fatal error: 'longintrepr.h' file not found

   pygame 2.4.0 itself supports Python 3.11; only the include path needs
   fixing.
"""

import os
from os.path import join

from pythonforandroid.recipe import CompiledComponentsPythonRecipe
from pythonforandroid.toolchain import current_directory


class Pygame2Recipe(CompiledComponentsPythonRecipe):
    version = "2.4.0"
    url = "https://github.com/pygame/pygame/archive/{version}.tar.gz"

    site_packages_name = "pygame"
    name = "pygame"

    depends = ["sdl2", "sdl2_image", "sdl2_mixer", "sdl2_ttf", "setuptools", "jpeg", "png"]
    call_hostpython_via_targetpython = False  # Due to setuptools
    install_in_hostpython = False

    def prebuild_arch(self, arch):
        super().prebuild_arch(arch)
        with current_directory(self.get_build_dir(arch.arch)):
            setup_template = open(join("buildconfig", "Setup.Android.SDL2.in")).read()
            old_surface = (
                "surface src_c/surface.c src_c/alphablit.c "
                "src_c/surface_fill.c $(SDL) $(DEBUG)"
            )
            new_surface = (
                "surface src_c/surface.c src_c/alphablit.c "
                "src_c/surface_fill.c src_c/simd_blitters_sse2.c "
                "src_c/simd_blitters_avx2.c $(SDL) $(DEBUG)"
            )
            if old_surface not in setup_template:
                raise RuntimeError(
                    "Setup.Android.SDL2.in no longer has the expected surface line; "
                    "update the pygame recipe"
                )
            setup_template = setup_template.replace(old_surface, new_surface)
            env = self.get_recipe_env(arch)
            env["ANDROID_ROOT"] = join(self.ctx.ndk.sysroot, "usr")

            png = self.get_recipe("png", self.ctx)
            png_lib_dir = join(png.get_build_dir(arch.arch), ".libs")
            png_inc_dir = png.get_build_dir(arch)

            jpeg = self.get_recipe("jpeg", self.ctx)
            jpeg_inc_dir = jpeg_lib_dir = jpeg.get_build_dir(arch.arch)

            sdl_mixer_includes = ""
            sdl2_mixer_recipe = self.get_recipe("sdl2_mixer", self.ctx)
            for include_dir in sdl2_mixer_recipe.get_include_dirs(arch):
                sdl_mixer_includes += f"-I{include_dir} "

            sdl2_image_includes = ""
            sdl2_image_recipe = self.get_recipe("sdl2_image", self.ctx)
            for include_dir in sdl2_image_recipe.get_include_dirs(arch):
                sdl2_image_includes += f"-I{include_dir} "

            setup_file = setup_template.format(
                sdl_includes=(
                    " -I" + join(self.ctx.bootstrap.build_dir, "jni", "SDL", "include")
                    + " -L" + join(self.ctx.bootstrap.build_dir, "libs", str(arch))
                    + " -L" + png_lib_dir + " -L" + jpeg_lib_dir
                    + " -L" + arch.ndk_lib_dir_versioned
                ),
                sdl_ttf_includes="-I" + join(self.ctx.bootstrap.build_dir, "jni", "SDL2_ttf"),
                sdl_image_includes=sdl2_image_includes,
                sdl_mixer_includes=sdl_mixer_includes,
                jpeg_includes="-I" + jpeg_inc_dir,
                png_includes="-I" + png_inc_dir,
                freetype_includes="",
            )
            open("Setup", "w").write(setup_file)

            self._fix_python311_includes()

    def _fix_python311_includes(self):
        """Point generated C sources at the Python 3.11 header location."""
        for root, _dirs, files in os.walk("src_c"):
            for name in files:
                if not name.endswith((".c", ".h")):
                    continue
                path = join(root, name)
                with open(path, encoding="utf-8", errors="replace") as handle:
                    source = handle.read()
                if '"longintrepr.h"' not in source:
                    continue
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(
                        source.replace('"longintrepr.h"', '"cpython/longintrepr.h"')
                    )

    def get_recipe_env(self, arch):
        env = super().get_recipe_env(arch)
        env["USE_SDL2"] = "1"
        env["PYGAME_CROSS_COMPILE"] = "TRUE"
        env["PYGAME_ANDROID"] = "TRUE"
        return env


recipe = Pygame2Recipe()
