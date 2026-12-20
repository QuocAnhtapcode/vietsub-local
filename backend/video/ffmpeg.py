"""Find and run FFmpeg and FFprobe."""

import functools
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from runtime import HOME, NO_WINDOW, child

CODECS = ("h264_nvenc", "libx264")


@functools.lru_cache
def binary(name):
    local = HOME / "tools" / (name + ".exe")
    if local.is_file():
        return str(local)
    if name == "ffmpeg":
        try:
            import imageio_ffmpeg

            return imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            pass
    path = shutil.which(name)
    if path:
        return path
    if name == "ffprobe" and os.getenv("APPDATA"):
        existing = Path(os.environ["APPDATA"]) / "Splitter Studio" / "utils" / "ffmpeg"
        for candidate in sorted(existing.glob("*/ffprobe.exe"), reverse=True):
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError(
        f"Thiếu {name}. Đặt ffmpeg.exe và ffprobe.exe trong thư mục tools ở thư mục dự án."
    )


def capture(cmd, timeout=30):
    return subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
        timeout=timeout,
    )


@functools.lru_cache
def encoders():
    """Test the actual device and driver, not just FFmpeg's compiled encoder list."""
    available = []
    for codec in CODECS:
        try:
            result = capture(
                [
                    binary("ffmpeg"),
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=s=640x360:r=25",
                    "-frames:v",
                    "1",
                    "-c:v",
                    codec,
                    "-f",
                    "null",
                    "-",
                ]
            )
            if result.returncode == 0:
                available.append(codec)
        except (OSError, subprocess.TimeoutExpired):
            continue
    return available


def probe(path: Path):
    result = capture(
        [
            binary("ffprobe"),
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path.resolve()),
        ]
    )
    if result.returncode:
        raise ValueError("Không đọc được phim. Hãy kiểm tra định dạng và đường dẫn.")
    meta = json.loads(result.stdout)
    streams = meta["streams"]
    video = next(
        (
            v
            for v in streams
            if v["codec_type"] == "video" and not v.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    if not video:
        raise ValueError("Tệp không có luồng hình.")
    dur = float(meta.get("format", {}).get("duration", video.get("duration", 0)))
    if not math.isfinite(dur) or dur <= 0:
        raise ValueError("Không xác định được thời lượng phim.")
    width, height = int(video["width"]), int(video["height"])
    sar = video.get("sample_aspect_ratio", "1:1")
    if re.fullmatch(r"[1-9]\d*:[1-9]\d*", sar):
        a, b = map(int, sar.split(":"))
        width = round(width * a / b)
    side = video.get("side_data_list", [])
    rotation = next(
        (row["rotation"] for row in side if "rotation" in row),
        video.get("tags", {}).get("rotate", 0),
    )
    if int(float(rotation)) % 180:
        width, height = height, width
    hdr = video.get("color_transfer") in {"smpte2084", "arib-std-b67"} or any(
        "DOVI" in x.get("side_data_type", "") for x in side
    )
    audio = [s for s in streams if s["codec_type"] == "audio"]
    labels = []
    for i, stream in enumerate(audio):
        tags = stream.get("tags", {})
        labels.append(
            " · ".join(
                str(t)
                for t in (
                    str(i + 1),
                    tags.get("language"),
                    stream.get("codec_name"),
                    tags.get("title", "")[:60],
                )
                if t
            )
        )
    return {
        "duration": dur,
        "width": width,
        "height": height,
        "hdr": hdr,
        "audio": labels,
        "videoIndex": video["index"],
        "audioCodecs": [a.get("codec_name") for a in audio],
        "attachments": sum(s["codec_type"] == "attachment" for s in streams),
        "videoCodecs": [s.get("codec_name") for s in streams if s["codec_type"] == "video"],
        "subtitles": [s.get("codec_name") for s in streams if s["codec_type"] == "subtitle"],
    }


def run_ffmpeg(args, cwd, length, progress, cancel):
    """Run one encode or copy of `length` seconds, reporting per cent."""
    command = [binary("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-n", "-nostats"]
    command += ["-stats_period", "0.35", "-progress", "pipe:1", *args]
    with tempfile.TemporaryFile() as log:
        with child(command, cancel, cwd=cwd, stdout=subprocess.PIPE, stderr=log) as proc:
            for line in proc.stdout:
                name, _, value = line.strip().partition(b"=")
                if name == b"out_time_us" and value.isdigit():
                    progress(min(99.0, float(value) / 10000 / length))
            failed = proc.wait()
        if cancel.is_set():
            raise InterruptedError
        if failed:
            log.seek(0)
            message = log.read(2000).decode("utf-8", "replace")
            raise RuntimeError("FFmpeg không thể xuất phim. " + message[:560])
