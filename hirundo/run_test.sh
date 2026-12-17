#!/bin/bash
# Checks for the Hirundo security rebuild. conda-build runs this after the recipe's own test commands.
set -euxo pipefail

# CVE-2026-150646: bicubic B and C outside [0, 1] must be rejected, in range must work.
ffmpeg -hide_banner -v error -f lavfi -i testsrc2=s=64x64:d=0.2 \
  -vf scale=160:160:flags=bicubic:param0=0:param1=0.6,format=rgb4 -f null -
for params in "param0=0:param1=60" "param0=-1:param1=0.5" "param0=3:param1=0"; do
  if ffmpeg -hide_banner -v error -f lavfi -i testsrc2=s=64x64:d=0.2 \
      -vf "scale=160:160:flags=bicubic:$params,format=rgb4" -f null - ; then
    echo "bicubic $params was accepted" >&2
    exit 1
  fi
done

# Patched audio filters still run, and audio round-trips losslessly.
ffmpeg -hide_banner -v error -f lavfi -i sine=frequency=440:sample_rate=16000:duration=1 \
  -af tremolo,vibrato -f null -
ffmpeg -hide_banner -v error -f lavfi -i sine=frequency=440:sample_rate=16000:duration=1 \
  -c:a pcm_s16le input.wav
ffmpeg -hide_banner -v error -i input.wav -c:a flac roundtrip.flac
test "$(ffmpeg -v error -i input.wav -f md5 -)" = "$(ffmpeg -v error -i roundtrip.flac -f md5 -)"
