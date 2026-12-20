"""The process that holds a speech model. Its exit is what frees the GPU.

Run by recognize.py as `python -m speech.worker AUDIO DEVICE [MODEL] [LANGUAGE]`. It prints one
JSON value per line: the language and model in use, then progress from 0 to 1, then the cues.
"""

import json
import os
import sys
import wave
from pathlib import Path

from speech import models
from speech.cleaning import looping, tidy, worth_keeping
from speech.timing import WIDEST, linger, shorten, split_words, trim_words, turns
from speech.voice import RATE, speech_probability, speech_windows

LONGEST = 6  # Seconds a line may stay up.


def say(value):
    print(json.dumps(value), flush=True)


def find_cuda():
    """Let Windows load the CUDA libraries that pip installed. Keep the result alive."""
    handles = []
    if os.name == "nt":
        for folder in (Path(sys.prefix) / "Lib/site-packages/nvidia").glob("*/bin"):
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
            handles.append(os.add_dll_directory(str(folder)))
    return handles


def read(audio):
    import numpy as np

    with wave.open(audio, "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    return samples.astype(np.float32) / 32768


def listen(model, pcm, windows, language):
    """Everything worth keeping that the model hears."""
    length = len(pcm) / RATE

    def hear(chosen, start, share, again=False):
        result = []
        for line in model.listen(pcm, chosen, again) if chosen else ():
            result.append(line)
            say(start + share * line.end / length)
        return result

    heard = hear(windows, 0, 0.8)
    # A loop hides the words around it. Listen to those windows again without repetition.
    loops = [(s.start + s.end) / 2 for s in heard if looping(s.text, language)]
    heard = [s for s in heard if worth_keeping(s.text, s.conf, language)]
    looped = [w for w in windows if any(w[0] <= at <= w[1] for at in loops)]
    kept = [(s.start, s.end) for s in heard]
    heard += [
        s
        for s in hear(looped, 0.8, 0.2, again=True)
        if s.conf > -1
        and worth_keeping(s.text, s.conf, language)
        and not any(a < s.end and s.start < b for a, b in kept)
    ]
    return heard


def cut(heard, language):
    """Subtitle lines [start, end, text, conf] in seconds, in order and without overlaps."""
    rows = []
    for line in heard:
        words = trim_words(line.words)
        long = words and words[-1][1] - words[0][0] > LONGEST
        lines = turns(words) if long else [words]
        if language == "en":
            lines = [part for row in lines if row for part in shorten(row, LONGEST, WIDEST)]
        cues = [cue for row in lines for cue in split_words(row)]
        for a, b, text in cues or [(line.start, line.end, line.text)]:
            rows.append([a, b, text, round(line.conf, 2)])
    rows = tidy(sorted(rows, key=lambda row: row[0]), language)
    for row, after in zip(rows, rows[1:]):
        row[1] = min(row[1], max(after[0], row[0] + 0.1))
    if language == "en":
        linger(rows)
    return rows


def main(audio, device, identifier="", language=""):
    handles = find_cuda()
    os.environ["HF_HUB_OFFLINE"] = "1"
    from speech.listeners import WhisperListener, hear_language

    pcm = read(audio)
    windows = speech_windows(speech_probability(pcm))
    language = language or hear_language(pcm, windows, device)
    identifier = models.find(identifier, language).id
    say({"asr": identifier, "lang": language})
    model = WhisperListener(identifier, language, device)
    for a, b, text, conf in cut(listen(model, pcm, windows, language), language):
        a = round(a * 1000)
        say([a, max(a + 100, round(b * 1000)), text, conf])
    del handles


if __name__ == "__main__":
    main(*sys.argv[1:])
