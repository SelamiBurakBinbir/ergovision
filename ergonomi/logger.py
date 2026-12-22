"""CSV (kare basina) ve JSON (oturum ozeti) yazimi."""
import csv
import json
import os

CSV_COLS = ["t_s", "frame", "valid", "side", "facing", "arm", "trunk_deg", "neck_deg",
            "neck_raw_deg", "upper_arm_deg",
            "lower_arm_deg", "wrist_deg", "wrist_measured_deg", "s_upper_arm", "s_lower_arm", "s_wrist", "s_neck",
            "s_trunk", "score_a", "score_b", "rula", "level", "reba_a", "reba_b", "reba",
            "reba_level", "bottleneck", "vis_min", "knee_deg", "reba_knee_adj", "knee_src",
            "seated"]


def _fmt(v):
    return "" if v is None else round(v, 1)


def _bottleneck(r):
    """Esitlikte tum bolgeler '+' ile: or. trunk+neck+upper_arm."""
    if not r.get("valid"):
        return ""
    return "+".join(r.get("bottlenecks") or []) or "none"


def _val(v):
    return "" if v is None else v


class CsvLog:
    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        self.f = open(os.path.join(folder, "rula_log.csv"), "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        self.w.writerow(CSV_COLS)

    def write(self, t, frame_idx, r):
        g = r.get
        self.w.writerow([
            round(t, 3), frame_idx, int(r["valid"]), r["side"], _val(r.get("facing")), _val(r.get("arm")),
            _fmt(g("trunk")), _fmt(g("neck")), _fmt(g("neck_raw")),
            _fmt(g("upper_arm")), _fmt(g("lower_arm")), _fmt(g("wrist")), _fmt(g("wrist_measured")),
            g("s_upper_arm", ""), g("s_lower_arm", ""), g("s_wrist", ""), g("s_neck", ""),
            g("s_trunk", ""), g("score_a", ""), g("score_b", ""), g("rula", ""), g("level", ""),
            g("reba_a", ""), g("reba_b", ""), g("reba", ""), g("reba_level", ""),
            _bottleneck(r), round(r["vis_min"], 2), _fmt(g("knee")), g("reba_knee_adj", ""),
            g("reba_knee_src", ""), "" if g("seated") is None else int(g("seated"))])

    def close(self):
        self.f.close()


def write_summary(folder, payload):
    path = os.path.join(folder, "summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path
