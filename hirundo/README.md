# FFmpeg 9.1.0 for audio decoding only

This branch builds a small FFmpeg 9.1.0 for Linux x86-64 and Apple Silicon. It decodes audio
through the FFmpeg libraries that TorchCodec links to, and nothing else. It keeps the
security patches of the `hirundo-9.1.0-cves` branch, which rebuilds the full GPL packages.

| | Linux | macOS |
| --- | --- | --- |
| Build string | `lgpl_hirundo_audio_910` | `lgpl_hirundo_audio_110` |
| Requirements | bzip2, libzlib, libgcc | bzip2, libzlib |

- **Included:** AAC, ALAC, FLAC, MP2, MP3, Opus, Vorbis, WMA, PCM and two ADPCM decoders, with
  the AAC, AIFF, ASF, CAF, FLAC, Matroska/WebM, MP4/MOV, MP3, Ogg, W64 and WAV readers.
- **Not included:** video and subtitle decoders, every encoder and muxer, network protocols,
  capture and playback devices, and all external libraries except bzip2 and zlib.
- **License:** LGPL 2.1 or later. GPL components are disabled.

## How it is built

`prepare.py` downloads conda-forge's archive, checks its SHA-256 and copies the recipe that
conda-build stored in it. The source and compilers stay pinned to what conda-forge used. It
adds `patches/`, replaces the configure step with `build_audio.sh`, and keeps only the
requirements named in `sources.json`.

`build.sh` runs on a native GitHub runner with conda-build 26.9.1 from `tools/pixi.lock`. On
macOS it installs the MacOSX 11.0 SDK that the original used. Three checks must pass:

- `run_test.sh` lists the built components and fails on anything unexpected.
- `compare.py` compares the archive with conda-forge's: requirements, linked libraries, files
  and exported symbols.
- `tests/decode_formats.py` installs the archive with Python 3.14.11 and decodes every file in
  `tests/audio` through TorchCodec 0.16.0. The files are generated 440 Hz tones.

The workflow pushes a new `packages/` branch only after both builds pass.

## Security advisories

`advisories.json` records, for each of 25 FFmpeg advisories, how it is resolved and whether
the affected source file is compiled. It is copied into the published `provenance.json`.

| Advisories | Resolution |
| --- | --- |
| CVE-2026-151018 to CVE-2026-151045 (19) | Patches 01–19, one upstream commit each. All are in libavfilter. Only `vf_hflip.c` (CVE-2026-151033) is compiled |
| CVE-2026-150646 | Patches 20 and 21, in libswscale. [51515b2](https://github.com/FFmpeg/FFmpeg/commit/51515b27e49f5e18656eb44e42c7555847824b1f) bounds bicubic B and C, and patch 21 applies the same bounds in the legacy scaler |
| CVE-2026-135722, CVE-2026-135730, CVE-2026-141533, CVE-2026-145314 | Fixed in the 9.1 release. Only `exif.c` (CVE-2026-141533) is compiled |
| CVE-2026-135733 | Not applicable: the ZeroMQ filters are not built |

`tests/swscale_bicubic_params.c` reproduces CVE-2026-150646 against a static libswscale.
