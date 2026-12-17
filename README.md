# FFmpeg 9.1.0 security rebuild for Linux x86-64 and Apple Silicon

These archives rebuild conda-forge's FFmpeg 9.1.0 GPL packages with the upstream
fixes for 20 CVEs that 9.1 does not contain yet. They are maintained separately
from conda-forge. Return to conda-forge once it publishes a release with the
fixes.

Each archive was built natively from the recipe stored in the original package,
with every build and host input pinned to the same package versions.
`compare.txt` shows that runtime requirements, run exports, the file list and
all exported symbols match the original. [provenance.json](provenance.json)
records the original archives, the patches, the recipe commit and the build run.
The archives have SHA-256 checksums and no independent signature. Pin them by
full commit ID and SHA-256, and resolve dependencies from conda-forge.
