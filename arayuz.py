"""ErgoVision arayuzu (Streamlit): Video Analizi ve Canli Analiz.

Calistirma:
    streamlit run arayuz.py

Puanlama mantigi app.py ile ayni siniftan (ergonomi.session.AnalysisSession) gelir.
Teknik ayarlar config.yaml'dan okunur; arayuzde yalnizca 4 gorev sorusu sorulur
(ergonomi.task). As-Is/To-Be karsilastirmasi: analyze.py, aci dogrulamasi: validate.py.
"""
import os
import re
import sys
import time

os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

import cv2  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import json  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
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
from ergonomi.task import COUPLINGS, LOADS, POSTURES, REPETITIVE, apply_task  # noqa: E402

OUT = os.environ.get("ERGO_OUT", os.path.join(ROOT, "out"))
UPLOADS = os.environ.get("ERGO_UPLOADS", os.path.join(ROOT, "data", "uploads"))
CONFIG_PATH = os.path.join(ROOT, "config.yaml")
VIDEO_TYPES = ["mp4", "mov", "avi", "mkv", "webm", "m4v"]
PAGES = ["Video Analizi", "Canlı Analiz"]
PREVIEW_EVERY = 3        # onizleme her 3 karede bir (isleme hizi icin)
CALIB_S = 3.0            # canli analizde ilk 3 sn notr boyun kalibrasyonu

st.set_page_config(page_title="ErgoVision", page_icon="🧍", layout="wide")


# =========================================================================== yardimcilar
def safe_name(text):
    text = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE).strip("_")
    return text[:60] or time.strftime("oturum_%Y%m%d_%H%M%S")


def to_rgb(frame, width=720):
    h, w = frame.shape[:2]
    if w > width:
        frame = cv2.resize(frame, (width, int(h * width / w)))
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def fmt(v, nd=2, suffix=""):
    return "—" if v is None else f"{v:.{nd}f}{suffix}"


def task_form(prefix):
    """4 gorev sorusu -> bu analizde kullanilacak yapilandirma."""
    st.markdown("**Görev bilgileri** (görüntüden ölçülemez)")
    c = st.columns(4)
    posture = c[0].selectbox("Duruş", list(POSTURES), key=f"{prefix}_posture")
    rep = c[1].selectbox("İş tekrarlı mı?", list(REPETITIVE), format_func=REPETITIVE.get,
                         key=f"{prefix}_rep")
    load = c[2].selectbox("Taşınan yük", list(LOADS), key=f"{prefix}_load")
    coup = c[3].selectbox("Kavrama", list(COUPLINGS), key=f"{prefix}_coup")
    return apply_task(load_config(CONFIG_PATH), rep, load, coup, posture)


# =========================================================================== grafikler
def fig_timeseries(df, thr, method):
    analyze.style()
    name, top = method.upper(), (7 if method == "rula" else 15)
    fig, ax = plt.subplots(figsize=(9, 3.0))
    ax.axhspan(thr - 0.5, top + 0.6, color=analyze.BAND, zorder=0)
    ax.text(0.005, top + 0.35, f"Yüksek risk bölgesi ({name} ≥ {thr})", transform=ax.get_yaxis_transform(),
            color=analyze.INK2, fontsize=9, va="top")
    ax.step(df["t_s"], df[method].where(df["valid"] == 1), where="post", color=analyze.ASIS, lw=2)
    ax.set_ylim(0.5, top + 0.6)
    ax.set_yticks(range(1, top + 1, 1 if method == "rula" else 2))
    ax.grid(axis="y", color=analyze.GRID, lw=0.8)
    ax.set_xlabel("Süre (s)")
    ax.set_ylabel(name)
    ax.set_title(f"{name} puanı zaman içinde")
    return fig


def fig_bottleneck(summary):
    analyze.style()
    me = summary["bottleneck"]["mean_excess"]
    parts = sorted(BOTTLENECK_PARTS, key=lambda p: me.get(p, 0.0))
    fig, ax = plt.subplots(figsize=(9, 2.6))
    for i, p in enumerate(parts):
        v = me.get(p, 0.0)
        ax.barh(i, v, height=0.55, color=analyze.ASIS, edgecolor="white", lw=2)
        ax.text(v + 0.02, i, f"{v:.2f}", va="center", fontsize=9, color=analyze.INK2)
    ax.set_yticks(range(len(parts)), [PART_LABELS[p] for p in parts])
    ax.tick_params(axis="y", length=0, labelcolor=analyze.INK)
    ax.grid(axis="x", color=analyze.GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Ortalama puan fazlası (nötr duruşa göre)")
    ax.set_title("Vücut bölgesi bazında zorlanma")
    return fig


def show_plot(fig):
    st.pyplot(fig)
    plt.close(fig)


# =========================================================================== sonuc ekrani
def show_session(folder, key):
    with open(os.path.join(folder, "summary.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    r, b = s["rula"], s["reba"]
    bn = s["bottleneck"]["overall"]
    c = st.columns(4)
    c[0].metric("Ortalama RULA", fmt(r["mean"]), help=f"En yüksek {r['max']} (ölçek 1–7)")
    c[1].metric("Ortalama REBA", fmt(b["mean"]), help=f"En yüksek {b['max']} (ölçek 1–15)")
    c[2].metric(f"Yüksek risk süresi (RULA ≥ {r['high_risk_threshold']})",
                fmt(r["pct_time_high_risk"], 1, " %"),
                help=f"REBA ≥ {b['high_risk_threshold']}: {fmt(b['pct_time_high_risk'], 1, ' %')}")
    c[3].metric("Darboğaz", PART_LABELS.get(bn, bn))
    if s["valid_ratio"] < 0.8:
        st.warning(f"Karelerin yalnızca %{100 * s['valid_ratio']:.0f}'i değerlendirilebildi. "
                   "Kişi kameraya yandan ve tam görünmeli.")

    left, right = st.columns([1.1, 1])
    vp = os.path.join(folder, "overlay.mp4")
    with left:
        if os.path.isfile(vp):
            st.video(vp)
        show_plot(fig_bottleneck(s))
    with right:
        df = pd.read_csv(os.path.join(folder, "rula_log.csv"))
        for tab, m in zip(st.tabs(["RULA", "REBA"]), ["rula", "reba"]):
            with tab:
                show_plot(fig_timeseries(df, s[m]["high_risk_threshold"], m))

    d = st.columns([1, 1, 1, 3])
    if os.path.isfile(vp):
        with open(vp, "rb") as fh:
            d[0].download_button("Video", fh.read(), "overlay.mp4", "video/mp4", key=f"mp4_{key}")
    with open(os.path.join(folder, "rula_log.csv"), "rb") as fh:
        d[1].download_button("CSV", fh.read(), "rula_log.csv", "text/csv", key=f"csv_{key}")
    with open(os.path.join(folder, "summary.json"), "rb") as fh:
        d[2].download_button("JSON", fh.read(), "summary.json", "application/json", key=f"json_{key}")


def run_session(cap, is_cam, fps, source, folder, cfg, preview, progress=None, total=0):
    """Ortak isleme dongusu. Bir dugmeye basilinca Streamlit betigi keser; finally ozeti yazar."""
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
            if progress is not None and total:
                progress.progress(min(sess.frames / total, 1.0), text=f"Kare {sess.frames} / {total}")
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
def page_video():
    st.header("Video Analizi")
    up = st.file_uploader("Video dosyası", type=VIDEO_TYPES)
    cfg = task_form("vid")
    src = None
    if up is not None:
        os.makedirs(UPLOADS, exist_ok=True)
        src = os.path.join(UPLOADS, os.path.basename(up.name))
        if not os.path.isfile(src) or os.path.getsize(src) != up.size:
            with open(src, "wb") as fh:
                fh.write(up.getbuffer())

    if st.button("Analizi başlat", type="primary", disabled=src is None):
        try:
            cap, _, fps = open_capture(cv2, src)
        except RuntimeError as e:
            st.error(f"{e} iPhone .mov (HEVC) ise videoyu H.264 MP4'e dönüştür.")
            return
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        progress = st.progress(0.0, text="Başlıyor")
        preview = st.empty()
        folder = os.path.join(OUT, safe_name(os.path.splitext(os.path.basename(src))[0]))
        st.session_state.video_last = folder       # yarida kesilse de sonuc gosterilsin
        run_session(cap, False, fps, src, folder, cfg, preview, progress, total)
        progress.empty()
        preview.empty()

    last = st.session_state.get("video_last")
    if last and os.path.isfile(os.path.join(last, "summary.json")):
        st.subheader(os.path.basename(last))
        show_session(last, "video")


def page_live():
    st.header("Canlı Analiz")
    st.caption("Kamerayı yana koy, vücudun yandan tam görünsün. İlk 3 saniye dik ve rahat dur.")
    cfg = task_form("live")
    running = st.session_state.get("live_running", False)
    b = st.columns([1, 1, 6])
    if b[0].button("Başlat", type="primary", disabled=running):
        st.session_state.live_running = True
        st.rerun()
    if b[1].button("Durdur", disabled=not running):
        st.session_state.live_running = False
        st.rerun()

    if running:
        try:
            cap, _, fps = open_camera()
        except RuntimeError as e:
            st.session_state.live_running = False
            st.error(f"Kamera açılamadı: {e}")
            return
        preview = st.empty()
        folder = os.path.join(OUT, time.strftime("canli_%Y%m%d_%H%M%S"))
        st.session_state.live_last = folder
        run_session(cap, True, fps, "0", folder, cfg, preview)
        st.session_state.live_running = False
        st.rerun()

    last = st.session_state.get("live_last")
    if last and os.path.isfile(os.path.join(last, "summary.json")):
        st.subheader("Son canlı oturum")
        show_session(last, "live")


def main():
    with st.sidebar:
        st.caption("RULA / REBA ergonomik risk analizi")
        page = st.radio("Sayfa", PAGES, key="page", label_visibility="collapsed")
    {"Video Analizi": page_video, "Canlı Analiz": page_live}[page]()


main()
