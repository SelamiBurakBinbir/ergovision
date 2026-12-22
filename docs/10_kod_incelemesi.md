# 10. Kod İncelemesi ve Düzeltmeler (21.12.2026)

Kod satır satır incelendi ve bulunan hatalar düzeltildi. Her düzeltmenin bir regresyon testi var (`tests/test_fixes.py`, `tests/test_app.py`). Toplam test sayısı 49'dan 69'a çıktı.

## Bulunan hatalar

| # | Önem | Hata | Etkisi | Düzeltme |
|---|---|---|---|---|
| 1 | Kritik | Kol baş üstündeyken üst kol açısı ±180° sınırında sarıyordu (+179 / −179), kayan ortalama da bunları 0°'a çekiyordu | Baş üstüne uzanmada RULA üst kol puanı **4 yerine 1** | Üst kol açısı −90°…270° aralığına normalleştirildi (`geometry.wrap`) |
| 2 | Kritik | Yalnızca kameraya yakın kol ölçülüyordu | Çalışan kol uzaktaysa risk düşük tahmin ediliyordu | İki kol ayrı puanlanıyor, **kötü olan** alınıyor (RULA kuralı). Uzak kol için daha sıkı görünürlük eşiği var. `arm` sütunu hangi kolun kullanıldığını gösteriyor |
| 3 | Kritik | Bilek açısı (parmak noktasından) el rahatken bile 15–20° ölçülüyordu | Tablo A puanı şişiyordu, genel darboğaz yanlışlıkla "Bilek" çıkıyordu | `wrist_mode: fixed` (varsayılan, 10°) ve `measured` seçenekleri eklendi. Bilek darboğaz adaylarından çıkarıldı, puanda kalmaya devam ediyor |
| 4 | Orta | Video süresi `kare_no / fps` ile hesaplanıyordu | Değişken kare hızlı (VFR) telefon videolarında maruziyet süreleri kayıyordu | Kapsayıcının zaman damgası (`CAP_PROP_POS_MSEC`) kullanılıyor, gerekirse kare/fps'e düşülüyor (`exposure.video_time`) |
| 5 | Orta | Ctrl+C ile durdurulunca `summary.json` yazılmıyordu | `analyze.py` o oturumu kullanamıyordu | Ctrl+C yakalanıyor, özet yazılıyor (`"interrupted": true`) |
| 6 | Orta | Bakış yönü bilinmeden "sağa bakıyor" varsayılıyordu | İlk karelerde ileri uzanan kol "geriye" sayılabiliyordu | Yön belli olana kadar kare puanlanmıyor |
| 7 | Orta | Boyun kalibrasyonu (`c`) kayda geçmiyordu | Özet eski ofseti gösteriyordu, oturum içi değişiklik görünmüyordu | Özette son ofset ve `neck_calibrations` (zaman + ofset) listesi var |
| 8 | Düşük | `q` ile çıkışta son kare sayılmıyordu | Geçerli kare oranı %100'ü aşabiliyordu | Sayaç kare işlendikten hemen sonra artıyor |
| 9 | Düşük | `--save-video` tek başına verilince her seferinde `out/run`'ın üzerine yazılıyordu | Önceki kayıt kayboluyordu | `out/run_YYYYAAGG_SSDDss` klasörü. Var olan kayıt üzerine yazılırken uyarı veriliyor |
| 10 | Düşük | Ekrandaki `c` ipucu yalnız kamerada görünüyordu | Bilgi eksikliği | Her modda gösteriliyor |

## Gemini test videosunda öncesi ve sonrası

| | Önce | Sonra |
|---|---|---|
| Geçerli kare | 237/240 | 240/240 |
| Ortalama RULA | 3,69 | 3,56 |
| Genel darboğaz | **Bilek** (yanlış) | **Boyun** |
| Uzanan kol | hiç ölçülmedi | 32 karede uzak kol puanlandı, üst kol 80°'ye kadar |
| Ölçülen / kullanılan bilek | 18° (puan 3) | ölçülen 18°, kullanılan 10° (puan 2) |

Bu video yapay zekâ ile üretildi, yalnızca sistemin davranışını göstermek için kullanıldı.

## Açık kalan ödünleşimler

- **Uzak kol eşiği (0,75):** Test videosunda uzak kolun görünürlüğü karelerin yalnızca %12'sinde 0,75'in üstündeydi (eşik 0,6 olsa %34). Düşük eşik, MediaPipe'ın tahminle doldurduğu "hayalet" kol açılarını da içeri alır. **Önerilen çözüm çekimde:** çalışan kol kameraya dönük olmalı. Eşik `config.yaml`'dan değiştirilebilir.
- **Bilek sabit değeri (10°):** Görevin gerçek bilek duruşuna göre belirlenmeli ve raporda varsayım olarak yazılmalı.
- **Kas kullanımı ve yük:** Varsayılan 0. Tekrarlı görevlerde `muscle_use: 1` olmalı, yoksa RULA ≥ 5 nadiren oluşur.

## Sonraki iyileştirmeler (22.12.2026)

| Değişiklik | Neden | Test |
|---|---|---|
| Sunucu kütüphanesi `starlette<1.8` sabitlendi | 1.8+ ile Streamlit arayüzü resim ve video gönderemiyordu (boş grafik, açılmayan video) | `MediaServingTests` |
| Arayüz 2 sayfaya, ayarlar 4 görev sorusuna indirildi | Kullanılmayan ayarlar karmaşa yaratıyordu. RULA yükü "aralıklı" kabul edilir; "statik/tekrarlı" seçeneği yük taşınmayan karelere de +2 ekleyip kaldırma videosunda yüksek risk süresini %100 gösteriyordu | `TaskTests`, `UiTests` |
| Diz açısı ölçümü ve uyluk açısından tahmin | REBA bacak puanının diz eki elle giriliyordu; tek değer bütün videoya uygulanıyordu | `test_knee.py` |
| İlk karede taraf seçimi | Görünürlük ortalaması sıfırdan başladığı için ilk karelerde varsayılan taraf (sağ) kullanılıp sonra değişiyordu | `FirstFrameSideTests` |
| Arayüz videolarında tuş ipucu kaldırıldı | `q` ve `c` tuşları yalnızca `app.py` penceresinde çalışır | `HintTests` |
| Diz açısı karşılaştırma raporuna ve doğrulama aracına eklendi | Rapor ve doğrulama yeni ölçümü kapsamıyordu. Doğrulamada yalnızca ölçülen (tahmin olmayan) diz değerleri karşılaştırılır | `KneeValidationTests`, `CompareKneeTests` |
