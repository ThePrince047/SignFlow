"""Descriptive gestures for the original upright-hand demo."""

import numpy as np


def gesture(hand):
    def distance(i, j):
        return np.linalg.norm(hand[i, :2] - hand[j, :2])

    tips = [8, 12, 16, 20]
    fingers = tuple(hand[i, 1] < hand[i - 2, 1] for i in tips)
    thumb = distance(4, 17) > distance(2, 17)
    if all(fingers[1:]) and distance(4, 8) < 0.34 * distance(0, 9):
        return "OK"
    if fingers == (True, False, False, True):
        return "Rock on"
    if thumb and not any(fingers) and hand[4, 1] < hand[3, 1]:
        return "Thumbs up"
    return {
        (False, False, False, False, False): "Fist",
        (True, True, True, True, True): "Open hand",
        (False, True, True, False, False): "Peace",
        (False, True, False, False, False): "Pointing",
        (False, False, False, False, True): "Pinky promise",
    }.get((thumb, *fingers), "Unknown")
