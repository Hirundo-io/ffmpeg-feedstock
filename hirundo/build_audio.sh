#!/bin/bash
# Configure FFmpeg for audio decoding only. prepare.py installs this as the recipe's build.sh.
set -ex

# conda-build's SUBDIR changes how FFmpeg's makefiles behave.
unset SUBDIR

if [[ "${target_platform}" == osx-* ]]; then
  # https://github.com/conda-forge/ffmpeg-feedstock/pull/115
  sed -i.bak s/-Wl,-single_module// configure
fi

join() { local IFS=,; echo "$*"; }

demuxers=(aac aiff asf caf flac matroska mov mp3 ogg w64 wav)
decoders=(
  aac aac_latm alac flac mp2 mp2float mp3 mp3float opus vorbis
  wmalossless wmapro wmav1 wmav2 wmavoice
  adpcm_ima_wav adpcm_ms pcm_alaw pcm_mulaw pcm_s8 pcm_u8
  pcm_f32be pcm_f32le pcm_f64be pcm_f64le
  pcm_s16be pcm_s16le pcm_s24be pcm_s24le pcm_s32be pcm_s32le
)
parsers=(aac aac_latm flac mpegaudio opus vorbis)
filters=(abuffer abuffersink aformat anull aresample atrim buffer buffersink format null scale)

# --disable-autodetect keeps out every library that is not named here. All seven shared
# libraries stay because TorchCodec links to each of them.
./configure \
  --prefix="${PREFIX}" \
  --cc="${CC}" \
  --cxx="${CXX}" \
  --nm="${NM}" \
  --ar="${AR}" \
  --pkg-config="${BUILD_PREFIX}/bin/pkg-config" \
  --disable-autodetect \
  --disable-everything \
  --disable-doc \
  --disable-ffplay \
  --disable-network \
  --disable-gpl \
  --disable-static \
  --enable-shared \
  --enable-pic \
  --enable-pthreads \
  --enable-hardcoded-tables \
  --enable-bzlib \
  --enable-zlib \
  --enable-protocol=file,pipe \
  --enable-bsf=aac_adtstoasc,extract_extradata,null \
  --enable-demuxer="$(join "${demuxers[@]}")" \
  --enable-decoder="$(join "${decoders[@]}")" \
  --enable-parser="$(join "${parsers[@]}")" \
  --enable-filter="$(join "${filters[@]}")" \
  || { cat ffbuild/config.log; exit 1; }

make -j"${CPU_COUNT}"
make install
