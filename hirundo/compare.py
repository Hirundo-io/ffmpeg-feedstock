"""Check the audio-only FFmpeg archive against conda-forge's original.

The public API must stay the same: only symbols listed in `REMOVED_SYMBOLS` may go and
only `REMOVED_FILES` may disappear. Requirements and linked libraries must be exactly the
ones in `sources.json` and `SYSTEM_LIBRARIES`. Exits non-zero on any other difference.
"""

import argparse
import json
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from conda_package_handling import api

from prepare import HERE, fetch

MACOS = platform.system() == "Darwin"
REMOVED_FILES = {"bin/ffplay"}
# Helpers for components that are not built: ancillary video data, DCA, FITS, H.264, TAK,
# MPEG-TS, the ELBG video quantizer, Vulkan and VideoToolbox.
REMOVED_SYMBOLS = re.compile(
    r"_?(av_smpte_(291m|436m)_|avpriv_(dca|elbg|fits|h264|tak|mpegts)_|av_vk_|av_map_videotoolbox_|av_vt_)\w+"
)
FFMPEG_LIBRARY = re.compile(r"lib(avcodec|avdevice|avfilter|avformat|avutil|swresample|swscale)\.")
SYSTEM_LIBRARIES = re.compile(
    r"/usr/lib/libSystem\.B\.dylib|lib(bz2|z)\.1?\.?.*dylib"
    if MACOS
    else r"lib(c|m|pthread|dl|gcc_s)\.so\.\d|ld-linux-x86-64\.so\.2|libbz2\.so\.1\.0|libz\.so\.1"
)


def run(*command: str) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def exported_symbols(library: Path) -> set[str]:
    # Undefined symbols have no address, so they have two fields instead of three. Filtering
    # them here avoids nm options that mean different things on macOS and Linux.
    output = run("nm", "-g" if MACOS else "-D", str(library))
    fields = (line.split() for line in output.splitlines())
    return {f[2].split("@")[0] for f in fields if len(f) == 3 and f[1] in "TDSRBCVW"}


def linked_libraries(binary: Path) -> set[str]:
    if MACOS:
        lines = run("otool", "-L", str(binary)).splitlines()[1:]
        names = {line.split()[0] for line in lines}
        return {n.removeprefix("@rpath/") for n in names}
    return set(re.findall(r"\(NEEDED\).*\[(.+)\]", run("readelf", "-d", str(binary))))


def files(prefix: Path) -> dict[str, str]:
    paths = json.loads((prefix / "info" / "paths.json").read_text())["paths"]
    return {entry["_path"]: entry.get("path_type", "") for entry in paths}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subdir", required=True)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("rebuilt", type=Path)
    args = parser.parse_args()

    source = json.loads((HERE / "sources.json").read_text())[args.subdir]
    original_archive = fetch(args.subdir, source, args.cache)
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        original, rebuilt = Path(tmp) / "original", Path(tmp) / "rebuilt"
        api.extract(str(original_archive), dest_dir=str(original))
        api.extract(str(args.rebuilt), dest_dir=str(rebuilt))

        before = json.loads((original / "info" / "index.json").read_text())
        after = json.loads((rebuilt / "info" / "index.json").read_text())
        identity = (after["build"], after["build_number"], after["license"], after["version"])
        if identity != (source["build_string"], source["build_number"], "LGPL-2.1-or-later", before["version"]):
            failures.append(f"unexpected package {identity}")
        if sorted(d.split()[0] for d in after["depends"]) != sorted(source["run"]) or after.get("constrains"):
            failures.append(f"unexpected requirements {after['depends']} {after.get('constrains')}")
        print(f"build {before['build']} -> {after['build']}")
        print(f"runtime requirements: {len(before['depends'])} -> {len(after['depends'])}: {', '.join(after['depends'])}")
        if (original / "info" / "run_exports.json").read_text() != (rebuilt / "info" / "run_exports.json").read_text():
            failures.append("run_exports.json differs")

        applied = (rebuilt / "info" / "recipe" / "meta.yaml").read_text()
        patches = sorted(p.name for p in (HERE / "patches").glob("*.patch"))
        missing = [p for p in patches if f"patches/hirundo/{p}" not in applied]
        if missing:
            failures.append(f"patches not applied: {missing}")
        print(f"{len(patches)} security patches applied")

        old_files, new_files = files(original), files(rebuilt)
        if old_files.keys() ^ new_files.keys() != REMOVED_FILES:
            failures.append(f"file list differs: {sorted(old_files.keys() ^ new_files.keys())}")
        print(f"files: {len(old_files)} -> {len(new_files)}, removed {', '.join(sorted(REMOVED_FILES))}")

        for name, kind in sorted(new_files.items()):
            library = name.startswith("lib/") and (".so." in name or name.endswith(".dylib"))
            if kind == "softlink" or not (library or name.startswith("bin/")):
                continue
            linked = {n for n in linked_libraries(rebuilt / name) if not FFMPEG_LIBRARY.match(n)}
            unexpected = {n for n in linked if not SYSTEM_LIBRARIES.fullmatch(n)}
            if unexpected:
                failures.append(f"{name} links to {sorted(unexpected)}")
            summary = f"{name}: links to {', '.join(sorted(linked)) or 'FFmpeg only'}"
            if library:
                old, new = exported_symbols(original / name), exported_symbols(rebuilt / name)
                removed = old - new
                if new - old or not all(REMOVED_SYMBOLS.fullmatch(s) for s in removed):
                    failures.append(f"{name}: exports differ {sorted(old ^ new)[:20]}")
                summary += f"; {len(new)} of {len(old)} exports kept"
            print(summary)

    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(1)
    print("requirements, linked libraries, files and exports are as expected")


if __name__ == "__main__":
    main()
