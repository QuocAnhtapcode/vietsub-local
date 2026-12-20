"""Programs and fonts that are too big for Git. Each is one exact version, checked by its hash."""

import hashlib
import shutil
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from runtime import HOME, LLAMA
from video.ffmpeg import binary
from video.subtitles import FONT_FILES, font_path

LLAMA_CPP = "https://github.com/ggml-org/llama.cpp/releases/download/b13543/"
FFPROBE = "https://github.com/ffbinaries/ffbinaries-prebuilt/releases/download/v6.1/"
NOTO = (
    "https://raw.githubusercontent.com/notofonts/noto-cjk/f8d157532fbfaeda587e826d4cd5b21a49186f7c/"
)


@dataclass(frozen=True)
class Download:
    label: str
    url: str
    sha256: str
    folder: Path  # Archives are unpacked here.


LLAMA_FILES = [
    Download(
        "llama.cpp",
        LLAMA_CPP + "llama-b13543-bin-win-cuda-12.4-x64.zip",
        "a2672b1d80978858c643e3869c83711c065bdbacbd9c0693bb7fe3cfb09dc01c",
        HOME / "tools" / "llama",
    ),
    Download(
        "CUDA cho llama.cpp",
        LLAMA_CPP + "cudart-llama-bin-win-cuda-12.4-x64.zip",
        "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6",
        HOME / "tools" / "llama",
    ),
]
FFPROBE_FILE = Download(
    "FFprobe",
    FFPROBE + "ffprobe-6.1-win-64.zip",
    "3c0ea2856cf65edff23a2d4e76b1ceabba65fe8b1bed684ee2eeba24aa9427c3",
    HOME / "tools",
)
FONT_DOWNLOADS = {
    "Noto Sans JP": Download(
        "Noto Sans JP",
        NOTO + "Sans/Variable/TTF/Subset/NotoSansJP-VF.ttf",
        "f4b373b226668ee33a6e54b02823dcd2d1209f17159f777421ae8c2275160369",
        HOME / "fonts",
    ),
    "Noto Serif JP": Download(
        "Noto Serif JP",
        NOTO + "Serif/Variable/TTF/Subset/NotoSerifJP-VF.ttf",
        "99999f906b3793c7c97661a05ef9d53488d488604683b308c756d084b71df7d1",
        HOME / "fonts",
    ),
}


def missing():
    """What this machine still needs. Copies installed elsewhere are used as they are."""
    needed = [] if LLAMA.is_file() else [*LLAMA_FILES]
    try:
        binary("ffprobe")
    except RuntimeError:
        needed.append(FFPROBE_FILE)
    for name in FONT_FILES:
        try:
            font_path(name)
        except ValueError:
            needed.append(FONT_DOWNLOADS[name])
    return needed


def fetch(url, path, sha256):
    """Save one file, or raise when it is not exactly the expected one."""
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as reply, path.open("wb") as file:
        total = int(reply.headers.get("Content-Length") or 0)
        done = shown = 0
        while block := reply.read(1 << 20):
            file.write(block)
            digest.update(block)
            done += len(block)
            if total and done * 10 // total > shown:
                shown = done * 10 // total
                print(f"  {shown * 10}%", flush=True)
    if digest.hexdigest() != sha256:
        raise OSError("tệp tải về không đúng mã SHA-256")


def install(wanted, tries=3):
    """Download everything first, then put it in place, so a broken network leaves no halves."""
    if not wanted:
        return
    (HOME / "tools").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME / "tools", prefix=".download-") as work:
        ready = []
        for number, item in enumerate(wanted):
            print(item.label, flush=True)
            name = item.url.rsplit("/", 1)[1]
            path = Path(work) / f"{number}-{name}"
            for attempt in range(1, tries + 1):
                try:
                    fetch(item.url, path, item.sha256)
                    break
                except OSError as error:
                    if attempt == tries:
                        raise RuntimeError(f"Không tải được {item.label}: {error}") from error
                    print(f"  Thử lại: {error}", flush=True)
                    time.sleep(attempt * 3)
            ready.append((item, name, path))
        for item, name, path in reversed(ready):  # llama-server.exe itself comes last.
            item.folder.mkdir(parents=True, exist_ok=True)
            if path.suffix == ".zip":
                with zipfile.ZipFile(path) as archive:
                    archive.extractall(item.folder)
            else:
                shutil.move(path, item.folder / name)
