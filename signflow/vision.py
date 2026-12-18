"""MediaPipe inference and model management."""

import hashlib
import urllib.request
from pathlib import Path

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


class Tracker:
    def __init__(self):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        self.detector = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_buffer=model_bytes()),
                num_hands=2,
                min_hand_detection_confidence=0.4,
                min_hand_presence_confidence=0.4,
            )
        )

    def detect(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.detector.detect(
            self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        )
        hands = np.array(
            [[(p.x, p.y, p.z) for p in hand] for hand in result.hand_landmarks],
            dtype=np.float32,
        ).reshape(-1, 21, 3)
        return hands, [item[0].category_name for item in result.handedness]

    def close(self):
        self.detector.close()
