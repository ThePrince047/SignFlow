"""Isolated sign recognition from a short sequence of hand poses."""

from pathlib import Path

import numpy as np

from .alphabet import encode


def features(frames, mirror=False):
    rows = []
    for frame in frames:
        hands = np.array([h for h in frame if np.any(h)], dtype=np.float32)
        if not len(hands):
            continue
        if mirror:
            hands[:, :, 0] = 1 - hands[:, :, 0]
        # Prefer the raised hand when the other hand rests at the waist.
        hands = hands[np.argsort(hands[:, :, 1].mean(axis=1))]
        shape = encode(hands[:1][None])[0].reshape(21, 3)
        wrist = hands[0, 0, :2]
        second = np.zeros(2)
        if len(hands) == 2:
            second = (hands[1, 0, :2] - wrist) * 3
        rows.append(
            np.r_[shape[[4, 8, 12, 16, 20, 5, 17], :2].flatten(), second, wrist]
        )
    if len(rows) < 5:
        raise ValueError("Show your hands for longer and try again.")
    rows = np.array(rows)
    # Suppress idle hands at the waist before aligning the active motion.
    active = rows[:, -1] < 0.66
    if active.sum() >= 3:
        rows = rows[active]
    height = rows[:, -1:] * 5
    rows[:, -2:] = (rows[:, -2:] - rows[:, -2:].mean(axis=0)) * 7
    rows = np.column_stack((rows, height))
    # Resample to smooth out frame rate and signing speed differences.
    times = np.linspace(0, len(rows) - 1, 16)
    return np.array(
        [np.interp(times, np.arange(len(rows)), col) for col in rows.T],
        dtype=np.float32,
    ).T


class Vocabulary:
    def __init__(self, path):
        self.path = Path(path)
        with np.load(Path(__file__).with_name("greetings.npz")) as data:
            self.samples = data["samples"]
            self.labels = data["labels"]
        with np.load(Path(__file__).with_name("everyday.npz")) as data:
            self.all_samples = np.concatenate((self.samples, data["samples"]))
            self.all_labels = np.concatenate((self.labels, data["labels"]))
            self.examples = dict(zip(data["names"].tolist(), data["examples"]))
        self.personal = {}
        if self.path.exists():
            with np.load(self.path) as data:
                self.personal = dict(zip(data["labels"], data["samples"]))

    def teach(self, label, frames):
        sample = features(frames)
        updated = {**self.personal, label: sample}
        temp = self.path.with_suffix(".tmp")
        with temp.open("wb") as file:
            np.savez_compressed(
                file, labels=list(updated), samples=list(updated.values())
            )
        temp.replace(self.path)
        self.personal = updated

    def predict(self, frames, *, greetings_only=False):
        samples = self.samples if greetings_only else self.all_samples
        labels = self.labels if greetings_only else self.all_labels
        if self.personal:
            samples = np.concatenate((samples, list(self.personal.values())))
            labels = np.concatenate((labels, list(self.personal)))
        return match(samples, labels, frames)


def match(samples, labels, frames):
    distances = []
    for mirror in (False, True):
        query = features(frames, mirror)
        # Allow a few frames of local timing variation in each direction.
        cost = np.abs(samples[:, :, None, :] - query).mean(axis=-1)
        cost[:, np.abs(np.subtract.outer(np.arange(16), np.arange(16))) > 2] = np.inf
        distances.append(
            (cost.min(axis=1).mean(axis=1) + cost.min(axis=2).mean(axis=1)) / 2
        )
    scores = np.minimum(*distances)
    best = scores.argmin()
    runner = scores[labels != labels[best]].min(initial=np.inf)
    if scores[best] > 0.32 or scores[best] > 0.94 * runner:
        return ""
    return str(labels[best])
