"""Tek bir analiz oturumu: kare -> poz -> aci -> puan -> maruziyet -> CSV / video / ozet.

Komut satiri (app.py) ve arayuz (arayuz.py) ayni sinifi kullanir; puanlama mantigi tek yerde kalir.

    s = AnalysisSession(cfg, source="data/v.mp4", log_dir="out/v", save_video=True)
    for frame, t in ...:
        r = s.step(frame, t)       # frame uzerine overlay cizer
    payload = s.finish()           # kayitlari kapatir, summary.json yazar
"""
import os
import time

from .analyzer import Analyzer
from .exposure import DtTracker, Exposure, PartStats, video_time
from .logger import CsvLog, write_summary
from .overlay import draw_overlay

BACKENDS = ("msmf", "dshow", "any")


def open_capture(cv2, source, backend="msmf", cam_size=(640, 480)):
    """Kamera indeksi veya video yolu acar. (cap, is_cam, fps) dondurur; acilamazsa RuntimeError."""
    source = str(source)
    is_cam = source.isdigit()
    if is_cam:
        flag = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW, "any": cv2.CAP_ANY}[backend]
        cap = cv2.VideoCapture(int(source), flag)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam_size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_size[1])
    else:
        if not os.path.isfile(source):
            raise RuntimeError(f"Video dosyasi bulunamadi: {source}")
        cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise RuntimeError("Kaynak acilamadi (kamera baska bir uygulamada acik olabilir "
                           "veya video formati desteklenmiyor).")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps < 1 or fps > 240:
        fps = 30.0
    return cap, is_cam, fps


def make_writer(cv2, path, fps, size):
    """Tarayicida oynayan H.264 (avc1) dener; olmazsa mp4v. (writer, codec) dondurur."""
    for codec in ("avc1", "mp4v"):
        w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*codec), fps, size)
        if w.isOpened():
            return w, codec
        w.release()
    raise RuntimeError(f"Video yazici acilamadi: {path}")


def frame_time(cv2, cap, is_cam, frame_idx, fps, prev_t, t0):
    if is_cam:
        return time.monotonic() - t0
    return video_time(cap.get(cv2.CAP_PROP_POS_MSEC), frame_idx, fps, prev_t)


class AnalysisSession:
    def __init__(self, cfg, source, src_fps=30.0, is_cam=False, log_dir=None, save_video=False,
                 method="rula", side="auto", complexity=1, pose=None, show_keys=True):
        import mediapipe as mp

        self.show_keys = show_keys
        self.cfg, self.source, self.src_fps, self.is_cam = cfg, str(source), src_fps, is_cam
        a = cfg["analysis"]
        self.log_dir = log_dir
        if save_video and not log_dir:
            self.log_dir = time.strftime("out/run_%Y%m%d_%H%M%S")
        self.overwrote = bool(self.log_dir and os.path.isfile(os.path.join(self.log_dir, "rula_log.csv")))
        self.csv = CsvLog(self.log_dir) if self.log_dir else None
        self.save_video = save_video
        self.writer, self.codec = None, None
        self._own_pose = pose is None
        self.pose = pose or mp.solutions.pose.Pose(model_complexity=complexity,
                                                   min_detection_confidence=0.5,
                                                   min_tracking_confidence=0.5)
        self.an = Analyzer(cfg, side)
        self.st = dict(method=method, expo_rula=Exposure(a["high_risk_rula"]),
                       expo_reba=Exposure(a["high_risk_reba"]), parts=PartStats())
        self.dtt = DtTracker(a["max_dt_s"])
        self.frames = self.n_valid = 0
        self.t = 0.0
        self.fps_ema = 0.0
        self._last = time.monotonic()
        self.closed = False
        self.payload = None

    # ------------------------------------------------------------------ kare
    def step(self, frame, t, draw=True):
        import cv2

        h, w = frame.shape[:2]
        self.t = t
        res = self.pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        lms = res.pose_landmarks.landmark if res.pose_landmarks else None
        r = self.an.process(lms, w, h)

        dt = self.dtt.step(t)
        if r["valid"]:
            self.n_valid += 1
            self.st["expo_rula"].add(dt, r["rula"], r["level"])
            self.st["expo_reba"].add(dt, r["reba"], r["reba_level"])
            self.st["parts"].add(dt, r["excess"])

        now = time.monotonic()
        inst = 1.0 / max(now - self._last, 1e-6)
        self._last = now
        self.fps_ema = inst if self.fps_ema == 0 else 0.9 * self.fps_ema + 0.1 * inst

        if self.csv:
            self.csv.write(t, self.frames, r)
        if draw or self.save_video:
            draw_overlay(cv2, frame, r, self.st, self.fps_ema, self.is_cam, self.show_keys)
        if self.save_video:
            if self.writer is None:
                self.writer, self.codec = make_writer(
                    cv2, os.path.join(self.log_dir, "overlay.mp4"), self.src_fps, (w, h))
            self.writer.write(frame)
        self.frames += 1          # bu kare tamamen islendi (erken cikista da sayilir)
        return r

    def calibrate(self, t=None):
        return self.an.calibrate_neck(self.t if t is None else t)

    # ------------------------------------------------------------------ bitis
    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.writer:
            self.writer.release()
        if self.csv:
            self.csv.close()
        if self._own_pose:
            self.pose.close()

    def finish(self, interrupted=False):
        """Kayitlari kapatir; log_dir varsa summary.json yazar. Ozet sozlugunu dondurur."""
        if self.payload is not None:
            return self.payload
        self.close()
        self.cfg["analysis"]["neck_offset_deg"] = round(self.an.neck_offset, 2)
        er, eb, parts = self.st["expo_rula"], self.st["expo_reba"], self.st["parts"]
        self.payload = {
            "session": os.path.basename(os.path.normpath(self.log_dir)) if self.log_dir else None,
            "source": self.source,
            "method": self.st["method"],
            "duration_s": round(self.t, 2),
            "frames": self.frames,
            "valid_frames": self.n_valid,
            "valid_ratio": round(self.n_valid / self.frames, 3) if self.frames else 0.0,
            "valid_time_s": round(er.total, 2),
            "interrupted": interrupted,
            "neck_calibrations": self.an.calibrations,
            "config": self.cfg,
            "rula": er.summary(),
            "reba": eb.summary(),
            "bottleneck": parts.summary(),
        }
        if self.codec:
            self.payload["video_codec"] = self.codec
        if self.log_dir:
            write_summary(self.log_dir, self.payload)
        return self.payload
