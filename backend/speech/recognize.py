"""Speech of one film to timed cues. The model itself runs in worker.py."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from languages import NAMES
from runtime import child
from speech import models
from speech.voice import RATE
from video.ffmpeg import binary

BACKEND = Path(__file__).resolve().parents[1]


def extract(path, track, audio, cancel):
    """One track as mono sound, at the rate the models expect."""
    args = [binary("ffmpeg"), "-nostdin", "-v", "error", "-protocol_whitelist", "file"]
    args += ["-i", str(path), "-map", f"0:a:{track}", "-af", "aresample=async=1:first_pts=0"]
    args += ["-ac", "1", "-ar", str(RATE), str(audio)]
    with child(args, cancel, stderr=subprocess.DEVNULL) as proc:
        if proc.wait():
            raise ValueError("Không đọc được luồng âm thanh đã chọn.")


def cue(number, a, b, text, conf):
    blank = {"full": "", "vi": "", "locked": False}
    return {"id": number, "a": a, "b": b, "ja": text, **blank, "conf": conf}


def recognize(path, track, duration, cancel, report, identifier="", language=""):
    """Cues of a film, and what made them. Without a language the film itself decides."""
    identifier, language = models.choose(identifier, language)
    with TemporaryDirectory(prefix="subtitle-audio-") as tmp:
        audio, errors = Path(tmp) / "mono.wav", Path(tmp) / "error.log"
        report("Đang tách tiếng", 0)
        extract(path, track, audio, cancel)
        for device in ("cuda", "cpu"):
            used = {"asr": identifier, "lang": language, "device": device}
            label = "Đang nạp model chép lời" if language else "Đang nghe để nhận ngôn ngữ"
            report(label, 0)
            command = [sys.executable, "-B", "-m", "speech.worker", str(audio), device]
            command += [identifier, language]
            cues = []
            with (
                errors.open("wb") as log,
                child(command, cancel, cwd=BACKEND, stdout=subprocess.PIPE, stderr=log) as proc,
            ):
                for line in proc.stdout:
                    if cancel.is_set():
                        raise InterruptedError
                    found = json.loads(line)
                    if isinstance(found, dict):
                        used |= found
                        label = f"Đang chép lời tiếng {NAMES[found['lang']]}"
                        label += "" if device == "cuda" else " · chạy bằng CPU nên chậm"
                        report(label, 0)
                    elif isinstance(found, list):
                        a, b, text, conf = found
                        b = min(b, duration)
                        if b > a >= 0 and text:
                            cues.append(cue(len(cues) + 1, a, b, text, conf))
                    else:
                        report(label, min(1, found))
                if cancel.is_set():
                    raise InterruptedError
                if proc.wait() == 0:
                    if not cues:
                        raise ValueError("Không tìm thấy lời thoại. Hãy kiểm tra luồng tiếng.")
                    return cues, used
            error = errors.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        reason = error[-1][:240] if error else "Kiểm tra thư viện CUDA."
        raise RuntimeError("Không chép được lời. " + reason)
