"""REBA puanlama (docs/04_rula_reba_kurallari.md). Saf fonksiyon.

Diz: ayaktaysa olculen diz fleksiyonu bacak puanina eklenir (30-60 -> +1, >60 -> +2).
Oturuyorsa eklenmez (yontemin kurali). Ayak bilegi gorunmuyorsa diz, uyluk acisindan alt sinir
olarak tahmin edilir (knee_src="estimated"); diz de gorunmuyorsa config'teki reba_knee_adj kullanilir.
"""
from .config import DEFAULT_INPUTS
from .geometry import clamp
from .rula import upper_arm_score

# Tablo A: gövde -> [boyun1 bacak1..4, boyun2 bacak1..4, boyun3 bacak1..4]
TABLE_A = {
    1: [1, 2, 3, 4, 1, 2, 3, 4, 3, 3, 5, 6],
    2: [2, 3, 4, 5, 3, 4, 5, 6, 4, 5, 6, 7],
    3: [2, 4, 5, 6, 4, 5, 6, 7, 5, 6, 7, 8],
    4: [3, 5, 6, 7, 5, 6, 7, 8, 6, 7, 8, 9],
    5: [4, 6, 7, 8, 6, 7, 8, 9, 7, 8, 9, 9],
}
# Tablo B: ust kol -> [on kol1 bilek1..3, on kol2 bilek1..3]
TABLE_B = {
    1: [1, 2, 2, 1, 2, 3],
    2: [1, 2, 3, 2, 3, 4],
    3: [3, 4, 5, 4, 5, 5],
    4: [4, 5, 5, 5, 6, 7],
    5: [6, 7, 8, 7, 8, 8],
    6: [7, 8, 8, 8, 9, 9],
}
# Tablo C: satir = Skor A (1..12), sutun = Skor B (1..12)
TABLE_C = [
    [1, 1, 1, 2, 3, 3, 4, 5, 6, 7, 7, 7],
    [1, 2, 2, 3, 4, 4, 5, 6, 6, 7, 7, 8],
    [2, 3, 3, 3, 4, 5, 6, 7, 7, 8, 8, 8],
    [3, 4, 4, 4, 5, 6, 7, 8, 8, 9, 9, 9],
    [4, 4, 4, 5, 6, 7, 8, 8, 9, 9, 9, 9],
    [6, 6, 6, 7, 8, 8, 9, 9, 10, 10, 10, 10],
    [7, 7, 7, 8, 9, 9, 9, 10, 10, 11, 11, 11],
    [8, 8, 8, 9, 10, 10, 10, 10, 10, 11, 11, 11],
    [9, 9, 9, 10, 10, 10, 11, 11, 11, 12, 12, 12],
    [10, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 12],
    [11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 12],
    [12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12],
]


def reba_level(score):
    """1 ihmal edilebilir, 2 dusuk, 3 orta, 4 yuksek, 5 cok yuksek."""
    return 1 if score <= 1 else 2 if score <= 3 else 3 if score <= 7 else 4 if score <= 10 else 5


def knee_adjustment(knee, inp, knee_src="measured"):
    """REBA bacak puanina diz eki. (ek, kaynak) dondurur; kaynak: seated / measured / estimated / config."""
    if inp.get("seated"):
        return 0, "seated"
    if knee is None:
        return inp["reba_knee_adj"], "config"
    return (0 if knee < 30 else 1 if knee <= 60 else 2), knee_src


def score_reba(trunk, neck, upper_arm, lower_arm, wrist, inp=None, knee=None, knee_src="measured"):
    i = {**DEFAULT_INPUTS, **(inp or {})}
    # Govde (one egilme +, geriye -)
    if trunk >= 0:
        s_t = 1 if trunk <= 5 else 2 if trunk <= 20 else 3 if trunk <= 60 else 4
    else:
        a = -trunk
        s_t = 1 if a <= 5 else 2 if a <= 20 else 3
    s_t = clamp(s_t + i["trunk_twist_side"], 1, 5)
    # Boyun: 0-20 fleksiyon = 1; >20 fleksiyon veya ekstansiyon = 2
    s_n = 2 if (neck < -5 or neck > 20) else 1
    s_n = clamp(s_n + i["neck_twist_side"], 1, 3)
    knee_adj, knee_src = knee_adjustment(knee, i, knee_src)
    legs = clamp(i["legs"] + knee_adj, 1, 4)
    score_a = clamp(TABLE_A[s_t][(s_n - 1) * 4 + (legs - 1)] + i["reba_load"], 1, 12)

    s_ua = upper_arm_score(upper_arm, i)
    s_la = 1 if 60 <= lower_arm <= 100 else 2
    s_w = 1 if (wrist is None or abs(wrist) <= 15) else 2
    # REBA: bilek yana sapmis VEYA donuk ise +1 (tek seferlik)
    twisted = i["wrist_twist"] >= 2
    s_w = clamp(s_w + (1 if (i["wrist_deviation"] or twisted) else 0), 1, 3)
    score_b = clamp(TABLE_B[s_ua][(s_la - 1) * 3 + (s_w - 1)] + i["reba_coupling"], 1, 12)

    table_c = TABLE_C[score_a - 1][score_b - 1]
    final = clamp(table_c + i["reba_activity"], 1, 15)
    return dict(reba_a=score_a, reba_b=score_b, reba=final, reba_level=reba_level(final),
                reba_knee_adj=knee_adj, reba_knee_src=knee_src,
                reba_parts={"trunk": s_t, "neck": s_n, "upper_arm": s_ua, "lower_arm": s_la, "wrist": s_w})
