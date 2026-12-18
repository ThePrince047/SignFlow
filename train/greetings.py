"""Build the greeting vocabulary and evaluate held-out recordings."""

import numpy as np

from signflow.words import features, match


def main():
    training = []
    tests = []
    with np.load(".data/tracks.npz") as tracks:
        for key, frames in tracks.items():
            label, i = key.split("_")
            try:
                sample = features(frames)
            except ValueError:
                print("Too few frames", key)
                continue
            if int(i) % 12 >= 10:
                tests.append((label, frames))
            else:
                training.append((label, sample))
    samples = np.array([s for _, s in training])
    labels = np.array([l for l, _ in training])
    np.savez_compressed("signflow/greetings.npz", samples=samples, labels=labels)
    for label, frames in tests:
        print(label, "->", match(samples, labels, frames) or "?")


if __name__ == "__main__":
    main()
