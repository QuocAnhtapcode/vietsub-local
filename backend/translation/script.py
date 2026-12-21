"""The dialogue as text for a model, and checks on what comes back."""

import math
import re

SCRIPT_TOKENS = 13000  # What is left of Gemma's context after the sheet, the batch and the answer.
READ = 18  # Characters of a subtitle that a viewer reads in a second.
REFUSED = re.compile(
    r"không thể (dịch|hỗ trợ|đáp ứng|thực hiện) (nội dung|yêu cầu|câu)|mô hình ngôn ngữ|\bas an AI\b",
    re.IGNORECASE,
)


def original(cue):
    return " ".join(cue["ja"].splitlines()).strip()


def line(cue):
    return f"[{cue['id']}] {cue['a'] // 60000}:{cue['a'] // 1000 % 60:02} {original(cue)}"


def groups(cues, indices, size=8, pause=4000, joined=True):
    """Batches of neighbouring cues. A long pause usually means another scene."""
    batch = []
    for i in indices:
        if batch and (
            (joined and i != batch[-1] + 1)
            or cues[i]["a"] - cues[batch[-1]]["b"] > pause
            or len(batch) >= size
        ):
            yield batch
            batch = []
        batch.append(i)
    if batch:
        yield batch


def windows(sizes, limit):
    """Split a script that is too long to read at once.

    Returns (first, last, from, to) per part: lines first..last are translated while lines
    from..to are shown, so every part also sees what comes before and after it.
    """
    total = sum(sizes)
    if total <= limit:
        return [(0, len(sizes), 0, len(sizes))]
    count = math.ceil(total / (limit * 0.7))
    parts = []
    start = done = 0
    for n in range(1, count + 1):
        end = start
        while end < len(sizes) and (done < total * n / count or n == count):
            done += sizes[end]
            end += 1
        margin = (limit - sum(sizes[start:end])) / 2
        low, high = start, end
        room = margin
        while low > 0 and sizes[low - 1] <= room:
            low -= 1
            room -= sizes[low]
        room = margin
        while high < len(sizes) and sizes[high] <= room:
            room -= sizes[high]
            high += 1
        if end > start:
            parts.append((start, end, low, high))
        start = end
    return parts


def excerpt(lines, sizes, limit):
    """Lines that tell the most about a film too long to read: its opening, then the longest."""
    if sum(sizes) <= limit:
        return lines
    keep, room = set(), limit
    for i, size in enumerate(sizes):
        if room - size < limit / 2:
            break
        keep.add(i)
        room -= size
    for i in sorted(range(len(lines)), key=lambda i: -sizes[i]):
        if i not in keep and sizes[i] <= room:
            keep.add(i)
            room -= sizes[i]
    return [lines[i] for i in sorted(keep)]


def parse(text, ids):
    found = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"\s*\[(\d+)\]\s*(.+?)\s*", line)
        if not m or int(m[1]) in found or re.search(r"\[\d+\]", m[2]):
            return {}
        found[int(m[1])] = m[2]
    return found if set(found) == set(ids) else {}


def valid(text, source):
    return (
        bool(text.strip())
        and not re.search(r"[\u3040-\u30ff\u3400-\u9fff]", text)
        and not REFUSED.search(text)
        # Names may stay as they are. An English sentence may not.
        and not (text.strip() == source and sum(w.islower() for w in source.split()) > 1)
        and not (
            text.strip() == source and re.search(r"[^\s\d.?!…-]", source) and not source.isascii()
        )
    )


def too_long(text, cue):
    return len(text) > min(80, max(32, (cue["b"] - cue["a"]) * READ / 1000))


def hold(cues, i, text):
    """Keep line i on screen until `text` can be read, in the silence after the voice.

    At least a second, at most 2 seconds longer than before and 7 seconds in all. A line never
    gets shorter, and it ends a tenth of a second before the next one, so the change shows.
    """
    cue = cues[i]
    after = cues[i + 1]["a"] - 100 if i + 1 < len(cues) else math.inf
    want = cue["a"] + max(1000, -(-len(text) * 1000 // READ))  # Whole milliseconds, rounded up.
    cue["b"] = max(cue["b"], min(want, cue["b"] + 2000, cue["a"] + 7000, after))
