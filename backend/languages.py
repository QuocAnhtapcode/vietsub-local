"""The spoken languages the app handles.

A cue keeps its spoken line under "ja" whatever the language is. Which language that is
can always be told from the text itself, so it is never stored next to the cues.
"""

import re

NAMES = {"ja": "Nhật", "en": "Anh"}
TAGS = {"ja": ("ja", "jpn"), "en": ("en", "eng")}  # How audio tracks name them.
TRACKS = {"vi": ("vie", "Tiếng Việt"), "ja": ("jpn", "日本語"), "en": ("eng", "English")}
JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")


def spoken(cues):
    """Language of the spoken lines. A few odd lines do not decide it."""
    lines = [c.get("ja") or "" for c in cues]
    lines = [text for text in lines if text.strip()]
    japanese = sum(JAPANESE.search(text) is not None for text in lines)
    return "ja" if japanese * 3 >= len(lines) else "en"
