#!/usr/bin/env bash
# Rebuild FFmpeg 9.1.0 for one subdir on a native runner. Pixi 0.84.1 must be on PATH.
# Usage: hirundo/build.sh SUBDIR
set -euo pipefail
subdir=$1
root=$(pwd)
(cd hirundo/tools && pixi install --locked)
export PATH="$root/hirundo/tools/.pixi/envs/default/bin:$PATH"
conda-build --version | grep -F 26.9.1

if [[ $subdir == osx-arm64 ]]; then
  test "$(uname -sm)" = "Darwin arm64"
  # conda-forge built the original against the 11.0 SDK at this path.
  curl --proto '=https' -fsSL --retry 2 -o sdk.tar.xz \
    https://github.com/phracker/MacOSX-SDKs/releases/download/11.3/MacOSX11.0.sdk.tar.xz
  echo "d3feee3ef9c6016b526e1901013f264467bb927865a03422a9cb925991cc9783  sdk.tar.xz" | shasum -a 256 -c -
  sudo mkdir -p /opt/conda-sdks && sudo tar -xf sdk.tar.xz -C /opt/conda-sdks
  rm sdk.tar.xz
else
  test "$(uname -sm)" = "Linux x86_64"
fi

python -E -s hirundo/prepare.py --subdir "$subdir" --out build/recipe --cache build/cache
CPU_COUNT=$(getconf _NPROCESSORS_ONLN)
export CONDA_PKGS_DIRS="$root/build/pkgs" CONDA_SOLVER=libmamba CPU_COUNT
conda-build --no-anaconda-upload --override-channels -c conda-forge \
  --croot "$root/build/croot" -m build/recipe/conda_build_config.yaml build/recipe
mkdir -p result
cp build/croot/"$subdir"/ffmpeg-9.1.0-*.conda result/
python -E -s hirundo/compare.py --subdir "$subdir" --cache build/cache result/ffmpeg-9.1.0-*.conda | tee result/compare.txt
