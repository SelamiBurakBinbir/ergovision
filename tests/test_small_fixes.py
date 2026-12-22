"""Kucuk iyilestirmeler: ilk karede taraf secimi, arayuz videosunda tus ipucu, diz dogrulamasi."""
import unittest
from types import SimpleNamespace

import numpy as np

from ergonomi.analyzer import IDX, Analyzer
from tests.test_pipeline import UPRIGHT, cfg_for_test, make_lms


class FirstFrameSideTests(unittest.TestCase):
    def test_first_frame_picks_more_visible_side(self):
        lms = make_lms(0.9, **UPRIGHT)
        for k in ("ear", "shoulder", "elbow", "wrist", "hip"):
            lms[IDX["right"][k]] = SimpleNamespace(x=lms[IDX["right"][k]].x, y=lms[IDX["right"][k]].y,
                                                   visibility=0.3)
        r = Analyzer(cfg_for_test(), "auto").process(lms, 1000, 1000)
        self.assertEqual(r["side"], "left")


class HintTests(unittest.TestCase):
    def _draw(self, show_keys):
        import cv2
        from ergonomi.exposure import Exposure, PartStats
        from ergonomi.overlay import draw_overlay
        captured = []
        real = cv2.putText

        def spy(img, text, *a, **k):
            captured.append(text)
            return real(img, text, *a, **k)
        frame = np.zeros((480, 640, 3), np.uint8)
        r = dict(valid=False, pts={}, facing=1, side="left")
        st = dict(method="rula", expo_rula=Exposure(5), expo_reba=Exposure(8), parts=PartStats())
        cv2.putText = spy
        try:
            draw_overlay(cv2, frame, r, st, 25.0, False, show_keys)
        finally:
            cv2.putText = real
        return " ".join(captured)

    def test_keys_hidden_in_ui_video(self):
        self.assertNotIn("q: cikis", self._draw(False))
        self.assertIn("q: cikis", self._draw(True))


class KneeValidationTests(unittest.TestCase):
    def test_manual_knee_optional(self):
        from ergonomi.validation import manual_knee
        pts = {"hip": (0, 0), "knee": (0, 10), "ankle": (10, 10)}
        self.assertAlmostEqual(manual_knee(pts), 90.0, places=6)
        self.assertIsNone(manual_knee({"hip": (0, 0)}))

    def test_system_knee_only_when_measured(self):
        from ergonomi.validation import system_knee
        self.assertEqual(system_knee({"knee_src": "measured", "knee_deg": 33.0}), 33.0)
        self.assertIsNone(system_knee({"knee_src": "estimated", "knee_deg": 20.0}))
        self.assertIsNone(system_knee({"knee_deg": 20.0}))


class CompareKneeTests(unittest.TestCase):
    def test_old_sessions_without_knee_column(self):
        import pandas as pd
        from ergonomi.compare import trial_metrics
        df = pd.DataFrame({"valid": [1, 1], "dt": [0.1, 0.1], "trunk_deg": [10, 20]})
        s = {"rula": {"mean": 3, "p90": 4, "pct_time_high_risk": 0}, "reba": {"mean": 3, "pct_time_high_risk": 0},
             "valid_ratio": 1, "valid_time_s": 0.2,
             "bottleneck": {"mean_excess": {p: 0 for p in ("trunk", "neck", "upper_arm", "wrist", "lower_arm")}}}
        m = trial_metrics({"summary": s, "df": df})
        self.assertIsNone(m["knee_deg"])


if __name__ == "__main__":
    unittest.main()
