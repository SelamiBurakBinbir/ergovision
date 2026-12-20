"""ErgoVision arayuzu (Streamlit).

Calistirma:
    streamlit run arayuz.py

Sayfalar: Video Analizi, Canli Analiz, Oturumlar, Karsilastirma, Dogrulama, Ayarlar.
Puanlama mantigi app.py ile ayni siniftan (ergonomi.session.AnalysisSession) gelir.
Ayarlar sayfasi config.yaml dosyasini DEGISTIRMEZ; degisiklikler bu tarayici oturumunda
kullanilir ve her analizin summary.json dosyasina yazilir.
"""
import copy
import glob
import json
import os
import re
import subprocess
import sys
import time

os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

import cv2  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import analyze  # noqa: E402
from ergonomi.compare import PART_LABELS  # noqa: E402
from ergonomi.config import DEFAULTS, load_config, validate  # noqa: E402
from ergonomi.rula import BOTTLENECK_PARTS  # noqa: E402
from ergonomi.session import BACKENDS, AnalysisSession, frame_time, open_capture  # noqa: E402

OUT = os.environ.get("ERGO_OUT", os.path.join(ROOT, "out"))
UPLOADS = os.environ.get("ERGO_UPLOADS", os.path.join(ROOT, "data", "uploads"))
CONFIG_PATH = os.path.join(ROOT, "config.yaml")
VIDEO_TYPES = ["mp4", "mov", "avi", "mkv", "webm", "m4v"]
PAGES = ["Video Analizi", "Canlı Analiz", "Oturumlar", "Karşılaştırma", "Doğrulama", "Ayarlar"]
RULA_LEVELS = {1: "Kabul edilebilir", 2: "İncelenmeli", 3: "Yakında değişim", 4: "Hemen değişim"}
REBA_LEVELS = {1: "İhmal edilebilir", 2: "Düşük", 3: "Orta", 4: "Yüksek", 5: "Çok yüksek"}

st.set_page_config(page_title="ErgoVision", page_icon="🧍", layout="wide")


# =========================================================================== yardimcilar
def cfg():
    if "cfg" not in st.session_state:
        st.session_state.cfg = load_config(CONFIG_PATH)
    return st.session_state.cfg


def safe_name(text):
    text = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE).strip("_")
    return text[:60] or time.strftime("oturum_%Y%m%d_%H%M%S")


def list_sessions():
    """out/ altindaki kayitli oturumlar (summary.json + rula_log.csv), yeniden eskiye."""
    found = []
    for sp in glob.glob(os.path.join(OUT, "*", "summary.json")):
        folder = os.path.dirname(sp)
        if not os.path.isfile(os.path.join(folder, "rula_log.csv")):
            continue
        try:
            with open(sp, encoding="utf-8") as fh:
                s = json.load(fh)
        except (OSError, ValueError):
            continue
        found.append((os.path.getmtime(sp), os.path.basename(folder), folder, s))
    found.sort(reverse=True)
    return [(name, folder, s) for _, name, folder, s in found]


def load_summary(folder):
    with open(os.path.join(folder, "summary.json"), encoding="utf-8") as fh:
        return json.load(fh)


def to_rgb(frame, width=720):
    h, w = frame.shape[:2]
    if w > width:
        frame = cv2.resize(frame, (width, int(h * width / w)))
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def fmt(v, nd=2, suffix=""):
    return "—" if v is None else f"{v:.{nd}f}{suffix}"


def ai_note():
    st.caption("Not: Yapay zekâ ile üretilmiş videolar yalnızca sistemin çalıştığını göstermek "
               "içindir. Deney sonucu olarak raporlanmaz.")


# =========================================================================== grafikler
def fig_session_timeseries(df, thr_rula):
    analyze.style()
    fig, ax = plt.subplots(figsize=(9, 3.0))
    ax.axhspan(thr_rula - 0.5, 7.6, color=analyze.BAND, zorder=0)
    ax.text(0.005, 7.35, f"Yüksek risk bölgesi (RULA ≥ {thr_rula})", transform=ax.get_yaxis_transform(),
            color=analyze.INK2, fontsize=9, va="top")
    y = df["rula"].where(df["valid"] == 1)
    ax.step(df["t_s"], y, where="post", color=analyze.ASIS, lw=2)
    ax.set_ylim(0.5, 7.6)
    ax.set_yticks(range(1, 8))
    ax.grid(axis="y", color=analyze.GRID, lw=0.8)
    ax.set_xlabel("Süre (s)")
    ax.set_ylabel("RULA")
    ax.set_title("RULA puanı zaman içinde (boşluk = geçersiz kare)")
    return fig


def fig_session_bottleneck(summary):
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
    ax.set_xlabel("Ortalama puan fazlası (nötr duruşa göre, zaman ağırlıklı)")
    ax.set_title("Vücut bölgesi bazında zorlanma (bilek hariç)")
    return fig


# =========================================================================== oturum gorunumu
def show_session(folder, key):
    """Kayitli bir oturumun ozeti, videosu, grafikleri ve indirmeleri."""
    s = load_summary(folder)
    r, b = s["rula"], s["reba"]
    bn = s["bottleneck"]["overall"]
    c = st.columns(6)
    c[0].metric("Ortalama RULA", fmt(r["mean"]), help=f"en yüksek {r['max']}, P90 {r['p90']}")
    c[1].metric(f"Yüksek risk (RULA ≥ {r['high_risk_threshold']})", fmt(r["pct_time_high_risk"], 1, " %"))
    c[2].metric("Ortalama REBA", fmt(b["mean"]), help=f"en yüksek {b['max']}, P90 {b['p90']}")
    c[3].metric(f"Yüksek risk (REBA ≥ {b['high_risk_threshold']})", fmt(b["pct_time_high_risk"], 1, " %"))
    c[4].metric("Genel darboğaz", PART_LABELS.get(bn, bn))
    c[5].metric("Geçerli kare", f"%{100 * s['valid_ratio']:.0f}",
                help=f"{s['valid_frames']} / {s['frames']} kare, {s['valid_time_s']:.1f} / {s['duration_s']:.1f} s")

    notes = []
    if s.get("interrupted") and not str(s.get("source", "")).isdigit():
        notes.append("Analiz yarıda durduruldu; özet o ana kadarki karelerden hesaplandı.")
    if s["valid_ratio"] < 0.8:
        notes.append("Geçerli kare oranı %80'in altında: kamera açısı veya görünürlük kontrol edilmeli.")
    if s["config"]["inputs"].get("muscle_use", 0) == 0 and r["max"] <= 4:
        notes.append("Kas kullanımı girdisi 0. Görev tekrarlıysa (dakikada ≥ 4) Ayarlar'dan 1 yap; "
                     "RULA ≥ 5 genelde bu girdiyle oluşur.")
    for n in notes:
        st.info(n)

    left, right = st.columns([1.1, 1])
    with left:
        vp = os.path.join(folder, "overlay.mp4")
        if os.path.isfile(vp):
            st.video(vp)
            if s.get("video_codec") == "mp4v":
                st.warning("Video mp4v ile kaydedildi; tarayıcı oynatamayabilir. İndirip oynatıcıda aç.")
        else:
            st.caption("Bu oturumda işaretli video kaydedilmedi.")
        rows = [{"Seviye": f"{k}: {RULA_LEVELS.get(int(k), '')}", "Süre %": v}
                for k, v in r["level_distribution_pct"].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with right:
        df = pd.read_csv(os.path.join(folder, "rula_log.csv"))
        fig = fig_session_timeseries(df, r["high_risk_threshold"])
        st.pyplot(fig)
        plt.close(fig)
        fig = fig_session_bottleneck(s)
        st.pyplot(fig)
        plt.close(fig)

    d = st.columns(3)
    with open(os.path.join(folder, "rula_log.csv"), "rb") as fh:
        d[0].download_button("CSV (kare bazında)", fh.read(), "rula_log.csv", "text/csv", key=f"csv_{key}")
    with open(os.path.join(folder, "summary.json"), "rb") as fh:
        d[1].download_button("JSON (özet)", fh.read(), "summary.json", "application/json", key=f"json_{key}")
    if os.path.isfile(vp):
        with open(vp, "rb") as fh:
            d[2].download_button("İşaretli video (MP4)", fh.read(), "overlay.mp4", "video/mp4",
                                 key=f"mp4_{key}")
    with st.expander("Kullanılan ayarlar ve ham özet"):
        st.json(s)


def run_session(cap, is_cam, fps, source, log_dir, save_video, opts, preview, progress=None,
                total=0, auto_calib_s=None, stop_after_s=None):
    """Ortak isleme dongusu. Bir dugmeye basilinca Streamlit betigi keser; finally ozeti yazar."""
    run_cfg = copy.deepcopy(cfg())
    sess = AnalysisSession(run_cfg, source, src_fps=fps, is_cam=is_cam, log_dir=log_dir,
                           save_video=save_video, method=opts["method"], side=opts["side"],
                           complexity=opts["complexity"])
    every = max(1, int(opts.get("preview_every", 2)))
    t0 = time.monotonic()
    prev_t = None
    calibrated = False
    interrupted = True
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = frame_time(cv2, cap, is_cam, sess.frames, fps, prev_t, t0)
            prev_t = t
            sess.step(frame, t)
            if auto_calib_s and not calibrated and t >= auto_calib_s:
                calibrated = sess.calibrate(t) or calibrated
            if sess.frames % every == 1 or every == 1:
                preview.image(to_rgb(frame), channels="RGB")
            if progress is not None and total:
                progress.progress(min(sess.frames / total, 1.0), text=f"Kare {sess.frames} / {total}")
            if stop_after_s and t >= stop_after_s:
                break
        interrupted = False
    finally:
        cap.release()
        sess.finish(interrupted)
    return sess


def run_options(prefix, allow_save=True):
    c = st.columns(4)
    opts = {
        "method": c[0].selectbox("Ekranda ana puan", ["rula", "reba"], key=f"{prefix}_method",
                                 format_func=str.upper),
        "side": c[1].selectbox("Analiz edilen taraf", ["auto", "left", "right"], key=f"{prefix}_side",
                               format_func={"auto": "Otomatik", "left": "Sol", "right": "Sağ"}.get),
        "complexity": c[2].selectbox("Model", [1, 0, 2], key=f"{prefix}_cx",
                                     format_func={0: "Hızlı (0)", 1: "Dengeli (1)", 2: "Doğru (2)"}.get),
        "preview_every": c[3].number_input("Önizleme her N karede", 1, 30, 3, key=f"{prefix}_prev",
                                           help="Büyük değer = daha hızlı işleme"),
    }
    opts["save_video"] = st.checkbox("İşaretli videoyu kaydet", value=True, key=f"{prefix}_save") \
        if allow_save else False
    return opts


def name_input(prefix, default):
    # anahtar varsayilana bagli: yeni video secilince ad da yenilenir
    name = safe_name(st.text_input("Oturum adı (out/ altındaki klasör)", value=default,
                                   key=f"{prefix}_name_{default}"))
    if os.path.isfile(os.path.join(OUT, name, "summary.json")):
        st.warning(f"`{name}` adlı bir oturum zaten var; analiz başlarsa üzerine yazılır.")
    return name


# =========================================================================== sayfalar
def page_video():
    st.header("Video Analizi")
    st.write("Bir video yükle veya bilgisayardaki yolunu yaz. Kişi kameraya yandan görünmeli.")
    ai_note()
    up = st.file_uploader("Video dosyası", type=VIDEO_TYPES)
    path = st.text_input("veya video yolu", placeholder=r"C:\Users\...\video.mp4").strip().strip('"')
    src = None
    if up is not None:
        os.makedirs(UPLOADS, exist_ok=True)
        src = os.path.join(UPLOADS, os.path.basename(up.name))
        if not os.path.isfile(src) or os.path.getsize(src) != up.size:
            with open(src, "wb") as fh:
                fh.write(up.getbuffer())
    elif path:
        src = path
    if src and not os.path.isfile(src):
        st.error(f"Dosya bulunamadı: {src}")
        src = None

    default = safe_name(os.path.splitext(os.path.basename(src))[0]) if src else ""
    name = name_input("vid", default)
    opts = run_options("vid")
    start = st.button("Analizi başlat", type="primary", disabled=not src)

    if start and src:
        try:
            cap, is_cam, fps = open_capture(cv2, src)
        except RuntimeError as e:
            st.error(str(e) + " iPhone .mov (HEVC) ise videoyu H.264 MP4'e dönüştür.")
            return
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        st.caption("İşleniyor... Durdurmak için sayfadaki herhangi bir düğmeye bas; o ana kadarki "
                   "sonuç kaydedilir.")
        progress = st.progress(0.0, text="Başlıyor")
        preview = st.empty()
        folder = os.path.join(OUT, name)
        st.session_state.video_last = folder      # yarida durdurulsa da sonuc gosterilsin
        run_session(cap, False, fps, src, folder, opts["save_video"], opts, preview, progress, total)
        progress.empty()
        preview.empty()
        st.success(f"Analiz tamamlandı: `{folder}`")

    last = st.session_state.get("video_last")
    if last and os.path.isfile(os.path.join(last, "summary.json")):
        st.subheader(f"Sonuç: {os.path.basename(last)}")
        show_session(last, "video")


def page_live():
    st.header("Canlı Analiz")
    st.write("Bilgisayar kamerasıyla canlı analiz. Kamerayı vücuduna dik, yandan bakacak şekilde yerleştir.")
    c = st.columns(3)
    cam = c[0].number_input("Kamera numarası", 0, 9, 0, key="live_cam")
    backend = c[1].selectbox("Arka uç", BACKENDS, key="live_backend",
                             help="Kamera açılmazsa dshow veya any dene")
    limit = c[2].number_input("En uzun süre (s, 0 = sınırsız)", 0, 3600, 0, key="live_limit")
    calib = st.checkbox("Başta 3 saniye nötr dur ve boyun kalibrasyonu yap", value=True, key="live_calib")
    log = st.checkbox("Oturumu kaydet (CSV + JSON)", value=True, key="live_log")
    name = name_input("live", st.session_state.setdefault("live_default", time.strftime("canli_%Y%m%d_%H%M%S"))) if log else None
    opts = run_options("live", allow_save=log)

    running = st.session_state.get("live_running", False)
    b = st.columns(2)
    if b[0].button("Başlat", type="primary", disabled=running):
        st.session_state.live_running = True
        st.rerun()
    if b[1].button("Durdur", disabled=not running):
        st.session_state.live_running = False
        st.session_state.pop("live_default", None)
        st.rerun()

    if running:
        st.info("Kamera açılıyor. İlk kare birkaç saniye sürebilir.")
        try:
            cap, is_cam, fps = open_capture(cv2, str(cam), backend)
        except RuntimeError as e:
            st.session_state.live_running = False
            st.error(str(e) + " Arka ucu değiştirip yeniden dene.")
            return
        if calib:
            st.caption("İlk 3 saniye: dik ve rahat dur (boyun nötr ofseti ölçülüyor).")
        preview = st.empty()
        folder = os.path.join(OUT, name) if log else None
        st.session_state.live_last = folder
        run_session(cap, True, fps, str(cam), folder, opts["save_video"], opts, preview,
                    auto_calib_s=3.0 if calib else None, stop_after_s=limit or None)
        st.session_state.live_running = False
        st.session_state.pop("live_default", None)
        st.rerun()

    last = st.session_state.get("live_last")
    if last and os.path.isfile(os.path.join(last, "summary.json")):
        st.subheader(f"Son canlı oturum: {os.path.basename(last)}")
        show_session(last, "live")


def page_sessions():
    st.header("Oturumlar")
    sessions = list_sessions()
    if not sessions:
        st.info(f"Kayıtlı oturum yok ({OUT}). Video Analizi sayfasından bir video işle.")
        return
    rows = []
    for name, _, s in sessions:
        rows.append({
            "Oturum": name,
            "Kaynak": os.path.basename(str(s.get("source", ""))),
            "Süre (s)": s["duration_s"],
            "Geçerli %": round(100 * s["valid_ratio"]),
            "Ort. RULA": s["rula"]["mean"],
            "RULA yüksek risk %": s["rula"]["pct_time_high_risk"],
            "Ort. REBA": s["reba"]["mean"],
            "Darboğaz": PART_LABELS.get(s["bottleneck"]["overall"], s["bottleneck"]["overall"]),
            "Kas kullanımı": s["config"]["inputs"].get("muscle_use"),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    names = [n for n, _, _ in sessions]
    pick = st.selectbox("Ayrıntı için oturum seç", names, key="sess_pick")
    folder = dict((n, f) for n, f, _ in sessions)[pick]
    show_session(folder, "sess")


def render_report(md_path):
    """rapor.md'yi gosterir; resim satirlarini st.image ile cizer."""
    base = os.path.dirname(md_path)
    with open(md_path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    buf = []
    for line in lines:
        m = re.match(r"!\[(.*?)\]\((.*?)\)", line.strip())
        if m:
            if buf:
                st.markdown("\n".join(buf))
                buf = []
            img = os.path.join(base, m.group(2))
            if os.path.isfile(img):
                st.image(img, caption=m.group(1))
        else:
            buf.append(line)
    if buf:
        st.markdown("\n".join(buf))


def page_compare():
    st.header("As-Is / To-Be Karşılaştırma")
    st.write("Hatalı düzenin (As-Is) ve iyileştirilmiş düzenin (To-Be) oturumlarını seç. "
             "İstatistik birimi denemedir; her düzende 3 deneme önerilir.")
    ai_note()
    sessions = list_sessions()
    names = [n for n, _, _ in sessions]
    if len(names) < 2:
        st.info("Karşılaştırma için en az iki kayıtlı oturum gerekli.")
        return
    folders = dict((n, f) for n, f, _ in sessions)
    c = st.columns(2)
    asis = c[0].multiselect("As-Is oturumları", names, key="cmp_asis")
    tobe = c[1].multiselect("To-Be oturumları", [n for n in names if n not in asis], key="cmp_tobe")
    rname = safe_name(st.text_input("Rapor klasörü adı", value="rapor", key="cmp_name"))
    if st.button("Raporu oluştur", type="primary", disabled=not (asis and tobe)):
        out = os.path.join(OUT, "_raporlar", rname)
        with st.spinner("Rapor ve grafikler hazırlanıyor..."):
            try:
                res, path = analyze.build_report([folders[n] for n in asis], [folders[n] for n in tobe], out)
            except (FileNotFoundError, KeyError, ValueError) as e:
                st.error(f"Rapor oluşturulamadı: {e}")
                return
        st.session_state.cmp_last = path

    path = st.session_state.get("cmp_last")
    if path and os.path.isfile(path):
        out = os.path.dirname(path)
        with open(os.path.join(out, "comparison.json"), encoding="utf-8") as fh:
            res = json.load(fh)
        rows = {r["key"]: r for r in res["metrics"]}
        ra, rp, rb = rows["rula_mean"], rows["rula_pct_high"], rows["reba_mean"]
        k = st.columns(4)
        k[0].metric("Ortalama RULA (To-Be)", fmt(ra["tobe_mean"]),
                    delta=fmt(ra["diff"]) if ra["diff"] is not None else None, delta_color="inverse",
                    help=f"As-Is: {fmt(ra['asis_mean'])}")
        k[1].metric("RULA yüksek risk süresi (To-Be)", fmt(rp["tobe_mean"], 1, " %"),
                    delta=fmt(rp["diff"], 1, " puan") if rp["diff"] is not None else None,
                    delta_color="inverse", help=f"As-Is: {fmt(rp['asis_mean'], 1, ' %')}")
        k[2].metric("Ortalama REBA (To-Be)", fmt(rb["tobe_mean"]),
                    delta=fmt(rb["diff"]) if rb["diff"] is not None else None, delta_color="inverse",
                    help=f"As-Is: {fmt(rb['asis_mean'])}")
        bn = res["bottleneck"]
        k[3].metric("Darboğaz (As-Is → To-Be)",
                    f"{PART_LABELS.get(bn['asis'], bn['asis'])} → {PART_LABELS.get(bn['tobe'], bn['tobe'])}")
        d = st.columns(2)
        with open(path, "rb") as fh:
            d[0].download_button("Raporu indir (Markdown)", fh.read(), "rapor.md", "text/markdown")
        with open(os.path.join(out, "comparison.json"), "rb") as fh:
            d[1].download_button("Karşılaştırma verisi (JSON)", fh.read(), "comparison.json", "application/json")
        st.caption(f"Klasör: `{out}`")
        st.divider()
        render_report(path)


def page_validation():
    st.header("Açı Doğrulama")
    st.write("Seçilen karelerde eklemleri elle işaretleyip sistemin açılarıyla karşılaştırır "
             "(hedef: MAE ≤ 10°, RULA ±1 içinde ≥ %80).")
    st.warning("Doğrulama yapay zekâ videosuyla değil, gerçek kayıtla yapılmalı.")
    sessions = list_sessions()
    if not sessions:
        st.info("Kayıtlı oturum yok.")
        return
    names = [n for n, _, _ in sessions]
    pick = st.selectbox("Oturum", names, key="val_pick")
    folder, s = [(f, s) for n, f, s in sessions if n == pick][0]
    src = str(s.get("source", ""))
    video = st.text_input("İşlenmemiş video (boş = overlay.mp4)",
                          value=src if os.path.isfile(src) else "", key=f"val_video_{pick}").strip().strip('"')
    n = st.number_input("Ölçülecek kare sayısı", 5, 100, 20, key="val_n")
    st.markdown("**Ölçüm** ayrı bir pencerede açılır (masaüstünde, tarayıcının arkasında kalabilir). "
                "Her karede sırayla **kulak, omuz, kalça, dirsek, el bileği**'ne tıkla. "
                "Enter = kaydet, r = yeniden, s = atla, q = çık.")
    c = st.columns(2)
    if c[0].button("Ölçüm penceresini aç", type="primary"):
        cmd = [sys.executable, os.path.join(ROOT, "validate.py"), "measure", "--session", folder, "--n", str(n)]
        if video:
            cmd += ["--video", video]
        subprocess.Popen(cmd, cwd=ROOT)
        st.success("Ölçüm penceresi açıldı. Bitince 'Raporu oluştur'a bas.")
    vcsv = os.path.join(folder, "validation", "validation.csv")
    if c[1].button("Raporu oluştur", disabled=not os.path.isfile(vcsv)):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "validate.py"), "report", "--session", folder],
                           cwd=ROOT, capture_output=True, text=True)
        if p.returncode != 0:
            st.error(p.stderr or p.stdout)
        else:
            st.code(p.stdout)
    if os.path.isfile(vcsv):
        st.caption(f"Ölçülen kare: {len(pd.read_csv(vcsv))}")
    rp = os.path.join(folder, "validation", "dogrulama_raporu.md")
    if os.path.isfile(rp):
        st.divider()
        with open(rp, encoding="utf-8") as fh:
            st.markdown(fh.read())


SEL = {  # (etiket, secenekler {deger: aciklama}, yardim)
    "legs": ("Bacaklar", {1: "Destekli, dengeli", 2: "Desteksiz / dengesiz"}, None),
    "shoulder_raised": ("Omuz kaldırılmış", {0: "Hayır", 1: "Evet"}, None),
    "arm_abducted": ("Kol yana açılmış (abdüksiyon)", {0: "Hayır", 1: "Evet"}, "2B kameradan ölçülemez"),
    "arm_supported": ("Kol destekli / yaslanıyor", {0: "Hayır", 1: "Evet (-1)"}, None),
    "wrist_deviation": ("Bilek yana sapmış", {0: "Hayır", 1: "Evet"}, None),
    "neck_twist_side": ("Boyun dönük / yana eğik", {0: "Hayır", 1: "Evet"}, None),
    "trunk_twist_side": ("Gövde dönük / yana eğik", {0: "Hayır", 1: "Evet"}, None),
    "muscle_use": ("Kas kullanımı (RULA)", {0: "Yok", 1: "Statik > 1 dk veya dakikada ≥ 4 tekrar"},
                   "Tekrarlı montaj görevlerinde 1"),
    "load_force": ("Yük / kuvvet (RULA)", {0: "< 2 kg, aralıklı", 1: "2-10 kg, aralıklı",
                                           2: "2-10 kg statik/tekrarlı", 3: "> 10 kg veya darbeli"}, None),
    "wrist_twist": ("Bilek burulması (RULA)", {1: "Orta aralıkta", 2: "Uç noktaya yakın"}, None),
    "arm_across": ("Kol orta hattı geçiyor (RULA)", {0: "Hayır", 1: "Evet"}, None),
    "reba_load": ("Yük (REBA)", {0: "< 5 kg", 1: "5-10 kg", 2: "> 10 kg", 3: "> 10 kg + ani kuvvet"}, None),
    "reba_coupling": ("Kavrama (REBA)", {0: "İyi", 1: "Orta", 2: "Zayıf", 3: "Kabul edilemez"}, None),
    "reba_knee_adj": ("Diz fleksiyonu (REBA)", {0: "< 30°", 1: "30-60°", 2: "> 60°"}, None),
    "reba_activity": ("Aktivite (REBA)", {0: "Yok", 1: "1 etken", 2: "2 etken", 3: "3 etken"},
                      "Statik > 1 dk / küçük aralıkta tekrar / hızlı büyük değişim"),
}


def page_settings():
    st.header("Ayarlar")
    st.write("Değişiklikler bu tarayıcı oturumunda sonraki analizlere uygulanır ve her oturumun "
             "`summary.json` dosyasına yazılır. `config.yaml` dosyası değişmez.")
    st.warning("As-Is ve To-Be oturumlarında görüntüden ölçülemeyen girdiler AYNI olmalı.")
    c0 = cfg()
    a, inp = c0["analysis"], c0["inputs"]
    with st.form("settings"):
        st.subheader("Analiz")
        c = st.columns(3)
        new_a = {
            "vis_min": c[0].slider("Eklem görünürlük eşiği", 0.1, 0.95, float(a["vis_min"]), 0.05),
            "window": c[1].slider("Kayan ortalama penceresi (kare)", 1, 31, int(a["window"]), 2),
            "neck_offset_deg": c[2].number_input("Nötr boyun ofseti (°)", -30.0, 45.0,
                                                 float(a["neck_offset_deg"]), 0.5),
            "high_risk_rula": c[0].selectbox("Yüksek risk eşiği RULA ≥", [3, 4, 5, 6, 7],
                                             index=[3, 4, 5, 6, 7].index(int(a["high_risk_rula"]))),
            "high_risk_reba": c[1].selectbox("Yüksek risk eşiği REBA ≥", [4, 8, 11],
                                             index=[4, 8, 11].index(int(a["high_risk_reba"]))
                                             if int(a["high_risk_reba"]) in (4, 8, 11) else 1),
            "max_dt_s": c[2].number_input("Tek kareye en fazla süre (s)", 0.05, 5.0, float(a["max_dt_s"]), 0.05),
            "arm_mode": c[0].selectbox("Kol", ["both", "near"], index=["both", "near"].index(a["arm_mode"]),
                                       format_func={"both": "İki kol (kötüsü)", "near": "Yalnız yakın kol"}.get),
            "far_arm_vis_min": c[1].slider("Uzak kol görünürlük eşiği", 0.3, 0.95,
                                           float(a["far_arm_vis_min"]), 0.05),
            "wrist_mode": c[2].selectbox("Bilek", ["fixed", "measured"],
                                         index=["fixed", "measured"].index(a["wrist_mode"]),
                                         format_func={"fixed": "Sabit değer", "measured": "Ölçülen (yaklaşık)"}.get),
            "wrist_fixed_deg": c[0].number_input("Sabit bilek açısı (°)", 0.0, 60.0, float(a["wrist_fixed_deg"]), 1.0,
                                                 help="0 = düz, 10 = hafif bükük, 20 = belirgin bükük"),
        }
        st.subheader("Görüntüden ölçülemeyen girdiler")
        c = st.columns(3)
        new_i = {}
        for i, (k, (label, choices, hlp)) in enumerate(SEL.items()):
            vals = list(choices)
            cur = inp.get(k, DEFAULTS["inputs"][k])
            new_i[k] = c[i % 3].selectbox(label, vals, index=vals.index(cur) if cur in vals else 0,
                                          format_func=lambda v, ch=choices: f"{v} · {ch[v]}", help=hlp, key=f"set_{k}")
        saved = st.form_submit_button("Uygula", type="primary")
    if saved:
        trial = copy.deepcopy(c0)
        trial["analysis"].update(new_a)
        trial["inputs"].update(new_i)
        try:
            validate(trial)
        except SystemExit as e:
            st.error(str(e))
        else:
            st.session_state.cfg = trial
            st.success("Ayarlar uygulandı. Sonraki analizler bu ayarlarla yapılacak.")

    c = st.columns(2)
    if c[0].button("config.yaml'dan yeniden yükle"):
        st.session_state.cfg = load_config(CONFIG_PATH)
        for k in SEL:
            st.session_state.pop(f"set_{k}", None)
        st.rerun()
    try:
        import yaml
        c[1].download_button("Ayarları YAML olarak indir",
                             yaml.safe_dump(cfg(), allow_unicode=True, sort_keys=False),
                             "config_arayuz.yaml", "text/yaml")
    except ImportError:
        pass


# =========================================================================== ana
def config_changed():
    return cfg() != load_config(CONFIG_PATH)


def main():
    with st.sidebar:
        st.title("ErgoVision")
        st.caption("RULA / REBA ergonomik risk analizi")
        page = st.radio("Sayfa", PAGES, key="page", label_visibility="collapsed")
        st.divider()
        i = cfg()["inputs"]
        st.caption(f"Kas kullanımı: **{i['muscle_use']}** · Yük: **{i['load_force']}** · "
                   f"Bilek: **{cfg()['analysis']['wrist_mode']}**")
        if config_changed():
            st.caption("Ayarlar config.yaml'dan farklı (Ayarlar sayfasında değiştirildi).")
        st.caption(f"Kayıt klasörü: `{OUT}`")
    {
        "Video Analizi": page_video, "Canlı Analiz": page_live, "Oturumlar": page_sessions,
        "Karşılaştırma": page_compare, "Doğrulama": page_validation, "Ayarlar": page_settings,
    }[page]()


main()
