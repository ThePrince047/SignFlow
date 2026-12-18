"""MediaPipe inference and model management."""

import hashlib
import urllib.request
from pathlib import Path
from time import monotonic

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
DIGEST = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def model_bytes():
    path = ROOT / "hand_landmarker.task"
    if not path.exists():
        with urllib.request.urlopen(URL, timeout=25) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError("Hand model download failed verification")
        temp = path.with_suffix(".tmp")
        temp.write_bytes(data)
        temp.replace(path)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError(f"Invalid model. Rename {path} and restart.")
    return data


def distinct_hand(first, other):
    """A second detection of the same palm must not count as another hand."""
    palms = np.stack([first, other])[:, [0, 5, 9, 13, 17], :2]
    scale = np.linalg.norm(palms[:, 0] - palms[:, 2], axis=1).mean()
    separation = np.linalg.norm(palms[0] - palms[1], axis=1)
    return separation[0] > 0.45 * scale and separation.mean() > 0.55 * scale


class Tracker:
    def __init__(self, *, live=False):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        data = model_bytes()
        self.timestamp = -1
        self.next_search = 0

        def create(video):
            modes = vision.RunningMode
            return vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(
                    base_options=mp.tasks.BaseOptions(model_asset_buffer=data),
                    running_mode=modes.VIDEO if video else modes.IMAGE,
                    num_hands=2,
                    min_hand_detection_confidence=0.30 if live else 0.4,
                    min_hand_presence_confidence=0.35 if live else 0.4,
                    min_tracking_confidence=0.4,
                )
            )

        self.detector = create(live)
        self.search = create(False) if live else None

    def detect(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        if self.search is None:
            return self.unpack(self.detector.detect(image))
        now = monotonic()
        self.timestamp = max(self.timestamp + 1, int(now * 1000))
        hands, names = self.unpack(
            self.detector.detect_for_video(image, self.timestamp)
        )
        if len(hands) == 2:
            self.next_search = 0
        elif len(hands) == 1 and now >= self.next_search:
            # Crop past the detected wrist to separate nearby palms.
            width = rgb.shape[1]
            wrist = hands[0, 0, 0]
            if wrist < 0.5:
                start, end = int(width * min(0.48, wrist + 0.07)), width
            else:
                start, end = 0, int(width * max(0.52, wrist - 0.07))
            crop = np.ascontiguousarray(rgb[:, start:end])
            detail = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=crop)
            candidates, labels = self.unpack(self.search.detect(detail))
            candidates[:, :, [0, 2]] *= (end - start) / width
            candidates[:, :, 0] += start / width
            for candidate, label in zip(candidates, labels):
                if distinct_hand(hands[0], candidate):
                    return np.vstack((hands, candidate[None])), [*names, label]
            self.next_search = now + 0.12
        return hands, names

    @staticmethod
    def unpack(result):
        hands = np.array(
            [[(p.x, p.y, p.z) for p in hand] for hand in result.hand_landmarks],
            dtype=np.float32,
        ).reshape(-1, 21, 3)
        return hands, [item[0].category_name for item in result.handedness]

    def close(self):
        self.detector.close()
        if self.search is not None:
            self.search.close()
