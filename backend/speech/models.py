"""The speech recognition models the app can switch between.

Each is a CTranslate2 Whisper with its own word times. To add one, describe it here.
"""

from dataclasses import dataclass

from languages import NAMES
from runtime import MODEL_DIR

FOLDER = MODEL_DIR / "asr"
CT2 = ("config.json", "model.bin", "tokenizer.json", "vocabulary.json", "preprocessor_config.json")


@dataclass(frozen=True)
class SpeechModel:
    id: str
    label: str
    folder: object
    repo: str
    revision: str
    languages: tuple = ("ja",)
    files: tuple = CT2

    @property
    def installed(self):
        return not self.missing()

    def missing(self):
        return [self.folder / f for f in self.files if not (self.folder / f).is_file()]


DETECTOR = "whisper-large-v3-turbo"  # Hears which language a film speaks.
DEFAULT = {"ja": "whisper-ja-1.5b", "en": "whisper-large-v3-turbo"}
MODELS = {
    m.id: m
    for m in (
        SpeechModel(
            "whisper-ja-1.5b",
            "whisper-ja 1.5B",
            FOLDER / "whisper-ja-1.5b",
            "TransWithAI/whisper-ja-1.5B-ct2",
            "1527314b14da",
        ),
        SpeechModel(
            "whisper-large-v3-turbo",
            "Whisper large-v3-turbo",
            FOLDER / "whisper-large-v3-turbo",
            "dropbox-dash/faster-whisper-large-v3-turbo",
            "0a363e9161cb",
            ("ja", "en"),
        ),
    )
}


def find(identifier, language="ja"):
    model = MODELS.get(identifier or DEFAULT.get(language))
    if not model:
        raise ValueError("Model chép lời không hợp lệ.")
    if language not in model.languages:
        raise ValueError(f"{model.label} không chép được tiếng {NAMES.get(language, language)}.")
    if not model.installed:
        raise ValueError(f"Chưa tải {model.label}. Chạy setup.cmd.")
    return model


def choose(identifier, language):
    """Check a request. Both stay empty when the film itself should decide."""
    if not identifier and not language:
        for model in (DETECTOR, *DEFAULT.values()):
            find(model, MODELS[model].languages[0])
        return "", ""
    language = language or "ja"
    return find(identifier, language).id, language


def catalog():
    return [
        {"id": m.id, "label": m.label, "installed": m.installed, "languages": m.languages}
        for m in MODELS.values()
    ]
