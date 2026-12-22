"""Aci dogrulamasi: elle isaretlenen eklemlerden aci hesabi ve hata istatistikleri.

Elle isaretlenen noktalar sistemle AYNI geometri fonksiyonundan gecer; boylece
olculen hata, poz tahmininin (eklem noktalarinin) hatasidir.
"""
import math

from .geometry import compute_angles, knee_flexion
from .rula import score_rula

CLICK_ORDER = ("ear", "shoulder", "hip", "elbow", "wrist")
KNEE_CLICKS = ("knee", "ankle")          # istege bagli: diz dogrulamasi icin
ALL_CLICKS = CLICK_ORDER + KNEE_CLICKS
CLICK_LABELS = {"ear": "KULAK", "shoulder": "OMUZ", "hip": "KALCA", "elbow": "DIRSEK",
                "wrist": "EL BILEGI", "knee": "DIZ", "ankle": "AYAK BILEGI"}
VALIDATED = ("trunk", "neck_raw", "upper_arm", "lower_arm")
VALID_LABELS = {"trunk": "Gövde", "neck_raw": "Boyun (ham)", "upper_arm": "Üst kol",
                "lower_arm": "Dirsek", "knee": "Diz"}
MAE_TARGET = 10.0


def manual_angles(points, facing):
    """points: CLICK_ORDER noktalari (piksel). Bilek dogrulanmaz (yaklasik deger)."""
    a = compute_angles(points, facing)
    return {k: a[k] for k in VALIDATED}


def manual_knee(points):
    """Elle isaretlenen kalca, diz ve ayak bileginden diz fleksiyonu; diz tiklanmadiysa None."""
    if not all(k in points for k in ("hip",) + KNEE_CLICKS):
        return None
    return knee_flexion(points["hip"], points["knee"], points["ankle"])


def system_knee(row):
    """Sistemin diz acisi; yalnizca OLCULEN (ayak bilegi gorunen) karelerde. Tahmin edilen
    (uyluk acisindan alt sinir) deger elle olcumle karsilastirilmaz."""
    if row.get("knee_src") != "measured":
        return None
    v = row.get("knee_deg")
    return None if v is None or v != v else float(v)


def pick_frames(df, n):
    """Gecerli karelerden zamana esit yayilmis n kare numarasi.
    Elle YAKIN kol isaretlendigi icin sistemin uzak kolu puanladigi kareler atlanir."""
    v = df[df["valid"] == 1]
    if "arm" in v.columns:
        v = v[v["arm"] == "near"]
    if len(v) == 0:
        return []
    n = min(n, len(v))
    if n == 1:
        return [int(v["frame"].iloc[0])]
    idx = [round(i * (len(v) - 1) / (n - 1)) for i in range(n)]
    return sorted({int(v["frame"].iloc[i]) for i in idx})


def error_stats(pairs):
    """pairs: [(sistem, elle)] -> n, MAE, RMSE, en buyuk hata, ortalama sapma (sistem - elle)."""
    errs = [s - m for s, m in pairs if s is not None and m is not None]
    n = len(errs)
    if n == 0:
        return dict(n=0, mae=None, rmse=None, max_abs=None, bias=None)
    return dict(n=n, mae=sum(abs(e) for e in errs) / n,
                rmse=math.sqrt(sum(e * e for e in errs) / n),
                max_abs=max(abs(e) for e in errs), bias=sum(errs) / n)


def rula_agreement(rows, inputs):
    """Elle olculen acilardan RULA hesaplar, sistemin RULA'siyla karsilastirir.
    rows: dict listesi (sys_* ve man_* alanlari). Boyun ofseti ve bilek sistemden alinir."""
    exact = within1 = n = 0
    for r in rows:
        if r.get("sys_rula") in (None, ""):
            continue
        offset = r["sys_neck_raw"] - r["sys_neck"]
        wrist = r.get("sys_wrist")
        man = score_rula(r["man_trunk"], r["man_neck_raw"] - offset, r["man_upper_arm"],
                         r["man_lower_arm"], None if wrist in (None, "") else wrist, inp=inputs)
        d = abs(man["rula"] - int(r["sys_rula"]))
        n += 1
        exact += d == 0
        within1 += d <= 1
    if n == 0:
        return dict(n=0, exact_pct=None, within1_pct=None)
    return dict(n=n, exact_pct=100.0 * exact / n, within1_pct=100.0 * within1 / n)
