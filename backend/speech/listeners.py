"""Run a speech model over windows of film."""

from collections import namedtuple

from speech import models
from speech.voice import RATE

Heard = namedtuple("Heard", "start end text conf words")  # words: (start, end, text) or empty


def load(folder, device):
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(folder),
        device=device,
        compute_type="int8_float16" if device == "cuda" else "int8",
        local_files_only=True,
    )


def hear_language(pcm, windows, device, samples=12):
    """Japanese or English, from the longest stretches of speech all over the film.

    Moans and music score for both. Real English scores for English alone, so a close result
    is a noisy Japanese film.
    """
    model = load(models.MODELS[models.DETECTOR].folder, device)
    score = {"ja": 0.0, "en": 0.0}
    length = len(pcm) / RATE
    rest = sorted(windows, key=lambda w: w[0] - w[1])
    chosen = []
    for n in range(samples):  # One from each part of the film, then the longest of the others.
        chosen += [w for w in rest if int(w[0] / length * samples) == n][:1]
    chosen += [w for w in rest if w not in chosen][: samples - len(chosen)]
    for a, b in chosen:
        found = dict(model.detect_language(pcm[int(a * RATE) : int(b * RATE)])[2])
        for language in score:
            score[language] += found.get(language, 0)
    return "en" if score["en"] > 2 * score["ja"] else "ja"


class WhisperListener:
    def __init__(self, identifier, language, device):
        from faster_whisper import BatchedInferencePipeline

        folder = models.find(identifier, language).folder
        self.language = language
        self.pipeline = BatchedInferencePipeline(load(folder, device))

    def listen(self, pcm, windows, again=False):
        segments, _ = self.pipeline.transcribe(
            pcm,
            language=self.language,
            task="transcribe",
            beam_size=8,
            batch_size=8,
            condition_on_previous_text=False,
            without_timestamps=False,
            word_timestamps=True,
            max_new_tokens=256,
            no_repeat_ngram_size=3 if again else 0,
            clip_timestamps=[{"start": a, "end": b} for a, b in windows],
        )
        for s in segments:
            words = [(w.start, w.end, w.word) for w in s.words or []]
            yield Heard(s.start, s.end, s.text.strip(), s.avg_logprob, words)
