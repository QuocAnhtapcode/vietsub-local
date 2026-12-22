"""The queue: drafts, approval, resuming, and which track and language a film has."""

import json
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from helpers import cues

import languages
import projects
import runtime
from cues import in_film, targets
from speech import models as speech_models
from translation import models as translation_models
from translation import script


class ProjectTests(unittest.TestCase):
    def test_film_waits_for_its_sheet(self):
        used = []

        class Model:
            def __init__(self, cues):
                self.cues = cues

            def batches(self, indices):
                return script.groups(self.cues, indices)

            def translate(self, batch):
                return {self.cues[i]["id"]: "Dạ." for i in batch}

        @contextmanager
        def fake_translator(mt, rows, sheet, cancel, temperature):
            used.append((mt, temperature, sheet, [c["ja"] for c in rows]))
            yield Model(rows)

        def wait(q, uid):
            end = time.monotonic() + 5
            while q.jobs[uid]["state"] in projects.BUSY:
                self.assertLess(time.monotonic(), end)
                time.sleep(0.02)
            return q.jobs[uid]["state"]

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(
                projects,
                "recognize",
                lambda *_: (cues(3), {"asr": "whisper-ja-1.5b", "lang": "ja"}),
            ),
            patch.object(projects, "write_sheet", lambda c, notes, _: ("Hồ sơ " + notes, ["Ai?"])),
            patch.object(projects, "translator", fake_translator),
            patch.object(projects, "probe", lambda p: {"duration": 60}),
            patch.object(speech_models.SpeechModel, "installed", True),
            patch.object(translation_models.TranslationModel, "installed", True),
        ):
            film = Path(tmp) / "phim.mp4"
            film.write_bytes(b"x")
            root = Path(tmp) / "projects"
            q = projects.Projects(root)
            try:
                body = {"mode": "movie", "prompt": "ghi chú"}
                uid = q.add(body, film, 0, projects.signature(film))["id"]
                self.assertEqual(wait(q, uid), "review")
                opened = q.open(uid)
                self.assertEqual((opened["prompt"], opened["checks"]), ("Hồ sơ ghi chú", ["Ai?"]))
                self.assertEqual(opened["asr"], "whisper-ja-1.5b")
                self.assertFalse(used)
                rows = opened["cues"]
                rows[1]["ja"] = "どこ?"
                was = [c["a"] for c in rows]
                q.save(uid, {"cues": rows[1:], "prompt": "x"})  # Questions keep the old numbering.
                self.assertEqual(q.open(uid)["starts"], was)
                q.save(uid, {"cues": rows, "prompt": "Đã sửa"})
                with self.assertRaises(ValueError):
                    q.approve(uid, {"cues": rows, "prompt": "  "})
            finally:
                q.close()
            # The film still waits after the app is closed and opened again.
            q = projects.Projects(root)
            try:
                self.assertEqual(q.jobs[uid]["state"], "review")
                self.assertEqual(q.open(uid)["prompt"], "Đã sửa")
                with self.assertRaises(ValueError):
                    q.approve(uid, {"cues": rows, "prompt": "Đã duyệt", "temperature": 3})
                self.assertEqual(q.jobs[uid]["state"], "review")
                q.approve(uid, {"cues": rows, "prompt": "Đã duyệt", "temperature": 0.8})
                self.assertEqual(wait(q, uid), "done")
                self.assertEqual(
                    used, [("gemma-4-12b", 0.8, "Đã duyệt", ["もしもし", "どこ?", "もしもし"])]
                )
                self.assertEqual([c["vi"] for c in q.open(uid)["cues"]], ["Dạ."] * 3)
                for again in (q.approve, q.save):
                    with self.assertRaises(ValueError):
                        again(uid, {"cues": rows, "prompt": "x"})
            finally:
                q.close()

    @contextmanager
    def slow_queue(self):
        """A queue whose steps stop and wait, one after another, until `gate` is released."""
        gate, reached = threading.Semaphore(0), threading.Semaphore(0)

        def hold(cancel):
            reached.release()
            while not gate.acquire(timeout=0.01):
                if cancel.is_set():
                    raise InterruptedError

        def listen(path, track, length, cancel, *_):
            hold(cancel)
            return cues(4), {"asr": "whisper-ja-1.5b", "lang": "ja"}

        def draft(rows, notes, cancel):
            hold(cancel)
            return "Hồ sơ", []

        class Model:
            def __init__(self, rows, cancel):
                self.rows, self.cancel = rows, cancel

            def batches(self, indices):
                return [[i] for i in indices]

            def translate(self, batch):
                hold(self.cancel)
                return {self.rows[i]["id"]: "Dạ." for i in batch}

        @contextmanager
        def fake_translator(mt, rows, sheet, cancel, temperature):
            yield Model(rows, cancel)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(projects, "recognize", listen),
            patch.object(projects, "write_sheet", draft),
            patch.object(projects, "translator", fake_translator),
            patch.object(projects, "probe", lambda p: {"duration": 60}),
            patch.object(speech_models.SpeechModel, "installed", True),
            patch.object(translation_models.TranslationModel, "installed", True),
        ):
            film = Path(tmp) / "phim.mp4"
            film.write_bytes(b"x")
            q = projects.Projects(Path(tmp) / "projects")

            def add(**body):
                return q.add({"mode": "movie", **body}, film, 0, projects.signature(film))["id"]

            def at_step():
                self.assertTrue(reached.acquire(timeout=5))

            def settle(uid, state):
                end = time.monotonic() + 5
                while q.jobs.get(uid, {}).get("state") != state:
                    self.assertLess(time.monotonic(), end)
                    time.sleep(0.01)

            try:
                yield q, add, gate, at_step, settle
            finally:
                q.close()

    def test_cancel_returns_to_the_last_approved_step(self):
        with self.slow_queue() as (q, add, gate, at_step, settle):
            uid = add(prompt="ghi chú")
            at_step()
            with self.assertRaises(ValueError):
                q.require_free()
            q.control(uid, "drop")  # Listening: nothing is worth keeping.
            settle(uid, None)
            self.assertFalse((q.root / uid).exists())
            q.require_free()

            uid = add(prompt="ghi chú")
            at_step()
            gate.release()
            at_step()
            q.control(uid, "drop")  # Drafting: the lines and the person's notes stay.
            settle(uid, "done")
            job = q.open(uid)
            self.assertEqual(
                (job["prompt"], job["sheet"], len(job["cues"])), ("ghi chú", "notes", 4)
            )

            uid = add()
            for _ in range(2):
                at_step()
                gate.release()
            settle(uid, "review")
            rows = q.open(uid)["cues"]
            rows[3].update(vi="Của tôi", full="Của tôi", locked=True)
            q.approve(uid, {"cues": rows, "prompt": "Đã duyệt"})
            at_step()
            gate.release()
            at_step()
            self.assertEqual(q.jobs[uid]["cues"][0]["vi"], "Dạ.")
            q.control(uid, "drop")  # Translating: back to the approved sheet.
            with self.assertRaises(ValueError):
                q.control(uid, "pause")
            settle(uid, "review")
            job = q.open(uid)
            self.assertEqual([c["vi"] for c in job["cues"]], ["", "", "", "Của tôi"])
            self.assertEqual(job["prompt"], "Đã duyệt")
            q.approve(uid, {"cues": job["cues"], "prompt": "Đã duyệt"})
            gate.release(3)
            settle(uid, "done")
            with self.assertRaises(ValueError):
                q.control(uid, "drop")

    def test_pause_rests_the_whole_queue(self):
        with self.slow_queue() as (q, add, gate, at_step, settle):
            first, second = add(), add()
            at_step()
            q.control(first, "pause")
            settle(first, "paused")
            time.sleep(0.1)
            self.assertEqual(q.jobs[second]["state"], "queued")
            self.assertEqual((q.status()["step"], q.status()["waiting"]), (first, 2))
            q.control(first, "drop")
            at_step()
            self.assertEqual((q.status()["step"], q.status()["waiting"]), (second, 1))
            third = add()
            q.control(second, "dropAll")
            settle(second, None)
            self.assertNotIn(third, q.jobs)
            q.require_free()

    def test_doubtful_lines_are_left_out_until_added(self):
        """They are not read, translated or written to a file. A person can still add each one."""
        drafted, read = [], []

        def listen(*_):
            rows = cues(5)
            rows[1]["conf"] = -1.2  # Barely heard.
            rows[3]["ja"] = rows[2]["ja"]  # Says the same again.
            rows[4]["ja"] = "はい"
            return rows, {"asr": "whisper-ja-1.5b", "lang": "ja"}

        def draft(rows, notes, cancel):
            drafted.append([c["id"] for c in rows])
            return "Hồ sơ", []

        class Model:
            def __init__(self, rows):
                self.rows = rows

            def batches(self, indices):
                return [[i] for i in indices]

            def translate(self, batch):
                return {self.rows[i]["id"]: f"Câu {self.rows[i]['id']}." for i in batch}

        @contextmanager
        def fake_translator(mt, rows, sheet, cancel, temperature):
            read.append([c["id"] for c in rows])
            yield Model(rows)

        def wait(q, uid):
            end = time.monotonic() + 5
            while q.jobs[uid]["state"] in projects.BUSY:
                self.assertLess(time.monotonic(), end)
                time.sleep(0.01)
            return q.jobs[uid]

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(projects, "recognize", listen),
            patch.object(projects, "write_sheet", draft),
            patch.object(projects, "translator", fake_translator),
            patch.object(projects, "probe", lambda p: {"duration": 60}),
            patch.object(speech_models.SpeechModel, "installed", True),
            patch.object(translation_models.TranslationModel, "installed", True),
        ):
            film = Path(tmp) / "phim.mp4"
            film.write_bytes(b"x")
            q = projects.Projects(Path(tmp) / "projects")
            try:
                for added, shown in (((), [1, 3, 5]), ((2,), [1, 2, 3, 5])):
                    read.clear()
                    uid = q.add({"mode": "movie"}, film, 0, projects.signature(film))["id"]
                    self.assertEqual(wait(q, uid)["state"], "review")
                    self.assertEqual(drafted.pop(), [1, 3, 5])
                    rows = q.open(uid)["cues"]
                    for n in added:
                        rows[n - 1]["keep"] = True
                    q.approve(uid, {"cues": rows, "prompt": "Hồ sơ"})
                    job = wait(q, uid)
                    self.assertEqual((job["state"], job["total"]), ("done", len(shown)))
                    self.assertEqual(read, [shown])
                    self.assertEqual([c["id"] for c in job["cues"] if c["vi"]], shown)
                    self.assertIn(f"bỏ {5 - len(shown)} câu", job["message"])
                    srt = (q.root / uid / "sub.vi.srt").read_text(encoding="utf-8")
                    self.assertEqual(srt.count("-->"), len(shown))
                # Asked for by name, a line is translated whatever it sounds like.
                body = {"mode": "translate", "cues": job["cues"], "selection": [4], "cue": True}
                one = wait(q, q.add(body)["id"])
                self.assertEqual((one["cues"][3]["vi"], one["total"]), ("Câu 4.", 1))
                with self.assertRaises(ValueError):
                    q.add(body | {"cue": False})
            finally:
                q.close()

    def test_which_lines_a_film_shows(self):
        def shown(**change):
            rows = cues(3)
            for row, said in zip(rows, ("もしもし", "どこ?", "はい")):
                row.update(ja=said, vi="Dạ.")
            rows[1].update(change)
            return [c["id"] for c in in_film(rows)] == [1, 2, 3]

        self.assertTrue(shown())
        self.assertTrue(shown(conf=-1))
        reasons = (
            {"conf": -1.01},
            {"ja": "もしもし"},  # The same as the line before.
            {"vi": " "},
            {"warning": "Chưa dịch được"},
            {"vi": "Một\nhai\nba"},
            {"vi": "Dài " * 9},  # 27 letters in 1.3 seconds.
            {"b": 4001},  # Into the next line.
        )
        for change in reasons:
            self.assertFalse(shown(**change), change)
            self.assertTrue(shown(**change, keep=True), change)

    def test_only_single_lines_may_line_up(self):
        with self.slow_queue() as (q, add, gate, at_step, settle):
            line = {"mode": "translate", "cues": cues(2), "selection": [1], "cue": True}
            uid = q.add(line)["id"]
            at_step()
            q.require_free(cue=True)
            with self.assertRaises(ValueError):
                q.require_free()
            q.control(uid, "pause")
            settle(uid, "paused")
            with self.assertRaises(ValueError):
                q.require_free(cue=True)

    def test_one_copy_of_the_app_holds_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            held = runtime.claim(Path(tmp))
            self.assertIsNone(runtime.claim(Path(tmp)))
            held.close()
            again = runtime.claim(Path(tmp))
            self.assertIsNotNone(again)
            again.close()

    def test_transcribe_without_translation(self):
        seen = []

        def fake(path, track, length, cancel, report, asr, lang):
            seen.append(asr)
            return cues(2), {"asr": asr, "lang": lang, "device": "cuda"}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(projects, "recognize", fake),
            patch.object(projects, "probe", lambda p: {"duration": 60}),
            patch.object(speech_models.SpeechModel, "installed", True),
        ):
            film = Path(tmp) / "phim.mp4"
            film.write_bytes(b"x")
            q = projects.Projects(Path(tmp) / "projects")
            try:
                ids = []
                for asr in ("whisper-ja-1.5b", "whisper-large-v3-turbo"):
                    body = {"mode": "movie", "asr": asr, "translate": False}
                    ids.append(q.add(body, film, 0, projects.signature(film))["id"])
                end = time.monotonic() + 5
                while any(j["state"] in projects.BUSY for j in q.status()["jobs"]):
                    self.assertLess(time.monotonic(), end)
                    time.sleep(0.02)
                self.assertEqual(seen, ["whisper-ja-1.5b", "whisper-large-v3-turbo"])
                self.assertEqual({j["state"] for j in q.status()["jobs"]}, {"done"})
                self.assertEqual(q.open(ids[0])["cues"][0]["vi"], "")
                rows = q.evaluate({"ids": ids})["rows"]
                self.assertEqual([r["asr"] for r in rows], seen)
                with self.assertRaises(ValueError):
                    q.evaluate({"ids": ids[:1]})
                scored = q.evaluate({"ids": ids[:1], "answer": ids[1]})["rows"]
                self.assertEqual([r["cer"] for r in scored], [0])
                with self.assertRaises(ValueError):
                    q.add({"mode": "movie", "asr": "x"}, film, 0, projects.signature(film))
            finally:
                q.close()

    def test_cues_without_japanese_are_left_alone(self):
        rows = cues()
        rows[1]["ja"] = " "
        self.assertEqual(targets(rows, None), [0, 2])
        with self.assertRaises(ValueError):
            targets(rows, [2])

    def test_locked_and_out_of_range(self):
        rows = cues()
        rows[1]["locked"] = True
        self.assertEqual(targets(rows, [2, 3]), [2])
        with self.assertRaises(ValueError):
            targets(rows, [2])
        with self.assertRaises(ValueError):
            targets(rows, [4])

    def test_autosave_updates_only_its_own_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = projects.Projects(Path(tmp))
            try:
                rows = cues()
                fixed = q.add({"mode": "draft", "cues": rows})["id"]
                auto = q.add({"mode": "draft", "cues": rows, "auto": True})["id"]
                rows[0].update(vi="Alo", conf=-1.2)
                q.save(auto, {"cues": rows, "prompt": "mới", "name": "Phim"})
                with self.assertRaises(ValueError):
                    q.save(fixed, {"cues": rows})
                with self.assertRaises(ValueError):
                    q.save(auto, {"cues": []})
                self.assertEqual(q.open(fixed)["cues"][0]["vi"], "")
                saved = json.loads((Path(tmp) / auto / "project.json").read_text(encoding="utf-8"))
                self.assertEqual(saved, q.open(auto))
                self.assertEqual(
                    (saved["cues"][0]["vi"], saved["cues"][0]["conf"], saved["prompt"]),
                    ("Alo", -1.2, "mới"),
                )
            finally:
                q.close()

    def test_japanese_audio_selection(self):
        self.assertEqual(projects.default_track(["1 · eng · aac", "2 · jpn · aac"]), 1)
        self.assertIsNone(projects.default_track(["1 · jpn · aac", "2 · jpn · aac"]))
        self.assertIsNone(projects.default_track([]))
        both = ["1 · jpn · aac", "2 · eng · aac", "3 · fra · aac"]
        self.assertEqual([projects.default_track(both, x) for x in ("", "ja", "en")], [0, 0, 1])
        self.assertEqual(projects.default_track(["1 · eng · aac", "2 · fra · aac"]), 0)

    def test_spoken_language(self):
        def said(*lines):
            return languages.spoken([{"ja": x} for x in lines])

        self.assertEqual(said("もしもし", "OK", "Hello", ""), "ja")
        self.assertEqual(said("Where are you going?", "Tokyo.", "No.", "はい", " "), "en")
        rows = cues(2)
        for row in rows:
            row["ja"] = "Where are you?"
        with tempfile.TemporaryDirectory() as tmp:
            q = projects.Projects(Path(tmp))
            try:
                uid = q.add({"mode": "draft", "cues": rows})["id"]
                self.assertEqual(q.open(uid)["lang"], "en")
            finally:
                q.close()

    def test_checkpoint_resume(self):
        calls = []

        class Model:
            def __init__(self, cues):
                self.cues = cues

            def batches(self, indices):
                return script.groups(self.cues, indices)

            def translate(self, batch):
                calls.append([self.cues[i]["id"] for i in batch])
                if len(calls) == 2:
                    raise RuntimeError("disconnected")
                return {self.cues[i]["id"]: "Xin chào." for i in batch}

        @contextmanager
        def fake_translator(mt, cues, sheet, cancel, temperature):
            self.assertEqual((mt, sheet), ("gemma-4-12b", "  Đúng ý  "))
            yield Model(cues)

        def wait_job(q):
            end = time.monotonic() + 5
            while q.status()["jobs"][0]["state"] in projects.BUSY and time.monotonic() < end:
                time.sleep(0.02)
            return q.status()["jobs"][0]["state"]

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(projects, "translator", fake_translator),
            patch.object(translation_models.TranslationModel, "installed", True),
        ):
            root = Path(tmp)
            q = projects.Projects(root)
            try:
                uid = q.add({"mode": "translate", "cues": cues(9), "prompt": "  Đúng ý  "})["id"]
                self.assertEqual(wait_job(q), "error")
                self.assertEqual(q.open(uid)["pending"], [8])
                self.assertTrue((root / uid / "sub.ja.srt").exists())
            finally:
                q.close()
            q = projects.Projects(root)
            try:
                q.control(uid, "resume")
                self.assertEqual(wait_job(q), "done")
                self.assertEqual(calls[1:], [[9], [9]])
                saved = json.loads((root / uid / "project.json").read_text(encoding="utf-8"))
                self.assertEqual(saved["prompt"], "  Đúng ý  ")
                self.assertTrue(all(c["vi"] == "Xin chào." for c in saved["cues"]))
                self.assertTrue((root / uid / "sub.vi.srt").exists())
            finally:
                q.close()


if __name__ == "__main__":
    unittest.main()
