"""Compare transcripts of one film, with or without a corrected answer.

Agreement: how much of a transcript other models also heard. It needs no answer, but it
only shows what models have in common. Models of one family can share a mistake.
Error rate: character edits against an answer that a person corrected.
"""

import functools
import re
import unicodedata

PAIR = 2  # A lone matching character is usually chance.


def plain(text):
    """Compare what was said, not how it was written: no marks, katakana as hiragana."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in text)
    text = re.sub(r"[ーー~〜]", "", text)
    return re.sub(r"[\W_]", "", text)


def scenes(versions, pause=1000, longest=45000):
    """Spans of film, in ms, whose borders fall where no version shows a line."""
    spans = sorted((c["a"], c["b"]) for cues in versions for c in cues if c["ja"].strip())
    result = []
    for a, b in spans:
        if result and a - result[-1][1] < pause and b - result[-1][0] < longest:
            result[-1][1] = max(result[-1][1], b)
        else:
            result.append([a, max(b, result[-1][1]) if result else b])
    return [tuple(s) for s in result]


def texts(cues, spans):
    """The lines that begin in each span."""
    found = [[] for _ in spans]
    at = 0
    for cue in sorted(cues, key=lambda c: c["a"]):
        while at + 1 < len(spans) and cue["a"] >= spans[at + 1][0]:
            at += 1
        if spans and cue["ja"].strip():
            found[at].append(" ".join(cue["ja"].split()))
    return found


def align(a, b):
    """Edit path between two strings: pairs of indexes, None where one side is missing."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        last = rows[-1]
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(last[j - 1] + (x != y), last[j] + 1, row[j - 1] + 1))
        rows.append(row)
    path = []
    i, j = len(a), len(b)
    while i or j:
        if i and j and rows[i][j] == rows[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            i, j = i - 1, j - 1
            path.append((i, j))
        elif i and rows[i][j] == rows[i - 1][j] + 1:
            i -= 1
            path.append((i, None))
        else:
            j -= 1
            path.append((None, j))
    return path[::-1]


@functools.lru_cache(maxsize=20000)
def shared(a, b):
    """Indexes of `a` and of `b` that match in runs of at least PAIR characters."""
    left, right = set(), set()
    run = []
    for i, j in [*align(a, b), (None, None)]:
        if i is not None and j is not None and a[i] == b[j]:
            run.append((i, j))
            continue
        if len(run) >= PAIR or (run and len(run) == len(a) == len(b)):
            left.update(i for i, _ in run)
            right.update(j for _, j in run)
        run = []
    return frozenset(left), frozenset(right)


def percent(part, whole):
    return round(100 * part / whole, 1) if whole else None


def agreement(lines, votes=2):
    """For each version: share of its text that `votes` others heard, and share of what
    the others agree on that it heard too.
    """
    count = len(lines)
    own = [0] * count
    backed = [0] * count
    wanted = [0] * count
    caught = [0] * count
    for row in zip(*lines):
        match = {}
        for m in range(count):
            for k in range(m + 1, count):
                match[m, k], match[k, m] = shared(row[m], row[k])
        for m in range(count):
            others = [k for k in range(count) if k != m]
            own[m] += len(row[m])
            backed[m] += sum(
                sum(i in match[m, k] for k in others) >= votes for i in range(len(row[m]))
            )
            for k in others:
                rest = [o for o in others if o != k]
                agreed = [
                    i
                    for i in range(len(row[k]))
                    if sum(i in match[k, o] for o in rest) >= votes - 1
                ]
                wanted[m] += len(agreed)
                caught[m] += sum(i in match[k, m] for i in agreed)
    return [(percent(backed[m], own[m]), percent(caught[m], wanted[m])) for m in range(count)]


def errors(answer, lines):
    """Character error rate against the answer, and how it splits."""
    wrong = missing = extra = total = 0
    for right, text in zip(answer, lines):
        total += len(right)
        for i, j in align(right, text):
            if j is None:
                missing += 1
            elif i is None:
                extra += 1
            else:
                wrong += right[i] != text[j]
    return {
        "cer": percent(wrong + missing + extra, total),
        "wrong": percent(wrong, total),
        "missing": percent(missing, total),
        "extra": percent(extra, total),
    }


def difference(row):
    """How unlike the versions of one scene are, from 0 to 1."""
    pairs = [(a, b) for i, a in enumerate(row) for b in row[i + 1 :] if a or b]
    if not pairs:
        return 0
    return sum(1 - 2 * len(shared(a, b)[0]) / (len(a) + len(b)) for a, b in pairs) / len(pairs)


def compare(versions, answer=None, start=0, end=None, limit=60):
    """`versions` and `answer` are cue lists. Times are in ms."""

    def inside(cues):
        return [c for c in cues if c["a"] >= start and (end is None or c["a"] < end)]

    versions = [inside(cues) for cues in versions]
    answer = inside(answer) if answer is not None else None
    if answer is not None and not any(plain(c["ja"]) for c in answer):
        raise ValueError("Bản đáp án không có lời gốc trong khoảng đã chọn.")
    spans = scenes([*versions, answer] if answer is not None else versions)
    shown = [texts(cues, spans) for cues in versions]
    bare = [[plain("".join(row)) for row in lines] for lines in shown]
    rows = []
    # Two versions can only confirm each other. One alone has nothing to agree with.
    votes = min(2, len(versions) - 1)
    agreed = agreement(bare, votes) if votes else [(None, None)]
    key = texts(answer, spans) if answer is not None else None
    truth = [plain("".join(row)) for row in key] if key else None
    for cues, lines, (backed, caught) in zip(versions, bare, agreed):
        rows.append(
            {
                "cues": len(cues),
                "minutes": round(sum(c["b"] - c["a"] for c in cues) / 60000, 1),
                "chars": sum(map(len, lines)),
                "doubtful": sum((c.get("conf") or 0) < -1 for c in cues),
                "backed": backed,
                "caught": caught,
                **(errors(truth, lines) if truth else {}),
            }
        )
    order = sorted(range(len(spans)), key=lambda n: -difference([b[n] for b in bare]))[:limit]
    return {
        "rows": rows,
        "scenes": [
            {
                "a": spans[n][0],
                "b": spans[n][1],
                "texts": [" / ".join(lines[n]) for lines in shown],
                "answer": " / ".join(key[n]) if key else None,
            }
            for n in sorted(order)
        ],
    }
