"""The list of subtitle lines that the page and the models exchange. Times are milliseconds."""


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
                "warning": str(c.get("warning", "")),
                "conf": c["conf"] if type(c.get("conf")) in (int, float) else None,
            }
        )
    return result


def targets(cues, selection):
    if selection is not None and (
        not isinstance(selection, list)
        or any(type(i) is not int or not 1 <= i <= len(cues) for i in selection)
    ):
        raise ValueError("Kiểm tra khoảng câu cần dịch.")
    ids = set(selection) if selection is not None else None
    indices = [i for i, c in enumerate(cues) if (ids is None or c["id"] in ids) and not c["locked"]]
    if not indices:
        raise ValueError("Chưa chọn câu nào có thể dịch. Kiểm tra khóa câu.")
    # Cues added by hand may have no spoken line. Leave them as they are.
    indices = [i for i in indices if cues[i]["ja"].strip()]
    if not indices:
        raise ValueError("Cần có lời gốc để dịch.")
    return indices
