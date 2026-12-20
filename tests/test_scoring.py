import unittest

from ergonomi import reba, rula
from ergonomi.rula import score_rula
from ergonomi.reba import score_reba


class TableShapeTests(unittest.TestCase):
    """Tablolarin boyutlari ve deger araliklari (yazim hatasi yakalamak icin)."""

    def test_rula_table_shapes(self):
        self.assertEqual(len(rula.TABLE_A), 18)
        self.assertTrue(all(len(v) == 8 for v in rula.TABLE_A.values()))
        self.assertEqual(sorted(rula.TABLE_B), [1, 2, 3, 4, 5, 6])
        self.assertTrue(all(len(v) == 12 for v in rula.TABLE_B.values()))
        self.assertEqual(len(rula.TABLE_C), 8)
        self.assertTrue(all(len(v) == 7 for v in rula.TABLE_C))

    def test_reba_table_shapes(self):
        self.assertTrue(all(len(v) == 12 for v in reba.TABLE_A.values()))
        self.assertEqual(sorted(reba.TABLE_A), [1, 2, 3, 4, 5])
        self.assertTrue(all(len(v) == 6 for v in reba.TABLE_B.values()))
        self.assertEqual(sorted(reba.TABLE_B), [1, 2, 3, 4, 5, 6])
        self.assertEqual(len(reba.TABLE_C), 12)
        self.assertTrue(all(len(v) == 12 for v in reba.TABLE_C))

    def test_tables_monotone(self):
        """Skor artinca nihai puan dusmemeli (Tablo C)."""
        for tc in (rula.TABLE_C, reba.TABLE_C):
            for row in tc:
                self.assertEqual(row, sorted(row))
            for col in range(len(tc[0])):
                column = [row[col] for row in tc]
                self.assertEqual(column, sorted(column))


class RulaTests(unittest.TestCase):
    def test_neutral_posture(self):
        r = score_rula(trunk=0, neck=5, upper_arm=10, lower_arm=80, wrist=0)
        self.assertEqual((r["rula"], r["level"], r["bottleneck"]), (1, 1, "none"))

    def test_hand_computed_case_1(self):
        # UA=3 LA=2 W=2 -> A=4 ; N=3 T=3 -> B=4 ; C[4][4]=4
        r = score_rula(trunk=30, neck=25, upper_arm=60, lower_arm=110, wrist=10)
        self.assertEqual((r["score_a"], r["score_b"], r["rula"]), (4, 4, 4))

    def test_hand_computed_case_2(self):
        # UA=4 LA=1 W=3 -> A=4 ; N=3 T=4 -> B=5 ; C[4][5]=5 -> seviye 3
        r = score_rula(trunk=70, neck=25, upper_arm=100, lower_arm=80, wrist=20)
        self.assertEqual((r["score_a"], r["score_b"], r["rula"], r["level"]), (4, 5, 5, 3))

    def test_load_adds_to_both_groups(self):
        # case 1 + load_force=2 -> A=6 B=6 -> C[6][6]=7
        r = score_rula(30, 25, 60, 110, 10, inp={"load_force": 2})
        self.assertEqual((r["score_a"], r["score_b"], r["rula"]), (6, 6, 7))

    def test_upper_arm_thresholds(self):
        s = lambda a: score_rula(0, 5, a, 80, 0)["s_upper_arm"]
        self.assertEqual([s(-21), s(-20), s(20), s(21), s(45), s(46), s(90), s(91)],
                         [2, 1, 1, 2, 2, 3, 3, 4])

    def test_neck_thresholds(self):
        s = lambda n: score_rula(0, n, 0, 80, 0)["s_neck"]
        self.assertEqual([s(-10), s(0), s(10), s(10.5), s(20), s(21)], [4, 1, 1, 2, 2, 3])

    def test_trunk_thresholds(self):
        s = lambda t: score_rula(t, 5, 0, 80, 0)["s_trunk"]
        self.assertEqual([s(0), s(5), s(6), s(20), s(21), s(60), s(61), s(-30)],
                         [1, 1, 2, 2, 3, 3, 4, 3])

    def test_forearm_and_wrist(self):
        f = lambda a: score_rula(0, 5, 0, a, 0)["s_lower_arm"]
        self.assertEqual([f(0), f(59), f(60), f(100), f(101)], [2, 2, 1, 1, 2])
        w = lambda a: score_rula(0, 5, 0, 80, a)["s_wrist"]
        self.assertEqual([w(None), w(0), w(5), w(10), w(15), w(16), w(-30)], [1, 1, 1, 2, 2, 3, 3])

    def test_bottleneck_is_largest_excess(self):
        r = score_rula(trunk=0, neck=5, upper_arm=100, lower_arm=80, wrist=0)
        self.assertEqual(r["bottleneck"], "upper_arm")
        r = score_rula(trunk=30, neck=5, upper_arm=0, lower_arm=80, wrist=0)
        self.assertEqual(r["bottleneck"], "trunk")

    def test_bottleneck_ties_reported_together(self):
        # govde 23 (3), boyun 29 (3), ust kol 80 (3): uc bolge de notrun 2 puan ustunde
        r = score_rula(trunk=23, neck=29, upper_arm=80, lower_arm=17, wrist=10)
        self.assertEqual(r["bottlenecks"], ["trunk", "neck", "upper_arm"])
        self.assertEqual(r["bottleneck"], "trunk")
        r = score_rula(trunk=0, neck=5, upper_arm=100, lower_arm=80, wrist=0)
        self.assertEqual(r["bottlenecks"], ["upper_arm"])
        self.assertEqual(score_rula(0, 5, 10, 80, 0)["bottlenecks"], [])

    def test_deterministic(self):
        a = score_rula(33.3, 14.1, 52.0, 95.0, 7.0)
        self.assertEqual(a, score_rula(33.3, 14.1, 52.0, 95.0, 7.0))


class RebaTests(unittest.TestCase):
    def test_neutral(self):
        # T=1 N=1 L=1 -> A=1 ; UA=1 LA=2 W=1 -> B=1 ; C=1
        r = score_reba(trunk=0, neck=5, upper_arm=0, lower_arm=0, wrist=0)
        self.assertEqual((r["reba_a"], r["reba_b"], r["reba"], r["reba_level"]), (1, 1, 1, 1))

    def test_hand_computed(self):
        # T=3 N=2 legs=2 -> TA=5 ; UA=3 LA=2 W=2 -> TB=5 ; C[5][5]=6 ; +activity 1 = 7
        r = score_reba(trunk=30, neck=25, upper_arm=60, lower_arm=110, wrist=20,
                       inp={"legs": 2, "reba_activity": 1})
        self.assertEqual((r["reba_a"], r["reba_b"], r["reba"], r["reba_level"]), (5, 5, 7, 3))

    def test_thresholds(self):
        t = lambda x: score_reba(x, 5, 0, 80, 0)["reba_a"]
        # govde 1,1,2,2,3,3,4 icin Tablo A (N1,L1) = 1,1,2,2,2,2,3
        self.assertEqual([t(0), t(5), t(6), t(20), t(21), t(60), t(61)], [1, 1, 2, 2, 2, 2, 3])
        n = lambda x: score_reba(0, x, 0, 80, 0)["reba_a"]
        self.assertEqual([n(0), n(20), n(21), n(-10)], [1, 1, 1, 1])  # T=1: N1=N2=1

    def test_wrist_adjustment_deviation_or_twist(self):
        b = lambda **inp: score_reba(0, 5, 0, 80, 20, inp=inp)["reba_b"]
        # UA=1 LA=1: W=2 -> 2, W=3 -> 2 (Tablo B satir 1: 1 2 2)
        self.assertEqual(b(), 2)
        self.assertEqual(b(wrist_deviation=1), 2)
        b2 = lambda **inp: score_reba(0, 5, 0, 0, 20, inp=inp)["reba_b"]
        # UA=1 LA=2: W=2 -> 2, W=3 -> 3
        self.assertEqual((b2(), b2(wrist_twist=2), b2(wrist_deviation=1, wrist_twist=2)), (2, 3, 3))

    def test_risk_levels(self):
        self.assertEqual([reba.reba_level(s) for s in (1, 2, 3, 4, 7, 8, 10, 11, 15)],
                         [1, 2, 2, 3, 3, 4, 4, 5, 5])


if __name__ == "__main__":
    unittest.main()
