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
Arayuz: streamlit run arayuz.py
"""
import argparse
import os
import sys
import time

from ergonomi.config import load_config
from ergonomi.overlay import LABELS
from ergonomi.session import AnalysisSession, frame_time, open_capture

DEFAULT_CONFIG = "config.yaml"


def run(args):
    # MSMF'in donanim donusumleri bazi kameralarda acilisi dakikalarca geciktirir
    os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
    import cv2

    cfg = load_config(args.config, required=args.config != DEFAULT_CONFIG)
    if args.window is not None:
        cfg["analysis"]["window"] = args.window
    if args.neck_offset is not None:
        cfg["analysis"]["neck_offset_deg"] = args.neck_offset

    if args.source.isdigit():
        print(f"Kamera {args.source} aciliyor (arka uc: {args.backend}) ...", flush=True)
    try:
        cap, is_cam, src_fps = open_capture(cv2, args.source, args.backend)
    except RuntimeError as e:
        sys.exit(str(e))
    if is_cam:
        print("Ilk kare bekleniyor (10 sn'den uzun surerse Ctrl+C ve --backend dshow dene) ...",
              flush=True)

    sess = AnalysisSession(cfg, args.source, src_fps=src_fps, is_cam=is_cam, log_dir=args.log,
                           save_video=args.save_video, method=args.method, side=args.side,
                           complexity=args.complexity)
    if sess.overwrote:
        print(f"UYARI: {sess.log_dir} icindeki onceki kayitlarin uzerine yaziliyor.")
    t0 = time.monotonic()
    prev_t = None
    interrupted = False
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = frame_time(cv2, cap, is_cam, sess.frames, src_fps, prev_t, t0)
            prev_t = t
            r = sess.step(frame, t)
            if args.no_display:
                if sess.frames % 100 == 1:
                    print(f"kare {sess.frames - 1}  t={t:6.1f}s  RULA={r.get('rula', '-')}", flush=True)
            else:
                cv2.imshow("ErgoVision", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key == ord("c") and sess.calibrate(t):
                    print(f"Boyun notr ofseti = {sess.an.neck_offset:.1f} derece (t = {t:.1f} s)")
    except KeyboardInterrupt:
        interrupted = True
        print("\nDurduruldu (Ctrl+C); kayitlar kapatiliyor ...")
    finally:
        cap.release()
        sess.close()
        cv2.destroyAllWindows()

    p = sess.finish(interrupted)
    if sess.an.calibrations:
        print(f"Boyun kalibrasyonu {len(sess.an.calibrations)} kez yapildi; oncesindeki kareler eski ofsetle puanlandi.")
    er, eb, parts = sess.st["expo_rula"], sess.st["expo_reba"], sess.st["parts"]
    print("\n--- Oturum ozeti ---")
    print(f"Gecerli sure       : {er.total:.1f} s / {sess.t:.1f} s   (gecerli kare: {sess.n_valid}/{sess.frames})")
    print(f"RULA ort / en yuksek: {er.mean:.2f} / {er.max}    yuksek risk (>= {er.threshold}): %{er.pct_high:.1f}")
    print(f"REBA ort / en yuksek: {eb.mean:.2f} / {eb.max}    yuksek risk (>= {eb.threshold}): %{eb.pct_high:.1f}")
    me = parts.mean_excess()
    print("Darbogaz (genel)   : " + LABELS[parts.overall()] + "   " +
          ", ".join(f"{LABELS[k]} {v:.2f}" for k, v in me.items()))
    if sess.log_dir:
        extra = f", video codec: {sess.codec}" if sess.codec else ""
        print(f"Kayitlar           : {sess.log_dir}  (summary.json dahil{extra})")
    return p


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
                    help="ekranda ustte yazan yontem (ikisi de hesaplanir, gosterilir ve loglanir)")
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
