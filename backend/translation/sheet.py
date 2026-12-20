"""The film sheet: setting, people, and how they address each other."""

import json
import re

import languages
from translation import models
from translation.llama import Server, serve
from translation.prompts import EDITOR, FIELDS, sheet_schema, style
from translation.script import REFUSED, SCRIPT_TOKENS, excerpt, line, original


def read_form(answer):
    """The model's answer, with the field names that the code uses."""
    return json.loads(answer, object_hook=lambda row: {FIELDS[k]: v for k, v in row.items()})


def own_pronoun(who):
    """Pronouns come in pairs: whoever says "anh" to others is "em", and the other way round.
    The model often leaves a neutral "tôi" on one side only.
    """
    if who["self"] not in ("tôi", "mình"):
        return who["self"]
    called = {c["as"] for c in who["calls"]}
    if called & {"anh", "chị"}:
        return "em"
    if "em" in called:
        return "chị" if re.search(r"\bnữ\b", who["role"], re.IGNORECASE) else "anh"
    return who["self"]


def render_sheet(found, language="ja"):
    """The sheet as plain text that a person can edit."""
    rows = ["Bối cảnh: " + " ".join(found["setting"].split()), "Nhân vật và xưng hô:"]
    for who in found["people"]:
        name, role = (" ".join(who[k].split()).strip(" .") for k in ("name", "role"))
        calls = [f'gọi {c["who"].strip()} là "{c["as"]}"' for c in who["calls"]]
        rows.append(
            f"- {name} ({role}): " + ", ".join([f'xưng "{own_pronoun(who)}"', *calls]) + "."
        )
    names = [
        f"{n['original'].strip()} → {n['vietnamese'].strip()}"
        for n in found.get("proper_names", [])
    ]
    if names:
        rows.append("Tên riêng: " + ", ".join(names))
    rows.append("Văn phong: " + style(language))
    return "\n".join(rows)


def write_sheet(cues, notes, cancel):
    """Draft the film sheet. Returns its text and the questions the user should settle."""
    language = languages.spoken(cues)
    model = models.find(models.WRITER)
    args = ["-m", str(model.weights), "-c", str(model.context), "-np", "1"]
    with serve(model.label, args, cancel) as at:
        server = Server(at, cancel)
        lines = [line(c) for c in cues if original(c)]
        ratio = server.size("\n".join(lines)) / max(1, sum(map(len, lines)) + len(lines))
        script = excerpt(lines, [(len(x) + 1) * ratio for x in lines], SCRIPT_TOKENS)
        user = "Lời thoại:\n" + "\n".join(script)
        if notes.strip():
            user += (
                "\n\nGhi chú của người dùng về phim này. Coi thông tin về nhân vật, quan hệ và "
                "xưng hô trong đó là đúng:\n" + notes.strip()[:4000]
            )
        for temperature in (0.2, 0.6):  # A sheet states facts. The user's setting is for lines.
            answer = server.chat(
                [
                    {"role": "system", "content": EDITOR[language]},
                    {"role": "user", "content": user},
                ],
                1600,
                temperature=temperature,
                chat_template_kwargs={"enable_thinking": False},
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "sheet", "schema": sheet_schema(language)},
                },
            )
            try:
                found = read_form(answer)
            except ValueError:
                continue
            if found["setting"].strip() and not REFUSED.search(answer):
                checks = [" ".join(q.split()) for q in found["questions"] if q.strip()]
                return render_sheet(found, language), checks
    raise RuntimeError("Gemma 4 chưa soạn được hồ sơ phim. Bấm Tiếp tục để thử lại.")
