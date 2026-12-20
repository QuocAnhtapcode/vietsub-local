"""Cut timed words into subtitle lines. A word is (start, end, text) in seconds."""

import re

PAUSE = 1.0  # Seconds of silence between two words that end a cue.
WIDEST = 84  # Characters in two lines of subtitle, for languages with Latin letters.
LONG_WORD = 2.0  # Seconds. Longer ones include noise beside the word.


def trim_words(words):
    """Whisper stretches a word over the noise beside it. Pull long ones back."""
    result = []
    for i, (a, b, text) in enumerate(words):
        if b - a > LONG_WORD:
            a, b = (b - LONG_WORD, b) if i == 0 else (a, a + LONG_WORD)
        result.append((a, b, text))
    return result


def split_words(words, pause=PAUSE):
    """Turn one segment's (start, end, text) words into cues that do not span silence.

    Whisper hears the film with silence removed, so a segment can join words that are
    minutes apart. A lone character beside such a gap is a misplaced piece of the
    neighbouring word: keep its text and use the neighbour's timing.
    """
    parts = []
    for word in trim_words(words):
        if not parts or word[0] - parts[-1][-1][1] > pause:
            parts.append([])
        parts[-1].append(word)
    cues = []
    orphan = ""
    for part in parts:
        text = "".join(w[2] for w in part)
        if sum(c.isalnum() for c in text) <= 1 and len(parts) > 1:
            if cues and not orphan and part is parts[-1]:
                cues[-1][2] += text
            else:
                orphan += text
                last = part
            continue
        cues.append([part[0][0], part[-1][1], orphan + text])
        orphan = ""
    if orphan:
        if cues:
            cues[-1][2] += orphan
        else:
            cues.append([last[0][0], last[-1][1], orphan])
    return [(a, b, text.strip()) for a, b, text in cues if text.strip()]


def shorten(part, longest, widest=1000):
    """Halve a line that is up for too long, or too wide, at its most natural break."""
    if part[-1][1] - part[0][0] <= longest and sum(len(w[2]) for w in part) <= widest:
        return [part]
    best, at = None, 0
    for i in range(1, len(part)):
        # Never start a line with a small kana, a mark, or the tail of a syllable.
        if part[i][2].strip()[:1] in "ぁぃぅぇぉっゃゅょゎァィゥェォッャュョんンー、。？！?!…":
            continue
        left, right = part[i - 1][1] - part[0][0], part[-1][1] - part[i][0]
        mark = 1.5 if re.search(r"[、,;\s]\s*$", part[i - 1][2]) else 0
        score = mark + (part[i][0] - part[i - 1][1]) + min(left, right) / (left + right + 0.01)
        if min(left, right) >= 0.8 and (best is None or score > best):
            best, at = score, i
    if not at:
        return [part]
    return shorten(part[:at], longest, widest) + shorten(part[at:], longest, widest)


def turns(words, pause=0.5, longest=6.0):
    """Cut the words of a long stretch into lines.

    A line ends after a sentence mark, at a pause, or when it has been up for too long.
    """
    parts = []
    for word in words:
        part = parts[-1] if parts else None
        if part and any(c.isalnum() for c in word[2]):
            text = "".join(w[2] for w in part)
            size = sum(c.isalnum() for c in text)
            ended = re.search(r"[。？！?!….]\s*$", text) and part[-1][1] - part[0][0] >= 0.5
            ended = ended and not re.search(r"\b(mr|mrs|ms|dr|st)\.\s*$", text, re.IGNORECASE)
            if ended or (word[0] - part[-1][1] > pause and size > 1):
                part = None
        if part is None:
            part = []
            parts.append(part)
        part.append(word)
    return [line for part in parts for line in shorten(part, longest)]


def linger(rows, shortest=1.0, letter=0.07):
    """Keep lines up long enough to read their translation, until the next one begins."""
    for row, after in zip(rows, [*rows[1:], [float("inf")]]):
        row[1] = max(row[1], min(row[0] + max(shortest, letter * len(row[2])), after[0]))
