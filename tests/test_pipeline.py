import copy
import unittest
from types import SimpleNamespace

from ergonomi.analyzer import IDX, NOSE, Analyzer
from ergonomi.config import DEFAULTS, load_config
from ergonomi.exposure import DtTracker, Exposure, PartStats
from ergonomi.filters import Smoother


def make_lms(vis=0.9, **side_points):
    """33 sahte landmark (normalize koordinat). Sag taraf noktalari verilen degerlerle doldurulur."""
    lms = [SimpleNamespace(x=0.5, y=0.5, visibility=vis) for _ in range(33)]
    for name, (x, y) in side_points.items():
        for side in ("left", "right"):
            lms[IDX[side][name]] = SimpleNamespace(x=x, y=y, visibility=vis)
    ear = side_points.get("ear", (0.5, 0.2))
    lms[NOSE] = SimpleNamespace(x=ear[0] + 0.05, y=ear[1] - 0.02, visibility=vis)  # sag tarafa bakiyor
    return lms


UPRIGHT = dict(ear=(0.5, 0.2), shoulder=(0.5, 0.4), hip=(0.5, 0.7), elbow=(0.5, 0.55),
               wrist=(0.5, 0.7), index=(0.5, 0.75))


def cfg_for_test():
    cfg = copy.deepcopy(DEFAULTS)
    cfg["analysis"]["neck_offset_deg"] = 0.0
    cfg["analysis"]["window"] = 3
    return cfg


class AnalyzerTests(unittest.TestCase):
    def test_upright_frame_is_valid_and_low_risk(self):
        an = Analyzer(cfg_for_test(), "right")
        r = an.process(make_lms(**UPRIGHT), 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertAlmostEqual(r["trunk"], 0, places=1)
        # kol duz asagida: on kol puani 2 (60-100 disi) -> A=2, B=1, C=2
        self.assertEqual((r["score_a"], r["score_b"], r["rula"]), (2, 1, 2))
        self.assertEqual(r["reba"], 1)
        self.assertEqual(set(r["excess"]), {"trunk", "neck", "upper_arm", "wrist", "lower_arm"})

    def test_low_visibility_makes_frame_invalid(self):
        an = Analyzer(cfg_for_test(), "right")
        lms = make_lms(**UPRIGHT)
        lms[IDX["right"]["wrist"]].visibility = 0.1     # yakin kol gorunmuyor
        lms[IDX["left"]["wrist"]].visibility = 0.1      # uzak kol da gorunmuyor
        r = an.process(lms, 1000, 1000)
        self.assertFalse(r["valid"])
        self.assertNotIn("rula", r)

    def test_hidden_near_arm_uses_visible_far_arm(self):
        an = Analyzer(cfg_for_test(), "right")
        lms = make_lms(**UPRIGHT)
        lms[IDX["right"]["wrist"]].visibility = 0.1
        r = an.process(lms, 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertEqual(r["arm"], "far")

    def test_no_pose_is_invalid(self):
        self.assertFalse(Analyzer(cfg_for_test(), "right").process(None, 640, 480)["valid"])

    def test_forward_lean_raises_score(self):
        an = Analyzer(cfg_for_test(), "right")
        lean = dict(UPRIGHT, shoulder=(0.65, 0.4), ear=(0.65, 0.2), elbow=(0.85, 0.4),
                    wrist=(1.0, 0.4), index=(1.05, 0.4))
        r = an.process(make_lms(**lean), 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertGreater(r["trunk"], 20)
        self.assertGreaterEqual(r["rula"], 5)

    def test_neck_calibration(self):
        an = Analyzer(cfg_for_test(), "right")
        tilted = dict(UPRIGHT, ear=(0.58, 0.2))     # kulak omuzdan one kacik
        an.process(make_lms(**tilted), 1000, 1000)
        self.assertTrue(an.calibrate_neck())
        r = an.process(make_lms(**tilted), 1000, 1000)
        self.assertAlmostEqual(r["neck"], 0, places=1)

    def test_auto_side_prefers_visible_side(self):
        an = Analyzer(cfg_for_test(), "auto")
        for _ in range(40):
            lms = make_lms(**UPRIGHT)
            for k in IDX["right"].values():
                lms[k].visibility = 0.1
            r = an.process(lms, 1000, 1000)
        self.assertEqual(r["side"], "left")


class StatsTests(unittest.TestCase):
    def test_exposure_is_time_based(self):
        # kareler 1 sn arayla ama tek kare en fazla 0.5 sn sayilir -> 10 aralik x 0.5 = 5 sn
        e, dtt = Exposure(5), DtTracker(0.5)
        for i in range(11):
            e.add(dtt.step(float(i)), 6, 3)
        self.assertAlmostEqual(e.total, 5.0, places=6)
        self.assertAlmostEqual(e.pct_high, 100.0, places=6)

    def test_exposure_percent_and_percentiles(self):
        e = Exposure(5)
        for i in range(11):
            e.add(0.0 if i == 0 else 1.0, 6 if 3 <= i <= 6 else 2, 3 if 3 <= i <= 6 else 1)
        self.assertAlmostEqual(e.pct_high, 40.0, places=6)
        s = e.summary()
        self.assertEqual((s["median"], s["p90"], s["max"]), (2, 6, 6))
        self.assertAlmostEqual(s["mean"], 3.6, places=6)
        self.assertEqual(s["level_distribution_pct"], {"1": 60.0, "3": 40.0})

    def test_dt_tracker_caps_gaps(self):
        d = DtTracker(0.5)
        got = [d.step(0.0), d.step(0.1), d.step(5.0), d.step(5.2)]
        for g, want in zip(got, [0.0, 0.1, 0.5, 0.2]):
            self.assertAlmostEqual(g, want, places=9)

    def test_part_stats(self):
        p = PartStats()
        zero = dict(trunk=0, neck=0, upper_arm=0, wrist=0, lower_arm=0)
        p.add(1.0, dict(zero, upper_arm=3, neck=1))
        p.add(1.0, dict(zero, upper_arm=1))
        s = p.summary()
        self.assertEqual(s["overall"], "upper_arm")
        self.assertAlmostEqual(s["mean_excess"]["upper_arm"], 2.0)
        self.assertAlmostEqual(s["pct_time_elevated"]["neck"], 50.0)
        self.assertEqual(PartStats().summary()["overall"], "none")

    def test_smoother(self):
        s = Smoother(3)
        self.assertEqual([s.push("a", v) for v in (3.0, 6.0, 9.0, 12.0)], [3.0, 4.5, 6.0, 9.0])
        self.assertIsNone(s.push("a", None))
        self.assertEqual(s.push("a", 5.0), 5.0)


class ConfigTests(unittest.TestCase):
    def test_defaults_without_file(self):
        self.assertEqual(load_config("yok.yaml")["analysis"]["window"], 7)

    def test_repo_config_loads(self):
        cfg = load_config("config.yaml")
        self.assertIn("load_force", cfg["inputs"])


if __name__ == "__main__":
    unittest.main()
