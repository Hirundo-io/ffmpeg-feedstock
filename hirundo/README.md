# FFmpeg 9.1.0 security rebuild

This branch rebuilds conda-forge's FFmpeg 9.1.0 GPL packages for Linux x86-64
(`gpl_h6aad29e_902`, CUDA 13 headers variant) and Apple Silicon (`gpl_hc5df374_102`)
with upstream security fixes that 9.1 does not contain yet.

`prepare.py` downloads the original archive, checks its SHA-256 and copies the
recipe that conda-build stored in it. That recipe pins every build and host input
to the exact package used by conda-forge, so the rebuild keeps the original
runtime requirements. It adds the patches in `patches/`, build 903 (Linux) or 103
(macOS) with a `gpl_hirundo_` build string, and `run_test.sh`.

`build.sh` runs on a native GitHub runner with conda-build 26.9.1 from
`tools/pixi.lock`. On macOS it installs the MacOSX 11.0 SDK that the original
used. `compare.py` then requires identical runtime requirements, run exports,
file list and exported symbols of every shared library. The workflow pushes a
new `packages/` branch only after both builds pass.

| Patch | CVE | Upstream change |
| --- | --- | --- |
| 01–19 | CVE-2026-151018 to CVE-2026-151045 | One upstream commit each, as cited by its CVE record (libavfilter) |
| 20 | CVE-2026-150646 | [51515b2](https://github.com/FFmpeg/FFmpeg/commit/51515b27e49f5e18656eb44e42c7555847824b1f) bounds bicubic B and C to [0, 1] in `filters.c` |
| 21 | CVE-2026-150646 | Applies the same bounds in the legacy `initFilter()` path that the CVE record cites |

`tests/swscale_bicubic_params.c` reproduces CVE-2026-150646 against a static
libswscale. With AddressSanitizer, B=0 and C=60 crash in
`yuv2rgb_X_c_template()` on unpatched 9.1. With patch 21 the context is refused,
and in-range values such as the default C=0.6, B=C=1/3 and B=C=1 still scale.

[CVE-2026-141533](https://github.com/FFmpeg/FFmpeg/commit/16d1c045924fc6d42bdca45bc6db22d5ba3ab8f8)
needs no patch. Its record covers unreleased commits before 9.1, and 9.1 already
contains the fix as [6316285](https://github.com/FFmpeg/FFmpeg/commit/63162850e598572c9239dabd2884a331cc50bfe0).
