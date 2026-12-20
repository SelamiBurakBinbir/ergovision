"""Testler icin SENTETIK oturum uretici (gercek olcum degildir).

app.py'nin yazdigi formatta summary.json + rula_log.csv uretir; acilar verilen
fonksiyondan gelir, puanlama gercek RULA/REBA modulleriyle yapilir.
"""
import copy
import os

from ergonomi.config import DEFAULTS
from ergonomi.exposure import DtTracker, Exposure, PartStats
from ergonomi.logger import CsvLog, write_summary
from ergonomi.reba import score_reba
from ergonomi.rula import score_rula


def make_session(folder, angle_fn, duration=20.0, fps=10.0, inputs=None, invalid_every=0):
    cfg = copy.deepcopy(DEFAULTS)
    cfg["inputs"].update(inputs or {})
    a = cfg["analysis"]
    er, eb, parts = Exposure(a["high_risk_rula"]), Exposure(a["high_risk_reba"]), PartStats()
    dtt = DtTracker(a["max_dt_s"])
    log = CsvLog(folder)
    n = int(duration * fps)
    n_valid = 0
    t = 0.0
    for i in range(n):
        t = i / fps
        r = dict(valid=True, side="right", facing=1, vis_min=0.9)
        if invalid_every and i % invalid_every == 0:
            r.update(valid=False, vis_min=0.2)
        else:
            ang = angle_fn(t)
            neck = ang["neck_raw"] - a["neck_offset_deg"]
            args = (ang["trunk"], neck, ang["upper_arm"], ang["lower_arm"], ang.get("wrist"))
            r.update(trunk=ang["trunk"], neck=neck, neck_raw=ang["neck_raw"],
                     upper_arm=ang["upper_arm"], lower_arm=ang["lower_arm"], wrist=ang.get("wrist"),
                     **score_rula(*args, inp=cfg["inputs"]), **score_reba(*args, inp=cfg["inputs"]))
        dt = dtt.step(t)
        if r["valid"]:
            n_valid += 1
            er.add(dt, r["rula"], r["level"])
            eb.add(dt, r["reba"], r["reba_level"])
            parts.add(dt, r["excess"])
        log.write(t, i, r)
    log.close()
    write_summary(folder, {
        "session": os.path.basename(os.path.normpath(folder)), "source": "sentetik",
        "duration_s": round(t, 2), "frames": n, "valid_frames": n_valid,
        "valid_ratio": round(n_valid / n, 3), "valid_time_s": round(er.total, 2), "config": cfg,
        "rula": er.summary(), "reba": eb.summary(), "bottleneck": parts.summary()})
    return folder
