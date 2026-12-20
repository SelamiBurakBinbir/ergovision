"""Poz noktalarindan acilara, acilardan RULA + REBA puanina.

- Govde ve boyun kameraya YAKIN taraftan olculur.
- Kollar: yakin kol + (gorunurse) uzak kol ayri ayri puanlanir, KOTU olan alinir
  (RULA: en cok yuklenen kol degerlendirilir). Uzak kol icin gorunurluk esigi
  daha siki tutulur, cunku MediaPipe gorunmeyen kolu tahminle doldurur.
- Bakis yonu (burun-kulak) belli olmadan kare puanlanmaz: yon, isaretli acilarin
  (one / geriye) yorumunu belirler.
"""
from .filters import Smoother
from .geometry import arm_angles, trunk_neck_angles
from .reba import score_reba
from .rula import score_rula

# MediaPipe Pose nokta indeksleri
NOSE = 0
IDX = {
    "left":  dict(ear=7, shoulder=11, elbow=13, wrist=15, index=19, hip=23),
    "right": dict(ear=8, shoulder=12, elbow=14, wrist=16, index=20, hip=24),
}
CORE = ("ear", "shoulder", "elbow", "wrist", "hip")   # taraf secimi icin
TRUNK_PTS = ("ear", "shoulder", "hip")
ARM_PTS = ("shoulder", "elbow", "wrist")
ANGLES = ("upper_arm", "lower_arm", "wrist")


def other(side):
    return "left" if side == "right" else "right"


class Analyzer:
    def __init__(self, cfg, side_arg="auto"):
        a = cfg["analysis"]
        self.inputs = cfg["inputs"]
        self.vis_min = a["vis_min"]
        self.far_vis_min = a["far_arm_vis_min"]
        self.arm_mode = a["arm_mode"]
        self.wrist_mode = a["wrist_mode"]
        self.wrist_fixed = float(a["wrist_fixed_deg"])
        self.neck_offset = a["neck_offset_deg"]
        self.smoother = Smoother(a["window"])
        self.side_arg = side_arg
        self.side = "right" if side_arg == "auto" else side_arg
        self.facing = None              # burun gorunene kadar bilinmiyor
        self.vis_ema = {"left": 0.0, "right": 0.0}
        self.last_neck_raw = None
        self.calibrations = []          # [{"t_s": .., "offset_deg": ..}]

    def calibrate_neck(self, t=None):
        """Mevcut (filtrelenmis) boyun acisini notr kabul et."""
        if self.last_neck_raw is None:
            return False
        self.neck_offset = self.last_neck_raw
        self.calibrations.append({"t_s": None if t is None else round(t, 3),
                                  "offset_deg": round(self.neck_offset, 2)})
        return True

    def _choose_side(self, lms):
        if self.side_arg != "auto":
            return self.side_arg
        for s in ("left", "right"):
            v = sum(lms[IDX[s][k]].visibility for k in CORE) / len(CORE)
            self.vis_ema[s] = 0.9 * self.vis_ema[s] + 0.1 * v
        if self.vis_ema[other(self.side)] > self.vis_ema[self.side] + 0.1:
            return other(self.side)
        return self.side

    def _arm(self, lms, w, h, which, side, thr, trunk_down):
        """Bir kolu olcer ve filtreler. Gorunmuyorsa filtresini temizleyip None doner."""
        ids = IDX[side]
        if min(lms[ids[k]].visibility for k in ARM_PTS) < thr:
            for k in ANGLES:
                self.smoother.push(f"{which}_{k}", None)
            return None
        P = {k: (lms[ids[k]].x * w, lms[ids[k]].y * h) for k in ARM_PTS + ("index",)}
        index = P["index"] if lms[ids["index"]].visibility >= thr else None
        raw = arm_angles(P["shoulder"], P["elbow"], P["wrist"], index, trunk_down, self.facing)
        if raw["lower_arm"] is None:
            return None
        sm = {k: self.smoother.push(f"{which}_{k}", raw[k]) for k in ANGLES}
        sm["wrist_measured"] = sm["wrist"]
        if self.wrist_mode == "fixed":
            sm["wrist"] = self.wrist_fixed
        sm["pts"] = P
        return sm

    def process(self, lms, w, h):
        """lms: MediaPipe landmark listesi (veya None). Donen sozluk 'valid' anahtarini icerir."""
        out = dict(valid=False, side=self.side, facing=self.facing, vis_min=0.0, pts={},
                   far_pts={}, arm=None, wrist_fixed=self.wrist_mode == "fixed")
        if lms is None:
            self.smoother.reset()
            return out
        side = self._choose_side(lms)
        if side != self.side:
            self.side = side
            self.smoother.reset()
        ids = IDX[self.side]
        pts = {k: (lms[i].x * w, lms[i].y * h) for k, i in ids.items()}
        pts["nose"] = (lms[NOSE].x * w, lms[NOSE].y * h)
        # bakis yonu: burun kulagin hangi tarafinda
        if lms[NOSE].visibility >= self.vis_min:
            d = pts["nose"][0] - pts["ear"][0]
            if abs(d) > 4:
                f = 1 if d > 0 else -1
                if f != self.facing:
                    if self.facing is not None:
                        self.smoother.reset()
                    self.facing = f
        vis_min = min(lms[ids[k]].visibility for k in CORE)
        out.update(side=self.side, facing=self.facing, vis_min=vis_min, pts=pts)
        trunk_vis = min(lms[ids[k]].visibility for k in TRUNK_PTS)
        if self.facing is None or trunk_vis < self.vis_min:
            self.smoother.reset()
            return out

        trunk, neck_raw, trunk_down = trunk_neck_angles(pts["ear"], pts["shoulder"], pts["hip"],
                                                        self.facing)
        arms = {"near": self._arm(lms, w, h, "near", self.side, self.vis_min, trunk_down)}
        if self.arm_mode == "both":
            arms["far"] = self._arm(lms, w, h, "far", other(self.side), self.far_vis_min, trunk_down)
        arms = {k: v for k, v in arms.items() if v is not None}
        if not arms:
            self.smoother.reset()
            return out

        sm_trunk = self.smoother.push("trunk", trunk)
        sm_neck_raw = self.smoother.push("neck_raw", neck_raw)
        self.last_neck_raw = sm_neck_raw
        neck = sm_neck_raw - self.neck_offset

        scored = []
        for which, arm in arms.items():
            args = (sm_trunk, neck, arm["upper_arm"], arm["lower_arm"], arm["wrist"])
            scored.append((which, arm, score_rula(*args, inp=self.inputs),
                           score_reba(*args, inp=self.inputs)))
        # RULA: en cok yuklenen kol (esitlikte yakin kol: olcumu daha guvenilir)
        which, arm, r_rula, _ = max(scored, key=lambda s: (s[2]["rula"], s[2]["score_a"],
                                                           s[0] == "near"))
        r_reba = max(scored, key=lambda s: (s[3]["reba"], s[0] == "near"))[3]
        if "far" in arms:
            out["far_pts"] = arms["far"]["pts"]
        out.update(valid=True, arm=which, trunk=sm_trunk, neck=neck, neck_raw=sm_neck_raw,
                   upper_arm=arm["upper_arm"], lower_arm=arm["lower_arm"], wrist=arm["wrist"],
                   wrist_measured=arm["wrist_measured"], **r_rula, **r_reba)
        return out
