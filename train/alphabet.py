"""Run from repository root with python -m train.alphabet."""

import string
import zipfile

import numpy as np

from signflow.alphabet import Alphabet, encode


def main():
    with (
        zipfile.ZipFile(".data/eraakash.zip") as z,
        z.open("Indian Sign Language Gesture Landmarks.csv") as f,
    ):
        rows = np.loadtxt(f, delimiter=",", skiprows=1, dtype=np.float32)
    rng = np.random.default_rng(42)
    output = {}
    tests = []
    for n in [1, 2]:
        xs, ys = [], []
        for idx, label in enumerate(string.ascii_uppercase):
            hands = rows[(rows[:, 0] == idx) & (rows[:, 1] == n - 1), 2:].reshape(
                -1, 2, 21, 3
            )[:, :n]
            if len(hands) < 150:
                continue
            # Reserve the last contiguous block before sampling the reference set.
            split = int(0.8 * len(hands))
            chosen = rng.choice(split, 96, replace=False)
            xs.append(encode(hands[chosen]))
            ys.extend([label] * len(chosen))
            tests.extend((label, h) for h in hands[split::10])
        output[f"x{n}"] = np.vstack(xs)
        output[f"y{n}"] = np.array(ys)
    path = "signflow/letters.npz"
    np.savez_compressed(path, **output)
    model = Alphabet(path)
    for letter in string.ascii_uppercase:
        results = [model.predict(h) for label, h in tests if label == letter]
        print(letter, len(results), results.count(letter), results.count(""))


if __name__ == "__main__":
    main()
