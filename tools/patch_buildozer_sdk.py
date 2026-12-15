"""Keep buildozer on a stable Android build-tools release.

buildozer 1.6.0 takes the newest ``build-tools`` entry reported by
``sdkmanager --list``. Two problems come from that:

* a release candidate such as ``38.0.0-rc1`` wins, and buildozer formats it
  back into the package name ``build-tools;38.0.0rc1`` (without the dash),
  which sdkmanager cannot find. No build-tools are installed at all and the
  ``aidl`` check aborts the build;
* the newest stable release may be newer than the Gradle plugin pinned by
  p4a, so the build is not reproducible.

The SDK API level is pinned in ``buildozer.spec`` (34), so skipping
prereleases and capping the version at 34.0.0 is safe. Run this right after
``pip install buildozer`` in CI.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

# Must be >= the API level in buildozer.spec; 34.0.0 matches AGP 8.1.1 there.
MAX_BUILD_TOOLS = (34, 0, 0)

NEEDLE = "            build_tools_versions.append(parse(version))"
PATCHED = (
    "            parsed_version = parse(version)\n"
    "            if parsed_version.is_prerelease:\n"
    "                continue\n"
    "            if parsed_version.release > MAX_BUILD_TOOLS:\n"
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
    if "MAX_BUILD_TOOLS" in source:
        print(f"{path} is already patched")
        return 0
    if NEEDLE not in source:
        print(f"patch site not found in {path}; check the buildozer version", file=sys.stderr)
        return 1

    source = source.replace(NEEDLE, PATCHED, 1)
    # MAX_BUILD_TOOLS is referenced from inside the method, so define it at
    # module level right before the target class.
    anchor = "class TargetAndroid(Target):"
    if anchor not in source:
        print(f"class anchor not found in {path}", file=sys.stderr)
        return 1
    source = source.replace(
        anchor,
        "MAX_BUILD_TOOLS = {}\n\n\n{}".format(MAX_BUILD_TOOLS, anchor),
        1,
    )
    path.write_text(source, encoding="utf-8")
    print(f"patched {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
