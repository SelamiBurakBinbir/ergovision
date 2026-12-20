"""As-Is / To-Be karsilastirma raporu.

Kullanim:
    python analyze.py --asis out/asis_01 out/asis_02 out/asis_03 \
                      --tobe out/tobe_01 out/tobe_02 out/tobe_03 --out out/rapor

Her klasor app.py --log ile kaydedilmis bir oturumdur (summary.json + rula_log.csv).
Cikti: rapor.md, comparison.json ve grafikler (PNG).
"""
import argparse
import json
import os
import sys
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ergonomi.compare import (ANGLE_COLS, ANGLE_LABELS, PART_LABELS, RISK_METRICS,  # noqa: E402
                              compare, load_session)
from ergonomi.rula import PARTS  # noqa: E402

# Renkler (dataviz referans paleti: kategorik slot 1-2, sirali mavi rampa)
ASIS, TOBE = "#257de0", "#f47230"
INK, INK2, GRID, BAND = "#191919", "#666666", "#e5e5e5", "#f3f3f3"
SEQ = {4: ["#b6d5f8", "#6aabf1", "#2370cd", "#0f4a96"],
       5: ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]}
LEVEL_NAMES = {
    "rula": {"1": "Seviye 1: kabul edilebilir (1-2)", "2": "Seviye 2: incelenmeli (3-4)",
             "3": "Seviye 3: yakında değişim (5-6)", "4": "Seviye 4: hemen değişim (7)"},
    "reba": {"1": "İhmal edilebilir (1)", "2": "Düşük (2-3)", "3": "Orta (4-7)",
             "4": "Yüksek (8-10)", "5": "Çok yüksek (11+)"},
}


def style():
    plt.rcParams.update({
        "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
        "axes.spines.right": False, "axes.spines.left": False, "axes.titlecolor": INK,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "legend.frameon": False, "figure.dpi": 110, "savefig.dpi": 150,
        "savefig.bbox": "tight", "savefig.facecolor": "white",
    })


# --------------------------------------------------------------------------- grafikler
def chart_timeseries(asis, tobe, threshold, path):
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.axhspan(threshold - 0.5, 7.6, color=BAND, zorder=0)
    ax.text(0.005, 7.35, f"Yüksek risk bölgesi (RULA ≥ {threshold})", transform=ax.get_yaxis_transform(),
            color=INK2, fontsize=9, va="top")
    ends = []
    for sess, color, label in ((asis, ASIS, "As-Is"), (tobe, TOBE, "To-Be")):
        df = sess["df"]
        y = df["rula"].where(df["valid"] == 1)
        ax.step(df["t_s"], y, where="post", color=color, lw=2, label=f"{label} ({sess['name']})")
        last = df[df["valid"] == 1].tail(1)
        if len(last):
            ends.append([float(last["t_s"].iloc[0]), float(last["rula"].iloc[0]), label])
    if len(ends) == 2 and abs(ends[0][1] - ends[1][1]) < 0.5:
        ends[0][1] += 0.3
        ends[1][1] -= 0.3
    for x, y, label in ends:
        ax.annotate(label, (x, y), xytext=(6, 0), textcoords="offset points", color=INK,
                    va="center", fontsize=9, fontweight="bold")
    ax.set_ylim(0.5, 7.6)
    ax.set_yticks(range(1, 8))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_xlabel("Süre (s)")
    ax.set_ylabel("RULA")
    ax.set_title("RULA puanı zaman içinde (her düzenin ilk denemesi)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)
    fig.savefig(path)
    plt.close(fig)


def chart_levels(dist, method, path):
    names = LEVEL_NAMES[method]
    levels = list(names)
    colors = SEQ[len(levels)]
    fig, ax = plt.subplots(figsize=(9, 2.6))
    rows = (("To-Be", dist["tobe"]), ("As-Is", dist["asis"]))
    for yi, (label, d) in enumerate(rows):
        left = 0.0
        for li, lvl in enumerate(levels):
            w = d.get(lvl, 0.0)
            if w <= 0:
                continue
            ax.barh(yi, w, left=left, height=0.55, color=colors[li], edgecolor="white", lw=2)
            if w >= 6:
                ax.text(left + w / 2, yi, f"%{w:.0f}", ha="center", va="center", fontsize=9,
                        color="white" if li >= 2 else INK)
            left += w
    ax.set_yticks([0, 1], [r[0] for r in rows])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Geçerli sürenin yüzdesi")
    ax.tick_params(axis="y", length=0, labelsize=10, labelcolor=INK)
    title = "RULA eylem seviyelerinde geçen süre" if method == "rula" else "REBA risk seviyelerinde geçen süre"
    ax.set_title(title)
    handles = [plt.Rectangle((0, 0), 1, 1, color=colors[i]) for i in range(len(levels))]
    ax.legend(handles, [names[l] for l in levels], loc="upper center",
              bbox_to_anchor=(0.5, -0.32), ncol=3 if len(levels) == 5 else 2, fontsize=8.5)
    fig.savefig(path)
    plt.close(fig)


def chart_bottleneck(res, path):
    ea, et = res["bottleneck"]["asis_mean_excess"], res["bottleneck"]["tobe_mean_excess"]
    parts = list(PARTS)[::-1]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    h = 0.36
    for i, p in enumerate(parts):
        for off, val, color in ((h / 2, ea[p], ASIS), (-h / 2, et[p], TOBE)):
            ax.barh(i + off, val, height=h, color=color, edgecolor="white", lw=2)
            ax.text(val + 0.02, i + off, f"{val:.2f}", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(range(len(parts)), [PART_LABELS[p] for p in parts])
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Ortalama puan fazlası (nötr duruşa göre, zaman ağırlıklı)")
    ax.set_title("Vücut bölgesi bazında zorlanma (darboğaz)")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=ASIS), plt.Rectangle((0, 0), 1, 1, color=TOBE)],
              ["As-Is", "To-Be"], loc="lower right")
    fig.savefig(path)
    plt.close(fig)


def chart_angles(res, path):
    rows = {r["key"]: r for r in res["metrics"]}
    cols = [c for c in ANGLE_COLS if rows[c]["asis_mean"] is not None or rows[c]["tobe_mean"] is not None]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    w = 0.36
    for i, c in enumerate(cols):
        r = rows[c]
        for off, mean, sd, n, color in ((-w / 2, r["asis_mean"], r["asis_sd"], r["asis_n"], ASIS),
                                        (w / 2, r["tobe_mean"], r["tobe_sd"], r["tobe_n"], TOBE)):
            if mean is None:
                continue
            ax.bar(i + off, mean, width=w, color=color, edgecolor="white", lw=2)
            if n >= 2 and sd:
                ax.errorbar(i + off, mean, yerr=sd, color=INK2, lw=1, capsize=3)
            ax.text(i + off, max(mean, 0) + (sd or 0) + 1.5, f"{mean:.0f}°", ha="center",
                    fontsize=8.5, color=INK2)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(len(cols)), [ANGLE_LABELS[c] for c in cols])
    ax.tick_params(axis="x", length=0, labelcolor=INK)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("Ortalama açı (derece)")
    ax.set_title("Eklem açıları (deneme ortalamaları; çizgi = ±1 SS)")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=ASIS), plt.Rectangle((0, 0), 1, 1, color=TOBE)],
              ["As-Is", "To-Be"], loc="upper right")
    fig.savefig(path)
    plt.close(fig)


# --------------------------------------------------------------------------- rapor
def f(x, nd=2, suffix=""):
    return "—" if x is None else f"{x:.{nd}f}{suffix}"


def ms(mean, sd, n, nd=2):
    if mean is None:
        return "—"
    return f"{mean:.{nd}f} ± {sd:.{nd}f}" if n >= 2 else f"{mean:.{nd}f}"


def metric_table(rows, keys_labels, nd=2):
    out = ["| Metrik | As-Is (ort. ± SS) | To-Be (ort. ± SS) | Fark (To-Be − As-Is) | Değişim | Cohen d |",
           "|---|---|---|---|---|---|"]
    for key, label in keys_labels:
        r = rows[key]
        out.append(f"| {label} | {ms(r['asis_mean'], r['asis_sd'], r['asis_n'], nd)} | "
                   f"{ms(r['tobe_mean'], r['tobe_sd'], r['tobe_n'], nd)} | {f(r['diff'], nd)} | "
                   f"{f(r['pct_change'], 1, ' %')} | {f(r['cohens_d'], 2)} |")
    return "\n".join(out)


def write_report(res, asis, tobe, out_dir, threshold_rula, threshold_reba):
    rows = {r["key"]: r for r in res["metrics"]}
    L = []
    L.append("# As-Is / To-Be Ergonomik Karşılaştırma Raporu\n")
    L.append(f"Oluşturma tarihi: {date.today().isoformat()} · As-Is deneme sayısı: {len(asis)} · "
             f"To-Be deneme sayısı: {len(tobe)}\n")

    warn = []
    if res["config_differences"]:
        d = ", ".join(f"`{k}` ({' / '.join(v)})" for k, v in res["config_differences"].items())
        warn.append(f"**Girdiler oturumlar arasında farklı:** {d}. Karşılaştırma yalnızca duruşu "
                    "ölçmeli; bu girdiler iki düzende aynı olmalıdır.")
    if len(asis) < 2 or len(tobe) < 2:
        warn.append("Her düzende en az 2 deneme olmadığı için standart sapma ve etki büyüklüğü "
                    "hesaplanamadı. Protokol 3 deneme önerir (docs/05).")
    low = [t["name"] for t in res["asis_trials"] + res["tobe_trials"] if t["valid_ratio"] < 0.8]
    if low:
        warn.append(f"Geçerli kare oranı %80'in altında olan denemeler: {', '.join(low)}. "
                    "Kamera açısı veya görünürlük kontrol edilmeli.")
    if warn:
        L.append("## Uyarılar\n")
        L += [f"- {w}" for w in warn]
        L.append("")

    ra, rp = rows["rula_mean"], rows["rula_pct_high"]
    L.append("## Özet\n")
    L.append(f"- **Ortalama RULA:** {f(ra['asis_mean'])} → {f(ra['tobe_mean'])} "
             f"({f(ra['pct_change'], 1, ' %')}).")
    L.append(f"- **Yüksek riskte (RULA ≥ {threshold_rula}) geçen süre:** %{f(rp['asis_mean'], 1)} → "
             f"%{f(rp['tobe_mean'], 1)} ({f(rp['diff'], 1)} yüzde puanı).")
    rb = rows["reba_pct_high"]
    L.append(f"- **Yüksek riskte (REBA ≥ {threshold_reba}) geçen süre:** %{f(rb['asis_mean'], 1)} → "
             f"%{f(rb['tobe_mean'], 1)}.")
    bn = res["bottleneck"]
    L.append(f"- **Darboğaz:** As-Is'te {PART_LABELS[bn['asis']]}, To-Be'de {PART_LABELS[bn['tobe']]}.\n")

    L.append("## Denemeler\n")
    L.append("| Düzen | Deneme | Geçerli süre (s) | Geçerli kare oranı | Ort. RULA | RULA yüksek risk (%) | Ort. REBA |")
    L.append("|---|---|---|---|---|---|---|")
    for cond, trials in (("As-Is", res["asis_trials"]), ("To-Be", res["tobe_trials"])):
        for t in trials:
            L.append(f"| {cond} | {t['name']} | {t['valid_time_s']:.1f} | %{100 * t['valid_ratio']:.0f} | "
                     f"{t['rula_mean']:.2f} | {t['rula_pct_high']:.1f} | {t['reba_mean']:.2f} |")
    L.append("")

    L.append("## Risk metrikleri\n")
    L.append(metric_table(rows, RISK_METRICS))
    L.append("\nDeğişim = (To-Be − As-Is) / As-Is. Negatif değer azalma, yani iyileşme demektir. "
             "Cohen d pozitifse To-Be daha düşüktür (yaklaşık yorum: 0,2 küçük, 0,5 orta, 0,8 büyük etki). "
             "Deneme sayısı az ve denemeler birbirine çok benzerse SS küçük kalır ve d olağandışı büyük "
             "çıkar. Bu durumda d'yi değil, fark ve değişim yüzdesini esas al.\n")
    L.append("![RULA zaman serisi](rula_zaman_serisi.png)\n")
    L.append("![RULA seviye dağılımı](rula_seviye_dagilimi.png)\n")
    L.append("![REBA seviye dağılımı](reba_seviye_dagilimi.png)\n")

    L.append("## Darboğaz analizi\n")
    L.append(metric_table(rows, [("excess_" + p, PART_LABELS[p]) for p in PARTS]))
    L.append("\nPuan fazlası = bölge alt puanı − 1 (nötr duruşa göre eklenen puan), zaman ağırlıklı ortalama.\n")
    L.append("![Darboğaz](darbogaz.png)\n")

    L.append("## Eklem açıları\n")
    L.append(metric_table(rows, [(c, ANGLE_LABELS[c] + " (°)") for c in ANGLE_COLS], nd=1))
    L.append("\nAçı değişimleri tek başına iyi ya da kötü değildir. Örneğin dirsek için hedef 60–100° aralığıdır. Yorumu RULA alt puanlarıyla birlikte yap.\n")
    L.append("![Eklem açıları](eklem_acilari.png)\n")

    L.append("## Yöntem notları\n")
    L.append("- İstatistik birimi denemedir. Ardışık kareler bağımsız olmadığı için kare bazında test yapılmamıştır.")
    L.append("- Tüm süre metrikleri zaman ağırlıklıdır (kare sayısı değil, geçen süre).")
    L.append("- 2B tek kamera kullanıldı. Omuz abdüksiyonu, burulma ve yana eğilme ölçülmez, `config.yaml` girdileri kullanılır (docs/04 §4.3).")
    path = os.path.join(out_dir, "rapor.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return path


CHARTS = ["rula_zaman_serisi.png", "rula_seviye_dagilimi.png", "reba_seviye_dagilimi.png",
          "darbogaz.png", "eklem_acilari.png"]


def build_report(asis_folders, tobe_folders, out_dir):
    """Oturumlari yukler, grafikleri + comparison.json + rapor.md yazar. (res, rapor yolu) dondurur."""
    asis = [load_session(p) for p in asis_folders]
    tobe = [load_session(p) for p in tobe_folders]
    os.makedirs(out_dir, exist_ok=True)
    res = compare(asis, tobe)
    thr_rula = asis[0]["summary"]["rula"]["high_risk_threshold"]
    thr_reba = asis[0]["summary"]["reba"]["high_risk_threshold"]

    style()
    chart_timeseries(asis[0], tobe[0], thr_rula, os.path.join(out_dir, CHARTS[0]))
    chart_levels(res["level_distribution"]["rula"], "rula", os.path.join(out_dir, CHARTS[1]))
    chart_levels(res["level_distribution"]["reba"], "reba", os.path.join(out_dir, CHARTS[2]))
    chart_bottleneck(res, os.path.join(out_dir, CHARTS[3]))
    chart_angles(res, os.path.join(out_dir, CHARTS[4]))

    with open(os.path.join(out_dir, "comparison.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    return res, write_report(res, asis, tobe, out_dir, thr_rula, thr_reba)


def main():
    ap = argparse.ArgumentParser(description="As-Is / To-Be karsilastirma raporu")
    ap.add_argument("--asis", nargs="+", required=True, help="As-Is oturum klasorleri")
    ap.add_argument("--tobe", nargs="+", required=True, help="To-Be oturum klasorleri")
    ap.add_argument("--out", default="out/rapor", help="rapor klasoru")
    args = ap.parse_args()

    try:
        res, report = build_report(args.asis, args.tobe, args.out)
    except FileNotFoundError as e:
        sys.exit(str(e))

    rows = {r["key"]: r for r in res["metrics"]}
    ra, rp = rows["rula_mean"], rows["rula_pct_high"]
    print(f"Ortalama RULA        : {f(ra['asis_mean'])} -> {f(ra['tobe_mean'])}  ({f(ra['pct_change'], 1, ' %')})")
    print(f"Yuksek risk suresi % : {f(rp['asis_mean'], 1)} -> {f(rp['tobe_mean'], 1)}")
    print(f"Darbogaz             : {res['bottleneck']['asis']} -> {res['bottleneck']['tobe']}")
    if res["config_differences"]:
        print(f"UYARI: oturumlar arasinda farkli girdiler: {res['config_differences']}")
    print(f"Rapor                : {report}")


if __name__ == "__main__":
    main()
