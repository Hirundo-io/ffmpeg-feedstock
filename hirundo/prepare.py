"""Turn conda-forge's FFmpeg 9.1.0 GPL build into a patched rebuild recipe.

The recipe is the one conda-build stored inside the published archive, with
every build and host input pinned to the exact package that produced it. The
rebuild adds the security patches, a new build number and extra tests, so its
runtime requirements stay identical to the original.

    pixi exec -s python==3.14.11 -s conda-package-handling -- \
        python -E -s hirundo/prepare.py --subdir linux-64 --out build/recipe
"""

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

from conda_package_handling import api

HERE = Path(__file__).resolve().parent
CHANNEL = "https://conda.anaconda.org/conda-forge"
LAST_PATCH = "    - patches/0007-dnn_backend_openvino-use-int64_t-for-ov_shape_t-dims.patch\n"


def fetch(subdir: str, source: dict, cache: Path) -> Path:
    archive = cache / subdir / source["archive"]
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(f"{CHANNEL}/{subdir}/{source['archive']}", archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != source["sha256"]:
        raise SystemExit(f"{archive} does not match {source['sha256']}")
    return archive


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"expected one {old!r} in the stored recipe")
    return text.replace(old, new)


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

    meta_file = args.out / "meta.yaml"
    meta = meta_file.read_text()
    original_number = source["build_number"] - 1
    original_string = source["archive"].removeprefix("ffmpeg-9.1.0-").removesuffix(".conda")
    meta = replace_once(meta, LAST_PATCH, LAST_PATCH + "".join(f"    - patches/hirundo/{p.name}\n" for p in patches))
    meta = replace_once(meta, f"  number: '{original_number}'\n", f"  number: '{source['build_number']}'\n")
    meta = replace_once(meta, f"  string: {original_string}\n", f"  string: {source['build_string']}\n")
    meta_file.write_text(meta)
    print(f"{args.out}: {len(patches)} patches, build {source['build_string']}")


if __name__ == "__main__":
    main()
