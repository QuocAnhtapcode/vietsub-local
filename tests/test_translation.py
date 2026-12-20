"""What the translators are sent, and what is done with their answers."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import FakeServer, cues

from translation import models, prompts, script, sheet, translators


class TranslationTests(unittest.TestCase):
    def test_alignment_and_retry(self):
        rows = cues(2)
        outputs = iter(["[1] Một.\n[1] Lặp.", "[1] Một.\n[2] あ", "[1] Xin chào.", "[2] A lô."])
        model = translators.HyMT(FakeServer(lambda *_: next(outputs)), rows, "")
        translators.translate_batch(rows, [0, 1], model)
        self.assertEqual([c["vi"] for c in rows], ["Xin chào.", "A lô."])
        self.assertEqual([(c["a"], c["b"]) for c in rows], [(0, 1300), (2000, 3300)])
        self.assertFalse(script.parse("[2] Hai.", [1, 2]))
        self.assertFalse(script.parse("[1] Một [2] Hai.", [1]))

    def test_warning_preserves_previous_version(self):
        for kind, answer in (
            (translators.HyMT, "もしもし"),
            (translators.Gemma, '{"1": "もしもし"}'),
        ):
            rows = cues(1)
            rows[0].update(vi="Đã sửa", full="Bản cũ")
            translators.translate_batch(
                rows, [0], kind(FakeServer(lambda *_, text=answer: text), rows, "")
            )
            self.assertTrue(rows[0]["warning"])
            self.assertEqual((rows[0]["vi"], rows[0]["full"]), ("Đã sửa", "Bản cũ"))

    def test_gemma_reads_sheet_and_repairs_single_lines(self):
        rows = cues(3)
        rows[0].update(full="Alo.", vi="Alo.")
        seen = []

        def answer(messages, options):
            seen.append((messages, options))
            return '{"2": "Em nghe.", "3": "あ"}' if len(seen) == 1 else '{"3": "Anh đây."}'

        model = translators.Gemma(FakeServer(answer), rows, "Hana xưng em")
        self.assertEqual(list(model.batches([1, 2])), [[1, 2]])
        translators.translate_batch(rows, [1, 2], model)
        self.assertEqual([c["vi"] for c in rows], ["Alo.", "Em nghe.", "Anh đây."])
        system, user = (m["content"] for m in seen[0][0])
        self.assertIn("Hana xưng em", system)
        self.assertEqual(system.count("もしもし"), 3)
        self.assertIn("もしもし → Alo.", user)
        schema = seen[0][1]["response_format"]["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["2", "3"])
        self.assertEqual(len(seen), 2)

    def test_gemma_shortens_only_lines_that_cannot_be_read(self):
        rows = cues(2)
        long = "Một câu rất dài mà người xem không thể nào đọc kịp trong một giây."
        answers = iter([json.dumps({"1": long, "2": "Ừ."}), '{"1": "Câu ngắn hơn."}'])
        model = translators.Gemma(FakeServer(lambda *_: next(answers)), rows, "")
        translators.translate_batch(rows, [0, 1], model)
        self.assertEqual(
            [(c["full"], c["vi"]) for c in rows], [(long, "Câu ngắn hơn."), ("Ừ.", "Ừ.")]
        )

    def test_long_scripts_are_read_in_parts(self):
        self.assertEqual(script.windows([10] * 5, 100), [(0, 5, 0, 5)])
        for sizes, limit in (([10] * 100, 300), ([5, 40, 12] * 60, 500), ([30] * 11, 100)):
            parts = script.windows(sizes, limit)
            self.assertEqual([i for p in parts for i in range(p[0], p[1])], list(range(len(sizes))))
            for start, end, low, high in parts:
                self.assertLessEqual(sum(sizes[low:high]), limit)
                self.assertTrue(low <= start < end <= high)
            if max(sizes) < limit / 10:
                self.assertTrue(all(p[2] < p[0] for p in parts[1:]))
        lines = [f"{i}" * (1 + i % 7) for i in range(200)]
        kept = script.excerpt(lines, [len(x) for x in lines], 200)
        self.assertLessEqual(sum(map(len, kept)), 200)
        self.assertEqual(kept[:5], lines[:5])
        self.assertEqual(kept, [x for x in lines if x in set(kept)])

    def test_english_film_is_translated_by_its_own_rules(self):
        rows = cues(2)
        for row, text in zip(rows, ("Godfrey! Godfrey!", "Where are you going?")):
            row["ja"] = text
        seen = []

        def answer(messages, options):
            seen.append(messages[0]["content"])
            return (
                '{"1": "Godfrey! Godfrey!", "2": "Where are you going?"}'
                if len(seen) == 1
                else '{"2": "Anh đi đâu?"}'
            )

        translators.translate_batch(rows, [0, 1], translators.Gemma(FakeServer(answer), rows, ""))
        self.assertEqual([r["vi"] for r in rows], ["Godfrey! Godfrey!", "Anh đi đâu?"])
        self.assertIn("tiếng Anh sang", seen[0])
        schema = prompts.sheet_schema("en")
        self.assertNotIn("ten_rieng", schema["properties"])
        self.assertIn("ten_rieng", prompts.SHEET["properties"])
        self.assertEqual(len(prompts.SELF["enum"]), 8)
        text = sheet.render_sheet({"setting": "A.", "people": [], "questions": []}, "en")
        self.assertNotIn("Tên riêng", text)

    def test_temperature(self):
        gemma, hy = (models.MODELS[m] for m in ("gemma-4-12b", "hy-mt3-7b"))
        self.assertEqual([models.temperature(None, m) for m in (gemma, hy)], [0.2, 0.15])
        self.assertEqual([models.temperature(v, gemma) for v in (0, 1, 1.5)], [0, 1, 1.5])
        for bad in (-0.1, 1.6, "0.2", True, float("nan")):
            with self.assertRaises(ValueError):
                models.temperature(bad, gemma)
        seen = []

        def answer(messages, options):
            seen.append(options["temperature"])
            return '{"1": "Alo."}' if len(seen) == 1 else "hỏng" if len(seen) == 2 else "[1] Alo."

        for kind in (translators.Gemma, translators.HyMT):
            rows = cues(1)
            translators.translate_batch(rows, [0], kind(FakeServer(answer), rows, "", 0.9))
            self.assertEqual(rows[0]["vi"], "Alo.")
        self.assertEqual(seen, [0.9, 0.9, 1.15])

    def test_the_form_is_read_with_english_names(self):
        answer = '{"boi_canh": "A", "nhan_vat": [{"ten": "B", "goi_nguoi_khac": [{"ai": "C", "la": "em"}]}]}'
        people = [{"name": "B", "calls": [{"who": "C", "as": "em"}]}]
        self.assertEqual(sheet.read_form(answer), {"setting": "A", "people": people})
        asked = set(re.findall(r'"(\w+)": \{', json.dumps(prompts.SHEET["properties"])))
        self.assertLessEqual(asked - {"items", "properties"}, set(prompts.FIELDS))

    def test_sheet_text(self):
        text = sheet.render_sheet(
            {
                "setting": "Hai người đi  bar.",
                "people": [
                    {
                        "name": "Hana",
                        "role": "nữ.",
                        "self": "em",
                        "calls": [{"who": "đàn ông", "as": "anh"}],
                    }
                ],
                "proper_names": [{"original": "ハナ", "vietnamese": "Hana"}],
                "questions": [],
            }
        )
        self.assertIn('- Hana (nữ): xưng "em", gọi đàn ông là "anh".', text)
        self.assertIn("ハナ → Hana", text)
        for me, role, called, right in (
            ("tôi", "Nữ", ["anh", "chị"], "em"),
            ("tôi", "Nam", ["em"], "anh"),
            ("mình", "Nữ, bạn của Hana", ["em"], "chị"),
            ("tôi", "Nam", ["tôi"], "tôi"),
            ("chị", "Nữ", ["em"], "chị"),
        ):
            who = {
                "role": role,
                "self": me,
                "calls": [{"who": "x", "as": c} for c in called],
            }
            self.assertEqual(sheet.own_pronoun(who), right, (me, role, called))
        self.assertIn("Văn phong: ", text)

    def test_own_style_replaces_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            own = Path(tmp) / "style-ja.txt"
            with patch.object(prompts, "STYLE_FILES", {"ja": own, "en": Path(tmp) / "missing.txt"}):
                self.assertEqual(prompts.style(), prompts.STYLE)
                own.write_text(" \n", encoding="utf-8")
                self.assertEqual(prompts.style(), prompts.STYLE)
                own.write_text("trang trọng,\ncâu ngắn.\n", encoding="utf-8-sig")
                self.assertEqual(prompts.style(), "trang trọng, câu ngắn.")
                self.assertEqual(prompts.style("en"), prompts.STYLE)

    def test_group_boundaries(self):
        rows = cues(12)
        rows[-1].update(a=30000, b=31700)
        self.assertEqual(list(script.groups(rows, range(12))), [list(range(8)), [8, 9, 10], [11]])


if __name__ == "__main__":
    unittest.main()
