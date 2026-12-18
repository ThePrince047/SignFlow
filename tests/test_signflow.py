import string
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from signflow.alphabet import Alphabet, Hold, encode
from signflow.camera import Camera
from signflow.vision import ROOT, distinct_hand
from signflow.words import Vocabulary, features


class RecognitionTests(unittest.TestCase):
    def test_recovery_rejects_duplicate_palm(self):
        model = Alphabet(ROOT / "signflow/letters.npz")
        first, second = model.example("A")
        self.assertFalse(distinct_hand(first, first + 0.02))
        self.assertTrue(distinct_hand(first, second))

    def test_hold_release_repeat(self):
        hold = Hold()
        values = [hold.update("A", i * 0.2) for i in range(15)]
        self.assertEqual("".join(values), "A")
        for t in (3, 3.2, 3.4):
            hold.update("", t)
        self.assertEqual(
            "".join(hold.update("A", 3.6 + i * 0.2) for i in range(5)), "A"
        )

    def test_tracking_gap(self):
        hold = Hold()
        hold.update("B", 0)
        self.assertEqual(hold.update("B", 2), "")

    def test_position_scale_and_hand_order(self):
        hands = np.random.default_rng(1).random((1, 2, 21, 3))
        np.testing.assert_allclose(
            encode(hands), encode(hands[:, ::-1] * 2 + 0.2), atol=1e-5
        )

    def test_alphabet(self):
        model = Alphabet(ROOT / "signflow/letters.npz")
        self.assertEqual(
            set(np.concatenate([y for _, y in model.bank.values()])),
            set(string.ascii_uppercase),
        )
        self.assertEqual(model.predict([]), "")
        for letter in string.ascii_uppercase:
            self.assertEqual(model.predict(model.example(letter)), letter)
        self.assertEqual(model.predict(np.zeros((1, 21, 3))), "")

    def test_custom_sign_round_trip(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "personal.npz"
            vocab = Vocabulary(path)
            self.assertEqual(len(set(vocab.labels)), 9)
            frames = np.random.default_rng(9).random((12, 1, 21, 3))
            vocab.teach("Thanks", frames)
            self.assertEqual(Vocabulary(path).predict(frames), "Thanks")

    def test_short_recording(self):
        with self.assertRaises(ValueError):
            features([[], []])

    @patch("signflow.camera.Tracker")
    @patch("signflow.camera.cv2.VideoCapture")
    def test_camera_failure_releases_resources(self, cap, tracker):
        cap.return_value.isOpened.return_value = False
        camera = Camera(0)
        camera.run()
        self.assertIn("unavailable", camera.error)
        cap.return_value.release.assert_called_once()
        tracker.return_value.close.assert_called_once()
