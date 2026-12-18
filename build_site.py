"""Export only public examples, models and browser assets to a static site."""

import json
import shutil
import string

import numpy as np

from signflow.alphabet import Alphabet
from signflow.camera import EDGES
from signflow.guide import DIALOGUES, GESTURES, GREETINGS
from signflow.vision import ROOT, model_bytes


def build():
    out = ROOT / "signflow-site"
    runtime = ROOT / ".data/browser/node_modules/@mediapipe/tasks-vision"
    if not runtime.is_dir():
        raise SystemExit("Install the browser runtime first. See HOSTING.md.")
    src = ROOT / "signflow"
    out.mkdir(exist_ok=True)
    for name in (
        "index.html",
        "app.mjs",
        "recognition.mjs",
        "style.css",
        "Apache-2.0.txt",
    ):
        shutil.copyfile(ROOT / "web" / name, out / name)
    shutil.copyfile(runtime / "vision_bundle.mjs", out / "vision_bundle.mjs")
    shutil.copytree(runtime / "wasm", out / "wasm", dirs_exist_ok=True)
    (out / "examples").mkdir(exist_ok=True)
    for name in GREETINGS:
        shutil.copyfile(
            src / "examples" / f"{name}.mp4", out / "examples" / f"{name}.mp4"
        )
    (out / "hand_landmarker.task").write_bytes(model_bytes())
    alphabet = Alphabet(src / "letters.npz")
    data = {
        "edges": EDGES,
        "greetings": GREETINGS,
        "dialogues": DIALOGUES,
        "gestures": GESTURES,
        "poses": {k: alphabet.example(k).tolist() for k in string.ascii_uppercase},
    }
    for n, (bank, labels) in alphabet.bank.items():
        bank.astype("<f4").tofile(out / f"letters{n}.bin")
        data[f"letters{n}"] = labels.tolist()
    with np.load(src / "greetings.npz") as g, np.load(src / "everyday.npz") as e:
        data["labels"] = g["labels"].tolist() + e["labels"].tolist()
        data["examples"] = dict(
            zip(e["names"].tolist(), np.round(e["examples"]).astype(int).tolist())
        )
        np.concatenate([g["samples"], e["samples"]]).astype("<f4").tofile(
            out / "words.bin"
        )
    (out / "catalog.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Ready to upload {out}")


if __name__ == "__main__":
    build()
