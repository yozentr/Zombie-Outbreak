"""Stop buildozer from picking prerelease Android build-tools.

buildozer 1.6.0 takes the newest ``build-tools`` entry reported by
``sdkmanager --list``, which can be a release candidate such as
``38.0.0-rc1``. It then formats that packaging version back into the package
name ``build-tools;38.0.0rc1`` (without the dash), sdkmanager cannot find it,
so no build-tools are installed and the ``aidl`` check aborts the build.

The SDK API level is pinned in ``buildozer.spec``, so ignoring prerelease
build-tools and using the newest stable one is safe. Run this right after
``pip install buildozer`` in CI.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

NEEDLE = "            build_tools_versions.append(parse(version))"
PATCHED = (
    "            parsed_version = parse(version)\n"
    "            if parsed_version.is_prerelease:\n"
    "                continue\n"
    "            build_tools_versions.append(parsed_version)"
)


def find_target_file() -> pathlib.Path | None:
    """Locate buildozer's android target without importing platform code."""
    spec = importlib.util.find_spec("buildozer")
    if spec is None or not spec.submodule_search_locations:
        return None
    return pathlib.Path(spec.submodule_search_locations[0]) / "targets" / "android.py"


def main() -> int:
    path = find_target_file()
    if path is None or not path.is_file():
        print("buildozer is not installed", file=sys.stderr)
        return 1

    source = path.read_text(encoding="utf-8")
    if PATCHED in source:
        print(f"{path} is already patched")
        return 0
    if NEEDLE not in source:
        print(f"patch site not found in {path}; check the buildozer version", file=sys.stderr)
        return 1

    path.write_text(source.replace(NEEDLE, PATCHED, 1), encoding="utf-8")
    print(f"patched {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
