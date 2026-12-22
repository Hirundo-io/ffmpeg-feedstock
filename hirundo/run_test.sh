#!/bin/bash
# Checks that the package decodes audio and nothing else. conda-build runs this after the
# recipe's own test commands. The decoding tests are in tests/decode_formats.py.
set -euxo pipefail

listed() { ffmpeg -hide_banner "-$1" | sed -n "s/^ *$2 \{1,\}\([a-z0-9_]\{1,\}\).*/\1/p" | sort; }

ffmpeg -hide_banner -L | grep "GNU Lesser General Public"
ffmpeg -hide_banner -buildconf | grep -- --disable-gpl

# No encoders, video or subtitle decoders, devices or network protocols.
test -z "$(listed encoders '[AVS][F.][S.][X.][B.][D.]')"
test -z "$(listed decoders '[VS][F.][S.][X.][B.][D.]')"
test -z "$(ffmpeg -hide_banner -devices | sed '1,/---/d')"
test "$(ffmpeg -hide_banner -protocols | grep -c '^  ')" = 4

test "$(listed decoders 'A[F.][S.][X.][B.][D.]' | wc -l)" -eq 31
for codec in aac alac flac mp3 opus pcm_s16le vorbis wmav1 wmav2; do
  listed decoders 'A[F.][S.][X.][B.][D.]' | grep -x "$codec"
done

# Of the filters with a security patch, only hflip is built: the ffmpeg command requires it.
# advisories.json relies on this list and on the empty ones above.
filters="$(ffmpeg -hide_banner -filters | sed -n 's/^ [T.][S.] \([a-z0-9_]\{1,\}\) .*/\1/p' | sort | xargs)"
test "$filters" = "abuffer abuffersink aformat alphamerge anull aresample atrim buffer buffersink crop format hflip null rotate scale transpose trim vflip"
test -z "$(ffmpeg -hide_banner -muxers | sed '1,/--/d')"
demuxers="$(ffmpeg -hide_banner -demuxers | sed '1,/--/d' | awk '{print $2}' | sort | xargs)"
test "$demuxers" = "aac aiff asf caf flac matroska,webm mov,mp4,m4a,3gp,3g2,mj2 mp3 ogg w64 wav"
