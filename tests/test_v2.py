import math
import os
import tempfile
import unittest

import pandas as pd

from ergonomi.compare import (cohens_d, compare, config_differences, level_distribution,
                              load_session, mean_sd, pct_change)
from ergonomi.validation import error_stats, manual_angles, pick_frames, rula_agreement
from tests.synth import make_session


def bad(t):   # As-Is: one egik, kol uzanmis, boyun egik
    return dict(trunk=35 + 5 * math.sin(t), neck_raw=45, upper_arm=70 + 10 * math.sin(t / 2),
                lower_arm=110, wrist=10)


def good(t):  # To-Be: dik, kol yanda, dirsek 80
    return dict(trunk=3, neck_raw=20, upper_arm=10 + 5 * math.sin(t), lower_arm=80, wrist=3)


class CompareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.tmp.name
        inp = {"muscle_use": 1}   # tekrarli is: iki duzende de ayni
        cls.asis = [load_session(make_session(os.path.join(d, f"asis_{i}"), bad, inputs=inp,
                                              invalid_every=10)) for i in range(2)]
        cls.tobe = [load_session(make_session(os.path.join(d, f"tobe_{i}"), good, inputs=inp))
                    for i in range(2)]
        cls.res = compare(cls.asis, cls.tobe)
        cls.rows = {r["key"]: r for r in cls.res["metrics"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_improvement_detected(self):
        r = self.rows["rula_mean"]
        self.assertGreater(r["asis_mean"], r["tobe_mean"])
        self.assertLess(r["pct_change"], 0)
        self.assertGreater(self.rows["rula_pct_high"]["asis_mean"], 50)
        self.assertEqual(self.rows["rula_pct_high"]["tobe_mean"], 0)

    def test_bottleneck_changes(self):
        self.assertIn(self.res["bottleneck"]["asis"], ("upper_arm", "trunk", "neck"))
        self.assertIn(self.res["bottleneck"]["tobe"], ("none", "neck", "wrist"))

    def test_invalid_frames_excluded(self):
        self.assertAlmostEqual(self.asis[0]["summary"]["valid_ratio"], 0.9, places=2)
        self.assertAlmostEqual(self.rows["trunk_deg"]["tobe_mean"], 3.0, places=3)

    def test_level_distribution_sums_to_100(self):
        for method in ("rula", "reba"):
            for cond in ("asis", "tobe"):
                self.assertAlmostEqual(sum(self.res["level_distribution"][method][cond].values()), 100.0, places=6)

    def test_no_config_difference(self):
        self.assertEqual(self.res["config_differences"], {})

    def test_config_difference_reported(self):
        with tempfile.TemporaryDirectory() as d:
            s1 = load_session(make_session(os.path.join(d, "a"), good, duration=2))
            s2 = load_session(make_session(os.path.join(d, "b"), good, duration=2, inputs={"load_force": 1}))
            self.assertEqual(config_differences([s1, s2]), {"load_force": ["0", "1"]})


class StatsHelperTests(unittest.TestCase):
    def test_mean_sd_and_effect(self):
        self.assertEqual(mean_sd([2.0, 4.0, None]), (3.0, math.sqrt(2.0), 2))
        self.assertAlmostEqual(cohens_d([5, 6, 7], [2, 3, 4]), 3.0)
        self.assertIsNone(cohens_d([5], [2, 3]))
        self.assertAlmostEqual(pct_change(5.0, 4.0), -20.0)
        self.assertIsNone(pct_change(0, 1))

    def test_level_distribution_weights_by_time(self):
        s = lambda vt, d: {"summary": {"valid_time_s": vt, "rula": {"level_distribution_pct": d}}}
        out = level_distribution([s(10, {"1": 100.0}), s(30, {"3": 100.0})])
        self.assertEqual(out, {"1": 25.0, "3": 75.0})


class ValidationTests(unittest.TestCase):
    def test_manual_angles_match_geometry(self):
        pts = dict(ear=(150, 40), shoulder=(150, 100), hip=(100, 200), elbow=(210, 100), wrist=(270, 100))
        m = manual_angles(pts, 1)
        self.assertAlmostEqual(m["trunk"], 26.565, places=2)
        self.assertAlmostEqual(m["lower_arm"], 0.0, places=3)
        self.assertNotIn("wrist", m)

    def test_pick_frames_spread(self):
        df = pd.DataFrame({"frame": range(100), "valid": [1] * 100})
        self.assertEqual(pick_frames(df, 5), [0, 25, 50, 74, 99])
        self.assertEqual(pick_frames(df.assign(valid=0), 5), [])

    def test_error_stats(self):
        s = error_stats([(10, 7), (20, 25), (None, 3)])
        self.assertEqual(s["n"], 2)
        self.assertAlmostEqual(s["mae"], 4.0)
        self.assertAlmostEqual(s["bias"], -1.0)
        self.assertAlmostEqual(s["max_abs"], 5.0)

    def test_rula_agreement(self):
        row = dict(sys_rula=1, sys_neck_raw=20.0, sys_neck=5.0, sys_wrist=0.0,
                   man_trunk=0.0, man_neck_raw=20.0, man_upper_arm=10.0, man_lower_arm=80.0)
        far = dict(row, man_trunk=70.0, man_upper_arm=100.0, man_neck_raw=50.0)
        a = rula_agreement([row, far], None)
        self.assertEqual((a["n"], a["exact_pct"], a["within1_pct"]), (2, 50.0, 50.0))


if __name__ == "__main__":
    unittest.main()
