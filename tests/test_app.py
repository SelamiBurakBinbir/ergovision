"""app.run uctan uca: sahte kamera/video ile (gercek MediaPipe, bos kareler).

Hata 5: Ctrl+C ile durdurunca summary.json yazilmiyordu.
Hata 8: q ile cikista son kare sayilmiyordu (gecerli oran > %100 olabiliyordu).
Hata 9: --save-video tek basina out/run'in uzerine yaziyordu.
"""
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np


def make_fake_capture(n_frames, interrupt_at=None):
    class FakeCap:
        def __init__(self, *a, **k):
            self.i = 0

        def isOpened(self):
            return True

        def set(self, *a):
            return True

        def get(self, prop):
            import cv2
            if prop == cv2.CAP_PROP_FPS:
                return 25.0
            if prop == cv2.CAP_PROP_POS_MSEC:
                return (self.i - 1) * 40.0
            return 0.0

        def read(self):
            if interrupt_at is not None and self.i == interrupt_at:
                raise KeyboardInterrupt
            if self.i >= n_frames:
                return False, None
            self.i += 1
            return True, np.zeros((120, 160, 3), np.uint8)

        def release(self):
            pass
    return FakeCap


def args_for(src, log, **kw):
    base = dict(source=src, method="rula", config="config.yaml", backend="msmf", side="auto",
                window=None, neck_offset=None, complexity=0, log=log, save_video=False,
                no_display=True)
    base.update(kw)
    return SimpleNamespace(**base)


class AppRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.video = os.path.join(self.tmp.name, "v.mp4")
        open(self.video, "wb").close()

    def tearDown(self):
        self.tmp.cleanup()

    def summary(self, log):
        with open(os.path.join(log, "summary.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_ctrl_c_still_writes_summary(self):
        import app
        import cv2
        log = os.path.join(self.tmp.name, "s1")
        with mock.patch.object(cv2, "VideoCapture", make_fake_capture(50, interrupt_at=5)):
            app.run(args_for(self.video, log))
        s = self.summary(log)
        self.assertTrue(s["interrupted"])
        self.assertEqual(s["frames"], 5)

    def test_q_counts_last_frame(self):
        import app
        import cv2
        log = os.path.join(self.tmp.name, "s2")
        keys = iter([255, 255, ord("q")])
        with mock.patch.object(cv2, "VideoCapture", make_fake_capture(50)), \
                mock.patch.object(cv2, "imshow"), mock.patch.object(cv2, "destroyAllWindows"), \
                mock.patch.object(cv2, "waitKey", lambda *_: next(keys)):
            app.run(args_for(self.video, log, no_display=False))
        s = self.summary(log)
        self.assertEqual(s["frames"], 3)
        with open(os.path.join(log, "rula_log.csv"), encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()) - 1, 3)
        self.assertLessEqual(s["valid_ratio"], 1.0)

    def test_video_time_from_timestamps(self):
        import app
        import cv2
        log = os.path.join(self.tmp.name, "s3")
        with mock.patch.object(cv2, "VideoCapture", make_fake_capture(26)):
            app.run(args_for(self.video, log))
        self.assertAlmostEqual(self.summary(log)["duration_s"], 1.0, places=3)   # 25 x 40 ms

    def test_save_video_without_log_uses_new_folder(self):
        import app
        import cv2
        cwd = os.getcwd()
        try:
            os.chdir(self.tmp.name)
            os.makedirs("out", exist_ok=True)
            with mock.patch.object(cv2, "VideoCapture", make_fake_capture(3)):
                app.run(args_for(self.video, None, save_video=True))
            runs = [d for d in os.listdir("out") if d.startswith("run_")]
            self.assertEqual(len(runs), 1)
        finally:
            os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
