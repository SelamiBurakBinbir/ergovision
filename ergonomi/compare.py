"""As-Is / To-Be karsilastirmasi: oturum yukleme, deneme metrikleri, toplama.

Istatistik birimi DENEMEDIR (kare degil): ardisik kareler birbirinden bagimsiz
olmadigi icin her deneme tek bir gozlem sayilir (docs/05 §5.4).
"""
import json
import math
import os

import pandas as pd

from .rula import BOTTLENECK_PARTS, PARTS

ANGLE_COLS = ["trunk_deg", "neck_deg", "upper_arm_deg", "lower_arm_deg", "wrist_deg", "knee_deg"]
ANGLE_LABELS = {"trunk_deg": "Gövde fleksiyonu", "neck_deg": "Boyun fleksiyonu",
                "upper_arm_deg": "Üst kol fleksiyonu", "lower_arm_deg": "Dirsek fleksiyonu",
                "wrist_deg": "Bilek (yaklaşık)", "knee_deg": "Diz fleksiyonu"}
PART_LABELS = {"trunk": "Gövde", "neck": "Boyun", "upper_arm": "Üst kol", "wrist": "Bilek",
               "lower_arm": "Ön kol", "none": "Yok"}
# (anahtar, etiket) - risk metrikleri: dusuk = iyi
RISK_METRICS = [
    ("rula_mean", "Ortalama RULA"),
    ("rula_p90", "RULA P90"),
    ("rula_pct_high", "RULA yüksek risk süresi (%)"),
    ("reba_mean", "Ortalama REBA"),
    ("reba_pct_high", "REBA yüksek risk süresi (%)"),
]


def load_session(folder):
    """Bir oturum klasorunu (summary.json + rula_log.csv) yukler."""
    sp, cp = os.path.join(folder, "summary.json"), os.path.join(folder, "rula_log.csv")
    for p in (sp, cp):
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Bulunamadi: {p} (oturum --log ile kaydedilmis olmali)")
    with open(sp, encoding="utf-8") as f:
        summary = json.load(f)
    df = pd.read_csv(cp)
    max_dt = summary["config"]["analysis"]["max_dt_s"]
    df["dt"] = df["t_s"].diff().fillna(0.0).clip(lower=0.0, upper=max_dt)
    name = summary.get("session") or os.path.basename(os.path.normpath(folder))
    return {"name": name, "folder": folder, "summary": summary, "df": df}


def _wmean(values, weights):
    mask = values.notna()
    v, w = values[mask].astype(float), weights[mask].astype(float)
    if len(v) == 0:
        return None
    if w.sum() <= 0:
        return float(v.mean())
    return float((v * w).sum() / w.sum())


def trial_metrics(sess):
    """Tek denemenin karsilastirma metrikleri."""
    s, df = sess["summary"], sess["df"]
    v = df[df["valid"] == 1]
    m = {
        "rula_mean": s["rula"]["mean"], "rula_p90": s["rula"]["p90"],
        "rula_pct_high": s["rula"]["pct_time_high_risk"],
        "reba_mean": s["reba"]["mean"], "reba_pct_high": s["reba"]["pct_time_high_risk"],
        "valid_ratio": s["valid_ratio"], "valid_time_s": s["valid_time_s"],
    }
    for c in ANGLE_COLS:
        m[c] = _wmean(v[c], v["dt"]) if c in v.columns else None
    for p in PARTS:
        m["excess_" + p] = s["bottleneck"]["mean_excess"][p]
    return m


def mean_sd(xs):
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0:
        return None, None, 0
    mu = sum(xs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return mu, sd, n


def cohens_d(asis, tobe):
    """Etki buyuklugu (As-Is - To-Be) / birlesik SS. Pozitif = To-Be daha dusuk.
    Her grupta en az 2 deneme yoksa None."""
    ma, sa, na = mean_sd(asis)
    mb, sb, nb = mean_sd(tobe)
    if na < 2 or nb < 2:
        return None
    pooled = math.sqrt(((na - 1) * sa ** 2 + (nb - 1) * sb ** 2) / (na + nb - 2))
    if pooled == 0:
        return None
    return (ma - mb) / pooled


def pct_change(a, b):
    """As-Is (a) -> To-Be (b) yuzde degisim. Negatif = azalma."""
    if a is None or b is None or a == 0:
        return None
    return 100.0 * (b - a) / a


def level_distribution(sessions, method="rula"):
    """Denemeleri gecerli sureleriyle agirliklandirarak seviye dagilimi (%)."""
    secs = {}
    for s in sessions:
        sm = s["summary"]
        vt = sm["valid_time_s"]
        for lvl, pct in sm[method]["level_distribution_pct"].items():
            secs[lvl] = secs.get(lvl, 0.0) + vt * pct / 100.0
    tot = sum(secs.values())
    return {k: (100.0 * v / tot if tot > 0 else 0.0)
            for k, v in sorted(secs.items(), key=lambda kv: int(kv[0]))}


def config_differences(sessions):
    """Oturumlar arasinda farkli olan 'inputs' anahtarlari (adil karsilastirma kontrolu)."""
    diffs = {}
    base = sessions[0]["summary"]["config"]["inputs"]
    for s in sessions[1:]:
        inp = s["summary"]["config"]["inputs"]
        for k in sorted(set(base) | set(inp)):
            if base.get(k) != inp.get(k):
                diffs.setdefault(k, set()).update({str(base.get(k)), str(inp.get(k))})
    return {k: sorted(v) for k, v in diffs.items()}


def overall_bottleneck(metric_list):
    means = {p: (mean_sd([m["excess_" + p] for m in metric_list])[0] or 0.0) for p in PARTS}
    best = max(BOTTLENECK_PARTS, key=lambda p: (means[p], -PARTS.index(p)))
    return (best if means[best] > 0 else "none"), means


def compare(asis_sessions, tobe_sessions):
    ma = [trial_metrics(s) for s in asis_sessions]
    mt = [trial_metrics(s) for s in tobe_sessions]
    keys = ([k for k, _ in RISK_METRICS] + ANGLE_COLS + ["excess_" + p for p in PARTS]
            + ["valid_ratio"])
    rows = []
    for k in keys:
        a, b = [m[k] for m in ma], [m[k] for m in mt]
        mua, sda, na = mean_sd(a)
        mub, sdb, nb = mean_sd(b)
        rows.append(dict(
            key=k, asis_mean=mua, asis_sd=sda, asis_n=na, tobe_mean=mub, tobe_sd=sdb, tobe_n=nb,
            diff=None if mua is None or mub is None else mub - mua,
            pct_change=pct_change(mua, mub), cohens_d=cohens_d(a, b)))
    bn_a, ex_a = overall_bottleneck(ma)
    bn_t, ex_t = overall_bottleneck(mt)
    return {
        "asis_trials": [dict(name=s["name"], **m) for s, m in zip(asis_sessions, ma)],
        "tobe_trials": [dict(name=s["name"], **m) for s, m in zip(tobe_sessions, mt)],
        "metrics": rows,
        "level_distribution": {
            "rula": {"asis": level_distribution(asis_sessions, "rula"),
                     "tobe": level_distribution(tobe_sessions, "rula")},
            "reba": {"asis": level_distribution(asis_sessions, "reba"),
                     "tobe": level_distribution(tobe_sessions, "reba")},
        },
        "bottleneck": {"asis": bn_a, "tobe": bn_t, "asis_mean_excess": ex_a,
                       "tobe_mean_excess": ex_t},
        "config_differences": config_differences(asis_sessions + tobe_sessions),
    }
