"""RULA puanlama (docs/04_rula_reba_kurallari.md). Saf fonksiyon: ayni girdi -> ayni puan."""
from .config import DEFAULT_INPUTS
from .geometry import clamp

# Bolgeler (esitlikte oncelik sirasi)
PARTS = ("trunk", "neck", "upper_arm", "wrist", "lower_arm")
# Darbogaz adaylari: bilek YOK. Bilek acisi yaklasiktir (parmak noktasi gurultulu)
# ve iyilestirmeyi yanlis bolgeye yonlendirmemeli; yine de puanda ve tablolarda yer alir.
BOTTLENECK_PARTS = ("trunk", "neck", "upper_arm", "lower_arm")

# Tablo A: (ust kol, on kol) -> [b1 d1, b1 d2, b2 d1, b2 d2, b3 d1, b3 d2, b4 d1, b4 d2]
TABLE_A = {
    (1, 1): [1, 2, 2, 2, 2, 3, 3, 3], (1, 2): [2, 2, 2, 2, 3, 3, 3, 3], (1, 3): [2, 3, 3, 3, 3, 3, 4, 4],
    (2, 1): [2, 3, 3, 3, 3, 4, 4, 4], (2, 2): [3, 3, 3, 3, 3, 4, 4, 4], (2, 3): [3, 4, 4, 4, 4, 4, 5, 5],
    (3, 1): [3, 3, 4, 4, 4, 4, 5, 5], (3, 2): [3, 4, 4, 4, 4, 4, 5, 5], (3, 3): [4, 4, 4, 4, 4, 5, 5, 5],
    (4, 1): [4, 4, 4, 4, 4, 5, 5, 5], (4, 2): [4, 4, 4, 4, 4, 5, 5, 5], (4, 3): [4, 4, 4, 5, 5, 5, 6, 6],
    (5, 1): [5, 5, 5, 5, 5, 6, 6, 7], (5, 2): [5, 6, 6, 6, 6, 7, 7, 7], (5, 3): [6, 6, 6, 7, 7, 7, 7, 8],
    (6, 1): [7, 7, 7, 7, 7, 8, 8, 9], (6, 2): [8, 8, 8, 8, 8, 9, 9, 9], (6, 3): [9, 9, 9, 9, 9, 9, 9, 9],
}
# Tablo B: boyun -> [govde1 bacak1, g1 b2, g2 b1, g2 b2, ... g6 b2]
TABLE_B = {
    1: [1, 3, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7],
    2: [2, 3, 2, 3, 4, 5, 5, 5, 6, 7, 7, 7],
    3: [3, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 7],
    4: [5, 5, 5, 6, 6, 7, 7, 7, 7, 7, 8, 8],
    5: [7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8],
    6: [8, 8, 8, 8, 8, 8, 8, 9, 9, 9, 9, 9],
}
# Tablo C: satir = Skor A (1..8+), sutun = Skor B (1..7+)
TABLE_C = [
    [1, 2, 3, 3, 4, 5, 5],
    [2, 2, 3, 4, 4, 5, 5],
    [3, 3, 3, 4, 4, 5, 6],
    [3, 3, 3, 4, 5, 6, 6],
    [4, 4, 4, 5, 6, 7, 7],
    [4, 4, 5, 6, 6, 7, 7],
    [5, 5, 6, 6, 7, 7, 7],
    [5, 5, 6, 7, 7, 7, 7],
]


def upper_arm_score(angle, i):
    """RULA ve REBA ust kol puani (ayni esikler)."""
    if angle < -20:
        s = 2
    elif angle <= 20:
        s = 1
    elif angle <= 45:
        s = 2
    elif angle <= 90:
        s = 3
    else:
        s = 4
    return clamp(s + i["shoulder_raised"] + i["arm_abducted"] - i["arm_supported"], 1, 6)


def score_rula(trunk, neck, upper_arm, lower_arm, wrist, inp=None):
    """Acilar (derece) -> RULA alt puanlari ve nihai puan. wrist None ise notr (1)."""
    i = {**DEFAULT_INPUTS, **(inp or {})}
    s_ua = upper_arm_score(upper_arm, i)
    s_la = clamp((1 if 60 <= lower_arm <= 100 else 2) + i["arm_across"], 1, 3)
    if wrist is None:
        s_w = 1
    else:
        aw = abs(wrist)
        s_w = 1 if aw <= 5 else 2 if aw <= 15 else 3
    s_w = clamp(s_w + i["wrist_deviation"], 1, 4)
    twist = clamp(i["wrist_twist"], 1, 2)
    score_a = TABLE_A[(s_ua, s_la)][(s_w - 1) * 2 + (twist - 1)] + i["muscle_use"] + i["load_force"]

    if neck < -5:
        s_neck = 4
    elif neck <= 10:
        s_neck = 1
    elif neck <= 20:
        s_neck = 2
    else:
        s_neck = 3
    s_neck = clamp(s_neck + i["neck_twist_side"], 1, 6)
    at = abs(trunk)
    s_trunk = 1 if at <= 5 else 2 if at <= 20 else 3 if at <= 60 else 4
    s_trunk = clamp(s_trunk + i["trunk_twist_side"], 1, 6)
    legs = clamp(i["legs"], 1, 2)
    score_b = TABLE_B[s_neck][(s_trunk - 1) * 2 + (legs - 1)] + i["muscle_use"] + i["load_force"]

    final = TABLE_C[clamp(score_a, 1, 8) - 1][clamp(score_b, 1, 7) - 1]
    level = 1 if final <= 2 else 2 if final <= 4 else 3 if final <= 6 else 4
    # Darbogaz: notr duruşa gore en cok puan ekleyen bolge
    excess = {"upper_arm": s_ua - 1, "lower_arm": s_la - 1, "wrist": s_w - 1,
              "neck": s_neck - 1, "trunk": s_trunk - 1}
    # esitlikte hepsi (oncelik sirasiyla); 'bottleneck' ilk sirada olan
    top = max(excess[k] for k in BOTTLENECK_PARTS)
    ties = [k for k in BOTTLENECK_PARTS if excess[k] == top] if top > 0 else []
    return dict(s_upper_arm=s_ua, s_lower_arm=s_la, s_wrist=s_w, s_neck=s_neck,
                s_trunk=s_trunk, score_a=score_a, score_b=score_b, rula=final, level=level,
                bottleneck=ties[0] if ties else "none", bottlenecks=ties, excess=excess)
