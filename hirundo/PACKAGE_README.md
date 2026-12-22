# FFmpeg 9.1.0 for audio decoding only

These archives contain FFmpeg 9.1.0 for Linux x86-64 and Apple Silicon, built to decode audio
and nothing else. They have no video or subtitle decoders, encoders, network access or device
support, and are licensed under LGPL 2.1 or later. They are maintained separately from
conda-forge and are not a replacement for its full FFmpeg package.

They include the upstream fixes for 20 CVEs that 9.1 does not contain yet.
[provenance.json](provenance.json) records how each known advisory is resolved, the
conda-forge archives that the recipes come from, the patches, the recipe commit and the build
run.

Each archive was built natively with the compilers that conda-forge used. In each platform's
folder, `compare.txt` lists its requirements and linked libraries, and `decode.txt` shows the
decoding test through TorchCodec. The archives have SHA-256 checksums and no independent
signature. Pin them by full commit ID and SHA-256, and resolve dependencies from conda-forge.
