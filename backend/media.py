"""Decode uploads into one predictable format before serving or analysing them."""

import subprocess
from pathlib import Path

import av
import imageio_ffmpeg

from .config import MAX_SECONDS
from .models import ClipError


def container(header: bytes):
    if header[4:8] == b"ftyp":
        return "mov"
    if header.startswith(b"\x1aE\xdf\xa3"):
        return "matroska"
    raise ClipError("Choose an MP4, MOV or WebM video.")


def ffmpeg(*args, timeout=150):
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            *map(str, args),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=timeout,
    )


def normalize(folder: Path):
    """Cap decoded length even for MediaRecorder blobs without duration metadata."""
    source = folder / "upload"
    clip = folder / "clip.mp4"
    with source.open("rb") as f:
        fmt = container(f.read(16))
    try:
        ffmpeg(
            "-protocol_whitelist",
            "file",
            "-f",
            fmt,
            "-max_pixels",
            "10000000",
            "-threads",
            2,
            "-i",
            source,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-t",
            MAX_SECONDS + 1,
            "-vf",
            "fps=24,scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
            "-c:v",
            "libx264",
            "-threads",
            2,
            "-preset",
            "veryfast",
            "-crf",
            23,
            "-pix_fmt",
            "yuv420p",
            "-maxrate",
            "4500k",
            "-bufsize",
            "9M",
            "-c:a",
            "aac",
            "-ar",
            16000,
            "-ac",
            1,
            "-movflags",
            "+faststart",
            clip,
        )
        with av.open(str(clip)) as video:
            duration = (video.duration or 0) / av.time_base
            if not video.streams.video or duration < 0.4:
                raise ClipError("No usable video. Record at least half a second.")
            if duration > MAX_SECONDS + 0.02:
                limit_label = (
                    f"{MAX_SECONDS // 60} minutes"
                    if MAX_SECONDS >= 60 and MAX_SECONDS % 60 == 0
                    else f"{MAX_SECONDS} seconds"
                )
                raise ClipError(f"This clip is longer than {limit_label}. Trim it and try again.")
            has_audio = bool(video.streams.audio)
        ffmpeg(
            "-i",
            clip,
            "-vf",
            "fps=1:start_time=0:round=up,scale=512:512:force_original_aspect_ratio=decrease",
            "-q:v",
            3,
            "-threads",
            1,
            "-start_number",
            0,
            folder / "frame_%03d.jpg",
        )
        if not (folder / "frame_000.jpg").is_file():
            raise ClipError("We could not extract any frames from the video.")
        return round(min(duration, MAX_SECONDS), 3), has_audio
    except (subprocess.SubprocessError, av.FFmpegError) as exc:
        raise ClipError(
            "This video could not be decoded. Try a shorter MP4 in H.264 format."
        ) from exc
    finally:
        source.unlink(missing_ok=True)


def extract_gesture_burst(
    clip: Path,
    folder: Path,
    step_idx: int,
    win_start: float,
    win_end: float,
    duration: float,
    count: int = 6,
) -> list[dict]:
    """Extract dense sub-second JPEG frames across a vague-gesture window."""
    if not clip.is_file() or duration <= 0.4 or step_idx > 99:
        return []
    lo = max(0.0, float(win_start))
    hi = min(max(0.1, duration - 0.05), max(lo + 0.5, float(win_end)))
    if hi <= lo:
        return []
    n = max(2, min(count, 8))
    span = max(0.5, hi - lo)
    fps = n / span
    pattern = folder / f"gesture_{step_idx:02d}_%02d.jpg"
    try:
        ffmpeg(
            "-ss",
            f"{lo:.3f}",
            "-t",
            f"{span:.3f}",
            "-i",
            clip,
            "-vf",
            f"fps={fps:.4f},scale=480:480:force_original_aspect_ratio=decrease",
            "-frames:v",
            n,
            "-q:v",
            3,
            "-threads",
            1,
            "-start_number",
            0,
            pattern,
            timeout=30,
        )
    except subprocess.SubprocessError:
        return []
    extracted = []
    step_t = span / max(1, n - 1)
    for idx in range(n):
        name = f"gesture_{step_idx:02d}_{idx:02d}.jpg"
        if (folder / name).is_file():
            t = min(duration - 0.05, round(lo + idx * step_t, 2))
            extracted.append({"file": name, "t": t})
    return extracted
