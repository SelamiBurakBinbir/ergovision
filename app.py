"""ErgoVision: kameradan / videodan gercek zamanli RULA + REBA analizi.

Akis:  kare -> MediaPipe Pose -> 2B eklem acilari -> kayan ortalama
       -> RULA / REBA puani -> maruziyet suresi + darbogaz -> ekran / CSV / JSON / video

Calistirma:
    python app.py --source 0                          # web kamerasi
    python app.py --source data/video.mp4             # video dosyasi
    python app.py --source 0 --log out/asis_01 --save-video
    python app.py --selftest                          # birim testleri (kamera gerekmez)

Tuslar (pencere acikken):  q / ESC = cikis,  c = notr boyun kalibrasyonu
Cikti klasoru (--log): rula_log.csv (kare basina), summary.json (oturum ozeti), overlay.mp4
"""
import argparse
import os
import sys
import time

from ergonomi.analyzer import Analyzer
from ergonomi.config import load_config
from ergonomi.exposure import DtTracker, Exposure, PartStats, video_time
from ergonomi.logger import CsvLog, write_summary
from ergonomi.overlay import LABELS, draw_overlay

DEFAULT_CONFIG = "config.yaml"


def run(args):
    # MSMF'in donanim donusumleri bazi kameralarda acilisi dakikalarca geciktirir
    os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
    import cv2
    import mediapipe as mp

    cfg = load_config(args.config, required=args.config != DEFAULT_CONFIG)
    if args.window is not None:
        cfg["analysis"]["window"] = args.window
    if args.neck_offset is not None:
        cfg["analysis"]["neck_offset_deg"] = args.neck_offset
    a = cfg["analysis"]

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

    log_dir = args.log or (time.strftime("out/run_%Y%m%d_%H%M%S") if args.save_video else None)
    if log_dir and os.path.isfile(os.path.join(log_dir, "rula_log.csv")):
        print(f"UYARI: {log_dir} icindeki onceki kayitlarin uzerine yaziliyor.")
    csv_log = CsvLog(log_dir) if log_dir else None
    writer = None

    pose = mp.solutions.pose.Pose(model_complexity=args.complexity,
                                  min_detection_confidence=0.5, min_tracking_confidence=0.5)
    an = Analyzer(cfg, args.side)
    st = dict(method=args.method, expo_rula=Exposure(a["high_risk_rula"]),
              expo_reba=Exposure(a["high_risk_reba"]), parts=PartStats())
    dtt = DtTracker(a["max_dt_s"])
    t0 = time.monotonic()
    frame_idx = n_valid = 0
    t = 0.0
    prev_t = None
    fps_ema = 0.0
    last = time.monotonic()
    interrupted = False
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            if is_cam:
                t = time.monotonic() - t0
            else:
                t = video_time(cap.get(cv2.CAP_PROP_POS_MSEC), frame_idx, src_fps, prev_t)
            prev_t = t
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            lms = res.pose_landmarks.landmark if res.pose_landmarks else None
            r = an.process(lms, w, h)

            dt = dtt.step(t)
            if r["valid"]:
                n_valid += 1
                st["expo_rula"].add(dt, r["rula"], r["level"])
                st["expo_reba"].add(dt, r["reba"], r["reba_level"])
                st["parts"].add(dt, r["excess"])

            now = time.monotonic()
            inst = 1.0 / max(now - last, 1e-6)
            last = now
            fps_ema = inst if fps_ema == 0 else 0.9 * fps_ema + 0.1 * inst

            if csv_log:
                csv_log.write(t, frame_idx, r)
            draw_overlay(cv2, frame, r, st, fps_ema, is_cam)
            if args.save_video:
                if writer is None:
                    writer = cv2.VideoWriter(os.path.join(log_dir, "overlay.mp4"),
                                             cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                writer.write(frame)
            frame_idx += 1          # bu kare tamamen islendi (q ile cikista da sayilir)

            if args.no_display:
                if frame_idx % 100 == 1:
                    print(f"kare {frame_idx - 1}  t={t:6.1f}s  RULA={r.get('rula', '-')}", flush=True)
            else:
                cv2.imshow("ErgoVision", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key == ord("c") and an.calibrate_neck(t):
                    print(f"Boyun notr ofseti = {an.neck_offset:.1f} derece (t = {t:.1f} s)")
    except KeyboardInterrupt:
        interrupted = True
        print("\nDurduruldu (Ctrl+C); kayitlar kapatiliyor ...")
    finally:
        cap.release()
        if writer:
            writer.release()
        if csv_log:
            csv_log.close()
        pose.close()
        cv2.destroyAllWindows()

    # ozet, oturum sonunda kullanilan boyun ofsetini yazsin (kalibrasyonlar ayrica listelenir)
    cfg["analysis"]["neck_offset_deg"] = round(an.neck_offset, 2)
    if an.calibrations:
        print(f"Boyun kalibrasyonu {len(an.calibrations)} kez yapildi; oncesindeki kareler eski ofsetle puanlandi.")
    er, eb, parts = st["expo_rula"], st["expo_reba"], st["parts"]
    print("\n--- Oturum ozeti ---")
    print(f"Gecerli sure       : {er.total:.1f} s / {t:.1f} s   (gecerli kare: {n_valid}/{frame_idx})")
    print(f"RULA ort / en yuksek: {er.mean:.2f} / {er.max}    yuksek risk (>= {er.threshold}): %{er.pct_high:.1f}")
    print(f"REBA ort / en yuksek: {eb.mean:.2f} / {eb.max}    yuksek risk (>= {eb.threshold}): %{eb.pct_high:.1f}")
    me = parts.mean_excess()
    print("Darbogaz (genel)   : " + LABELS[parts.overall()] + "   " +
          ", ".join(f"{LABELS[p]} {v:.2f}" for p, v in me.items()))
    if log_dir:
        payload = {
            "session": os.path.basename(os.path.normpath(log_dir)),
            "source": args.source,
            "duration_s": round(t, 2),
            "frames": frame_idx,
            "valid_frames": n_valid,
            "valid_ratio": round(n_valid / frame_idx, 3) if frame_idx else 0.0,
            "valid_time_s": round(er.total, 2),
            "interrupted": interrupted,
            "neck_calibrations": an.calibrations,
            "config": cfg,
            "rula": er.summary(),
            "reba": eb.summary(),
            "bottleneck": parts.summary(),
        }
        print(f"Kayitlar           : {log_dir}  ({os.path.basename(write_summary(log_dir, payload))} dahil)")


def selftest():
    import unittest
    root = os.path.dirname(os.path.abspath(__file__))
    suite = unittest.defaultTestLoader.discover(os.path.join(root, "tests"), top_level_dir=root)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)


def main():
    ap = argparse.ArgumentParser(description="ErgoVision: gercek zamanli RULA / REBA analizi")
    ap.add_argument("--source", default="0", help="kamera indeksi (0) veya .mp4 yolu")
    ap.add_argument("--method", choices=["rula", "reba"], default="rula",
                    help="ekranda ana gosterilen yontem (ikisi de hesaplanir ve loglanir)")
    ap.add_argument("--config", default=DEFAULT_CONFIG, help="yapilandirma dosyasi (yaml)")
    ap.add_argument("--backend", choices=["msmf", "dshow", "any"], default="msmf",
                    help="Windows kamera arka ucu (kamera acilmazsa dshow veya any dene)")
    ap.add_argument("--side", choices=["auto", "left", "right"], default="auto")
    ap.add_argument("--window", type=int, default=None, help="kayan ortalama penceresi (config'i ezer)")
    ap.add_argument("--neck-offset", type=float, default=None, help="notr boyun ofseti (config'i ezer)")
    ap.add_argument("--complexity", type=int, choices=[0, 1, 2], default=1,
                    help="MediaPipe model karmasikligi (0 = en hizli)")
    ap.add_argument("--log", default=None, help="CSV + JSON (+ video) icin cikti klasoru")
    ap.add_argument("--save-video", action="store_true", help="isaretli videoyu kaydet")
    ap.add_argument("--no-display", action="store_true", help="pencere acma (hizli isleme)")
    ap.add_argument("--selftest", action="store_true", help="birim testleri (kamera gerekmez)")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    else:
        run(args)


if __name__ == "__main__":
    main()
