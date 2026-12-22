"""Fetch what is missing: tools, fonts and models. With arguments, only the models named.

An optional model comes only when it is named.
"""

import sys

import tools
from speech import models as speech_models
from translation import models as translation_models

MODELS = speech_models.MODELS | translation_models.MODELS
NEEDED = [name for name, model in MODELS.items() if not getattr(model, "optional", False)]


def download(identifiers):
    from huggingface_hub import hf_hub_download

    for identifier in identifiers or NEEDED:
        model = MODELS[identifier]
        for name in model.files:
            if not (model.folder / name).is_file():
                print(f"{model.label} · {name}", flush=True)
                hf_hub_download(model.repo, name, revision=model.revision, local_dir=model.folder)
        print(f"{model.label} · OK", flush=True)


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if set(wanted) - set(MODELS):
        sys.exit("Model: " + ", ".join(MODELS))
    if not wanted:
        tools.install(tools.missing())
        print("Công cụ và phông chữ · OK", flush=True)
    download(wanted)
