import string
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from signflow.alphabet import Alphabet, Hold, encode
from signflow.camera import Camera
from signflow.live import LiveSigns
from signflow.vision import ROOT, distinct_hand
from signflow.words import Vocabulary, features


class RecognitionTests(unittest.TestCase):
    def test_live_separates_signs_after_rest(self):
        hand = np.full((1, 21, 3), 0.4)
        rest = np.full((1, 21, 3), 0.9)
        live = LiveSigns()
        frames = (
            [hand] * 6 + [rest] * 2 + [hand] * 5 + [rest] * 6 + [hand] * 8 + [rest] * 6
        )
        clips = [
            clip
            for i, frame in enumerate(frames)
            if (clip := live.update(frame, i / 10))
        ]
        self.assertEqual([len(clip) for clip in clips], [11, 8])

    def test_live_timeout_requires_release(self):
        hand = np.full((1, 21, 3), 0.5)
        live = LiveSigns()
        clips = [live.update(hand, i / 10) for i in range(110)]
        self.assertEqual(sum(clip is not None for clip in clips), 1)
        self.assertIsNone(live.update([], 11.5))
        self.assertFalse(live.waiting)

    def test_guide_matches_vocabulary(self):
        from signflow.guide import DIALOGUES, EXAMPLES, GREETINGS

        with TemporaryDirectory() as folder:
            words = Vocabulary(Path(folder) / "personal.npz")
            self.assertEqual(
                set(words.all_labels), set(GREETINGS) | set(words.examples)
            )
            for label in GREETINGS:
                self.assertTrue((EXAMPLES / f"{label}.mp4").is_file())
            for dialogue in DIALOGUES.values():
                for _, sign in dialogue:
                    self.assertIn(sign, words.all_labels)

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
