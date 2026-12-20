"""Subtitle files. The line shown can be Vietnamese, the spoken one, or both."""

import os
import re
from pathlib import Path

from runtime import HOME

FONT_FILES = {"Noto Sans JP": "NotoSansJP-VF.ttf", "Noto Serif JP": "NotoSerifJP-VF.ttf"}
FONTS = tuple(FONT_FILES)


def font_path(name):
    filename = FONT_FILES[name]
    for folder in (HOME / "fonts", Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"):
        file = folder / filename
        if file.is_file():
            return file
    raise ValueError(f"Thiếu {filename}. Hãy đặt font vào thư mục fonts cạnh ứng dụng.")


def ass_color(hexcolor):
    return "&H00" + (hexcolor[5:7] + hexcolor[3:5] + hexcolor[1:3]).upper()


def ass_time(ms):
    cs = max(0, int((ms + 5) // 10))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def text_only(t):
    if not isinstance(t, str) or "\0" in t:
        raise ValueError("Nội dung phụ đề không hợp lệ.")
    clean = re.sub(r"</?(?:i|b|u|font)(?:\s+[^>]*)?>", "", t, flags=re.IGNORECASE)
    # Escape untrusted text so it cannot introduce ASS override blocks or new events.
    return (
        clean.strip()
        .replace("\\", "\\\u200b")
        .replace("{", "｛")
        .replace("}", "｝")
        .replace("\r", "")
        .replace("\n", r"\N")
    )


def make_ass(cues, lang, s, info, start_ms, end_ms):
    w = round(info["width"] * 1080 / info["height"])
    alignment = {"bottom": 0, "middle": 3, "top": 6}[s["position"]] + {
        "left": 1,
        "center": 2,
        "right": 3,
    }[s["align"]]
    margin = round(s["margin"] * 10.8)
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {w}",
        "PlayResY: 1080",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{s['font']},{s['size']},{ass_color(s['color'])},&H000000FF,{ass_color(s['borderColor'])},&H80000000,{-int(s['bold'])},{-int(s['italic'])},0,0,100,100,0,0,1,{s['border']},{s['shadow']},{alignment},{round(0.04 * w)},{round(0.04 * w)},{margin},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    events = 0
    for i, cue in enumerate(cues, 1):
        if (
            not isinstance(cue, dict)
            or any(type(cue.get(k)) is not int for k in ("a", "b"))
            or not 0 <= cue["a"] < cue["b"]
        ):
            raise ValueError(f"Mốc thời gian không hợp lệ ở câu {i}.")
        a = max(start_ms, cue["a"] + s["offset"])
        b = min(end_ms, cue["b"] + s["offset"])
        if b <= a or ass_time(a - start_ms) == ass_time(b - start_ms):
            continue
        value = r"\N".join(
            filter(
                None,
                (
                    text_only(cue.get(k) or "")
                    for k in (("ja", "vi") if lang == "both" else (lang,))
                ),
            )
        )
        if not value:
            continue
        lines.append(
            f"Dialogue: 0,{ass_time(a - start_ms)},{ass_time(b - start_ms)},Default,,0,0,0,,{value}"
        )
        events += 1
    if not events and not start_ms and end_ms >= round(info["duration"] * 1000):
        raise ValueError(
            "Không có lời thoại trong thời lượng phim. Kiểm tra độ lệch hoặc chọn phụ đề khác."
        )
    return "\n".join(lines) + "\n"


def make_srt(cues, lang, offset, duration):
    rows = []

    def stamp(n):
        return f"{n // 3600000:02}:{n // 60000 % 60:02}:{n // 1000 % 60:02},{n % 1000:03}"

    for cue in cues:
        a = max(0, cue["a"] + offset)
        b = min(duration, cue["b"] + offset)
        if b <= a:
            continue
        text = re.sub(r"<[^>]*>", "", (cue.get(lang) or "")).strip()
        if not text:
            continue
        rows.append(f"{len(rows) + 1}\n{stamp(a)} --> {stamp(b)}\n{text}\n")
    if not rows:
        raise ValueError("Không có lời thoại trong thời lượng phim.")
    return "\n".join(rows)
