"""The translation models the app can switch between."""

from dataclasses import dataclass

from runtime import MODEL_DIR


@dataclass(frozen=True)
class TranslationModel:
    id: str
    label: str
    folder: object
    repo: str
    revision: str
    files: tuple
    context: int
    temperature: float  # Default. Low keeps wording steady, high adds variety and risk.
    optional: bool = False  # Fetched only when asked for by name.

    @property
    def weights(self):
        return self.folder / self.files[0]

    @property
    def installed(self):
        return self.weights.is_file()


HOTTEST = 1.5
DEFAULT = WRITER = "gemma-4-12b"  # The writer reads the whole script and drafts the film sheet.
MODELS = {
    m.id: m
    for m in (
        TranslationModel(
            "gemma-4-12b",
            "Gemma 4 12B",
            MODEL_DIR / "gemma",
            "google/gemma-4-12B-it-qat-q4_0-gguf",
            "29d097773436b69ff9feafd636ab4cf873786537",
            ("gemma-4-12b-it-qat-q4_0.gguf",),
            20480,
            0.2,
        ),
        # A mixture of experts: llama.cpp keeps in RAM what does not fit on the graphics card.
        TranslationModel(
            "gemma-4-26b",
            "Gemma 4 26B · nâng cao",
            MODEL_DIR / "gemma-26b",
            "google/gemma-4-26B-A4B-it-qat-q4_0-gguf",
            "d1c082be9cf3c8a514acf63b8761f4b41935842e",
            ("gemma-4-26B_q4_0-it.gguf",),
            20480,
            0.2,
            optional=True,
        ),
        TranslationModel(
            "hy-mt3-7b",
            "Hy-MT3 7B · nhanh hơn",
            MODEL_DIR / "hy",
            "tencent/Hy-MT3-7B-GGUF",
            "main",
            ("Hy-MT3-7B-Q4_K_M.gguf",),
            8192,
            0.15,
        ),
    )
}


def find(identifier=None):
    model = MODELS.get(identifier or DEFAULT)
    if not model:
        raise ValueError("Model dịch không hợp lệ.")
    if not model.installed:
        raise ValueError(f"Chưa tải {model.label}. Chạy setup.cmd.")
    return model


def temperature(value, model):
    """The user's temperature for a model, or the model's own default."""
    if value is None:
        return model.temperature
    if type(value) not in (int, float) or not 0 <= value <= HOTTEST:
        raise ValueError(f"Temperature cần nằm trong khoảng 0 đến {HOTTEST}.".replace(".5", ",5"))
    return float(value)


def catalog():
    return [
        {
            "id": m.id,
            "label": m.label,
            "installed": m.installed,
            "temperature": m.temperature,
        }
        for m in MODELS.values()
    ]
