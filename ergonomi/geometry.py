"""2B aci hesaplari (piksel koordinati, y asagi dogru artar)."""
import math


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def wrap(angle, lo=-180.0):
    """Aciyi [lo, lo + 360) araligina getirir.
    Ust kol icin lo = -90 kullanilir: kol bas ustundeyken aci +-180 sinirinda
    ziplamaz (179 / -179 yerine 179 / 181), kayan ortalama da bozulmaz."""
    return (angle - lo) % 360.0 + lo


def interior_angle(a, b, c):
    """a-b-c noktalarinin b'deki ic acisi (derece, 0..180). Dejenere ise None."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return None
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(clamp(cos, -1.0, 1.0)))


def knee_flexion(hip, knee, ankle):
    """Diz fleksiyonu (derece): duz bacak = 0, dik acili oturus ~ 90. Dejenere ise None."""
    inner = interior_angle(hip, knee, ankle)
    return None if inner is None else 180.0 - inner


def thigh_from_vertical(hip, knee):
    """Uylugun (kalca -> diz) dikeyle yaptigi aci, 0..180 derece. Ayak bilegi gorunmediginde
    diz fleksiyonu icin ALT SINIR tahmini: ayak yerdeyken baldir dikey veya one egiktir,
    bu yuzden diz fleksiyonu >= bu aci. Dejenere ise None."""
    dx, dy = knee[0] - hip[0], knee[1] - hip[1]
    if math.hypot(dx, dy) < 1e-6:
        return None
    return abs(math.degrees(math.atan2(dx, dy)))


def trunk_neck_angles(ear, shoulder, hip, facing):
    """Govde fleksiyonu, ham boyun acisi ve govdenin 'asagi' yonunun mutlak acisi.
    facing: +1 kisi saga bakiyor, -1 sola. Pozitif = one dogru."""
    hx, hy = hip[0] - shoulder[0], hip[1] - shoulder[1]
    trunk_down = math.degrees(math.atan2(hx * facing, hy))
    trunk = -trunk_down
    nx, ny = ear[0] - shoulder[0], ear[1] - shoulder[1]
    neck_abs = math.degrees(math.atan2(nx * facing, -ny))
    return trunk, wrap(neck_abs - trunk), trunk_down


def arm_angles(shoulder, elbow, wrist, index, trunk_down, facing):
    """Ust kol (govdeye gore, -90..270), dirsek fleksiyonu, bilek (yaklasik; index None ise None)."""
    ex, ey = elbow[0] - shoulder[0], elbow[1] - shoulder[1]
    arm_abs = math.degrees(math.atan2(ex * facing, ey))
    upper_arm = wrap(arm_abs - trunk_down, -90.0)
    ia = interior_angle(shoulder, elbow, wrist)
    lower_arm = None if ia is None else 180.0 - ia
    wr = None
    if index is not None:
        iw = interior_angle(elbow, wrist, index)
        wr = None if iw is None else 180.0 - iw
    return dict(upper_arm=upper_arm, lower_arm=lower_arm, wrist=wr)


def compute_angles(p, facing):
    """Tek taraf icin tum acilar. p: {'ear','shoulder','elbow','wrist','hip','index'(ops.)} -> (x, y).
    Donen: trunk, neck_raw, upper_arm, lower_arm, wrist (wrist None olabilir)."""
    trunk, neck_raw, trunk_down = trunk_neck_angles(p["ear"], p["shoulder"], p["hip"], facing)
    arm = arm_angles(p["shoulder"], p["elbow"], p["wrist"], p.get("index"), trunk_down, facing)
    return dict(trunk=trunk, neck_raw=neck_raw, **arm)
