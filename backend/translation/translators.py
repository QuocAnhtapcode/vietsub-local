"""The two translators. Timing never goes through a model."""

import json
from contextlib import contextmanager

import languages
from cues import READ
from translation import models
from translation.llama import Server, serve
from translation.prompts import RULES
from translation.script import (
    SCRIPT_TOKENS,
    groups,
    hold,
    line,
    original,
    parse,
    too_long,
    valid,
    windows,
)


def keyed(ids, value):
    """JSON schema that makes the answer name every cue exactly once."""
    return {
        "type": "object",
        "properties": {str(n): value for n in ids},
        "required": [str(n) for n in ids],
        "additionalProperties": False,
    }


class Gemma:
    """Reads the whole script, then answers in JSON so that lines cannot shift."""

    def __init__(self, server, cues, sheet, temperature=0.2):
        self.server, self.cues, self.sheet, self.style = server, cues, sheet, ""
        self.temperature = temperature
        spoken = languages.spoken(cues)
        self.rules = RULES[spoken]
        if spoken == "ja":
            # Beside the lines the style counts for more than before a whole script. English
            # lines were already good, and gained nothing from it.
            self.sheet, _, style = sheet.partition("\nVăn phong:")
            self.style = "\n\nVăn phong:" + style if style.strip() else ""
        lines = [line(c) for c in cues]
        ratio = server.size("\n".join(lines)) / max(1, sum(map(len, lines)) + len(lines))
        self.lines = lines
        self.parts = windows([(len(x) + 1) * ratio for x in lines], SCRIPT_TOKENS)

    def batches(self, indices):
        return groups(self.cues, indices, size=16, pause=20000, joined=False)

    def system(self, i):
        start, end, low, high = next(p for p in self.parts if p[0] <= i < p[1])
        whole = len(self.parts) == 1
        title = "Lời thoại cả phim" if whole else "Lời thoại phần phim quanh đoạn cần dịch"
        sheet = f"\n\nHồ sơ phim:\n{self.sheet.strip()}" if self.sheet.strip() else ""
        return f"{self.rules}{sheet}\n\n{title}, để hiểu mạch truyện:\n" + "\n".join(
            self.lines[low:high]
        )

    def json(self, system, user, ids):
        answer = self.server.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max(256, 110 * len(ids)),
            temperature=self.temperature,
            top_p=0.95,
            top_k=64,
            chat_template_kwargs={"enable_thinking": False},
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "out", "schema": keyed(ids, {"type": "string"})},
            },
        )
        try:
            return {int(k): " ".join(str(v).split()) for k, v in json.loads(answer).items()}
        except ValueError:
            return {}

    def translate(self, batch):
        cues = self.cues
        before = [i for i in range(max(0, batch[0] - 10), batch[0]) if cues[i]["full"].strip()]
        text = ""
        if before:
            text = "Các câu ngay trước, đã dịch:\n" + "\n".join(
                f"{original(cues[i])} → {cues[i]['full']}" for i in before
            )
            text += "\n\n"
        text += "Dịch các câu sau sang tiếng Việt. Trả về JSON, khóa là mã câu:\n"
        text += "\n".join(f"[{cues[i]['id']}] {original(cues[i])}" for i in batch) + self.style
        found = self.json(self.system(batch[0]), text, [cues[i]["id"] for i in batch])
        good = {}
        for i in batch:
            n = cues[i]["id"]
            if valid(found.get(n, ""), original(cues[i])):
                good[n] = found[n]
            elif len(batch) > 1:
                good |= self.translate([i])
        return good

    def shorten(self, batch, full):
        """On-screen versions of lines that cannot be read in time."""
        rows = []
        for i in batch:
            c = self.cues[i]
            room = int(min(80, max(32, (c["b"] - c["a"]) * READ / 1000)))
            rows.append(f"[{c['id']}] (tối đa {room} ký tự) {full[c['id']]}")
        return self.json(
            "Bạn rút gọn phụ đề tiếng Việt để người xem đọc kịp. Giữ ý chính, xưng hô và mức độ "
            "thô của câu. Không thêm ý.",
            "Rút gọn các câu sau. Trả về JSON, khóa là mã câu:\n" + "\n".join(rows),
            [self.cues[i]["id"] for i in batch],
        )


class HyMT:
    """Hy-MT3 takes no system prompt. Its own template carries the background."""

    def __init__(self, server, cues, sheet, temperature=0.15):
        self.server, self.cues, self.sheet = server, cues, sheet
        self.temperature = temperature

    def batches(self, indices):
        return groups(self.cues, indices)

    def request(self, batch, kind):
        cues = self.cues
        first, last = cues[batch[0]], cues[batch[-1]]
        before = [
            i
            for i in range(max(0, batch[0] - 8), batch[0])
            if cues[i]["full"].strip() and first["a"] - cues[i]["b"] < 60000
        ]
        after = [
            i
            for i in range(batch[-1] + 1, min(len(cues), batch[-1] + 4))
            if cues[i]["a"] - last["b"] < 20000
        ]
        parts = []
        if self.sheet.strip():
            parts.append(self.sheet.strip())
        if before:
            parts.append(
                "Previous lines, already translated:\n"
                + "\n".join(f"{original(cues[i])} → {cues[i]['full']}" for i in before)
            )
        if after:
            parts.append(
                "Next lines (do not translate):\n" + "\n".join(original(cues[i]) for i in after)
            )
        background = "[Background Information]\n" + "\n\n".join(parts) + "\n\n" if parts else ""
        return (
            f"{background}Please translate the following text into {kind}"
            + (", taking the provided background information into consideration" if parts else "")
            + ". Return only the translation, preserving each [ID] on its own line.\n\n"
            "[Source Text]\n" + "\n".join(f"[{cues[i]['id']}] {original(cues[i])}" for i in batch)
        )

    def translate(self, batch, kind="Vietnamese"):
        cues = self.cues
        ids = [cues[i]["id"] for i in batch]
        for temperature in (self.temperature, self.temperature + 0.25):
            answer = self.server.chat(
                [{"role": "user", "content": self.request(batch, kind)}],
                max(256, 128 * len(batch)),
                temperature=temperature,
            )
            found = parse(answer, ids)
            if found and all(valid(found[cues[i]["id"]], original(cues[i])) for i in batch):
                return found
        if len(batch) == 1:
            return {}
        half = len(batch) // 2
        return self.translate(batch[:half], kind) | self.translate(batch[half:], kind)

    def shorten(self, batch, full):
        found = {}
        for group in groups(self.cues, batch):
            found |= self.translate(group, "concise Vietnamese subtitles")
        return found


@contextmanager
def translator(identifier, cues, sheet, cancel, temperature=None):
    """Yield an engine with batches(), translate() and shorten()."""
    model = models.find(identifier)
    heat = models.temperature(temperature, model)
    args = ["-m", str(model.weights), "-c", str(model.context), "-np", "1"]
    with serve(model.label, args, cancel) as at:
        engine = HyMT if model.id == "hy-mt3-7b" else Gemma
        yield engine(Server(at, cancel), cues, sheet, heat)


def translate_batch(cues, batch, engine, film=None):
    """Translate some of `cues`. When those leave lines out, `film` is the whole list."""
    full = engine.translate(batch)
    # Time to read the whole translation, before anything is cut from it. A line that was left
    # out keeps its time, so a person can still add it.
    for i in batch:
        if full.get(cues[i]["id"]):
            hold(film or cues, cues[i]["id"] - 1, full[cues[i]["id"]])
    long = [i for i in batch if too_long(full.get(cues[i]["id"], ""), cues[i])]
    brief = engine.shorten(long, full) if long else {}
    for i in batch:
        cue = cues[i]
        text = full.get(cue["id"])
        if text:
            sub = brief.get(cue["id"], "")
            fits = valid(sub, original(cue)) and len(sub) < len(text)
            cue.update(full=text, vi=sub if fits else text, warning="")
        else:
            cue["warning"] = "Chưa dịch được · kiểm tra câu gốc"
