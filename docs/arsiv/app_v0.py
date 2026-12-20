"""ErgoVision v0: kameradan / videodan gercek zamanli RULA analizi.

Akis:  kare -> MediaPipe Pose -> 2B eklem acilari -> kayan ortalama
       -> RULA puani -> maruziyet suresi + darbogaz -> ekran / CSV / video

Calistirma:
    python app.py --source 0                       # web kamerasi
    python app.py --source data/video.mp4          # video dosyasi
    python app.py --source 0 --log out/deneme1 --save-video
    python app.py --selftest                       # kamera olmadan mantik testi

Tuslar (pencere acikken):  q / ESC = cikis,  c = nötr boyun kalibrasyonu

Varsayimlar (v0): kamera calisana YANDAN bakar, analiz edilen taraf kameraya
daha yakindir. Yuk, kas kullanimi, omuz kalkikligi gibi goruntuden
olculemeyen girdiler asagidaki sabitlerden gelir (v1'de config.yaml olacak).
"""
import argparse
import csv
import math
import os
import sys
import time
from collections import deque

# --------------------------------------------------------------------------
# Sabitler (docs/04_rula_reba_kurallari.md ile birebir uyumlu)
# --------------------------------------------------------------------------
VIS_MIN = 0.5            # bir eklemin "gorunur" sayilmasi icin en dusuk guven
HIGH_RISK = 5            # RULA >= 5 -> yuksek risk (eylem seviyesi 3+)
MAX_DT = 0.5             # tek kareye yazilabilecek en buyuk sure (sn)
NECK_OFFSET_DEFAULT = 15.0   # kulak-omuz hattinin dogal one egimi (derece)

# 2B'den olculemeyen duzeltmeler ve girdiler (v0'da sabit)
MUSCLE_USE = 0           # statik duruş / tekrar icin +1
LOAD_FORCE = 0           # yuk: <2kg=0, 2-10kg=+1 ...
LEGS = 1                 # bacaklar destekli ve dengeli
WRIST_TWIST = 1          # bilek donmesi (1 = orta aralik)
SHOULDER_RAISED = 0
ARM_ABDUCTED = 0
ARM_SUPPORTED = 0
ARM_ACROSS = 0           # on kol orta hatti geciyor
WRIST_DEVIATION = 0
NECK_TWIST_SIDE = 0
TRUNK_TWIST_SIDE = 0

# MediaPipe Pose nokta indeksleri
NOSE = 0
IDX = {
    "left":  dict(ear=7, shoulder=11, elbow=13, wrist=15, index=19, hip=23),
    "right": dict(ear=8, shoulder=12, elbow=14, wrist=16, index=20, hip=24),
}
CORE = ("ear", "shoulder", "elbow", "wrist", "hip")

# --------------------------------------------------------------------------
# RULA tablolari
# --------------------------------------------------------------------------
# Tablo A: (ust kol, on kol) -> [bilek1 donme1, b1 d2, b2 d1, b2 d2, b3 d1, b3 d2, b4 d1, b4 d2]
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

# Ekranda ASCII kullaniyoruz (OpenCV yazi tipi Turkce karakterleri cizemez)
LABELS = {"upper_arm": "Ust kol", "lower_arm": "On kol", "wrist": "Bilek",
          "neck": "Boyun", "trunk": "Govde"}
# Esitlik durumunda darbogaz onceligi
BOTTLENECK_ORDER = ("trunk", "neck", "upper_arm", "wrist", "lower_arm")

GREEN, YELLOW, ORANGE, RED = (0, 200, 0), (0, 220, 220), (0, 140, 255), (0, 0, 230)
LEVEL_COLORS = {1: GREEN, 2: YELLOW, 3: ORANGE, 4: RED}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# --------------------------------------------------------------------------
# Geometri: 2B aci hesaplari (piksel koordinati, y asagi dogru artar)
# --------------------------------------------------------------------------
def interior_angle(a, b, c):
    """a-b-c noktalarinin b'deki ic acisi (derece, 0..180)."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return None
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(clamp(cos, -1.0, 1.0)))


def compute_angles(p, facing):
    """p: {'ear','shoulder','elbow','wrist','hip','index'(ops.)} -> (x, y) piksel.
    facing: +1 kisi saga bakiyor, -1 sola. Pozitif aci = one dogru (fleksiyon).
    Donen sozluk: trunk, neck_raw, upper_arm, lower_arm, wrist (wrist None olabilir)."""
    sh, hip, ear = p["shoulder"], p["hip"], p["ear"]
    # govde: omuz->kalca vektoru ile asagi yonu arasindaki aci (one egilme pozitif)
    hx, hy = hip[0] - sh[0], hip[1] - sh[1]
    trunk_down = math.degrees(math.atan2(hx * facing, hy))
    trunk = -trunk_down
    # boyun: omuz->kulak vektorunun dikeyden sapmasi, govdeye gore
    nx, ny = ear[0] - sh[0], ear[1] - sh[1]
    neck_abs = math.degrees(math.atan2(nx * facing, -ny))
    neck_raw = neck_abs - trunk
    # ust kol: omuz->dirsek vektorunun asagi yonden sapmasi, govdeye gore
    ex, ey = p["elbow"][0] - sh[0], p["elbow"][1] - sh[1]
    arm_abs = math.degrees(math.atan2(ex * facing, ey))
    upper_arm = arm_abs - trunk_down
    # on kol: dirsek fleksiyonu (kol duzken 0)
    ia = interior_angle(sh, p["elbow"], p["wrist"])
    lower_arm = None if ia is None else 180.0 - ia
    # bilek (yaklasik): isaret parmagi noktasi gurultulu
    wrist = None
    if "index" in p:
        iw = interior_angle(p["elbow"], p["wrist"], p["index"])
        wrist = None if iw is None else 180.0 - iw
    return dict(trunk=trunk, neck_raw=neck_raw, upper_arm=upper_arm,
                lower_arm=lower_arm, wrist=wrist)


# --------------------------------------------------------------------------
# RULA puanlama (saf fonksiyon: ayni aci -> ayni puan)
# --------------------------------------------------------------------------
def score_rula(trunk, neck, upper_arm, lower_arm, wrist):
    """Acilar (derece) -> RULA alt puanlari ve nihai puan.
    wrist None ise nötr (1) kabul edilir."""
    # Ust kol
    if upper_arm < -20:
        s_ua = 2
    elif upper_arm <= 20:
        s_ua = 1
    elif upper_arm <= 45:
        s_ua = 2
    elif upper_arm <= 90:
        s_ua = 3
    else:
        s_ua = 4
    s_ua = clamp(s_ua + SHOULDER_RAISED + ARM_ABDUCTED - ARM_SUPPORTED, 1, 6)
    # On kol
    s_la = 1 if 60 <= lower_arm <= 100 else 2
    s_la = clamp(s_la + ARM_ACROSS, 1, 3)
    # Bilek (nötr tolerans +-5 derece)
    if wrist is None:
        s_w = 1
    else:
        aw = abs(wrist)
        s_w = 1 if aw <= 5 else 2 if aw <= 15 else 3
    s_w = clamp(s_w + WRIST_DEVIATION, 1, 4)
    table_a = TABLE_A[(s_ua, s_la)][(s_w - 1) * 2 + (WRIST_TWIST - 1)]
    score_a = table_a + MUSCLE_USE + LOAD_FORCE
    # Boyun (ekstansiyon icin -5 derece tolerans)
    if neck < -5:
        s_neck = 4
    elif neck <= 10:
        s_neck = 1
    elif neck <= 20:
        s_neck = 2
    else:
        s_neck = 3
    s_neck = clamp(s_neck + NECK_TWIST_SIDE, 1, 6)
    # Govde (dik toleransi +-5 derece)
    at = abs(trunk)
    s_trunk = 1 if at <= 5 else 2 if at <= 20 else 3 if at <= 60 else 4
    s_trunk = clamp(s_trunk + TRUNK_TWIST_SIDE, 1, 6)
    table_b = TABLE_B[s_neck][(s_trunk - 1) * 2 + (LEGS - 1)]
    score_b = table_b + MUSCLE_USE + LOAD_FORCE
    final = TABLE_C[clamp(score_a, 1, 8) - 1][clamp(score_b, 1, 7) - 1]
    level = 1 if final <= 2 else 2 if final <= 4 else 3 if final <= 6 else 4
    # Darbogaz: nötr duruşa gore en cok puan ekleyen bolge
    excess = {"upper_arm": s_ua - 1, "lower_arm": s_la - 1, "wrist": s_w - 1,
              "neck": s_neck - 1, "trunk": s_trunk - 1}
    best = max(BOTTLENECK_ORDER, key=lambda k: (excess[k], -BOTTLENECK_ORDER.index(k)))
    bottleneck = best if excess[best] > 0 else "none"
    return dict(s_upper_arm=s_ua, s_lower_arm=s_la, s_wrist=s_w, s_neck=s_neck,
                s_trunk=s_trunk, score_a=score_a, score_b=score_b,
                rula=final, level=level, bottleneck=bottleneck)


# --------------------------------------------------------------------------
# Filtre, analiz, maruziyet
# --------------------------------------------------------------------------
class Smoother:
    """Her aci icin son N degerin kayan ortalamasi."""

    def __init__(self, n):
        self.n = max(1, n)
        self.bufs = {}

    def push(self, name, value):
        if value is None:
            self.bufs.pop(name, None)
            return None
        buf = self.bufs.setdefault(name, deque(maxlen=self.n))
        buf.append(value)
        return sum(buf) / len(buf)

    def reset(self):
        self.bufs.clear()


class Analyzer:
    def __init__(self, side_arg, window, neck_offset):
        self.side_arg = side_arg
        self.smoother = Smoother(window)
        self.neck_offset = neck_offset
        self.last_neck_raw = None
        self.side = "right" if side_arg == "auto" else side_arg
        self.facing = 1
        self.vis_ema = {"left": 0.0, "right": 0.0}

    def calibrate_neck(self):
        if self.last_neck_raw is not None:
            self.neck_offset = self.last_neck_raw
            return True
        return False

    def _choose_side(self, lms):
        if self.side_arg != "auto":
            return self.side_arg
        for s in ("left", "right"):
            v = sum(lms[IDX[s][k]].visibility for k in CORE) / len(CORE)
            self.vis_ema[s] = 0.9 * self.vis_ema[s] + 0.1 * v
        other = "left" if self.side == "right" else "right"
        if self.vis_ema[other] > self.vis_ema[self.side] + 0.1:
            return other
        return self.side

    def process(self, lms, w, h):
        out = dict(valid=False, side=self.side, facing=self.facing, vis_min=0.0, pts={})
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
        if lms[NOSE].visibility >= VIS_MIN:
            d = pts["nose"][0] - pts["ear"][0]
            if abs(d) > 4:
                f = 1 if d > 0 else -1
                if f != self.facing:
                    self.facing = f
                    self.smoother.reset()
        vis_min = min(lms[ids[k]].visibility for k in CORE)
        out.update(side=self.side, facing=self.facing, vis_min=vis_min, pts=pts)
        if vis_min < VIS_MIN:
            self.smoother.reset()
            return out
        p = dict(pts)
        if lms[ids["index"]].visibility < VIS_MIN:
            p.pop("index")
        raw = compute_angles(p, self.facing)
        if raw["lower_arm"] is None:
            return out
        sm = {}
        for name in ("trunk", "neck_raw", "upper_arm", "lower_arm", "wrist"):
            sm[name] = self.smoother.push(name, raw[name])
        self.last_neck_raw = sm["neck_raw"]
        neck = sm["neck_raw"] - self.neck_offset
        sc = score_rula(sm["trunk"], neck, sm["upper_arm"], sm["lower_arm"], sm["wrist"])
        out.update(valid=True, trunk=sm["trunk"], neck=neck, upper_arm=sm["upper_arm"],
                   lower_arm=sm["lower_arm"], wrist=sm["wrist"], **sc)
        return out


class Exposure:
    """Zaman tabanli maruziyet: kare sayisi degil, gecen sure toplanir."""

    def __init__(self):
        self.prev_t = None
        self.total = 0.0
        self.high = 0.0
        self.weighted = 0.0
        self.max_rula = 0

    def update(self, t, valid, rula):
        dt = 0.0 if self.prev_t is None else clamp(t - self.prev_t, 0.0, MAX_DT)
        self.prev_t = t
        if valid:
            self.total += dt
            self.weighted += rula * dt
            if rula >= HIGH_RISK:
                self.high += dt
            self.max_rula = max(self.max_rula, rula)

    @property
    def pct_high(self):
        return 100.0 * self.high / self.total if self.total > 0 else 0.0

    @property
    def mean_rula(self):
        return self.weighted / self.total if self.total > 0 else 0.0


# --------------------------------------------------------------------------
# Ekran cizimi
# --------------------------------------------------------------------------
def draw_overlay(cv2, frame, r, expo, fps, is_cam):
    h, w = frame.shape[:2]
    P = r["pts"]
    col = (255, 200, 0)
    if P:
        chain1 = ("ear", "shoulder", "hip")
        chain2 = ("shoulder", "elbow", "wrist", "index")
        for chain in (chain1, chain2):
            for a, b in zip(chain, chain[1:]):
                if a in P and b in P:
                    cv2.line(frame, tuple(map(int, P[a])), tuple(map(int, P[b])), col, 3)
        for k, v in P.items():
            cv2.circle(frame, tuple(map(int, v)), 5, (255, 255, 255), -1)
    # yari saydam panel
    x0, y0, pw, ph = 10, 10, 300, 215
    ov = frame.copy()
    cv2.rectangle(ov, (x0, y0), (x0 + pw, y0 + ph), (30, 30, 30), -1)
    cv2.addWeighted(ov, 0.6, frame, 0.4, 0, frame)
    font = cv2.FONT_HERSHEY_SIMPLEX

    def txt(s, y, scale=0.55, color=(255, 255, 255), thick=1):
        cv2.putText(frame, s, (x0 + 10, y0 + y), font, scale, color, thick, cv2.LINE_AA)

    if r["valid"]:
        c = LEVEL_COLORS[r["level"]]
        cv2.rectangle(frame, (x0, y0), (x0 + pw, y0 + 42), c, -1)
        cv2.putText(frame, f"RULA: {r['rula']}  (Seviye {r['level']})", (x0 + 10, y0 + 30),
                    font, 0.85, (0, 0, 0), 2, cv2.LINE_AA)
        rows = [("Govde", r["trunk"], r["s_trunk"], ""),
                ("Boyun", r["neck"], r["s_neck"], ""),
                ("Ust kol", r["upper_arm"], r["s_upper_arm"], ""),
                ("On kol", r["lower_arm"], r["s_lower_arm"], ""),
                ("Bilek", r["wrist"], r["s_wrist"], "~")]
        for i, (name, ang, sc, approx) in enumerate(rows):
            a = "  -  " if ang is None else f"{approx}{ang:5.0f} d"
            txt(f"{name:8s} {a}   puan {sc}", 66 + i * 21)
        bn = LABELS.get(r["bottleneck"], "Yok")
        txt(f"Darbogaz: {bn}", 66 + 5 * 21 + 4, 0.6, (0, 220, 255), 2)
    else:
        cv2.rectangle(frame, (x0, y0), (x0 + pw, y0 + 42), (90, 90, 90), -1)
        cv2.putText(frame, "Eklemler gorunmuyor", (x0 + 10, y0 + 29), font, 0.7,
                    (255, 255, 255), 2, cv2.LINE_AA)
        txt("Yandan, tum ust vucut gorunsun", 70)
    txt(f"Yuksek risk suresi: %{expo.pct_high:4.1f}", 176, 0.6, (255, 255, 255), 2)
    cv2.putText(frame, f"Taraf: {r['side']}  Bakis: {'sag' if r['facing'] > 0 else 'sol'}  "
                       f"FPS: {fps:4.1f}", (x0 + 10, y0 + 202), font, 0.45, (200, 200, 200), 1,
                cv2.LINE_AA)
    hint = "q: cikis   c: notr boyun kalibrasyonu" if is_cam else "q: cikis"
    cv2.putText(frame, hint, (10, h - 10), font, 0.5, (255, 255, 255), 1, cv2.LINE_AA)


# --------------------------------------------------------------------------
# Ana dongu
# --------------------------------------------------------------------------
CSV_COLS = ["t_s", "frame", "valid", "side", "trunk_deg", "neck_deg", "upper_arm_deg",
            "lower_arm_deg", "wrist_deg", "s_upper_arm", "s_lower_arm", "s_wrist", "s_neck",
            "s_trunk", "score_a", "score_b", "rula", "level", "bottleneck", "vis_min"]


def fmt(v):
    return "" if v is None else round(v, 1)


def run(args):
    # MSMF'in donanim donusumleri bazi kameralarda acilisi dakikalarca geciktirir
    os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
    import cv2
    import mediapipe as mp

    is_cam = args.source.isdigit()
    if is_cam:
        backend = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW, "any": cv2.CAP_ANY}[args.backend]
        print(f"Kamera {args.source} aciliyor (arka uc: {args.backend}) ...", flush=True)
        cap = cv2.VideoCapture(int(args.source), backend)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        print("Ilk kare bekleniyor (10 sn'den uzun surerse Ctrl+C ve --backend dshow dene) ...",
              flush=True)
    else:
        if not os.path.isfile(args.source):
            sys.exit(f"Video dosyasi bulunamadi: {args.source}")
        cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        sys.exit("Kaynak acilamadi (kamera baska bir uygulamada acik olabilir).")
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    if not src_fps or src_fps < 1 or src_fps > 240:
        src_fps = 30.0

    log_dir = args.log or ("out/run" if args.save_video else None)
    csv_file = writer = None
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        csv_file = open(os.path.join(log_dir, "rula_log.csv"), "w", newline="", encoding="utf-8")
        csv_w = csv.writer(csv_file)
        csv_w.writerow(CSV_COLS)

    pose = mp.solutions.pose.Pose(model_complexity=args.complexity,
                                  min_detection_confidence=0.5, min_tracking_confidence=0.5)
    an = Analyzer(args.side, args.window, args.neck_offset)
    expo = Exposure()
    t0 = time.monotonic()
    frame_idx = 0
    fps_ema = 0.0
    last = time.monotonic()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            t = (time.monotonic() - t0) if is_cam else frame_idx / src_fps
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            lms = res.pose_landmarks.landmark if res.pose_landmarks else None
            r = an.process(lms, w, h)
            expo.update(t, r["valid"], r.get("rula", 0))

            now = time.monotonic()
            inst = 1.0 / max(now - last, 1e-6)
            last = now
            fps_ema = inst if fps_ema == 0 else 0.9 * fps_ema + 0.1 * inst

            if csv_file:
                g = r.get
                csv_w.writerow([round(t, 3), frame_idx, int(r["valid"]), r["side"],
                                fmt(g("trunk")), fmt(g("neck")), fmt(g("upper_arm")),
                                fmt(g("lower_arm")), fmt(g("wrist")), g("s_upper_arm", ""),
                                g("s_lower_arm", ""), g("s_wrist", ""), g("s_neck", ""),
                                g("s_trunk", ""), g("score_a", ""), g("score_b", ""),
                                g("rula", ""), g("level", ""), g("bottleneck", ""),
                                round(r["vis_min"], 2)])

            draw_overlay(cv2, frame, r, expo, fps_ema, is_cam)
            if args.save_video:
                if writer is None:
                    writer = cv2.VideoWriter(os.path.join(log_dir, "overlay.mp4"),
                                             cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                writer.write(frame)

            if args.no_display:
                if frame_idx % 100 == 0:
                    print(f"kare {frame_idx}  t={t:6.1f}s  RULA={r.get('rula', '-')}", flush=True)
            else:
                cv2.imshow("ErgoVision v0", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key == ord("c") and an.calibrate_neck():
                    print(f"Boyun nötr ofseti = {an.neck_offset:.1f} derece")
            frame_idx += 1
    finally:
        cap.release()
        if writer:
            writer.release()
        if csv_file:
            csv_file.close()
        pose.close()
        cv2.destroyAllWindows()

    print("\n--- Oturum ozeti ---")
    print(f"Gecerli sure      : {expo.total:.1f} s  (toplam kare: {frame_idx})")
    print(f"Ortalama RULA     : {expo.mean_rula:.2f}   (en yuksek: {expo.max_rula})")
    print(f"Yuksek risk suresi: %{expo.pct_high:.1f}  (RULA >= {HIGH_RISK})")
    if log_dir:
        print(f"Kayitlar          : {log_dir}")


# --------------------------------------------------------------------------
# Kamerasiz mantik testi:  python app.py --selftest
# --------------------------------------------------------------------------
def selftest():
    def near(a, b, tol=0.2):
        return abs(a - b) <= tol

    # Geometri: dik duruş
    p = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), elbow=(100, 160),
             wrist=(100, 220), index=(100, 250))
    a = compute_angles(p, 1)
    assert near(a["trunk"], 0) and near(a["neck_raw"], 0) and near(a["upper_arm"], 0), a
    assert near(a["lower_arm"], 0) and near(a["wrist"], 0), a
    # Geometri: govde one egik (sag bakis), kol yatay one uzanmis
    p = dict(ear=(150, 40), shoulder=(150, 100), hip=(100, 200), elbow=(210, 100),
             wrist=(270, 100), index=(300, 100))
    a = compute_angles(p, 1)
    assert near(a["trunk"], 26.565), a
    assert near(a["upper_arm"], 116.565), a
    # Ayni duruşun sola bakan aynasi ayni acilari vermeli
    pm = {k: (300 - x, y) for k, (x, y) in p.items()}
    am = compute_angles(pm, -1)
    assert near(am["trunk"], a["trunk"]) and near(am["upper_arm"], a["upper_arm"]), am
    # Dirsek 90 derece
    p = dict(ear=(100, 40), shoulder=(100, 100), hip=(100, 200), elbow=(100, 160),
             wrist=(160, 160), index=(190, 160))
    assert near(compute_angles(p, 1)["lower_arm"], 90), "dirsek"

    # RULA: elle hesaplanmis vakalar (docs/04 tablolari)
    r = score_rula(trunk=0, neck=5, upper_arm=10, lower_arm=80, wrist=0)
    assert r["rula"] == 1 and r["level"] == 1 and r["bottleneck"] == "none", r
    # UA=3, LA=2, W=2 -> A=4 ; N=3, T=3 -> B=4 ; C[4][4]=4
    r = score_rula(trunk=30, neck=25, upper_arm=60, lower_arm=110, wrist=10)
    assert (r["score_a"], r["score_b"], r["rula"]) == (4, 4, 4), r
    # UA=4, LA=1, W=3 -> A=4 ; N=3, T=4 -> B=5 ; C[4][5]=5
    r = score_rula(trunk=70, neck=25, upper_arm=100, lower_arm=80, wrist=20)
    assert (r["score_a"], r["score_b"], r["rula"]) == (4, 5, 5), r
    assert r["level"] == 3 and r["rula"] >= HIGH_RISK
    # Esik sinirlari
    assert score_rula(0, 5, 20, 80, 0)["s_upper_arm"] == 1
    assert score_rula(0, 5, 21, 80, 0)["s_upper_arm"] == 2
    assert score_rula(0, 5, 91, 80, 0)["s_upper_arm"] == 4
    assert score_rula(0, 10, 0, 80, 0)["s_neck"] == 1
    assert score_rula(0, 10.5, 0, 80, 0)["s_neck"] == 2
    assert score_rula(0, -10, 0, 80, 0)["s_neck"] == 4

    # Maruziyet: 10 sn gecerli, 4 sn'si yuksek risk -> %40
    e = Exposure()
    for i in range(0, 11):
        e.update(float(i), True, 6 if 3 <= i <= 6 else 2)
    assert near(e.pct_high, 40.0, 0.01), e.pct_high
    print("selftest: TUM TESTLER GECTI")


def main():
    ap = argparse.ArgumentParser(description="ErgoVision v0: gercek zamanli RULA analizi")
    ap.add_argument("--source", default="0", help="kamera indeksi (0) veya .mp4 yolu")
    ap.add_argument("--backend", choices=["msmf", "dshow", "any"], default="msmf",
                    help="Windows kamera arka ucu (kamera acilmazsa dshow veya any dene)")
    ap.add_argument("--side", choices=["auto", "left", "right"], default="auto")
    ap.add_argument("--window", type=int, default=7, help="kayan ortalama penceresi (kare)")
    ap.add_argument("--neck-offset", type=float, default=NECK_OFFSET_DEFAULT,
                    help="notr boyun ofseti (derece); calisirken 'c' tusu ile de ayarlanir")
    ap.add_argument("--complexity", type=int, choices=[0, 1, 2], default=1,
                    help="MediaPipe model karmasikligi (0 = en hizli)")
    ap.add_argument("--log", default=None, help="CSV (ve video) icin cikti klasoru")
    ap.add_argument("--save-video", action="store_true", help="isaretli videoyu kaydet")
    ap.add_argument("--no-display", action="store_true", help="pencere acma (hizli isleme)")
    ap.add_argument("--selftest", action="store_true", help="kamerasiz mantik testi")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    else:
        run(args)


if __name__ == "__main__":
    main()
