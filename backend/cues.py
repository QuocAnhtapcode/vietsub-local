"""The list of subtitle lines that the page and the models exchange. Times are milliseconds."""

UNSURE = -1  # Whisper's own confidence. Below this a line is more guess than hearing.
READ = 18  # Characters of a subtitle that a viewer reads in a second.


def check_cues(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Chưa có phụ đề.")
    result = []
    for i, c in enumerate(rows, 1):
        if not (
            isinstance(c, dict)
            and all(type(c.get(k)) is int for k in ("a", "b"))
            and 0 <= c["a"] < c["b"]
            and all(isinstance(c.get(k), str) for k in ("ja", "vi", "full"))
        ):
            raise ValueError(f"Dữ liệu câu {i} không hợp lệ.")
        result.append(
            {
                "id": i,
                "a": c["a"],
                "b": c["b"],
                "ja": c["ja"],
                "vi": c["vi"],
                "full": c["full"],
                "locked": bool(c.get("locked")),
                "keep": bool(c.get("keep")),
                "warning": str(c.get("warning", "")),
                "conf": c["conf"] if type(c.get("conf")) in (int, float) else None,
            }
        )
    return result


def doubtful(cues, i):
    """A line that was barely heard, or that says the same as the one before it.

    It is not translated, shown or exported until a person adds it, which sets `keep`.
    """
    c = cues[i]
    said = c["ja"].strip()
    if c.get("keep") or not said:
        return False
    unsure = c.get("conf") is not None and c["conf"] < UNSURE
    return unsure or (i > 0 and said == cues[i - 1]["ja"].strip())


def in_film(cues):
    """The lines a translated film shows: those with nothing to check, and those a person added.

    A missing line does less harm than a wrong one. The page names the reasons, see issue() in
    web/cues.js, and both have to agree.
    """

    def fine(i):
        c = cues[i]
        time = c["b"] - c["a"]
        return not (
            c.get("warning")
            or doubtful(cues, i)
            or not c["vi"].strip()
            or time > 7000
            or (i + 1 < len(cues) and c["b"] > cues[i + 1]["a"])
            or c["vi"].count("\n") > 1
            or len("".join(c["vi"].split())) * 1000 > READ * time
        )

    return [c for i, c in enumerate(cues) if c.get("keep") or fine(i)]


def targets(cues, selection, every=False):
    """Indices of the lines to translate. Doubtful ones only when `every` line was asked for."""
    if selection is not None and (
        not isinstance(selection, list)
        or any(type(i) is not int or not 1 <= i <= len(cues) for i in selection)
    ):
        raise ValueError("Kiểm tra khoảng câu cần dịch.")
    ids = set(selection) if selection is not None else None
    indices = [
        i
        for i, c in enumerate(cues)
        if (ids is None or c["id"] in ids) and not c["locked"] and (every or not doubtful(cues, i))
    ]
    if not indices:
        raise ValueError("Chưa có câu nào để dịch. Kiểm tra câu đang khóa hoặc đang bỏ.")
    # Cues added by hand may have no spoken line. Leave them as they are.
    indices = [i for i in indices if cues[i]["ja"].strip()]
    if not indices:
        raise ValueError("Cần có lời gốc để dịch.")
    return indices
