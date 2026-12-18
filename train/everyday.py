"""Build the everyday vocabulary and its landmark demonstrations."""

import hashlib
import io
import zipfile
from pathlib import Path

import numpy as np

from signflow.words import Vocabulary, features

LABELS = {
    "water": "Water",
    "time": "Time",
    "understand": "Understand",
    "namaste": "Namaste",
    "byebye": "Bye bye",
    "please": "Please",
    "sorry": "Sorry",
    "correct": "Correct",
    "good": "Good",
    "bad": "Bad",
    "food": "Food",
    "lunch": "Lunch",
    "house": "House",
    "iloveyou": "I love you",
    "deaf": "Deaf",
}


def recordings():
    with zipfile.ZipFile(".data/phrases.zip") as outer:
        raw = outer.read(outer.namelist()[0])
    if (
        hashlib.sha256(raw).hexdigest()
        != "b7113209b6d72bd709ca155efce9fcf8b0888e64b2f4f41f7e3287b8b8be68c1"
    ):
        raise ValueError("Unexpected common phrases dataset")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for key, label in LABELS.items():
            for i in range(30):
                rows = np.stack(
                    [
                        np.load(io.BytesIO(archive.read(f"MP_Data/{key}/{i}/{j}.npy")))
                        for j in range(30)
                    ]
                )
                # Holistic stores pose (33x4), face (468x3), then two hands.
                hands = rows[:, -126:].reshape(-1, 2, 21, 3).astype(np.float32)
                pose = rows[:, :132].reshape(-1, 33, 4)
                body = pose[:, [11, 12, 0], :2]
                demo = np.concatenate(
                    (body, hands.reshape(-1, 42, 3)[:, :, :2]), axis=1
                )
                yield label, i, hands, (demo * [480, 270]).astype(np.float32)


def main():
    groups = {}
    tests = []
    for label, i, hands, demo in recordings():
        if i >= 25:
            tests.append((label, hands))
            continue
        try:
            sample = features(hands)
        except ValueError:
            continue
        visible = np.count_nonzero(
            (hands[:, :, 0, 1] > 0) & (hands[:, :, :, 1].min(axis=2) < 0.72)
        )
        groups.setdefault(label, []).append((sample, demo, visible))
    labels, samples, examples = [], [], []
    for name, items in groups.items():
        print(name, len(items), max(item[2] for item in items))
        if len(items) < 5:
            raise ValueError(name)
        examples.append(max(items, key=lambda item: item[2])[1])
        for sample, _, _ in items:
            labels.append(name)
            samples.append(sample)
    np.savez_compressed(
        "signflow/everyday.npz",
        labels=labels,
        samples=samples,
        names=list(groups),
        examples=examples,
    )
    vocab = Vocabulary(Path(".data/unused.npz"))
    results = []
    for label, hands in tests:
        try:
            prediction = vocab.predict(hands)
        except ValueError:
            prediction = ""
        results.append((label, prediction))
    for name in groups:
        print(name, [p for label, p in results if label == name])
    print(
        "Total, correct, rejected",
        len(results),
        sum(a == b for a, b in results),
        sum(not b for _, b in results),
    )


if __name__ == "__main__":
    main()
