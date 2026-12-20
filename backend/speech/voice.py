"""Where in the film somebody speaks."""

RATE = 16000  # Samples per second, everywhere in this package.


FRAME = 512  # Samples per voice detector step.
VOICE = 0.35  # Speech probability that opens a window.


def speech_windows(prob, step=FRAME / RATE, pause=1.5, pad=0.3, shortest=0.2, longest=28.0):
    """Windows of film to transcribe, in seconds, from per-frame speech probabilities.

    Short pauses stay inside so Whisper hears whole exchanges. It can take 30 seconds at
    once, so longer stretches break where speech is least likely.
    """
    found = []
    start = quiet = None
    for i, p in enumerate([*prob, *[0.0] * (int(pause / step) + 2)]):
        if p >= VOICE:
            start, quiet = i if start is None else start, None
        elif start is not None and p < VOICE - 0.15:
            quiet = i if quiet is None else quiet
            if (i - quiet) * step >= pause:
                if (quiet - start) * step >= shortest:
                    found.append((start, quiet))
                start = quiet = None
    limit = int((longest - 2 * pad) / step)
    parts = []
    for a, b in found:
        while b - a > limit:
            cut = min(
                range(a + limit // 3, a + limit), key=lambda i: sum(prob[max(0, i - 4) : i + 5])
            )
            parts.append((a, cut))
            a = cut
        parts.append((a, b))
    end = len(prob) * step
    windows = [[max(0, a * step - pad), min(end, b * step + pad)] for a, b in parts]
    for left, right in zip(windows, windows[1:]):
        if left[1] > right[0]:
            left[1] = right[0] = (left[1] + right[0]) / 2
    return windows


def speech_probability(pcm, every=10, settle=5):
    """Silero's memory sticks at "no speech" after minutes of dense noise, and faster-whisper
    carries it through the whole film. Renew it every few seconds instead.
    """
    import numpy as np
    from faster_whisper.vad import get_vad_model

    model = get_vad_model()
    count = len(pcm) // FRAME
    every, settle = (int(s * RATE / FRAME) for s in (every, settle))
    out = []
    for at in range(0, count, every):
        first = max(0, at - settle)
        # The detector writes into its input, so give it a copy.
        piece = pcm[first * FRAME : min(count, at + every) * FRAME].copy()
        out.append(np.asarray(model(piece)).reshape(-1)[at - first :])
    return np.concatenate(out).tolist() if out else []
