"""Ekrana iskelet, panel ve risk renklerini cizer. (Yazilar ASCII: OpenCV Turkce karakter cizemez.)"""

GREEN, YELLOW, ORANGE, RED = (0, 200, 0), (0, 220, 220), (0, 140, 255), (0, 0, 230)
RULA_COLORS = {1: GREEN, 2: YELLOW, 3: ORANGE, 4: RED}
REBA_COLORS = {1: GREEN, 2: GREEN, 3: YELLOW, 4: ORANGE, 5: RED}
REBA_NAMES = {1: "ihmal", 2: "dusuk", 3: "orta", 4: "yuksek", 5: "cok yuksek"}
LABELS = {"upper_arm": "Ust kol", "lower_arm": "On kol", "wrist": "Bilek",
          "neck": "Boyun", "trunk": "Govde", "none": "Yok"}


def draw_overlay(cv2, frame, r, st, fps, is_cam, show_keys=True):
    """r: Analyzer sonucu. st: {'method','expo_rula','expo_reba','parts'}."""
    h = frame.shape[0]
    font = cv2.FONT_HERSHEY_SIMPLEX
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
        used = r.get("arm") == "far"
        col_far, th = ((0, 140, 255), 3) if used else ((170, 170, 170), 1)
        chain = ("shoulder", "elbow", "wrist", "index")
        for a, b in zip(chain, chain[1:]):
            if a in F and b in F:
                cv2.line(frame, tuple(map(int, F[a])), tuple(map(int, F[b])), col_far, th)

    x0, y0, pw, ph = 10, 10, 330, 311
    ov = frame.copy()
    cv2.rectangle(ov, (x0, y0), (x0 + pw, y0 + ph), (30, 30, 30), -1)
    cv2.addWeighted(ov, 0.6, frame, 0.4, 0, frame)

    def txt(s, y, scale=0.55, color=(255, 255, 255), thick=1):
        cv2.putText(frame, s, (x0 + 10, y0 + y), font, scale, color, thick, cv2.LINE_AA)

    primary_reba = st["method"] == "reba"
    if r["valid"]:
        if primary_reba:
            c, label = REBA_COLORS[r["reba_level"]], f"REBA: {r['reba']} ({REBA_NAMES[r['reba_level']]})"
            second = f"RULA: {r['rula']} (Seviye {r['level']})"
        else:
            c, label = RULA_COLORS[r["level"]], f"RULA: {r['rula']}  (Seviye {r['level']})"
            second = f"REBA: {r['reba']} ({REBA_NAMES[r['reba_level']]})"
        cv2.rectangle(frame, (x0, y0), (x0 + pw, y0 + 42), c, -1)
        cv2.putText(frame, label, (x0 + 10, y0 + 30), font, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
        rows = [("Govde", r["trunk"], r["s_trunk"], ""), ("Boyun", r["neck"], r["s_neck"], ""),
                ("Ust kol", r["upper_arm"], r["s_upper_arm"], ""),
                ("On kol", r["lower_arm"], r["s_lower_arm"], ""),
                ("Bilek", r["wrist"], r["s_wrist"], "=" if r.get("wrist_fixed") else "~")]
        for i, (name, ang, sc, approx) in enumerate(rows):
            a = "  -  " if ang is None else f"{approx}{ang:5.0f} d"
            txt(f"{name:8s} {a}   puan {sc}", 66 + i * 21)
        # diz yalnizca REBA'yi etkiler: puan yerine bacak puanina eki goster
        src = r.get("reba_knee_src")
        knee = r.get("knee")
        k_ang = "  -  " if knee is None else f"{'~' if src == 'estimated' else ' '}{knee:5.0f} d"
        k_note = {"seated": "oturuyor", "config": f"REBA +{r.get('reba_knee_adj', 0)} (ayar)"}.get(
            src, f"REBA +{r.get('reba_knee_adj', 0)}")
        txt(f"{'Diz':8s} {k_ang}   {k_note}", 66 + 5 * 21)
        arm_txt = {"near": "yakin", "far": "UZAK"}.get(r.get("arm"), "-")
        cv2.putText(frame, f"kol: {arm_txt}", (x0 + pw - 82, y0 + 221), font, 0.45,
                    (0, 140, 255) if r.get("arm") == "far" else (200, 200, 200), 1, cv2.LINE_AA)
        names = " + ".join(LABELS[p] for p in r.get("bottlenecks") or []) or "Yok"
        label = f"Anlik darbogaz: {names}"
        scale = 0.58   # esitlikte uzun metin: panele sigana kadar kucult
        while scale > 0.38 and cv2.getTextSize(label, font, scale, 2)[0][0] > pw - 20:
            scale -= 0.02
        txt(label, 199, scale, (0, 220, 255), 2)
        txt(second, 221, 0.55, (230, 230, 230))
    else:
        cv2.rectangle(frame, (x0, y0), (x0 + pw, y0 + 42), (90, 90, 90), -1)
        cv2.putText(frame, "Eklemler gorunmuyor", (x0 + 10, y0 + 29), font, 0.7,
                    (255, 255, 255), 2, cv2.LINE_AA)
        txt("Bakis yonu bekleniyor (yuz yandan gorunsun)" if r["facing"] is None
            else "Yandan, tum ust vucut gorunsun", 70)
    er, eb = st["expo_rula"], st["expo_reba"]
    txt(f"Yuksek risk suresi  RULA %{er.pct_high:4.1f}", 247, 0.55, (255, 255, 255), 2)
    txt(f"                    REBA %{eb.pct_high:4.1f}", 267, 0.55, (255, 255, 255), 2)
    txt(f"Genel darbogaz: {LABELS[st['parts'].overall()]}", 289, 0.55, (0, 220, 255), 1)
    bakis = {1: "sag", -1: "sol"}.get(r["facing"], "?")
    cv2.putText(frame, f"Taraf: {r['side']}  Bakis: {bakis}  "
                       f"FPS: {fps:4.1f}", (x0 + 10, y0 + ph + 18), font, 0.45, (255, 255, 255), 1,
                cv2.LINE_AA)
    hint = "(= sabit, ~ yaklasik / tahmin)"
    if show_keys:   # tuslar yalnizca app.py penceresinde calisir; arayuz videosunda gosterilmez
        hint = "q: cikis   c: notr boyun kalibrasyonu   " + hint
    cv2.putText(frame, hint, (10, h - 10), font, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
