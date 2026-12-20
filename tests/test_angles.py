import unittest

from ergonomi.geometry import compute_angles, interior_angle


class AngleTests(unittest.TestCase):
    def test_interior_angle(self):
        self.assertAlmostEqual(interior_angle((0, 1), (0, 0), (1, 0)), 90, places=3)
        self.assertAlmostEqual(interior_angle((-1, 0), (0, 0), (1, 0)), 180, places=3)
        self.assertIsNone(interior_angle((0, 0), (0, 0), (1, 0)))

    def test_upright_posture_is_zero(self):
        p = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), elbow=(100, 160),
                 wrist=(100, 220), index=(100, 250))
        a = compute_angles(p, 1)
        for k in ("trunk", "neck_raw", "upper_arm", "lower_arm", "wrist"):
            self.assertAlmostEqual(a[k], 0, places=1, msg=k)

    def test_trunk_lean_and_arm_forward(self):
        p = dict(ear=(150, 40), shoulder=(150, 100), hip=(100, 200), elbow=(210, 100),
                 wrist=(270, 100), index=(300, 100))
        a = compute_angles(p, 1)
        self.assertAlmostEqual(a["trunk"], 26.565, places=2)
        # kol yatay (90 derece) iken govde 26.6 derece one egik -> govdeye gore 116.6
        self.assertAlmostEqual(a["upper_arm"], 116.565, places=2)

    def test_mirror_image_gives_same_angles(self):
        p = dict(ear=(150, 40), shoulder=(150, 100), hip=(100, 200), elbow=(210, 100),
                 wrist=(270, 100), index=(300, 100))
        m = {k: (300 - x, y) for k, (x, y) in p.items()}
        a, b = compute_angles(p, 1), compute_angles(m, -1)
        for k in ("trunk", "neck_raw", "upper_arm", "lower_arm", "wrist"):
            self.assertAlmostEqual(a[k], b[k], places=3, msg=k)

    def test_elbow_90(self):
        p = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), elbow=(100, 160),
                 wrist=(160, 160), index=(190, 160))
        self.assertAlmostEqual(compute_angles(p, 1)["lower_arm"], 90, places=3)

    def test_missing_index_gives_no_wrist(self):
        p = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), elbow=(100, 160),
                 wrist=(100, 220))
        self.assertIsNone(compute_angles(p, 1)["wrist"])


if __name__ == "__main__":
    unittest.main()
