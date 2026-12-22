"""Decode every file in tests/audio with TorchCodec and the FFmpeg installed next to Python.

Each file holds half a second of a 440 Hz tone. The test also checks which FFmpeg libraries
were loaded, that video is refused, and that the CVE-2026-150646 bounds are enforced.
"""

import ctypes
import re
import sys
from importlib.metadata import version
from pathlib import Path

import torch
from torchcodec.decoders import AudioDecoder, VideoDecoder

AUDIO = Path(__file__).resolve().parent / "audio"
LIB = Path(sys.prefix).resolve() / "lib"
SAMPLE_RATE = 16000
SWS_BICUBIC = 4
MACOS = sys.platform == "darwin"
FFMPEG_LIBRARY = re.compile(r"lib(avcodec|avdevice|avfilter|avformat|avutil|swresample|swscale)\.")


def loaded_ffmpeg() -> set[Path]:
    if MACOS:
        dyld = ctypes.CDLL(None)
        dyld._dyld_get_image_name.restype = ctypes.c_char_p
        paths = {dyld._dyld_get_image_name(i).decode() for i in range(dyld._dyld_image_count())}
    else:
        paths = {line.split()[-1] for line in Path("/proc/self/maps").read_text().splitlines()}
    return {Path(p).resolve() for p in paths if FFMPEG_LIBRARY.match(Path(p).name)}


def check_tone(file: Path, source: Path | bytes) -> None:
    decoder = AudioDecoder(source, sample_rate=SAMPLE_RATE, num_channels=1)
    samples = decoder.get_all_samples().data[0]
    seconds = len(samples) / SAMPLE_RATE
    peak = torch.fft.rfft(samples).abs().argmax().item() / seconds
    if not 0.4 < seconds < 0.65 or abs(peak - 440) > 5:
        raise SystemExit(f"{file.name}: {seconds:.2f} s, peak {peak:.0f} Hz")
    print(f"{file.name}: codec {decoder.metadata.codec}, {seconds:.2f} s, peak {peak:.0f} Hz")


def check_video_is_refused(file: Path) -> None:
    try:
        VideoDecoder(file)[0]
    except (RuntimeError, ValueError):
        print("video decoding is refused")
        return
    raise SystemExit("a video stream was decoded")


def check_bicubic_bounds() -> None:
    suffix = "10.dylib" if MACOS else "so.10"
    swscale = ctypes.CDLL(str(LIB / f"libswscale.{suffix}"))
    avutil = ctypes.CDLL(str(LIB / ("libavutil.61.dylib" if MACOS else "libavutil.so.61")))
    pixel_format = avutil.av_get_pix_fmt
    pixel_format.argtypes = [ctypes.c_char_p]
    create = swscale.sws_getContext
    create.restype = ctypes.c_void_p
    create.argtypes = [ctypes.c_int] * 7 + [ctypes.c_void_p] * 2 + [ctypes.POINTER(ctypes.c_double)]
    source, target = pixel_format(b"yuv420p"), pixel_format(b"rgb4")
    for b, c, accepted in ((0, 0.6, True), (1, 1, True), (0, 60, False), (-1, 0.5, False), (3, 0, False)):
        parameters = (ctypes.c_double * 2)(b, c)
        context = create(64, 64, source, 160, 160, target, SWS_BICUBIC, None, None, parameters)
        if bool(context) != accepted:
            raise SystemExit(f"CVE-2026-150646: B={b} C={c} accepted={bool(context)}")
    print("CVE-2026-150646: out-of-range bicubic parameters are refused")


def main() -> None:
    print(f"Python {sys.version.split()[0]}, torch {version('torch')}, torchcodec {version('torchcodec')}")
    files = sorted(AUDIO.iterdir())
    for file in files:
        check_tone(file, file)
        check_tone(file, file.read_bytes())
    check_video_is_refused(AUDIO / "video.mp4")
    check_bicubic_bounds()
    libraries = loaded_ffmpeg()
    if len(libraries) != 7 or any(path.parent != LIB for path in libraries):
        raise SystemExit(f"unexpected FFmpeg libraries: {sorted(map(str, libraries))}")
    print(f"{len(files)} files decoded from disk and memory with the packaged FFmpeg")


if __name__ == "__main__":
    main()
