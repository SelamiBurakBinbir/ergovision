"""Kucuk iyilestirmeler: ilk karede taraf secimi, videodaki puan tablosu, diz dogrulamasi."""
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


class OverlayTests(unittest.TestCase):
    """Videodaki tablo: RULA ve REBA yan yana, yalnizca o anki kare."""

    def _result(self, trunk, neck, upper_arm, lower_arm, wrist=10, knee=0, **extra):
        from ergonomi.reba import score_reba
        from ergonomi.rula import score_rula
        a = (trunk, neck, upper_arm, lower_arm, wrist)
        return dict(valid=True, pts={}, facing=1, side="left", arm="near", reba_arm="near",
                    wrist_fixed=True, trunk=trunk, neck=neck, upper_arm=upper_arm, lower_arm=lower_arm,
                    wrist=wrist, knee=knee,
                    **{**score_rula(*a), **score_reba(*a, knee=knee, knee_src="estimated"), **extra})

    def test_same_angle_shows_both_methods_scores(self):
        from ergonomi.overlay import table_rows
        r = self._result(-5, 12, -4, 23)
        self.assertEqual((r["rula"], r["reba"]), (2, 1))
        rows = {x[0]: x[1:] for x in table_rows(r)}
        self.assertEqual(rows["Gövde"], ("−5°", "1", "1", False))
        self.assertEqual(rows["Boyun"], ("12°", "2", "1", False))
        self.assertEqual(rows["Bilek"], ("10°*", "2", "1", False))
        self.assertEqual(rows["Diz"], ("~0°", "—", "+0", False))

    def test_strained_part_marked_only_when_posture_is_risky(self):
        from ergonomi.overlay import table_rows
        ok = self._result(-5, 12, -4, 23)          # RULA 2: kabul edilebilir
        self.assertFalse(any(x[4] for x in table_rows(ok)))
        bad = self._result(70, 5, 10, 80)
        self.assertGreaterEqual(bad["rula"], 3)
        self.assertEqual([x[0] for x in table_rows(bad) if x[4]], ["Gövde"])

    def test_note_when_methods_score_different_arms(self):
        from ergonomi.overlay import arm_note
        self.assertEqual(arm_note({"arm": "near", "reba_arm": "near"}), "")
        self.assertIn("uzak kol", arm_note({"arm": "far", "reba_arm": "far"}))
        self.assertIn("REBA uzak", arm_note({"arm": "near", "reba_arm": "far"}))

    def test_keys_hidden_in_ui_video(self):
        from ergonomi.overlay import hint_text
        self.assertEqual(hint_text(False, 25.0), "")
        self.assertIn("q: çıkış", hint_text(True, 25.0))

    def test_draws_on_any_frame_size(self):
        import cv2
        from ergonomi.overlay import draw_overlay
        invalid = dict(valid=False, pts={}, facing=None, side="left")
        for shape in ((48, 64, 3), (480, 640, 3), (1920, 1080, 3)):
            for r in (invalid, self._result(30, 25, 60, 30)):
                with self.subTest(shape=shape, valid=r["valid"]):
                    frame = np.zeros(shape, np.uint8)
                    draw_overlay(cv2, frame, r, {"method": "rula"}, 25.0, False, True)
                    self.assertTrue(frame.any())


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
