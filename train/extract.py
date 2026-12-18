"""Extract only landmark tracks from the INCLUDE greetings subset."""

import zipfile
from pathlib import Path

import cv2
import numpy as np

from signflow.vision import Tracker


def extract():
    tracker = Tracker()
    tracks = {}
    with zipfile.ZipFile(".data/greetings.zip") as archive:
        for i, name in enumerate(sorted(archive.namelist())):
            if not name.lower().endswith(".mp4"):
                continue
            path = Path(".data/clip.mp4")
            path.write_bytes(archive.read(name))
            cap = cv2.VideoCapture(str(path))
            frames = []
            stride = max(1, round(cap.get(cv2.CAP_PROP_FPS) / 9))
            while cap.grab():
                if int(cap.get(cv2.CAP_PROP_POS_FRAMES)) % stride:
                    continue
                ok, frame = cap.retrieve()
                if not ok:
                    break
                h, w = frame.shape[:2]
                image = cv2.resize(frame, (640, round(640 * h / w)))
                hands, _ = tracker.detect(cv2.flip(image, 1))
                padded = np.zeros((2, 21, 3), np.float32)
                padded[: len(hands)] = hands
                frames.append(padded)
            cap.release()
            key = f"{Path(name).parent.name}_{i}"
            tracks[key] = np.array(frames)
            print(key, len(frames), sum(np.any(f) for f in frames), flush=True)
    tracker.close()
    np.savez_compressed(".data/tracks.npz", **tracks)


if __name__ == "__main__":
    extract()
