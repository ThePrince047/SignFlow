"""A single background worker owns the camera and tracker."""

from threading import Event, Thread
from time import monotonic

import cv2

from .vision import Tracker

EDGES = [(0, 5), (5, 9), (9, 13), (13, 17), (17, 0), (0, 1)] + [
    (i, i + 1) for base in (1, 5, 9, 13, 17) for i in range(base, base + 3)
]


def overlay(frame, hands, names):
    h, w = frame.shape[:2]
    for hand, name in zip(hands, names):
        points = (hand[:, :2] * [w, h]).astype(int)
        low = points.min(axis=0) - 12
        high = points.max(axis=0) + 12
        cv2.rectangle(frame, tuple(low), tuple(high), (175, 215, 99), 1)
        cv2.putText(
            frame,
            name,
            (max(0, int(low[0])), max(18, int(low[1]) - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (175, 255, 99),
            2,
        )
        for a, b in EDGES:
            cv2.line(
                frame,
                tuple(points[a]),
                tuple(points[b]),
                (160, 240, 70),
                2,
                cv2.LINE_AA,
            )
        for point in points:
            cv2.circle(frame, tuple(point), 4, (245, 250, 255), -1, cv2.LINE_AA)


class Camera(Thread):
    def __init__(self, index):
        super().__init__(daemon=True)
        self.index = index
        self.stop = Event()
        self.latest = None
        self.error = ""
        self.status = "Loading hand model..."

    def run(self):
        tracker = cap = None
        try:
            tracker = Tracker(live=True)
            if self.stop.is_set():
                return
            self.status = "Opening camera..."
            cap = cv2.VideoCapture(self.index)
            if not cap.isOpened():
                raise RuntimeError(
                    "Camera unavailable. Check permissions or try --camera 1."
                )
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            while not self.stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("Camera disconnected. Reconnect and retry.")
                h, w = frame.shape[:2]
                frame = cv2.flip(frame, 1)
                sample = (
                    cv2.resize(frame, (640, round(h * 640 / w))) if w > 640 else frame
                )
                hands, names = tracker.detect(sample)
                overlay(frame, hands, names)
                self.latest = (
                    monotonic(),
                    cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
                    hands,
                )
        except Exception as exc:  # noqa: BLE001 - report worker failures to Tk
            self.error = str(exc) or type(exc).__name__
        finally:
            if cap is not None:
                cap.release()
            if tracker is not None:
                tracker.close()
