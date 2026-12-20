"""Finding speech, cleaning transcripts, cutting lines, and choosing models."""

import unittest
from unittest.mock import patch

import helpers  # noqa: F401

from speech import cleaning, evaluate, models, timing, voice


class SpeechTests(unittest.TestCase):
    def test_cues_do_not_span_silence(self):
        split = timing.split_words
        # Measured on a real film: one character was placed 30 minutes before its word.
        stray = [(442.0, 442.3, "楽"), (2247.2, 2247.5, "しい"), (2247.5, 2247.9, "んだから")]
        self.assertEqual(split(stray), [(2247.2, 2247.9, "楽しいんだから")])
        self.assertEqual(
            split([(1, 1.4, "もし"), (1.5, 2, "もし"), (9, 9.5, "はい、"), (9.6, 10, "どうぞ")]),
            [(1, 2, "もしもし"), (9, 10, "はい、どうぞ")],
        )
        self.assertEqual(split([(1, 2, "そう"), (60, 60.2, "だ")]), [(1, 2, "そうだ")])
        self.assertEqual(split([(1, 1.2, "え"), (50, 50.2, "?")]), [(50, 50.2, "え?")])
        self.assertEqual(split([(1, 1.2, "え")]), [(1, 1.2, "え")])
        self.assertEqual(split([]), [])

    def test_stretched_words_are_trimmed(self):
        split = timing.split_words
        self.assertEqual(split([(0, 12, "お"), (12, 12.5, "疲れ")]), [(10, 12.5, "お疲れ")])
        self.assertEqual(split([(0, 0.5, "もう"), (0.5, 9, "一回")]), [(0, 2.5, "もう一回")])

    def test_speech_windows(self):
        windows = voice.speech_windows
        step = 0.1
        prob = [0.0] * 20 + [0.9] * 10 + [0.0] * 10 + [0.9] * 10 + [0.0] * 50 + [0.9] + [0.0] * 30
        # A one second pause stays inside. A single frame is too short to be speech.
        found = windows(prob, step)
        self.assertEqual([[round(x, 1) for x in w] for w in found], [[1.7, 5.3]])
        speech = [0.9] * 700
        speech[250] = 0.4
        found = windows(speech, step)
        self.assertTrue(all(b - a <= 28.01 for a, b in found))
        self.assertEqual((found[0][0], found[-1][1]), (0, 70))
        self.assertTrue(all(p[1] == q[0] for p, q in zip(found, found[1:])))
        self.assertAlmostEqual(found[0][1], 25, delta=0.6)
        self.assertEqual(windows([], step), [])

    def test_transcript_filter(self):
        keep = cleaning.worth_keeping
        for text, conf in (
            ("もしもし、どうしたの?", -0.3),
            ("お疲れ様でした。", -0.3),
            ("はい", -0.4),
            ("これでいい?", -1.2),
            ("すごいすごい", -0.6),
        ):
            self.assertTrue(keep(text, conf), text)
        for text, conf in (
            ("ご視聴ありがとうございました", -0.2),
            ("おやすみなさい", -0.7),
            ("お疲れ様でしたお疲れ様でした", -0.6),
            ("私はあなたを愛しています。", -0.4),
            ("ああああああああああああ", -0.1),
            ("あー、んー", -0.3),
            ("来い、来い、来い、来い、来い、来い", -0.4),
            ("mouse", -0.5),
            ("何か言った?", -1.8),
            ("…", -0.1),
        ):
            self.assertFalse(keep(text, conf), text)

    def test_english_transcript_filter(self):
        for text, conf in (
            ("No, no, no, no!", -0.3),
            ("Thank you.", -0.2),
            ("Oh?", -0.5),
            ("Uh-huh.", -0.4),
            ("I was at the subtitles office by noon.", -0.3),
            ("Ah, there you are.", -0.4),
            ("Subscribe? To what?", -0.4),
        ):
            self.assertTrue(cleaning.worth_keeping(text, conf, "en"), text)
        for text, conf in (
            ("Thanks for watching!", -0.2),
            ("Thank you so much for watching.", -0.2),
            ("Please subscribe to my channel", -0.2),
            ("Subtitles by the Amara.org community", -0.2),
            ("Thank you.", -0.7),
            ("[Music]", -0.2),
            ("(applause)", -0.2),
            ("Ah, ah, oh, oh, ah", -0.2),
            ("I know, I know, I know, I know, I know, I know, I know", -0.2),
            ("もしもし", -0.2),
            ("What did you say?", -1.8),
            ("♪♪", -0.2),
        ):
            self.assertFalse(cleaning.worth_keeping(text, conf, "en"), text)
        talk = [[0, 1, "Where to?", -0.2], [2, 3, "Thank you.", -0.2], [40, 41, "Thank you.", -0.2]]
        self.assertEqual(cleaning.tidy(talk, "en"), talk[:2])

    def test_long_stretches_become_lines(self):
        def lines(words):
            return ["".join(w[2] for w in part) for part in timing.turns(words)]

        talk = [(0, 0.6, "どこ"), (0.6, 0.7, "?"), (0.8, 1.2, "うち"), (2, 2.4, "おいで")]
        self.assertEqual(lines(talk), ["どこ?", "うち", "おいで"])
        steady = [(i * 0.5, i * 0.5 + 0.5, "ああい") for i in range(30)]
        self.assertTrue(all(p[-1][1] - p[0][0] <= 6 for p in timing.turns(steady)))
        self.assertEqual(lines([]), [])
        spoken = [(i * 0.5, i * 0.5 + 0.5, c) for i, c in enumerate("もっとこっちに、来てみてほら")]
        self.assertEqual(lines(spoken), ["もっとこっちに、", "来てみてほら"])

    def test_english_lines_are_cut_at_sentences(self):
        words = [
            "I",
            "saw",
            "Mr.",
            "Smith",
            "today.",
            "He",
            "was",
            "very,",
            "very",
            "late",
            "for",
            "the",
            "train",
            "again.",
        ]
        timed = [(i * 0.5, i * 0.5 + 0.5, " " + w) for i, w in enumerate(words)]
        lines = ["".join(w[2] for w in part).strip() for part in timing.turns(timed)]
        self.assertEqual(lines[0], "I saw Mr. Smith today.")
        self.assertEqual(" ".join(lines), " ".join(words))
        words = [
            "We",
            "went",
            "to",
            "Venice,",
            "and",
            "one",
            "night",
            "I",
            "went",
            "for",
            "a",
            "ride",
            "in",
            "one",
            "of",
            "those",
            "boats",
            "a",
            "man",
            "pushes",
            "with",
            "a",
            "stick.",
        ]
        timed = [(i * 0.2, i * 0.2 + 0.2, " " + w) for i, w in enumerate(words)]
        parts = ["".join(w[2] for w in part).strip() for part in timing.shorten(timed, 6, 84)]
        self.assertEqual(" ".join(parts), " ".join(words))
        self.assertTrue(len(parts) > 1 and all(len(p) <= 84 for p in parts), parts)
        self.assertEqual(timing.shorten(timed, 6), [timed])
        rows = [
            [0, 0.3, "Why?"],
            [0.6, 0.9, "No."],
            [5, 5.2, "Oh."],
            [9, 11, "Come in."],
            [12, 12.1, "Yes."],
        ]
        timing.linger(rows)
        self.assertEqual([r[1] for r in rows], [0.6, 1.6, 6, 11, 13])
        slow = [[0, 1, "x" * 50], [60, 61, "Yes."]]
        timing.linger(slow)
        self.assertAlmostEqual(slow[0][1], 3.5)

    def test_spelled_out_sounds(self):
        for text in ("ちゅるるっ…", "もぐもぐ…", "ぺろっ…", "ごくっ…", "あむっ!?", "ぷるるぅ…"):
            self.assertTrue(cleaning.sounds_only(text), text)
        for text in ("これください", "国に帰る", "もう来る", "飲む?", "ああ、すごい", "これ来る"):
            self.assertFalse(cleaning.sounds_only(text), text)
        strip = cleaning.without_sounds
        self.assertEqual(strip("おいしい…ちゅるる、ちゅるる"), "おいしい…")
        self.assertEqual(strip("ねえ、こっち来て。"), "ねえ、こっち来て。")

    def test_tidy_looks_at_neighbours(self):
        tidy = cleaning.tidy
        talk = [[0, 1, "どこ行くの?", -0.2], [2, 3, "うん", -0.2], [30, 31, "うん", -0.2]]
        self.assertEqual(tidy(talk), talk[:2])
        dogs = [[i * 2, i * 2 + 1, "犬の声", -0.1] for i in range(6)]
        self.assertEqual(tidy(dogs), [[0, 1, "犬の声", -1.01]])
        self.assertEqual(tidy([[i, i + 0.5, "おやすみなさい", -0.1] for i in range(5)]), [])
        self.assertEqual(len(tidy(dogs[:3])), 3)
        self.assertEqual(tidy([]), [])

    def test_model_catalog(self):
        self.assertEqual(
            set(models.MODELS),
            {"whisper-ja-1.5b", "whisper-large-v3-turbo"},
        )
        with patch.object(models.SpeechModel, "installed", True):
            choose = models.choose
            self.assertEqual(choose("", ""), ("", ""))
            self.assertEqual(choose("", "en"), ("whisper-large-v3-turbo", "en"))
            self.assertEqual(choose(None, "ja"), ("whisper-ja-1.5b", "ja"))
            self.assertEqual(choose("whisper-large-v3-turbo", None)[1], "ja")
            for bad in (("missing", ""), ("whisper-ja-1.5b", "en"), ("", "ko")):
                with self.assertRaises(ValueError):
                    choose(*bad)

    def test_evaluation(self):
        def film(*lines):
            return [{"a": a, "b": a + 1500, "ja": ja, "conf": -0.3} for a, ja in lines]

        self.assertEqual(evaluate.plain("ドコ、行くのー?"), "どこ行くの")
        answer = film((0, "どこに行くの?"), (5000, "お腹すいた"), (9000, "もう帰ろう"))
        same = evaluate.compare([answer, answer], answer)["rows"][0]
        self.assertEqual((same["cer"], same["missing"], same["extra"]), (0, 0, 0))
        short = film((0, "どこに行くの"), (5000, "お腹すいた"))
        extra = film(*[(c["a"], c["ja"]) for c in answer], (20000, "ご飯たべる"))
        rows = evaluate.compare([short, extra], answer)["rows"]
        self.assertEqual((rows[0]["missing"], rows[0]["extra"]), (31.2, 0))
        self.assertEqual((rows[1]["missing"], rows[1]["extra"]), (0, 31.2))
        # With two versions each is measured against the other.
        rows = evaluate.compare([answer, short])["rows"]
        self.assertEqual([(r["backed"], r["caught"]) for r in rows], [(68.8, 100), (100, 68.8)])
        alone = evaluate.compare([short], answer)["rows"][0]
        self.assertEqual((alone["missing"], alone["backed"]), (31.2, None))
        # Two models agree. The third missed one line and invented another.
        odd = film((0, "どこに行くの"), (5000, "お腹すいた"), (20000, "また明日ね"))
        rows = evaluate.compare([answer, answer, odd])["rows"]
        self.assertEqual(rows[2]["caught"], 68.8)
        self.assertEqual(rows[2]["backed"], 68.8)
        self.assertEqual(rows[0]["caught"], 100)
        part = evaluate.compare([answer, short], answer, 4000, 8000)
        self.assertEqual([r["cer"] for r in part["rows"]], [0, 0])
        with self.assertRaises(ValueError):
            evaluate.compare([answer, short], answer, 60000)


if __name__ == "__main__":
    unittest.main()
