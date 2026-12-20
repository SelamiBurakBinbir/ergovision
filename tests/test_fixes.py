"""Kod incelemesinde bulunan hatalarin regresyon testleri (docs/10_kod_incelemesi.md)."""
import copy
import unittest
from types import SimpleNamespace

from ergonomi.analyzer import IDX, NOSE, Analyzer
from ergonomi.config import DEFAULTS, validate
from ergonomi.exposure import PartStats, video_time
from ergonomi.filters import Smoother
from ergonomi.geometry import compute_angles, wrap
from ergonomi.rula import score_rula
from tests.test_pipeline import UPRIGHT, make_lms


def cfg(**analysis):
    c = copy.deepcopy(DEFAULTS)
    c["analysis"].update(neck_offset_deg=0.0, window=3, **analysis)
    return c


class OverheadArmTests(unittest.TestCase):
    """Hata 1: kol bas ustundeyken aci +-180 sinirinda ziplayip puan 4 -> 1 dusuyordu."""

    BASE = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), wrist=(100, -20))

    def test_overhead_arm_does_not_wrap(self):
        for dx in (1, -1):
            ua = compute_angles(dict(self.BASE, elbow=(100 + dx, 40)), 1)["upper_arm"]
            self.assertAlmostEqual(ua, 180 - dx * 0.955, delta=0.1)
            self.assertEqual(score_rula(0, 5, ua, 80, 0)["s_upper_arm"], 4)

    def test_smoothing_overhead_stays_overhead(self):
        sm = Smoother(7)
        for dx in (1, -1, 1, -1, 1):
            ua = compute_angles(dict(self.BASE, elbow=(100 + dx, 40)), 1)["upper_arm"]
            s = sm.push("ua", ua)
            self.assertGreater(s, 170)
            self.assertEqual(score_rula(0, 5, s, 80, 0)["s_upper_arm"], 4)

    def test_extension_still_negative(self):
        # kol 30 derece geride
        p = dict(self.BASE, elbow=(100 - 30, 100 + 52))
        self.assertAlmostEqual(compute_angles(p, 1)["upper_arm"], -30, delta=0.5)

    def test_wrap(self):
        self.assertAlmostEqual(wrap(-179, -90), 181)
        self.assertAlmostEqual(wrap(190), -170)
        self.assertAlmostEqual(wrap(-30, -90), -30)


class BothArmsTests(unittest.TestCase):
    """Hata 2: sadece kameraya yakin kol olculuyordu; uzanan uzak kol gorulmuyordu."""

    def reaching_far_arm(self, far_vis=0.9):
        lms = make_lms(**UPRIGHT)                         # yakin (sag) kol asagida dinleniyor
        for k, (x, y) in dict(elbow=(0.62, 0.38), wrist=(0.75, 0.36), index=(0.78, 0.36)).items():
            lms[IDX["left"][k]] = SimpleNamespace(x=x, y=y, visibility=far_vis)  # uzak kol one uzanmis
        return lms

    def test_worse_far_arm_is_scored(self):
        r = Analyzer(cfg(), "right").process(self.reaching_far_arm(), 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertEqual(r["arm"], "far")
        self.assertGreater(r["upper_arm"], 80)
        self.assertGreaterEqual(r["s_upper_arm"], 3)

    def test_far_arm_below_strict_threshold_ignored(self):
        r = Analyzer(cfg(), "right").process(self.reaching_far_arm(far_vis=0.6), 1000, 1000)
        self.assertEqual(r["arm"], "near")      # 0.6 >= vis_min (0.5) ama < far_arm_vis_min (0.75)
        self.assertEqual(r["s_upper_arm"], 1)

    def test_near_mode_ignores_far_arm(self):
        r = Analyzer(cfg(arm_mode="near"), "right").process(self.reaching_far_arm(), 1000, 1000)
        self.assertEqual(r["arm"], "near")
        self.assertEqual(r["far_pts"], {})


class WristTests(unittest.TestCase):
    """Hata 3: yaklasik bilek acisi puani sisiriyor ve darbogazi 'Bilek' yapiyordu."""

    def bent_wrist_lms(self):
        return make_lms(**dict(UPRIGHT, index=(0.53, 0.74)))   # ~ 22 derece bukuk gorunen el

    def test_fixed_wrist_mode(self):
        r = Analyzer(cfg(wrist_mode="fixed", wrist_fixed_deg=10.0), "right").process(
            self.bent_wrist_lms(), 1000, 1000)
        self.assertEqual(r["wrist"], 10.0)
        self.assertGreater(r["wrist_measured"], 15)
        self.assertEqual(r["s_wrist"], 2)

    def test_measured_wrist_mode(self):
        r = Analyzer(cfg(wrist_mode="measured"), "right").process(self.bent_wrist_lms(), 1000, 1000)
        self.assertGreater(r["wrist"], 15)
        self.assertEqual(r["s_wrist"], 3)

    def test_wrist_never_bottleneck(self):
        r = score_rula(trunk=0, neck=5, upper_arm=0, lower_arm=80, wrist=40)
        self.assertEqual(r["s_wrist"], 3)
        self.assertEqual(r["bottleneck"], "none")
        p = PartStats()
        p.add(1.0, dict(trunk=1, neck=0, upper_arm=0, wrist=2, lower_arm=0))
        self.assertEqual(p.overall(), "trunk")

    def test_config_rejects_unknown_mode(self):
        c = cfg(wrist_mode="olcum")
        with self.assertRaises(SystemExit):
            validate(c)


class VideoTimeTests(unittest.TestCase):
    """Hata 4: degisken kare hizli videoda sure kare_no / fps ile yanlis hesaplaniyordu."""

    def test_uses_container_timestamp(self):
        self.assertAlmostEqual(video_time(1500.0, 10, 30.0, 1.2), 1.5)

    def test_falls_back_when_missing_or_backwards(self):
        self.assertAlmostEqual(video_time(0.0, 0, 30.0, None), 0.0)
        self.assertAlmostEqual(video_time(0.0, 60, 30.0, 1.9), 2.0)
        self.assertAlmostEqual(video_time(1000.0, 60, 30.0, 2.5), 2.5 + 1 / 30.0)


class FacingTests(unittest.TestCase):
    """Hata 6: bakis yonu bilinmeden +1 varsayilip isaretli acilar ters yorumlaniyordu."""

    def test_invalid_until_facing_known(self):
        an = Analyzer(cfg(), "right")
        lms = make_lms(**UPRIGHT)
        lms[NOSE].visibility = 0.1
        r = an.process(lms, 1000, 1000)
        self.assertFalse(r["valid"])
        self.assertIsNone(r["facing"])
        r = an.process(make_lms(**UPRIGHT), 1000, 1000)
        self.assertTrue(r["valid"])
        self.assertEqual(r["facing"], 1)


class CalibrationTests(unittest.TestCase):
    """Hata 7: kalibrasyon kayda gecmiyordu."""

    def test_calibration_is_recorded(self):
        an = Analyzer(cfg(), "right")
        an.process(make_lms(**dict(UPRIGHT, ear=(0.58, 0.2))), 1000, 1000)
        self.assertTrue(an.calibrate_neck(12.345))
        self.assertEqual(len(an.calibrations), 1)
        self.assertEqual(an.calibrations[0]["t_s"], 12.345)
        self.assertAlmostEqual(an.calibrations[0]["offset_deg"], an.neck_offset, places=2)


if __name__ == "__main__":
    unittest.main()
