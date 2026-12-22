# 3. Sistem Tasarım Dokümanı

## 3.1 Mimari ve Veri Akışı

```
 Kamera / MP4
      │  kare (BGR) + zaman damgası
      ▼
 ┌─────────────┐   33 eklem noktası (x, y, görünürlük)
 │  pose.py    │──────────────────────────────┐
 └─────────────┘                              ▼
                                       ┌─────────────┐  ham açılar
                                       │  angles.py  │───────────┐
                                       └─────────────┘           ▼
                                                          ┌──────────────┐  filtrelenmiş açılar
                                                          │ smoothing.py │──────────┐
                                                          └──────────────┘          ▼
        config.yaml (yük, kas kullanımı, eşikler) ───────────────────────▶ ┌──────────────────┐
                                                                            │ rula.py / reba.py│  alt puanlar + nihai puan
                                                                            └────────┬─────────┘
                                         ┌───────────────────────────────────────────┼──────────────────────┐
                                         ▼                                           ▼                      ▼
                                  ┌─────────────┐                           ┌──────────────┐        ┌─────────────┐
                                  │ exposure.py │ maruziyet %, darboğaz     │  overlay.py  │ ekran  │  logger.py  │ CSV / JSON
                                  └─────────────┘                           └──────────────┘ + MP4  └─────────────┘
                                                                                                           │
                                                                                         analyze.py ◀──────┘  As-Is vs To-Be raporu
```

## 3.2 Klasör Yapısı

```
staj-ergonomi/
├── app.py                 # CLI giriş noktası: canlı/video analiz
├── analyze.py             # As-Is / To-Be karşılaştırma raporu
├── config.yaml            # görüntüden ölçülemeyen girdiler ve eşikler
├── requirements.txt
├── ergonomi/
│   ├── pose.py            # MediaPipe sarmalayıcı
│   ├── angles.py          # 2B vektör geometrisi, açı tanımları
│   ├── smoothing.py       # kayan ortalama, geçersiz kare yönetimi
│   ├── rula.py            # RULA kuralları ve tabloları (saf fonksiyonlar)
│   ├── reba.py            # REBA kuralları ve tabloları
│   ├── exposure.py        # zaman tabanlı maruziyet ve darboğaz
│   ├── overlay.py         # ekrana çizim
│   └── logger.py          # CSV/JSON yazımı
├── tests/
│   ├── test_rula.py
│   └── test_angles.py
├── data/                  # ham videolar (git'e eklenmez)
├── out/                   # çıktılar
└── docs/
```

## 3.3 Teknoloji Seçimi

| Bileşen | Seçim | Gerekçe |
|---|---|---|
| Dil | Python 3.11 | MediaPipe ve OpenCV desteği. 3.13 ile MediaPipe uyumsuz olabilir. |
| Poz tahmini | MediaPipe Pose (BlazePose, 33 nokta) | CPU'da gerçek zamanlı çalışır, görünürlük skoru verir, kurulumu tek `pip` komutu |
| Görüntü G/Ç | OpenCV | Kamera ve MP4 okuma/yazma, çizim |
| Veri | pandas, numpy | Loglama ve analiz |
| Grafik | matplotlib | As-Is / To-Be grafikleri |

Alternatif: YOLOv8/11-Pose (17 nokta). Kulak ve parmak noktaları ayrıntılı olmadığı için boyun ve bilek açılarında MediaPipe daha uygun.

> Not: MediaPipe'ın eski `mp.solutions.pose` arayüzü yeni sürümlerde kaldırılmış olabilir. Kurulumdan sonra çalıştığını doğrula ve sürümü `requirements.txt` dosyasında sabitle. Çalışmıyorsa Tasks API (`PoseLandmarker` ile `.task` model dosyası) kullanılır.

## 3.4 Açı Tanımları (2B, yandan görünüm)

Kullanılan MediaPipe noktaları: kulak (7/8), omuz (11/12), dirsek (13/14), bilek (15/16), işaret parmağı (19/20), kalça (23/24), diz (25/26), ayak bileği (27/28). Görüntüde y ekseni aşağı doğru artar.

| Açı | Hesap | Not |
|---|---|---|
| **Gövde fleksiyonu** | `kalça→omuz` vektörü ile dikey yukarı vektör arasındaki açı | Öne eğilme pozitif, geriye eğilme negatif (yüz yönüne göre) |
| **Boyun fleksiyonu** | `omuz→kulak` vektörü ile `kalça→omuz` vektörü arasındaki açı, eksi nötr ofset | Nötr ofset kalibrasyonla bulunur (varsayılan yaklaşık 10–15°) |
| **Üst kol fleksiyonu** | `omuz→dirsek` vektörü ile `omuz→kalça` vektörü arasındaki işaretli açı, −90°…270° aralığına normalleştirilir | Kol öndeyse fleksiyon (+), arkadaysa ekstansiyon (−). Normalleştirme, kol baş üstündeyken ±180° sarmasını önler. **İki kol ayrı ölçülür**, RULA'sı kötü olan kullanılır (uzak kol için görünürlük eşiği 0,75) |
| **Ön kol (dirsek) fleksiyonu** | `180° − ∠(omuz, dirsek, bilek)` | Kol düzken 0° |
| **Bilek fleksiyonu** | `180° − ∠(dirsek, bilek, işaret parmağı)` | **Yaklaşık değer**: el rahatken bile 15–20° ölçülür. Varsayılan `wrist_mode: fixed` (10°), ölçülen değer CSV'de `wrist_measured_deg` sütununda |
| **Diz fleksiyonu** | `180° − ∠(kalça, diz, ayak bileği)`. Ayak bileği kadraj dışındaysa: uyluğun dikeyle açısı (alt sınır tahmini) | REBA bacak düzeltmesi (+1 / +2). Oturarak çalışmada uygulanmaz |

**Yüz yönü:** `burun.x > omuz.x` ise kişi sağa bakıyordur. İşaretli açılarda ileri/geri yönünü belirlemek için kullanılır.

**İç açı:** `θ = arccos( (a−b)·(c−b) / (|a−b||c−b|) )`. İşaretli açı için `atan2(çapraz, nokta)` kullanılır.

## 3.5 Gürültü Filtreleme

1. **Görünürlük eşiği:** Bir açıda kullanılan noktalardan birinin görünürlüğü 0.5'in altındaysa o açı o karede geçersizdir.
2. **Kayan ortalama:** Her açı için son N geçerli değerin ortalaması alınır (varsayılan N = 7, 30 FPS'te yaklaşık 0,23 s). Filtre **açılara** uygulanır, puanlara değil: puanlar ayrık değerlerdir ve doğrudan ortalamaları anlamsızdır.
3. **Geçersiz kare:** Gerekli açılardan biri geçersizse kare puanlanmaz, CSV'ye `valid=0` olarak yazılır ve maruziyet hesabına katılmaz.

## 3.6 Maruziyet ve Darboğaz

- **Zaman tabanlı hesap:** Her karenin süresi `Δt = t_i − t_{i−1}` olarak alınır. Videoda `t = kare_no / fps`, kamerada `time.monotonic()` kullanılır. Kare sayısı yerine süre kullanılır, çünkü web kamerasında FPS değişkendir.
- **Yüksek risk süresi %** = Σ Δt (RULA ≥ 5) / Σ Δt (geçerli kareler) × 100. Eşik yapılandırma dosyasından değiştirilebilir. REBA için eşik ≥ 8'dir.
- **Darboğaz (anlık):** Her vücut bölgesi için `puan fazlası = alt puan − 1` hesaplanır (nötr duruşa göre eklediği puan). Fazlası en büyük bölge darboğazdır, eşitlikte sıra: gövde, boyun, üst kol, ön kol. **Bilek darboğaz adayı değildir**, çünkü açısı yaklaşıktır (docs/10). Hepsi 0 ise "yok". *(İlk taslakta alt puan / maksimum puan oranı düşünülmüştü; RULA'da kol düz dururken ön kol puanı bile 2 olduğundan ön kol her zaman darboğaz çıkıyordu, bu yüzden değiştirildi.)*
- **Darboğaz (oturum):** Her bölgenin zaman ağırlıklı ortalama puan fazlası ve nötrün üstünde kaldığı süre yüzdesi hesaplanır (`summary.json` → `bottleneck`). Ortalaması en yüksek bölge, iyileştirmenin hedefleneceği uzuvdur.

## 3.7 Log Formatı

**CSV (kare başına bir satır):**
```
t_s, frame, valid, side, facing, arm, trunk_deg, neck_deg, neck_raw_deg, upper_arm_deg,
lower_arm_deg, wrist_deg, wrist_measured_deg, s_upper_arm, s_lower_arm, s_wrist, s_neck, s_trunk,
score_a, score_b, rula, level, reba_a, reba_b, reba, reba_level, bottleneck, vis_min,
knee_deg, reba_knee_adj, knee_src, seated
```

`seated`: otomatik algılanan duruş (1 = oturuyor). `knee_src`: `measured` (ayak bileği görünüyor), `estimated` (uyluk açısından alt sınır), `config` (diz görünmüyor, `config.yaml` değeri), `seated` (oturarak çalışma, diz eki yok). Sütunlar adla okunur; eski oturumlarda son dört sütun yoktur.

**JSON (oturum özeti):**
```json
{
  "session": "asis_01", "source": "data/asis_01.mp4", "duration_s": 120.4, "valid_ratio": 0.96,
  "config": {"load_kg": 1, "muscle_use": 1, "window": 7, "high_risk_threshold": 5},
  "rula": {"mean": 5.3, "median": 5, "p90": 7, "max": 7, "pct_time_high_risk": 68.2,
           "level_distribution_pct": {"1-2": 0, "3-4": 31.8, "5-6": 52.1, "7": 16.1}},
  "bottleneck": {"overall": "upper_arm",
                 "mean_strain_ratio": {"upper_arm": 0.62, "neck": 0.55, "trunk": 0.41, "lower_arm": 0.48, "wrist": 0.50}}
}
```

## 3.8 Komut Satırı Arayüzü

```
python app.py --source 0|<dosya.mp4> [--method rula|reba|both] [--side left|right|auto]
              [--window 7] [--save-video] [--log out/<oturum_adi>] [--config config.yaml]
python analyze.py out/asis_01 out/tobe_01 --out out/rapor
```
