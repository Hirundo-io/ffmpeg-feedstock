"""Check that a rebuilt FFmpeg archive matches the conda-forge original apart from the fixes.

Runtime requirements, run exports, the file list and every exported symbol of
the shared libraries must be identical. Exits non-zero on any difference.
"""

import argparse
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from conda_package_handling import api

from prepare import HERE, fetch

ALLOWED_INDEX_CHANGES = {"build", "build_number", "timestamp"}


def exported_symbols(library: Path) -> set[str]:
    if platform.system() == "Darwin":
        command = ["nm", "-gU", "-j", str(library)]
    else:
        command = ["nm", "-D", "--defined-only", "--format=just-symbols", str(library)]
    output = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    return {line.strip() for line in output.splitlines() if line.strip()}


def shared_libraries(prefix: Path) -> list[Path]:
    paths = json.loads((prefix / "info" / "paths.json").read_text())["paths"]
    names = [
        entry["_path"]
        for entry in paths
        if entry.get("path_type") != "softlink"
        and entry["_path"].startswith("lib/")
        and (".so." in entry["_path"] or entry["_path"].endswith(".dylib"))
    ]
    return [prefix / name for name in sorted(names)]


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
        for key in sorted((before.keys() | after.keys()) - ALLOWED_INDEX_CHANGES):
            if before.get(key) != after.get(key):
                failures.append(f"index.json {key}: {before.get(key)!r} != {after.get(key)!r}")
        if after["build"] != source["build_string"] or after["build_number"] != source["build_number"]:
            failures.append(f"unexpected build {after['build']} {after['build_number']}")
        print(f"build {before['build']} -> {after['build']}; {len(after['depends'])} runtime requirements compared")

        for name in ("run_exports.json",):
            if (original / "info" / name).read_text() != (rebuilt / "info" / name).read_text():
                failures.append(f"{name} differs")

        def listed(prefix: Path) -> set[str]:
            return {e["_path"] for e in json.loads((prefix / "info" / "paths.json").read_text())["paths"]}

        if listed(original) != listed(rebuilt):
            failures.append(f"file list differs: {sorted(listed(original) ^ listed(rebuilt))}")
        print(f"{len(listed(rebuilt))} paths compared")

        total = 0
        for library in shared_libraries(original):
            counterpart = rebuilt / library.relative_to(original)
            old, new = exported_symbols(library), exported_symbols(counterpart)
            total += len(new)
            if old != new:
                failures.append(f"{library.name}: exports differ {sorted(old ^ new)[:20]}")
            print(f"{library.relative_to(original)}: {len(new)} exported symbols match")
        print(f"{total} exported symbols compared")

    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(1)
    print("runtime requirements, run exports, file list and exports match the original")


if __name__ == "__main__":
    main()
