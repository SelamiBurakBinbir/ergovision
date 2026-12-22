"""Aci dogrulama araci (docs/05 §5.5).

1) Olcum: oturumdan esit aralikli N gecerli kare secilir. Her karede sirayla
   KULAK, OMUZ, KALCA, DIRSEK, EL BILEGI noktalarina tiklarsin. Bacak gorunuyorsa
   istege bagli olarak DIZ ve AYAK BILEGI'ne de tikla (diz dogrulamasi).
   Tuslar: Enter/Bosluk = kaydet ve sonraki, r = bu kareyi yeniden isaretle,
           s = kareyi atla, q = cik (yapilanlar kaydedilir, sonra kaldigin yerden devam).
       python validate.py measure --session out/asis_01 --video data/asis_01.mp4 --n 20

2) Rapor: MAE / RMSE / en buyuk hata ve RULA uyumu.
       python validate.py report --session out/asis_01

ONEMLI: Mumkunse ISLENMEMIS videoyu (--video) kullan. overlay.mp4 uzerinde sistemin
cizdigi iskelet gorunur; noktalari ona bakarak degil, anatomik olarak isaretle.
"""
import argparse
import csv
import json
import os
import sys

import pandas as pd

from ergonomi.validation import (ALL_CLICKS, CLICK_LABELS, CLICK_ORDER, MAE_TARGET, VALID_LABELS,
                                 VALIDATED, error_stats, manual_angles, manual_knee, pick_frames,
                                 rula_agreement, system_knee)

FIELDS = (["frame", "t_s", "facing", "sys_trunk", "sys_neck_raw", "sys_neck", "sys_upper_arm",
           "sys_lower_arm", "sys_wrist", "sys_rula"]
          + [f"man_{k}" for k in VALIDATED]
          + [f"{p}_{c}" for p in CLICK_ORDER for c in ("x", "y")]
          + ["sys_knee", "man_knee"] + [f"{p}_{c}" for p in ("knee", "ankle") for c in ("x", "y")])
MAX_H = 800


def _num(v):
    return None if v is None or (isinstance(v, float) and v != v) or v == "" else float(v)


def measure(args):
    import cv2

    log = os.path.join(args.session, "rula_log.csv")
    if not os.path.isfile(log):
        sys.exit(f"Bulunamadi: {log}")
    df = pd.read_csv(log)
    if "facing" not in df.columns or "neck_raw_deg" not in df.columns:
        sys.exit("Bu oturum eski surumle kaydedilmis (facing / neck_raw_deg sutunu yok). "
                 "Oturumu v2 ile yeniden kaydet.")
    video = args.video or os.path.join(args.session, "overlay.mp4")
    if not os.path.isfile(video):
        sys.exit(f"Video bulunamadi: {video} (--video ile ham videoyu ver veya oturumu --save-video ile kaydet)")
    if not args.video:
        print("UYARI: overlay.mp4 kullaniliyor. Cizili iskelete degil, anatomik noktalara tikla.")

    out_dir = os.path.join(args.session, "validation")
    os.makedirs(out_dir, exist_ok=True)
    out_csv = os.path.join(out_dir, "validation.csv")
    done = set()
    if os.path.isfile(out_csv):
        done = set(pd.read_csv(out_csv)["frame"].astype(int))
    targets = [fr for fr in pick_frames(df, args.n) if fr not in done]
    if not targets:
        print(f"Olculecek kare kalmadi ({len(done)} kare olculmus). Simdi: python validate.py report --session {args.session}")
        return
    print(f"{len(targets)} kare olculecek (onceden olculen: {len(done)}).")
    rows_by_frame = df.set_index("frame")

    new_file = not os.path.isfile(out_csv)
    fields = FIELDS
    if not new_file:      # eski surumle baslanmis dosya: kendi basligiyla devam et
        with open(out_csv, encoding="utf-8") as fr:
            fields = next(csv.reader(fr), FIELDS)
    fh = open(out_csv, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
    if new_file:
        w.writeheader()

    cap = cv2.VideoCapture(video)
    win = "Dogrulama - eklemlere sirayla tikla"
    cv2.namedWindow(win)
    clicks = []
    cv2.setMouseCallback(win, lambda e, x, y, *_: clicks.append((x, y))
                         if e == cv2.EVENT_LBUTTONDOWN and len(clicks) < len(ALL_CLICKS) else None)
    frame_idx, ti, quit_all = -1, 0, False
    try:
        while ti < len(targets) and not quit_all:
            ok, frame = cap.read()
            if not ok:
                print("Video bitti; kalan kareler bulunamadi (video ile CSV kare sayisi uyusmuyor olabilir).")
                break
            frame_idx += 1
            if frame_idx != targets[ti]:
                continue
            row = rows_by_frame.loc[frame_idx]
            h, wd = frame.shape[:2]
            scale = min(1.0, MAX_H / h)
            base = cv2.resize(frame, (int(wd * scale), int(h * scale))) if scale < 1 else frame.copy()
            facing = int(row["facing"])
            clicks.clear()
            while True:
                img = base.copy()
                for i, (x, y) in enumerate(clicks):
                    cv2.circle(img, (x, y), 5, (0, 255, 255), -1)
                    cv2.putText(img, CLICK_LABELS[ALL_CLICKS[i]], (x + 7, y - 7),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
                n_done = len(clicks)
                head = f"Kare {frame_idx} ({ti + 1}/{len(targets)})  "
                if n_done < len(CLICK_ORDER):
                    msg = head + f"Tikla: {CLICK_LABELS[CLICK_ORDER[n_done]]}   [r: sifirla  s: atla  q: cik]"
                else:
                    pts = {k: (x / scale, y / scale) for k, (x, y) in zip(ALL_CLICKS, clicks)}
                    man = manual_angles(pts, facing)
                    man_knee = manual_knee(pts) if n_done == len(ALL_CLICKS) else None
                    sys_knee = system_knee(row.to_dict())
                    segs = [("ear", "shoulder"), ("shoulder", "hip"), ("shoulder", "elbow"), ("elbow", "wrist")]
                    if man_knee is not None:
                        segs += [("hip", "knee"), ("knee", "ankle")]
                    for a, b in segs:
                        pa, pb = clicks[ALL_CLICKS.index(a)], clicks[ALL_CLICKS.index(b)]
                        cv2.line(img, pa, pb, (0, 255, 255), 2)
                    msg = head + "  ".join(f"{VALID_LABELS[k][:6]} {man[k]:.0f}/{row[c]:.0f}" for k, c in
                                           (("trunk", "trunk_deg"), ("neck_raw", "neck_raw_deg"),
                                            ("upper_arm", "upper_arm_deg"), ("lower_arm", "lower_arm_deg")))
                    if man_knee is not None:
                        msg += f"  Diz {man_knee:.0f}/" + ("-" if sys_knee is None else f"{sys_knee:.0f}")
                    msg += "   (elle/sistem)  [Enter: kaydet"
                    msg += "]" if n_done == len(ALL_CLICKS) else " | diz icin DIZ ve AYAK BILEGI'ne de tikla]"
                cv2.rectangle(img, (0, 0), (img.shape[1], 26), (30, 30, 30), -1)
                cv2.putText(img, msg, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
                cv2.imshow(win, img)
                key = cv2.waitKey(20) & 0xFF
                if key == ord("q"):
                    quit_all = True
                    break
                if key == ord("r"):
                    clicks.clear()
                if key == ord("s"):
                    break
                if key in (13, 32) and len(clicks) in (len(CLICK_ORDER), len(ALL_CLICKS)):
                    rec = {"frame": frame_idx, "t_s": row["t_s"], "facing": facing,
                           "sys_trunk": row["trunk_deg"], "sys_neck_raw": row["neck_raw_deg"],
                           "sys_neck": row["neck_deg"], "sys_upper_arm": row["upper_arm_deg"],
                           "sys_lower_arm": row["lower_arm_deg"], "sys_wrist": row["wrist_deg"],
                           "sys_rula": row["rula"]}
                    rec.update({f"man_{k}": round(v, 2) for k, v in man.items()})
                    if man_knee is not None:
                        rec["man_knee"] = round(man_knee, 2)
                        rec["sys_knee"] = "" if sys_knee is None else round(sys_knee, 2)
                    for k, (x, y) in pts.items():
                        rec[f"{k}_x"], rec[f"{k}_y"] = round(x, 1), round(y, 1)
                    w.writerow(rec)
                    fh.flush()
                    cv2.imwrite(os.path.join(out_dir, f"kare_{frame_idx:05d}.png"), img)
                    break
            ti += 1
    finally:
        fh.close()
        cap.release()
        cv2.destroyAllWindows()
    print(f"Kaydedildi: {out_csv}\nRapor icin: python validate.py report --session {args.session}")


def report(args):
    path = os.path.join(args.session, "validation", "validation.csv")
    if not os.path.isfile(path):
        sys.exit(f"Bulunamadi: {path} (once 'measure' calistir)")
    df = pd.read_csv(path)
    rows = [{k: _num(v) if k != "frame" else int(v) for k, v in r.items()} for r in df.to_dict("records")]
    inputs = None
    sp = os.path.join(args.session, "summary.json")
    if os.path.isfile(sp):
        with open(sp, encoding="utf-8") as fh:
            inputs = json.load(fh)["config"]["inputs"]

    keys = list(VALIDATED) + (["knee"] if "man_knee" in df.columns else [])
    stats = {k: error_stats([(r.get(f"sys_{k}"), r.get(f"man_{k}")) for r in rows]) for k in keys}
    agree = rula_agreement(rows, inputs)
    maes = [s["mae"] for s in stats.values() if s["mae"] is not None]
    all_pass = bool(maes) and max(maes) <= MAE_TARGET

    L = ["# Açı Doğrulama Raporu\n",
         f"Oturum: `{args.session}` · Ölçülen kare: {len(rows)}\n",
         "Elle işaretlenen noktalar sistemle aynı geometri fonksiyonundan geçirildi. Ölçülen hata poz "
         "tahmininin (eklem noktalarının) ve 7 karelik filtrenin hatasıdır.\n",
         "| Açı | n | MAE (°) | RMSE (°) | En büyük hata (°) | Ortalama sapma, sistem − elle (°) | Hedef (MAE ≤ 10°) |",
         "|---|---|---|---|---|---|---|"]
    for k in keys:
        s = stats[k]
        if s["n"] == 0:
            L.append(f"| {VALID_LABELS[k]} | 0 | — | — | — | — | — |")
            continue
        ok = "✅" if s["mae"] <= MAE_TARGET else "❌"
        L.append(f"| {VALID_LABELS[k]} | {s['n']} | {s['mae']:.1f} | {s['rmse']:.1f} | {s['max_abs']:.1f} | "
                 f"{s['bias']:+.1f} | {ok} |")
    L.append("")
    if agree["n"]:
        L.append(f"**RULA uyumu** (elle ölçülen açılardan hesaplanan RULA ile sistemin RULA'sı, n = {agree['n']}): "
                 f"birebir aynı %{agree['exact_pct']:.0f}, ±1 içinde %{agree['within1_pct']:.0f} "
                 f"(hedef: ±1 içinde en az %80 → {'✅' if agree['within1_pct'] >= 80 else '❌'}).\n")
    if "knee" in keys:
        L.append("Diz: yalnızca sistemin ayak bileğini gördüğü (ölçülen) kareler karşılaştırıldı; "
                 "uyluk açısından tahmin edilen değerler alt sınır olduğu için dışarıda tutuldu.\n")
    L.append("Bilek açısı doğrulanmadı (yaklaşık değer olarak raporlanır, docs/04 §4.3).")
    out = os.path.join(args.session, "validation", "dogrulama_raporu.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    for k in keys:
        s = stats[k]
        if s["n"]:
            print(f"{k:10s} n={s['n']:2d}  MAE={s['mae']:5.1f}  RMSE={s['rmse']:5.1f}  max={s['max_abs']:5.1f}  sapma={s['bias']:+5.1f}")
    if agree["n"]:
        print(f"RULA uyumu: birebir %{agree['exact_pct']:.0f}, +-1 icinde %{agree['within1_pct']:.0f}")
    print(f"Hedef (tum acilarda MAE <= {MAE_TARGET:.0f}): {'GECTI' if all_pass else 'GECMEDI'}")
    print(f"Rapor: {out}")


def main():
    ap = argparse.ArgumentParser(description="Aci dogrulama araci")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure", help="karelerde eklemleri elle isaretle")
    m.add_argument("--session", required=True)
    m.add_argument("--video", default=None, help="islenmemis video (yoksa overlay.mp4)")
    m.add_argument("--n", type=int, default=20, help="olculecek kare sayisi")
    r = sub.add_parser("report", help="hata istatistikleri ve rapor")
    r.add_argument("--session", required=True)
    args = ap.parse_args()
    measure(args) if args.cmd == "measure" else report(args)


if __name__ == "__main__":
    main()
