"""Turn conda-forge's FFmpeg 9.1.0 GPL build into a patched, audio-only recipe.

The recipe is the one conda-build stored inside the published archive, with
every build and host input pinned to the exact package that produced it. This
keeps its source, patches and compilers, adds the security patches, and replaces
the configure step, tests and license. `sources.json` names the few host and
runtime requirements that remain.

    pixi exec -s python==3.14.11 -s conda-package-handling -s pyyaml -- \
        python -E -s hirundo/prepare.py --subdir linux-64 --out build/recipe
"""

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

import yaml
from conda_package_handling import api

HERE = Path(__file__).resolve().parent
CHANNEL = "https://conda.anaconda.org/conda-forge"
LAST_PATCH = "patches/0007-dnn_backend_openvino-use-int64_t-for-ov_shape_t-dims.patch"


def fetch(subdir: str, source: dict, cache: Path) -> Path:
    archive = cache / subdir / source["archive"]
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(f"{CHANNEL}/{subdir}/{source['archive']}", archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != source["sha256"]:
        raise SystemExit(f"{archive} does not match {source['sha256']}")
    return archive


def select(requirements: list[str], names: list[str]) -> list[str]:
    kept = [r for r in requirements if r.split()[0] in names]
    if sorted(r.split()[0] for r in kept) != sorted(names):
        raise SystemExit(f"expected {names} in the stored recipe, found {kept}")
    return kept


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subdir", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    args = parser.parse_args()

    source = json.loads((HERE / "sources.json").read_text())[args.subdir]
    archive = fetch(args.subdir, source, args.cache)
    with tempfile.TemporaryDirectory() as tmp:
        api.extract(str(archive), dest_dir=tmp, components="info")
        if args.out.exists():
            shutil.rmtree(args.out)
        shutil.copytree(Path(tmp) / "info" / "recipe", args.out)

    patches = sorted((HERE / "patches").glob("*.patch"))
    shutil.copytree(HERE / "patches", args.out / "patches" / "hirundo")
    shutil.copy2(HERE / "run_test.sh", args.out / "run_test.sh")
    shutil.copy2(HERE / "build_audio.sh", args.out / "build.sh")
    (args.out / "bld.bat").unlink()
    (args.out / "meta.yaml.template").unlink()

    meta_file = args.out / "meta.yaml"
    meta = yaml.safe_load(meta_file.read_text())
    if meta["source"]["patches"][-1] != LAST_PATCH:
        raise SystemExit(f"expected {LAST_PATCH} last in the stored recipe")
    meta["source"]["patches"] += [f"patches/hirundo/{p.name}" for p in patches]
    meta["build"]["number"] = source["build_number"]
    meta["build"]["string"] = source["build_string"]
    del meta["build"]["ignore_run_exports_from"]
    requirements = meta["requirements"]
    for section in ("host", "run"):
        requirements[section] = select(requirements[section], source[section])
    requirements.pop("run_constrained", None)
    meta["test"] = {"commands": ["ffmpeg --help", "ffprobe -version"]}
    meta["about"] |= {
        "license": "LGPL-2.1-or-later",
        "license_family": "LGPL",
        "license_file": ["COPYING.LGPLv2.1", "LICENSE.md"],
        "summary": "FFmpeg libraries for audio decoding only, with security fixes",
    }
    meta["extra"] = {
        "final": True,
        "copy_test_source_files": True,
        "remote_url": "https://github.com/Hirundo-io/ffmpeg-feedstock",
    }
    meta_file.write_text(yaml.safe_dump(meta, sort_keys=False, width=200))
    print(f"{args.out}: {len(patches)} patches, build {source['build_string']}")


if __name__ == "__main__":
    main()
