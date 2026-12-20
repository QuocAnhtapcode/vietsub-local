"""Subtitle files and export settings. FFmpeg is not run."""

import tempfile
import unittest
from pathlib import Path

from helpers import cues

import languages
from video import export, subtitles


class VideoTests(unittest.TestCase):
    def test_blank_cues_are_skipped_per_track(self):
        rows = cues()
        rows[1]["vi"] = "Xin chào"
        srt = subtitles.make_srt(rows, "vi", 0, 6000)
        self.assertEqual(srt, "1\n00:00:02,000 --> 00:00:03,300\nXin chào\n")
        info = {"width": 640, "height": 360, "duration": 6}
        for language, count in (("vi", 1), ("ja", 3)):
            ass = subtitles.make_ass(rows, language, export.options({}), info, 0, 6000)
            self.assertEqual(ass.count("Dialogue:"), count)

    def test_exported_track_names_the_spoken_language(self):
        self.assertEqual(languages.TRACKS[languages.spoken(cues(1))][0], "jpn")
        self.assertEqual(languages.TRACKS[languages.spoken([{"ja": "Hello there."}])][0], "eng")

    def test_tracks_without_any_text_are_left_out(self):
        rows = cues(2)
        both = export.options({"lang": "both"})
        self.assertEqual(export.chosen_tracks(rows, both), ("ja",))
        rows[1]["vi"] = "Xin chào"
        self.assertEqual(export.chosen_tracks(rows, both), ("vi", "ja"))
        with self.assertRaises(ValueError):
            export.chosen_tracks(cues(1), export.options({"lang": "vi"}))

    def test_results_never_replace_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for number in ("", " (1)", " (2)"):
                (folder / "result.mp4").write_text("mới", encoding="utf-8")
                made = export.place(folder / "result.mp4", folder, "phim")
                self.assertEqual(made.name, f"phim{number}.mp4")


if __name__ == "__main__":
    unittest.main()
