"""Diz fleksiyonu (REBA bacak puani eki).

REBA: ayakta diz 30-60 derece -> +1, > 60 derece -> +2; oturarak calismada eklenmez.
Ayak bilegi gorunmuyorsa diz, uyluk acisindan alt sinir olarak tahmin edilir;
diz de gorunmuyorsa config'teki reba_knee_adj kullanilir.
"""
import unittest

from ergonomi.analyzer import Analyzer
from ergonomi.geometry import knee_flexion
from ergonomi.reba import knee_adjustment, score_reba
from tests.test_pipeline import UPRIGHT, cfg_for_test, make_lms

BASE = {"seated": 0, "reba_knee_adj": 0}


class KneeGeometryTests(unittest.TestCase):
    def test_straight_and_right_angle(self):
        self.assertAlmostEqual(knee_flexion((0, 0), (0, 10), (0, 20)), 0.0, places=6)
        self.assertAlmostEqual(knee_flexion((0, 0), (0, 10), (10, 10)), 90.0, places=6)

    def test_degenerate(self):
        self.assertIsNone(knee_flexion((0, 0), (0, 0), (0, 5)))


class KneeAdjustmentTests(unittest.TestCase):
    def test_thresholds_standing(self):
        for knee, adj in ((0, 0), (29.9, 0), (30, 1), (60, 1), (60.1, 2), (120, 2)):
            with self.subTest(knee=knee):
                self.assertEqual(knee_adjustment(knee, BASE), (adj, "measured"))

    def test_seated_never_adds(self):
        self.assertEqual(knee_adjustment(95, {**BASE, "seated": 1}), (0, "seated"))

    def test_hidden_knee_falls_back_to_config(self):
        self.assertEqual(knee_adjustment(None, {**BASE, "reba_knee_adj": 2}), (2, "config"))

    def test_bent_knees_raise_reba(self):
        args = (40, 10, 30, 80, 10)
        straight = score_reba(*args, inp=BASE, knee=10)
        bent = score_reba(*args, inp=BASE, knee=70)
        self.assertGreater(bent["reba_a"], straight["reba_a"])
        self.assertEqual(bent["reba_knee_adj"], 2)


def standing_lms(knee_xy, ankle_xy, vis=0.9):
    lms = make_lms(vis, **UPRIGHT)
    from ergonomi.analyzer import IDX
    from types import SimpleNamespace
    for side in ("left", "right"):
        lms[IDX[side]["knee"]] = SimpleNamespace(x=knee_xy[0], y=knee_xy[1], visibility=vis)
        lms[IDX[side]["ankle"]] = SimpleNamespace(x=ankle_xy[0], y=ankle_xy[1], visibility=vis)
    return lms


class AnalyzerKneeTests(unittest.TestCase):
    def test_straight_leg_measured_zero(self):
        r = Analyzer(cfg_for_test(), "right").process(standing_lms((0.5, 0.85), (0.5, 1.0)), 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertAlmostEqual(r["knee"], 0.0, places=3)
        self.assertEqual((r["reba_knee_adj"], r["reba_knee_src"]), (0, "measured"))

    def test_bent_leg_adds_two(self):
        # kalca (0.5,0.7) -> diz (0.6,0.8) -> ayak bilegi (0.5,0.9): ic aci 90 -> fleksiyon 90
        r = Analyzer(cfg_for_test(), "right").process(standing_lms((0.6, 0.8), (0.5, 0.9)), 1000, 1000)
        self.assertAlmostEqual(r["knee"], 90.0, places=3)
        self.assertEqual(r["reba_knee_adj"], 2)

    def hidden(self, *names):
        lms = standing_lms((0.6, 0.8), (0.5, 0.9))
        from ergonomi.analyzer import IDX
        for side in ("left", "right"):
            for n in names:
                lms[IDX[side][n]].visibility = 0.1
        return Analyzer(cfg_for_test(), "right").process(lms, 1000, 1000)

    def test_hidden_ankle_uses_thigh_estimate(self):
        # kalca (0.5,0.7) -> diz (0.6,0.8): uyluk dikeyle 45 derece -> tahmin 45 (gercek 90'in alt siniri)
        r = self.hidden("ankle")
        self.assertTrue(r["valid"])
        self.assertAlmostEqual(r["knee"], 45.0, places=3)
        self.assertEqual((r["reba_knee_adj"], r["reba_knee_src"]), (1, "estimated"))
        self.assertNotIn("ankle", r["pts"])
        self.assertIn("knee", r["pts"])

    def test_hidden_knee_falls_back_to_config_and_frame_stays_valid(self):
        r = self.hidden("knee", "ankle")
        self.assertTrue(r["valid"])
        self.assertIsNone(r["knee"])
        self.assertEqual(r["reba_knee_src"], "config")
        self.assertNotIn("knee", r["pts"])


class ThighEstimateTests(unittest.TestCase):
    def test_vertical_and_horizontal_thigh(self):
        from ergonomi.geometry import thigh_from_vertical
        self.assertAlmostEqual(thigh_from_vertical((0, 0), (0, 10)), 0.0, places=6)
        self.assertAlmostEqual(thigh_from_vertical((0, 0), (-10, 0)), 90.0, places=6)

    def test_estimate_never_exceeds_true_flexion_with_foot_on_floor(self):
        """Baldir dikey ya da one egikken (ayak dizin arkasinda) tahmin <= gercek diz acisi."""
        import math
        from ergonomi.geometry import thigh_from_vertical
        hip = (0.0, 0.0)
        for thigh in range(0, 91, 10):
            knee = (math.sin(math.radians(thigh)), math.cos(math.radians(thigh)))
            for shin in range(0, 41, 10):          # baldirin dikeyden one egimi
                ankle = (knee[0] - math.sin(math.radians(shin)), knee[1] + math.cos(math.radians(shin)))
                with self.subTest(thigh=thigh, shin=shin):
                    self.assertLessEqual(thigh_from_vertical(hip, knee),
                                         knee_flexion(hip, knee, ankle) + 1e-6)

if __name__ == "__main__":
    unittest.main()


class AutoPostureTests(unittest.TestCase):
    """Durus her karede uyluk acisindan otomatik belirlenir (soru sorulmaz)."""

    def run_frames(self, knee_xy, ankle_xy, n=10, posture="auto"):
        cfg = cfg_for_test()
        cfg["analysis"]["posture"] = posture
        an = Analyzer(cfg, "right")
        r = None
        for _ in range(n):
            r = an.process(standing_lms(knee_xy, ankle_xy), 1000, 1000)
        return r

    def test_horizontal_thigh_is_seated_no_knee_adjustment(self):
        # kalca (0.5,0.7) -> diz (0.65,0.7): uyluk yatay; diz 90 derece -> oturuyor, ek yok
        r = self.run_frames((0.65, 0.7), (0.65, 0.85))
        self.assertTrue(r["seated"])
        self.assertEqual((r["reba_knee_adj"], r["reba_knee_src"]), (0, "seated"))

    def test_vertical_thigh_is_standing(self):
        r = self.run_frames((0.6, 0.8), (0.5, 0.9))     # uyluk 45 derece: ayakta, diz 90 -> +2
        self.assertFalse(r["seated"])
        self.assertEqual(r["reba_knee_adj"], 2)

    def test_config_override_standing_for_squat_tasks(self):
        r = self.run_frames((0.65, 0.7), (0.65, 0.85), posture="standing")
        self.assertFalse(r["seated"])
        self.assertEqual(r["reba_knee_adj"], 2)

    def test_hidden_legs_default_to_standing(self):
        lms = standing_lms((0.65, 0.7), (0.65, 0.85))
        from ergonomi.analyzer import IDX
        for side in ("left", "right"):
            for k in ("knee", "ankle"):
                lms[IDX[side][k]].visibility = 0.1
        r = Analyzer(cfg_for_test(), "right").process(lms, 1000, 1000)
        self.assertFalse(r["seated"])
