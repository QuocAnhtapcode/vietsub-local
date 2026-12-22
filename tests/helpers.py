"""Shared by the tests. Importing this first makes the backend importable."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from cues import check_cues


def cues(n=3):
    """Lines that differ from their neighbours: a repeated one would be left out of the film."""
    return check_cues(
        [
            {
                "a": i * 2000,
                "b": i * 2000 + 1300,
                "ja": "もしもし" + "。" * (i % 2),
                "vi": "",
                "full": "",
            }
            for i in range(n)
        ]
    )


class FakeServer:
    """Answers chats from a function. One character counts as one token."""

    def __init__(self, answer):
        self.answer = answer

    def size(self, text):
        return len(text)

    def chat(self, messages, tokens, **options):
        return self.answer(messages, options)
