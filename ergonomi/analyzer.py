"""Poz noktalarindan acilara, acilardan RULA + REBA puanina.

- Govde ve boyun kameraya YAKIN taraftan olculur.
- Kollar: yakin kol + (gorunurse) uzak kol ayri ayri puanlanir, KOTU olan alinir
  (RULA: en cok yuklenen kol degerlendirilir). Uzak kol icin gorunurluk esigi
  daha siki tutulur, cunku MediaPipe gorunmeyen kolu tahminle doldurur.
- Bakis yonu (burun-kulak) belli olmadan kare puanlanmaz: yon, isaretli acilarin
  (one / geriye) yorumunu belirler.
- Diz (REBA): yakin bacakta kalca-diz-ayak bilegi gorunurse olculur. Ayak bilegi gorunmezse
  (kadraj disi) uyluk acisindan alt sinir olarak tahmin edilir. Diz de gorunmezse REBA
  config'teki diz ekini kullanir. Diz, karenin gecerliligini etkilemez.
- Durus (oturma / ayakta): her karede uyluk acisindan otomatik belirlenir ve yumusatilir.
  Oturuyorsa REBA diz eki uygulanmaz. Bacak hic gorunmediyse ayakta kabul edilir
  (diz eki uygulanabilir: risk dusuk gosterilmez); bacak kayboldugunda son durum korunur.
"""
from .filters import Smoother
from .geometry import arm_angles, knee_flexion, thigh_from_vertical, trunk_neck_angles
from .reba import score_reba
from .rula import score_rula

# MediaPipe Pose nokta indeksleri
NOSE = 0
IDX = {
    "left":  dict(ear=7, shoulder=11, elbow=13, wrist=15, index=19, hip=23, knee=25, ankle=27),
    "right": dict(ear=8, shoulder=12, elbow=14, wrist=16, index=20, hip=24, knee=26, ankle=28),
}
LEG_PTS = ("hip", "knee", "ankle")
SIT_THIGH_DEG = 55.0     # uyluk dikeyle >= 55 derece -> oturuyor (ayakta duran kiside uyluk dikeye yakin)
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
        self.vis_ema = None             # ilk karede dogrudan baslatilir
        self.posture = a.get("posture", "auto")
        self.sit_ema = None             # oturma olasiligi (otomatik durus)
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
        vis = {s: sum(lms[IDX[s][k]].visibility for k in CORE) / len(CORE) for s in ("left", "right")}
        if self.vis_ema is None:
            # ilk karede gecmis yok: sifirdan yavas yukselen ortalama yuzunden ilk karelerde
            # yanlis taraf (varsayilan sag) kullanilip sonra degisiyordu
            self.vis_ema = vis
            return max(vis, key=lambda s: (vis[s], s == self.side))
        for s in vis:
            self.vis_ema[s] = 0.9 * self.vis_ema[s] + 0.1 * vis[s]
        if self.vis_ema[other(self.side)] > self.vis_ema[self.side] + 0.1:
            return other(self.side)
        return self.side

    def _seated(self, thigh):
        """Bu karede oturuyor mu? thigh: uylugun dikeyle acisi (gorunmuyorsa None)."""
        if self.posture != "auto":
            return self.posture == "seated"
        if thigh is not None:
            v = 1.0 if thigh >= SIT_THIGH_DEG else 0.0
            self.sit_ema = v if self.sit_ema is None else 0.8 * self.sit_ema + 0.2 * v
        return self.sit_ema is not None and self.sit_ema >= 0.5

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

        knee_vis = min(lms[ids[k]].visibility for k in ("hip", "knee")) >= self.vis_min
        seated = self._seated(thigh_from_vertical(pts["hip"], pts["knee"]) if knee_vis else None)
        ankle_vis = knee_vis and lms[ids["ankle"]].visibility >= self.vis_min
        measured = knee_flexion(pts["hip"], pts["knee"], pts["ankle"]) if ankle_vis else None
        estimate = thigh_from_vertical(pts["hip"], pts["knee"]) if knee_vis and not ankle_vis else None
        # iki kaynak ayri filtrelenir: kaynak degisince deger sicramasin
        sm_meas = self.smoother.push("knee", measured)
        sm_est = self.smoother.push("knee_thigh", estimate)
        sm_knee, knee_src = (sm_meas, "measured") if sm_meas is not None else (sm_est, "estimated")
        if sm_meas is None:
            pts.pop("ankle", None)            # gorunmeyen noktayi cizme
        if sm_knee is None:
            pts.pop("knee", None)

        reba_inp = {**self.inputs, "seated": int(seated)}
        scored = []
        for which, arm in arms.items():
            args = (sm_trunk, neck, arm["upper_arm"], arm["lower_arm"], arm["wrist"])
            scored.append((which, arm, score_rula(*args, inp=self.inputs),
                           score_reba(*args, inp=reba_inp, knee=sm_knee, knee_src=knee_src)))
        # RULA: en cok yuklenen kol (esitlikte yakin kol: olcumu daha guvenilir)
        which, arm, r_rula, _ = max(scored, key=lambda s: (s[2]["rula"], s[2]["score_a"],
                                                           s[0] == "near"))
        reba_arm, _, _, r_reba = max(scored, key=lambda s: (s[3]["reba"], s[0] == "near"))
        if "far" in arms:
            out["far_pts"] = arms["far"]["pts"]
        out.update(valid=True, arm=which, reba_arm=reba_arm, trunk=sm_trunk, neck=neck, neck_raw=sm_neck_raw,
                   upper_arm=arm["upper_arm"], lower_arm=arm["lower_arm"], wrist=arm["wrist"],
                   wrist_measured=arm["wrist_measured"], knee=sm_knee, seated=seated, **r_rula, **r_reba)
        return out
