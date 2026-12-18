"""Optional integration test with a recorded clip and a hidden Tk window."""

import os
import unittest
from time import monotonic
from unittest.mock import patch


@unittest.skipUnless(
    os.getenv("SIGNFLOW_VIDEO"), "Set SIGNFLOW_VIDEO to a video with visible hands"
)
class DesktopTest(unittest.TestCase):
    def test_replay(self):
        import cv2

        from signflow.app import App
        from signflow.camera import Camera, overlay
        from signflow.vision import Tracker

        app = App(0)
        app.withdraw()
        self.addCleanup(app.close)
        app.toggle_fullscreen()
        self.assertFalse(app.sidebar.winfo_manager())
        app.toggle_fullscreen()
        self.assertEqual(app.sidebar.winfo_manager(), "pack")
        app.toggle_fit()
        self.assertFalse(app.fill_view)
        app.toggle_fit()
        guide = app.guide()
        guide.withdraw()
        for category in guide.categories:
            guide.category(category)
            for index in range(guide.items.size()):
                guide.items.selection_clear(0, "end")
                guide.items.selection_set(index)
                guide.choose()
                if category == "Greetings":
                    self.assertEqual(guide.position, 1)
                    guide.toggle()
                    self.assertIsNone(guide.timer)
                    guide.restart()
                if category == "Conversation":
                    guide.advance()
                if category == "Everyday":
                    self.assertEqual(guide.position, 1)
        guide.destroy()
        tracker = Tracker(live=True)
        self.addCleanup(tracker.close)
        cap = cv2.VideoCapture(os.environ["SIGNFLOW_VIDEO"])
        self.addCleanup(cap.release)
        app.camera = Camera(0)
        app.select("Greetings")
        with patch.object(app.camera, "is_alive", return_value=True):
            while cap.grab():
                if int(cap.get(cv2.CAP_PROP_POS_FRAMES)) % 3:
                    continue
                ok, frame = cap.retrieve()
                self.assertTrue(ok)
                frame = cv2.flip(frame, 1)
                hands, names = tracker.detect(frame)
                overlay(frame, hands, names)
                app.camera.latest = (
                    monotonic(),
                    cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
                    hands,
                )
                if not app.frames and not app.recording:
                    app.capture()
                app.tick()
                if len(app.frames) >= 12 and sum(bool(len(h)) for h in app.frames) >= 5:
                    break
            self.assertGreaterEqual(sum(bool(len(h)) for h in app.frames), 5)
            app.capture()
            app.practice("Live", "Hello")
            original = app.text.get("1.0", "end-1c")
            with patch.object(app.words, "predict", return_value="Hello"):
                for t in range(10):
                    app.read_live(app.alphabet.example("L"), t * 0.1)
                app.read_live([], 1.4)
            self.assertIn("Matched", app.tip["text"])
            self.assertEqual(app.text.get("1.0", "end-1c"), original)
            app.select("Letters")
            app.pair_check.invoke()
            app.text.delete("1.0", "end")
            single = app.alphabet.example("L")
            pair = app.alphabet.example("A")
            for i in range(12):
                app.read_letter(single, i * 0.1)
            self.assertEqual(app.text.get("1.0", "end-1c"), "")
            for i in range(10):
                app.read_letter(single if i == 4 else pair, 2 + i * 0.1)
            self.assertEqual(app.text.get("1.0", "end-1c"), "A")
            app.append("AB")
            app.backspace()
            self.assertTrue(app.text.get("1.0", "end-1c").endswith("A"))
        app.camera = None
