"""Stage rebuilt FFmpeg archives as a static Conda channel with provenance."""

import argparse
import hashlib
import io
import json
import os
import shutil
import tarfile
import zipfile
from pathlib import Path

from compression import zstd

from prepare import CHANNEL, HERE


def digest(path: Path, algorithm: str) -> str:
    return hashlib.new(algorithm, path.read_bytes()).hexdigest()


def index_json(archive: Path) -> dict:
    with zipfile.ZipFile(archive) as outer:
        info = next(n for n in outer.namelist() if n.startswith("info-"))
        data = zstd.decompress(outer.read(info))
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        member = tar.extractfile("info/index.json")
        assert member is not None
        return json.load(member)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True, help="one folder per subdir")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    sources = json.loads((HERE / "sources.json").read_text())
    args.out.mkdir(parents=True)
    empty = {"info": {"subdir": "noarch"}, "packages": {}, "packages.conda": {}, "repodata_version": 1}
    (args.out / "noarch").mkdir()
    (args.out / "noarch" / "repodata.json").write_text(json.dumps(empty, indent=2) + "\n")
    sums, archives = [], []
    for subdir, source in sorted(sources.items()):
        (archive,) = (args.results / subdir).glob("ffmpeg-9.1.0-*.conda")
        target = args.out / subdir / archive.name
        target.parent.mkdir()
        shutil.copy2(archive, target)
        for report in ("compare.txt", "decode.txt"):
            shutil.copy2(args.results / subdir / report, args.out / subdir / report)
        record = index_json(target) | {
            "md5": digest(target, "md5"),
            "sha256": digest(target, "sha256"),
            "size": target.stat().st_size,
        }
        if record["build"] != source["build_string"]:
            raise SystemExit(f"{archive.name} is not build {source['build_string']}")
        repodata = {"info": {"subdir": subdir}, "packages": {}, "packages.conda": {archive.name: record}, "repodata_version": 1}
        (args.out / subdir / "repodata.json").write_text(json.dumps(repodata, indent=2, sort_keys=True) + "\n")
        sums.append(f"{record['sha256']}  {subdir}/{archive.name}")
        archives.append(
            {
                "archive": f"{subdir}/{archive.name}",
                "sha256": record["sha256"],
                "original_archive": f"{CHANNEL}/{subdir}/{source['archive']}",
                "original_sha256": source["sha256"],
            }
        )
    (args.out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    server, repository, run_id, commit = (
        os.environ["GITHUB_SERVER_URL"],
        os.environ["GITHUB_REPOSITORY"],
        os.environ["GITHUB_RUN_ID"],
        os.environ["GITHUB_SHA"],
    )
    provenance = {
        "advisories": json.loads((HERE / "advisories.json").read_text()),
        "archives": archives,
        "build_run": f"{server}/{repository}/actions/runs/{run_id}",
        "patches": sorted(p.name for p in (HERE / "patches").glob("*.patch")),
        "recipe": f"{server}/{repository}/tree/{commit}/hirundo",
    }
    (args.out / "provenance.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    shutil.copy2(HERE / "PACKAGE_README.md", args.out / "README.md")
    shutil.copy2(HERE.parent / "LICENSE.txt", args.out / "LICENSE.txt")


if __name__ == "__main__":
    main()
