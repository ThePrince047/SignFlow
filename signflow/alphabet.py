"""Match poses against normalized ISL reference examples."""

import numpy as np


def encode(points):
    """Batch of (hands, 21, xyz) in 4:3 frame coordinates, sorted by wrist."""
    points = np.asarray(points, dtype=np.float32)
    if points.shape[1] == 2:
        points = points.copy()
        swap = points[:, 0, 0, 0] > points[:, 1, 0, 0]
        points[swap] = points[swap, ::-1]
    wrist = points[:, :, :1]
    local = (points - wrist) * np.array([1, 0.75, 0.45], np.float32)
    scale = np.linalg.norm(local[:, :, [5, 9, 13, 17]], axis=-1).mean(axis=2).clip(0.01)
    shape = (local / scale[:, :, None, None]).reshape(len(points), -1)
    if points.shape[1] == 1:
        return shape
    delta = (wrist[:, 1, 0, :2] - wrist[:, 0, 0, :2]) * [1, 0.75]
    offset = delta / scale.mean(axis=1, keepdims=True)
    return np.column_stack((shape, offset)).astype(np.float32)


class Alphabet:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as data:
            self.bank = {n: (data[f"x{n}"], data[f"y{n}"]) for n in (1, 2)}

    def example(self, letter):
        """Reconstruct a representative sample for the visual guide."""
        for n, (bank, labels) in self.bank.items():
            group = bank[labels == letter]
            if not len(group):
                continue
            distances = np.mean((group - group.mean(axis=0)) ** 2, axis=1)
            for i in distances.argsort():
                row = group[i]
                points = row[: n * 63].reshape(n, 21, 3).copy()
                if n == 2:
                    points[1, :, :2] += row[-2:]
                points /= [1, 0.75, 0.45]
                if self.predict(points) == letter:
                    return points
        raise ValueError(f"Missing reference pose for {letter}")

    def predict(self, points):
        if not len(points):
            return ""
        bank, labels = self.bank[len(points)]
        both = np.stack([points, points])
        both[1, :, :, 0] = 1 - both[1, :, :, 0]
        features = encode(both)
        distances = np.minimum(
            *(np.mean((bank - row) ** 2, axis=1) for row in features)
        )
        nearest = np.argpartition(distances, 4)[:5]
        choices, counts = np.unique(labels[nearest], return_counts=True)
        if counts.max() < 4 or distances[nearest].mean() > 0.065:
            return ""
        return str(choices[counts.argmax()])


class Hold:
    """Commit once per steady sign. Brief tracking gaps do not rearm it."""

    def __init__(self, seconds=0.75):
        self.seconds = seconds
        self.last = self.candidate = ""
        self.start = 0
        self.previous = None

    def update(self, label, now):
        if (
            label != self.candidate
            or self.previous is None
            or now - self.previous > 0.45
        ):
            self.start, self.candidate = now, label
        self.previous = now
        elapsed = now - self.start
        if not label and elapsed >= 0.35:
            self.last = ""
        if label and self.last != label and elapsed >= self.seconds:
            self.last = label
            return label
        return ""
