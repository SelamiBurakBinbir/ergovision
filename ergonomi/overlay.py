"""Ekrana iskeleti ve anlik puan tablosunu cizer.

Tablo yalnizca O ANKI kareyi anlatir: RULA ve REBA esit agirlikta, her bolgenin iki yontemdeki
puani yan yana. Oturum geneli degerler sonuc ekraninda / konsol ozetindedir.
Yazilar Pillow ile cizilir: OpenCV Turkce karakter ve derece isareti cizemez.
"""
import os
from functools import lru_cache

import numpy as np

GREEN, YELLOW, ORANGE, RED = (0, 200, 0), (0, 220, 220), (0, 140, 255), (60, 60, 240)   # BGR
WHITE, SOFT, DARK = (255, 255, 255), (200, 200, 200), (30, 30, 30)
RULA_COLORS = {1: GREEN, 2: YELLOW, 3: ORANGE, 4: RED}
REBA_COLORS = {1: GREEN, 2: GREEN, 3: YELLOW, 4: ORANGE, 5: RED}
RULA_NAMES = {1: "Kabul edilebilir", 2: "İncelenmeli", 3: "Yakında değişim", 4: "Hemen değişim"}
REBA_NAMES = {1: "İhmal edilebilir", 2: "Düşük risk", 3: "Orta risk", 4: "Yüksek risk",
              5: "Çok yüksek risk"}
LABELS = {"upper_arm": "Ust kol", "lower_arm": "On kol", "wrist": "Bilek",
          "neck": "Boyun", "trunk": "Govde", "none": "Yok"}      # konsol (ASCII)
ROWS = (("trunk", "Gövde"), ("neck", "Boyun"), ("upper_arm", "Üst kol"), ("lower_arm", "Ön kol"),
        ("wrist", "Bilek"))
STRAINED_FROM = 3          # 'en cok zorlanan' yalnizca durus riskliyse (RULA >= 3) isaretlenir
LEGEND = "* sabit değer    ~ tahmin    ▸ en çok zorlanan"
PANEL_W, PANEL_H = 330, 292


@lru_cache(maxsize=32)
def _font(size, bold=False):
    import matplotlib
    from PIL import ImageFont
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", name), size)


def _degrees(value, prefix="", suffix=""):
    if value is None:
        return "—"
    v = int(round(value))
    return f"{prefix}{'−' if v < 0 else ''}{abs(v)}°{suffix}"


def table_rows(r):
    """Tablo satirlari: (bolge, aci, RULA, REBA, vurgulu mu)."""
    strained = set(r.get("bottlenecks") or []) if r["rula"] >= STRAINED_FROM else set()
    reba = r.get("reba_parts") or {}
    rows = []
    for key, label in ROWS:
        if key != "wrist":
            angle = _degrees(r[key])
        elif r.get("wrist_fixed"):
            angle = _degrees(r[key], suffix="*")
        else:
            angle = _degrees(r[key], prefix="~")
        rows.append((label, angle, str(r[f"s_{key}"]), str(reba.get(key, "—")), key in strained))
    # diz yalnizca REBA'yi etkiler: bacak puanina ek
    src = r.get("reba_knee_src")
    adj = f"+{r.get('reba_knee_adj', 0)}" + ("*" if src == "config" else "")
    rows.append(("Diz (oturuyor)" if src == "seated" else "Diz",
                 _degrees(r.get("knee"), prefix="~" if src == "estimated" else ""), "—", adj, False))
    return rows


def arm_note(r):
    """Kol satirlari kameraya uzak koldan geliyorsa aciklama; degilse bos."""
    rula, reba = r.get("arm"), r.get("reba_arm", r.get("arm"))
    if rula == reba:
        return "Puanlanan kol: uzak kol (turuncu)" if rula == "far" else ""
    names = {"near": "yakın", "far": "uzak"}
    return f"Puanlanan kol: RULA {names[rula]}, REBA {names[reba]}"


def hint_text(show_keys, fps):
    """Alt satir: tuslar yalnizca app.py penceresinde calisir; arayuz videosunda gosterilmez."""
    return f"q: çıkış    c: nötr boyun kalibrasyonu    {fps:.0f} FPS" if show_keys else ""


def _region(cv2, frame, x, y, w, h, paint, alpha=0.72):
    """Karenin bir bolgesini koyulastirip uzerine Pillow ile cizer (tum kareyi donusturmeden)."""
    from PIL import Image, ImageDraw
    crop = frame[y:y + h, x:x + w]
    if crop.size == 0:
        return
    dark = cv2.addWeighted(np.full_like(crop, DARK[0]), alpha, crop, 1 - alpha, 0)
    img = Image.fromarray(dark)          # renkler BGR verildigi icin kanal donusumu gerekmez
    paint(ImageDraw.Draw(img))
    frame[y:y + h, x:x + w] = np.asarray(img)


def _skeleton(cv2, frame, r):
    P = r["pts"]
    if P:
        for chain in (("ear", "shoulder", "hip", "knee", "ankle"), ("shoulder", "elbow", "wrist", "index")):
            for a, b in zip(chain, chain[1:]):
                if a in P and b in P:
                    cv2.line(frame, tuple(map(int, P[a])), tuple(map(int, P[b])), (255, 200, 0), 3)
        for v in P.values():
            cv2.circle(frame, tuple(map(int, v)), 5, (255, 255, 255), -1)
    F = r.get("far_pts") or {}
    if F:   # uzak kol: puanlanan kolsa kalin turuncu, degilse ince gri
        used = "far" in (r.get("arm"), r.get("reba_arm"))
        col_far, th = ((0, 140, 255), 3) if used else ((170, 170, 170), 1)
        chain = ("shoulder", "elbow", "wrist", "index")
        for a, b in zip(chain, chain[1:]):
            if a in F and b in F:
                cv2.line(frame, tuple(map(int, F[a])), tuple(map(int, F[b])), col_far, th)


def _paint_scores(d, r, method, px):
    scores = [("RULA", r["rula"], 7, RULA_COLORS[r["level"]], RULA_NAMES[r["level"]]),
              ("REBA", r["reba"], 15, REBA_COLORS[r["reba_level"]], REBA_NAMES[r["reba_level"]])]
    if method == "reba":
        scores.reverse()
    for i, (name, value, top, color, text) in enumerate(scores):
        y = 10 + i * 38
        d.rounded_rectangle([px(10), px(y), px(158), px(y + 32)], px(4), fill=color)
        d.text((px(18), px(y + 16)), name, font=_font(px(15), True), fill=(0, 0, 0), anchor="lm")
        d.text((px(150), px(y + 16)), f"{value} / {top}", font=_font(px(17), True), fill=(0, 0, 0),
               anchor="rm")
        d.text((px(168), px(y + 16)), text, font=_font(px(15), True), fill=WHITE, anchor="lm")


def _paint_table(d, r, px):
    cols = ((190, "Açı"), (252, "RULA"), (312, "REBA"))
    d.text((px(26), px(102)), "Bölge", font=_font(px(13)), fill=SOFT, anchor="lm")
    for x, title in cols:
        d.text((px(x), px(102)), title, font=_font(px(13)), fill=SOFT, anchor="rm")
    d.line([px(10), px(114), px(320), px(114)], fill=(120, 120, 120), width=1)
    for i, (label, angle, rula, reba, strained) in enumerate(table_rows(r)):
        y = 127 + i * 21
        font = _font(px(14), strained)
        if strained:
            d.rectangle([px(8), px(y - 10), px(322), px(y + 10)], fill=(60, 95, 110))
            d.text((px(12), px(y)), "▸", font=font, fill=WHITE, anchor="lm")
        d.text((px(26), px(y)), label, font=font, fill=WHITE, anchor="lm")
        for (x, _), text in zip(cols, (angle, rula, reba)):
            d.text((px(x), px(y)), text, font=font, fill=WHITE, anchor="rm")
    d.text((px(12), px(257)), LEGEND, font=_font(px(11)), fill=SOFT, anchor="lm")
    d.text((px(12), px(277)), arm_note(r), font=_font(px(11)), fill=SOFT, anchor="lm")


def draw_overlay(cv2, frame, r, st, fps, is_cam, show_keys=True):
    """r: Analyzer sonucu. st['method']: hangi puanin ustte yazilacagi."""
    h, w = frame.shape[:2]
    _skeleton(cv2, frame, r)
    scale = min(max(min(w / 900, h / 640), 0.8), 2.0)

    def px(v):
        return int(round(v * scale))

    def paint(d):
        if r["valid"]:
            _paint_scores(d, r, st["method"], px)
            _paint_table(d, r, px)
            return
        d.text((px(12), px(22)), "Puan hesaplanamıyor", font=_font(px(16), True), fill=WHITE, anchor="lm")
        d.text((px(12), px(48)), "Yüz yandan görünmeli" if r["facing"] is None
               else "Tüm üst vücut yandan görünmeli", font=_font(px(14)), fill=SOFT, anchor="lm")

    _region(cv2, frame, 10, 10, px(PANEL_W), px(PANEL_H if r["valid"] else 66), paint)
    hint = hint_text(show_keys, fps)
    if hint:
        bar = px(26)
        _region(cv2, frame, 0, max(h - bar, 0), w, bar, lambda d: d.text(
            (px(10), bar // 2), hint, font=_font(px(12)), fill=WHITE, anchor="lm"), alpha=0.5)
