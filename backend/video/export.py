"""Export a film with subtitles, or a 30 second trial of it."""

import os
import re
import tempfile
from pathlib import Path

from languages import TRACKS, spoken
from video.ffmpeg import encoders, probe, run_ffmpeg
from video.subtitles import FONTS, font_path, make_ass, make_srt, text_only


def options(raw):
    if not isinstance(raw, dict):
        raise TypeError("Thiếu thiết lập xuất phim.")
    s = {}

    def choice(k, allowed):
        v = raw.get(k, allowed[0])
        if v not in allowed:
            raise ValueError(f"Giá trị {k} không hợp lệ.")
        s[k] = v

    def number(k, default, low, high, whole=True):
        v = raw.get(k, default)
        if type(v) not in (int, float) or not low <= v <= high or (whole and v != int(v)):
            raise ValueError(f"Kiểm tra {k} trong khoảng {low}–{high}.")
        s[k] = int(v) if whole else v

    choice("mode", ("mp4", "soft"))
    choice("lang", ("vi", "ja", "both"))
    choice("defaultTrack", ("vi", "ja", "off"))
    choice("font", FONTS)
    choice("position", ("bottom", "middle", "top"))
    choice("align", ("center", "left", "right"))
    number("start", 0, 0, 3600000, False)
    number("offset", 0, -3600000, 3600000)
    number("size", 54, 18, 160)
    number("border", 3, 0, 12, False)
    number("shadow", 1, 0, 12, False)
    number("margin", 6, 0, 35)
    for key, default in [("color", "#ffffff"), ("borderColor", "#000000")]:
        v = raw.get(key, default)
        if not isinstance(v, str) or not re.fullmatch("#[0-9a-fA-F]{6}", v):
            raise ValueError("Mã màu không hợp lệ.")
        s[key] = v
    for key in ["bold", "italic"]:
        s[key] = raw.get(key, key == "bold") is True
    name = raw.get("name", "")
    if not isinstance(name, str) or len(name) > 150 or re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError("Kiểm tra tên tệp, không nhập đường dẫn.")
    s["name"] = name.strip(" .")
    if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", s["name"], re.IGNORECASE):
        raise ValueError("Tên tệp dành riêng cho Windows.")
    return s


def chosen_tracks(cues, s):
    """Languages that have any text, in the order they are added to the film."""
    wanted = ("vi", "ja") if s["lang"] == "both" else (s["lang"],)
    tracks = tuple(k for k in wanted if any(text_only(cue.get(k) or "") for cue in cues))
    if not tracks:
        raise ValueError("Không còn phụ đề trong ngôn ngữ đã chọn.")
    return tracks


def copy_args(cues, s, info, tracks, folder, duration):
    """FFmpeg arguments that add subtitle tracks and copy everything else as it is."""
    soft = s["mode"] == "soft"
    default = s["defaultTrack"]
    if default != "off" and default not in tracks:
        default = tracks[0]
    args = []
    for lang in tracks:
        name = lang + (".ass" if soft else ".srt")
        text = (
            make_ass(cues, lang, s, info, 0, duration)
            if soft
            else make_srt(cues, lang, s["offset"], duration)
        )
        (folder / name).write_text(text, encoding="utf-8-sig")
        args += ["-i", name]
    args += ["-map", "0:v", "-map", "0:a?"]
    for i in range(len(tracks)):
        args += ["-map", f"{i + 1}:s:0"]
    args += ["-map", "0:s?", "-map_metadata", "0", "-map_chapters", "0", "-c", "copy"]
    if soft:
        font = font_path(s["font"])
        about = f"-metadata:s:t:{info['attachments']}"
        args += ["-map", "0:t?", "-attach", str(font)]
        args += [about, "mimetype=font/ttf", about, "filename=" + font.name]
    else:
        args += ["-c:s", "mov_text", "-movflags", "+faststart"]
    for i, lang in enumerate(tracks):
        code, title = TRACKS[spoken(cues) if lang == "ja" else lang]
        for tag in (f"language={code}", f"title={title}", f"handler_name={title}"):
            args += [f"-metadata:s:s:{i}", tag]
        args += [f"-disposition:s:{i}", "default" if default == lang else "0"]
    for i, codec in enumerate(info["subtitles"], len(tracks)):
        args += [f"-disposition:s:{i}", "-default"]
        if soft and codec == "mov_text":
            args += [f"-c:s:{i}", "srt"]
    return args


# What players usually do with the plain subtitles of an MP4.
PLAIN = {
    "font": "Arial",
    "size": 54,
    "border": 3,
    "shadow": 1,
    "color": "#ffffff",
    "borderColor": "#000000",
    "bold": True,
    "italic": False,
    "position": "bottom",
    "align": "center",
    "margin": 6,
}
TONE_MAP = [
    "zscale=t=linear:npl=100",
    "format=gbrpf32le",
    "zscale=p=bt709",
    "tonemap=tonemap=hable:desat=0",
    "zscale=t=bt709:m=bt709:r=tv",
]


def trial_args(cues, s, info, folder, start, end):
    """FFmpeg arguments that draw the subtitles into the picture, for the browser to play."""
    look = s if s["mode"] == "soft" else s | PLAIN
    lang = s["lang"]
    if lang == "both":
        lang = "ja" if s["defaultTrack"] == "ja" else "vi"
    text = make_ass(cues, lang, look, info, start, end)
    (folder / "overlay.ass").write_text(text, encoding="utf-8-sig")
    w, h = round(info["width"] / 2) * 2, info["height"]
    filters = [
        *(TONE_MAP if info["hdr"] else []),
        f"scale={w}:{h + h % 2}",
        "setsar=1",
        "format=yuv420p",
        "ass=overlay.ass",
    ]
    codec = encoders()[0]
    quality = (
        ["-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
        if codec == "h264_nvenc"
        else ["-preset", "fast", "-crf", "19"]
    )
    args = ["-map", f"0:{info['videoIndex']}", "-map", "0:a:0?"]
    args += ["-c:a", "aac", "-b:a", "192k", "-ac", "2"]
    args += ["-t", f"{(end - start) / 1000:.3f}", "-map_chapters", "-1"]
    return [*args, "-vf", ",".join(filters), "-c:v", codec, *quality, "-movflags", "+faststart"]


def verify(output, info, seconds, tracks, soft):
    """Refuse a result that lost anything of the film. A trial has no tracks of its own."""
    made = probe(output)
    if abs(made["duration"] - seconds) > max(0.65, seconds * 0.001):
        raise RuntimeError("Thời lượng kết quả khác dự kiến. Hãy kiểm tra nguồn và âm thanh.")
    if not tracks:
        return
    if any(made[key] != info[key] for key in ("videoCodecs", "audioCodecs")):
        raise RuntimeError("Luồng hình hoặc tiếng thay đổi. Đã dừng xuất.")
    if soft and made["attachments"] != info["attachments"] + 1:
        raise RuntimeError("Thiếu phông chữ đính kèm.")
    if made["subtitles"][: len(tracks)] != ["ass" if soft else "mov_text"] * len(tracks):
        raise RuntimeError("Sai định dạng phụ đề.")
    if len(made["subtitles"]) < len(tracks) + len(info["subtitles"]):
        raise RuntimeError("Kết quả thiếu luồng phụ đề.")


def place(output, folder, name):
    """Move the result to its folder under a free name. Nothing is ever overwritten."""
    for i in range(10000):
        final = folder / (name + (f" ({i})" if i else "") + output.suffix)
        if final.exists():
            continue
        try:
            if os.name == "nt":
                output.rename(final)  # Windows refuses replacement.
            else:
                os.link(output, final)
        except FileExistsError:
            continue
        return final
    raise ValueError("Tên tệp đã được dùng quá nhiều lần.")


def render(source: Path, settings, cues, destination: Path, preview, progress, cancel):
    s = options(settings)
    source = source.resolve()
    info = probe(source)
    if not isinstance(cues, list) or not cues:
        raise ValueError("Thiếu phụ đề.")
    duration = round(info["duration"] * 1000)
    start = round(s["start"] * 1000) if preview else 0
    if start >= duration:
        raise ValueError("Mốc xem thử phải nằm trước cuối phim.")
    end = min(duration, start + 30000) if preview else duration
    seconds = (end - start) / 1000
    soft = s["mode"] == "soft"
    if soft:
        font_path(s["font"])  # Complain before any work is done.
    if preview and not encoders():
        raise ValueError("Không có bộ mã hóa H.264 cho đoạn thử.")
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    tracks = () if preview else chosen_tracks(cues, s)
    with tempfile.TemporaryDirectory(dir=destination, prefix=".subtitle-") as work:
        folder = Path(work)
        output = folder / ("result.mkv" if soft and not preview else "result.mp4")
        args = ["-ss", f"{start / 1000:.3f}"] if start else []
        args += ["-protocol_whitelist", "file", "-i", str(source)]
        args += (
            trial_args(cues, s, info, folder, start, end)
            if preview
            else copy_args(cues, s, info, tracks, folder, duration)
        )
        run_ffmpeg([*args, str(output)], folder, seconds, progress, cancel)
        verify(output, info, seconds, tracks, soft)
        if cancel.is_set():
            raise InterruptedError
        return place(output, destination, s["name"] or source.stem)
