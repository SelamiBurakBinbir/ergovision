"""ErgoVision arayuzu (Streamlit): Video Analizi ve Canli Analiz.

Calistirma:
    streamlit run arayuz.py

Puanlama mantigi app.py ile ayni siniftan (ergonomi.session.AnalysisSession) gelir.
Teknik ayarlar config.yaml'dan okunur; arayuzde yalnizca 3 gorev sorusu sorulur
(ergonomi.task). As-Is/To-Be karsilastirmasi: analyze.py, aci dogrulamasi: validate.py.

Yerlesim: sol panel = tum kontroller, ana alan = onizleme veya sonuclar.
"""
import os
import re
import sys
import threading
import time

os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

import json  # noqa: E402

import altair as alt  # noqa: E402
import cv2  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import analyze  # noqa: E402
from ergonomi.compare import PART_LABELS  # noqa: E402
from ergonomi.config import load_config  # noqa: E402
from ergonomi.rula import BOTTLENECK_PARTS  # noqa: E402
from ergonomi.session import BACKENDS, AnalysisSession, frame_time, open_capture  # noqa: E402
from ergonomi.task import COUPLINGS, LOADS, REPETITIVE, apply_task  # noqa: E402

OUT = os.environ.get("ERGO_OUT", os.path.join(ROOT, "out"))
UPLOADS = os.environ.get("ERGO_UPLOADS", os.path.join(ROOT, "data", "uploads"))
CONFIG_PATH = os.path.join(ROOT, "config.yaml")
VIDEO_TYPES = ["mp4", "mov", "avi", "mkv", "webm", "m4v"]
PAGES = ["Video Analizi", "Canlı Analiz"]
PREVIEW_EVERY = 3        # onizleme her 3 karede bir (isleme hizi icin)
CALIB_S = 3.0            # canli analizde ilk 3 sn notr boyun kalibrasyonu
PREVIEW_BOX = (960, 600)  # onizleme bu kutuya sigar (dikey videolar tasmasin)
RESULT_VIDEO_H = 330     # sonuc videosunun en buyuk yuksekligi (px)
SCORE_TOP = {"rula": 7, "reba": 15}
SCORE_TICKS = {"rula": [1, 3, 5, 7], "reba": [1, 4, 8, 11, 15]}
STOP_WAIT_S = 20.0       # Durdur sonrasi onceki betigin kayitlari kapatmasi icin en uzun bekleme

st.set_page_config(page_title="ErgoVision", page_icon=":material/accessibility_new:",
                   layout="wide", initial_sidebar_state="expanded")
# Streamlit'in varsayilan ust boslugu (6rem) sonuclari ekranin disina itiyor
st.html("""<style>
[data-testid="stMainBlockContainer"] {padding: 2.25rem 2.5rem 2rem;}
[data-testid="stSidebarHeader"] {height: 2.5rem; min-height: 0; margin-bottom: 0;}
.lv {display: grid; grid-template-columns: 2.75rem 1fr; font-size: .8125rem; margin-bottom: .5rem;}
.lv strong {line-height: 1; font-weight: 600;}
.lv .bar {display: flex; gap: 2px; height: 10px; border-radius: 5px; overflow: hidden;}
.lv .txt {display: flex; flex-wrap: wrap; gap: 0 .75rem; margin-top: .25rem; line-height: 1.35;}
.lv .txt b {display: inline-block; width: .55rem; height: .55rem; border-radius: 2px; margin-right: .3rem;}
</style>""")


# =========================================================================== yardimcilar
def safe_name(text):
    text = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE).strip("_")
    return text[:60] or time.strftime("oturum_%Y%m%d_%H%M%S")


def to_rgb(frame, box=PREVIEW_BOX):
    h, w = frame.shape[:2]
    k = min(box[0] / w, box[1] / h, 1.0)
    if k < 1.0:
        frame = cv2.resize(frame, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def fmt(v, nd=2, prefix=""):
    """Turkce ondalik virgulu; olculemeyen deger icin tire."""
    return "—" if v is None else f"{prefix}{v:.{nd}f}".replace(".", ",")


def clock(seconds):
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


def level_name(method, level):
    """'Seviye 4: hemen değişim (7)' -> 'hemen değişim'."""
    return analyze.LEVEL_NAMES[method][str(level)].split(":")[-1].split("(")[0].strip().replace("İ", "i").lower()


def start_run(key):
    st.session_state[key] = True


def task_form(disabled):
    """3 gorev sorusu -> bu analizde kullanilacak yapilandirma (durus goruntuden otomatik)."""
    st.markdown("**Görev bilgileri**", help="Görüntüden ölçülemeyen, puanı etkileyen bilgiler.")
    rep = st.selectbox("İş tekrarlı mı?", list(REPETITIVE), format_func=REPETITIVE.get,
                       key="task_rep", disabled=disabled)
    load = st.selectbox("Taşınan yük", list(LOADS), key="task_load", disabled=disabled)
    coup = st.selectbox("Kavrama", list(COUPLINGS), key="task_coup", disabled=disabled)
    return apply_task(load_config(CONFIG_PATH), rep, load, coup)


def run_button(flag, running, ready=True):
    """Tek konumda Baslat / Durdur. Durdur'a basmak betigi keser; run_session ozeti yazar."""
    if running:
        st.button("Durdur", type="primary", icon=":material/stop:", width="stretch", key=f"{flag}_stop")
    else:
        st.button("Analizi başlat", type="primary", icon=":material/play_arrow:", width="stretch",
                  disabled=not ready, on_click=start_run, args=(flag,), key=f"{flag}_start")


def empty_state(title, text):
    with st.container(border=True, height=420, horizontal_alignment="center",
                      vertical_alignment="center", gap="small"):
        st.markdown(f"**{title}**", width="content")
        st.caption(text, width="content")


# =========================================================================== grafikler
def score_segments(df, method):
    """Ayni puanin surdugu araliklar: t0, t1, puan (degerlendirilemeyen kareler: None)."""
    v = df[method].where(df["valid"] == 1)
    key = v.fillna(-1)
    first = df.index[key != key.shift()]
    t0 = df.loc[first, "t_s"].to_numpy()
    end = float(df["t_s"].iloc[-1]) if len(df) else 0.0
    return [{"t0": float(a), "t1": float(b), "puan": None if pd.isna(p) else int(p)}
            for a, b, p in zip(t0, [*t0[1:], end], v.loc[first])]


def chart_timeseries(df, thr, method):
    name, top = method.upper(), SCORE_TOP[method]
    segs = score_segments(df, method)
    line, hover = [], []
    for s in segs:
        line += [{"t": s["t0"], "puan": s["puan"]}, {"t": s["t1"], "puan": s["puan"]}]
        hover.append({**s, "aralik": f"{fmt(s['t0'], 1)}–{fmt(s['t1'], 1)} s",
                      "deger": "Değerlendirilemedi" if s["puan"] is None else str(s["puan"])})
    for i, row in enumerate(line):
        row["i"] = i
    line = pd.DataFrame(line, columns=["t", "puan", "i"])
    hover = pd.DataFrame(hover, columns=["t0", "t1", "puan", "aralik", "deger"])
    x = alt.X("t:Q", title="Süre (s)", scale=alt.Scale(nice=False), axis=alt.Axis(grid=False, tickCount=8))
    y = alt.Y("puan:Q", title=None, scale=alt.Scale(domain=[0.5, top + 0.5], nice=False),
              axis=alt.Axis(values=SCORE_TICKS[method], format="d", labelOverlap=False,
                            gridColor=analyze.GRID))
    band = alt.Chart(pd.DataFrame([{"a": thr - 0.5, "b": top + 0.5}])).mark_rect(
        color=analyze.BAND).encode(y=alt.Y("a:Q", title=None), y2="b:Q")
    label = alt.Chart(pd.DataFrame([{"b": top + 0.5, "m": f"Yüksek risk ({name} ≥ {thr})"}])).mark_text(
        align="left", baseline="top", dx=6, dy=5, color=analyze.INK2, fontSize=12).encode(
        x=alt.value(0), y="b:Q", text="m:N")
    steps = alt.Chart(line).mark_line(color=analyze.ASIS, strokeWidth=2, strokeJoin="round").encode(
        x=x, y=y, order="i:Q")
    # gorunmez dikdortgenler: imlec cizginin ustunde olmasa da araligin puanini gosterir
    hit = alt.Chart(hover).mark_rect(color=analyze.INK).encode(
        x=alt.X("t0:Q", title="Süre (s)"), x2="t1:Q",
        opacity=alt.value(0),
        tooltip=[alt.Tooltip("deger:N", title=name), alt.Tooltip("aralik:N", title="Süre")])
    return alt.layer(band, label, steps, hit).properties(height=235)


def levels_html(summary):
    """RULA ve REBA icin surenin risk seviyelerine dagilimi: ince cubuk + tam metin."""
    out = []
    for m in ("rula", "reba"):
        colors = analyze.SEQ[len(analyze.LEVEL_NAMES[m])]
        shares = [(int(k), v) for k, v in summary[m]["level_distribution_pct"].items() if v > 0]
        bar = "".join(f'<i style="flex:{v} 0 0;background:{colors[k - 1]}"></i>' for k, v in sorted(shares))
        text = "".join(f'<span><b style="background:{colors[k - 1]}"></b>%{v:.0f} {level_name(m, k)}</span>'
                       for k, v in sorted(shares))
        out.append(f'<div class="lv"><strong>{m.upper()}</strong><div><div class="bar">{bar}</div>'
                   f'<div class="txt">{text}</div></div></div>')
    return "".join(out)


def chart_bottleneck(summary):
    me = summary["bottleneck"]["mean_excess"]
    df = pd.DataFrame([{"bolge": PART_LABELS[p], "deger": me.get(p, 0.0), "etiket": fmt(me.get(p, 0.0))}
                       for p in BOTTLENECK_PARTS])
    y = alt.Y("bolge:N", sort="-x", title=None,
              axis=alt.Axis(ticks=False, domain=False, labelColor=analyze.INK, labelPadding=8))
    x = alt.X("deger:Q", title=None, axis=None,
              scale=alt.Scale(domain=[0, max(1.0, df["deger"].max() * 1.12)], nice=False))
    base = alt.Chart(df).encode(x=x, y=y, tooltip=[alt.Tooltip("bolge:N", title="Bölge"),
                                                 alt.Tooltip("etiket:N", title="Puan fazlası")])
    bars = base.mark_bar(size=18, cornerRadiusEnd=4, color=analyze.ASIS)
    text = base.mark_text(align="left", dx=6, color=analyze.INK2, fontSize=13).encode(text="etiket:N")
    return (bars + text).properties(height=150)


# =========================================================================== sonuc ekrani
def download_buttons(folder, key):
    files = [("Video", "overlay.mp4", "video/mp4"), ("CSV", "rula_log.csv", "text/csv"),
             ("JSON", "summary.json", "application/json")]
    with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
        for label, name, mime in files:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                with open(path, "rb") as fh:
                    st.download_button(label, fh.read(), name, mime, key=f"{name}_{key}",
                                       icon=":material/download:", on_click="ignore")


def result_video(path):
    """Videoyu oranini bozmadan en fazla RESULT_VIDEO_H yuksekliginde, ortali gosterir."""
    cap = cv2.VideoCapture(path)
    w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    cap.release()
    with st.container(horizontal_alignment="center"):
        st.video(path, width=int(RESULT_VIDEO_H * w / h) if w and h else "stretch")


def show_metrics(s):
    r, b, bn = s["rula"], s["reba"], s["bottleneck"]
    has_data = bool(r["level_distribution_pct"])
    part = bn["overall"]

    def score_card(name, m, top):
        return (f"{name} ortalaması", fmt(m["mean"]), f"Yüksek riskte {fmt(m['pct_time_high_risk'], 1, '%')}",
                f"Ölçek 1–{top}, süre ağırlıklı ortalama. En yüksek puan: {m['max']}. "
                f"Yüksek risk: {name} ≥ {m['high_risk_threshold']} olan sürenin payı.")

    cards = [
        score_card("RULA", r, SCORE_TOP["rula"]),
        score_card("REBA", b, SCORE_TOP["reba"]),
        ("En çok zorlanan", PART_LABELS.get(part, part),
         f"Ortalama {fmt(bn['mean_excess'].get(part, 0.0), 2, '+')} puan",
         "Darboğaz: nötr duruşa göre en çok RULA puanı ekleyen vücut bölgesi."),
    ]
    *cols, wide = st.columns([1, 1, 1, 1.7], gap="small")
    for col, (label, value, note, tip) in zip(cols, cards):
        col.metric(label, value if has_data else "—", note if has_data else None, delta_color="off",
                   delta_arrow="off", help=tip, border=True, height="stretch")
    with wide.container(border=True, height="stretch", gap="xsmall"):
        st.markdown("Risk seviyelerinde geçen süre",
                    help="Her puan bir risk seviyesine karşılık gelir. Koyu renk, daha yüksek risk demektir.")
        if has_data:
            st.html(levels_html(s))
        else:
            st.caption("Değerlendirilebilen kare yok.")


def show_session(folder, key):
    with open(os.path.join(folder, "summary.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    head, actions = st.columns([1.4, 1], vertical_alignment="center")
    with head:
        st.header(os.path.basename(folder), anchor=False)
        info = [f"Süre {clock(round(s['duration_s']))}", f"{s['frames']} kare"]
        task = s["config"].get("task")
        if task:
            info += ["Tekrarlı iş" if task["repetitive"] else "Tekrarsız iş",
                     f"Yük {task['load']}", f"Kavrama: {task['coupling'].split(' (')[0].replace('İ', 'i').lower()}"]
        if s.get("interrupted") and s["source"] != "0":
            info.append("Yarıda durduruldu")
        st.caption(" · ".join(info).replace("<", "&lt;"))
    with actions:
        download_buttons(folder, key)

    show_metrics(s)
    if s["valid_ratio"] < 0.8:
        st.warning(f"Karelerin yalnızca %{100 * s['valid_ratio']:.0f} kadarı değerlendirilebildi. "
                   "Kişi kameraya yandan ve tam görünmeli.", icon=":material/warning:")

    left, right = st.columns([1.15, 1], gap="medium")
    vp = os.path.join(folder, "overlay.mp4")
    with left:
        if os.path.isfile(vp):
            result_video(vp)
        st.markdown("**Bölgelere göre zorlanma**",
                    help="Nötr duruşa göre eklenen ortalama puan. Yüksek değer, daha çok zorlanma demektir.")
        st.altair_chart(chart_bottleneck(s), width="stretch")
    with right:
        df = pd.read_csv(os.path.join(folder, "rula_log.csv"))
        for m in ("rula", "reba"):
            st.markdown(f"**{m.upper()} puanı**")
            st.altair_chart(chart_timeseries(df, s[m]["high_risk_threshold"], m), width="stretch")


def run_session(cap, is_cam, fps, source, folder, cfg, preview, status, total=0):
    """Ortak isleme dongusu. Durdur'a basilinca Streamlit betigi keser; finally ozeti yazar."""
    # Streamlit (fastReruns) Durdur'da yeni betigi eskisi bitmeden baslatir; yeni betik bu olayi
    # bekler (wait_previous_run), yoksa summary.json yazilmadan sonuc ekrani cizilmeye calisilir.
    done = st.session_state.run_done = threading.Event()
    try:
        _process(cap, is_cam, fps, source, folder, cfg, preview, status, total)
    finally:
        done.set()


def wait_previous_run():
    done = st.session_state.pop("run_done", None)
    if done is not None:
        done.wait(STOP_WAIT_S)


def _process(cap, is_cam, fps, source, folder, cfg, preview, status, total):
    sess = AnalysisSession(cfg, source, src_fps=fps, is_cam=is_cam, log_dir=folder,
                           save_video=True, method="rula", side="auto", complexity=1, show_keys=False)
    t0 = time.monotonic()
    prev_t = None
    calibrated = not is_cam
    interrupted = True
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = frame_time(cv2, cap, is_cam, sess.frames, fps, prev_t, t0)
            prev_t = t
            sess.step(frame, t)
            if not calibrated and t >= CALIB_S:
                calibrated = sess.calibrate(t)
            if sess.frames % PREVIEW_EVERY == 1:
                preview.image(to_rgb(frame), channels="RGB")
                if not is_cam:
                    ratio = min(sess.frames / total, 1.0) if total else 0.0
                    status.progress(ratio, text=f"Kare {sess.frames} / {total}" if total
                                    else f"Kare {sess.frames}")
                elif not calibrated:
                    status.info("Kalibrasyon: dik ve rahat dur, kameraya yandan görün.",
                                icon=":material/accessibility_new:")
                else:
                    status.success(f"Kayıt sürüyor: {clock(t)}", icon=":material/videocam:")
        interrupted = False
    finally:
        cap.release()
        sess.finish(interrupted)


def open_camera():
    """Kamera 0'i sirayla MSMF, DirectShow ve varsayilan arka uclarla dener."""
    err = None
    for backend in BACKENDS:
        try:
            return open_capture(cv2, "0", backend)
        except RuntimeError as e:
            err = e
    raise err


# =========================================================================== sayfalar
def save_upload(up):
    os.makedirs(UPLOADS, exist_ok=True)
    src = os.path.join(UPLOADS, os.path.basename(up.name))
    if not os.path.isfile(src) or os.path.getsize(src) != up.size:
        with open(src, "wb") as fh:
            fh.write(up.getbuffer())
    return src


def has_result(folder):
    return bool(folder) and os.path.isfile(os.path.join(folder, "summary.json"))


def run_area():
    """Analiz sirasinda ana alan: ustte durum, altinda buyuk onizleme."""
    status = st.empty()
    with st.container(horizontal_alignment="center"):
        preview = st.empty()
    return status, preview


def page_video(panel, running):
    with panel:
        up = st.file_uploader("Video dosyası", type=VIDEO_TYPES, disabled=running)
        cfg = task_form(running)
        run_button("video_run", running, ready=up is not None)
    src = save_upload(up) if up is not None else None

    if running and src:
        st.header("Video analiz ediliyor", anchor=False)
        try:
            cap, _, fps = open_capture(cv2, src)
        except RuntimeError as e:
            st.session_state.run_error = f"{e} iPhone .mov (HEVC) ise videoyu H.264 MP4'e dönüştür."
            st.rerun()
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        status, preview = run_area()
        folder = os.path.join(OUT, safe_name(os.path.splitext(os.path.basename(src))[0]))
        st.session_state.video_last = folder       # yarida kesilse de sonuc gosterilsin
        run_session(cap, False, fps, src, folder, cfg, preview, status, total)
        st.rerun()

    last = st.session_state.get("video_last")
    if has_result(last):
        show_session(last, "video")
    else:
        st.header("Video Analizi", anchor=False)
        empty_state("Video hazır" if src else "Henüz video seçilmedi",
                    "Görev bilgilerini kontrol et ve analizi başlat." if src else
                    "Sol panelden bir video yükle. Kişi kameraya yandan ve tam görünmeli.")


def page_live(panel, running):
    with panel:
        cfg = task_form(running)
        run_button("live_run", running)

    if running:
        st.header("Canlı Analiz", anchor=False)
        status, preview = run_area()
        status.info("Kamera açılıyor.", icon=":material/videocam:")
        try:
            cap, _, fps = open_camera()
        except RuntimeError as e:
            st.session_state.run_error = f"Kamera açılamadı: {e}"
            st.rerun()
        folder = os.path.join(OUT, time.strftime("canli_%Y%m%d_%H%M%S"))
        st.session_state.live_last = folder
        run_session(cap, True, fps, "0", folder, cfg, preview, status)
        st.rerun()

    last = st.session_state.get("live_last")
    if has_result(last):
        show_session(last, "live")
    else:
        st.header("Canlı Analiz", anchor=False)
        empty_state("Kamera hazır olduğunda başlat",
                    "Kamerayı yana koy, vücudun yandan tam görünsün. İlk 3 saniye dik ve rahat dur.")


def main():
    wait_previous_run()
    # Bayrak okunur okunmaz silinir: Durdur, sayfa yenileme veya hata sonrasi analiz kendiliginden
    # yeniden baslamaz. Analiz surerken Durdur disindaki kontroller kilitlidir.
    video_run = st.session_state.pop("video_run", False)
    live_run = st.session_state.pop("live_run", False)
    running = video_run or live_run
    panel = st.sidebar
    with panel:
        st.markdown("### ErgoVision")
        st.caption("RULA / REBA ergonomik risk analizi")
        page = st.segmented_control("Sayfa", PAGES, default=PAGES[0], required=True, key="page",
                                    label_visibility="collapsed", disabled=running, width="stretch")
    error = st.session_state.pop("run_error", None)
    if error:
        st.error(error, icon=":material/error:")
    if page == PAGES[1]:
        page_live(panel, live_run)
    else:
        page_video(panel, video_run)


main()
