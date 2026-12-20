# 2. Gereksinim Dokümanı

Öncelik: **Z** = Zorunlu, **Ö** = Önemli, **İ** = İsteğe bağlı. "v0" sütunu, gereksinimin ilk prototipte olup olmadığını gösterir.

## 2.1 Fonksiyonel Gereksinimler

| ID | Gereksinim | Öncelik | v0 |
|---|---|---|---|
| FR-01 | Sistem, canlı web kamerasından görüntü almalıdır. | Z | ✅ |
| FR-02 | Sistem, `.mp4` video dosyasını girdi olarak işleyebilmelidir. | Z | ✅ |
| FR-03 | Her karede insan eklem noktaları ve her noktanın görünürlük (güvenilirlik) değeri çıkarılmalıdır. | Z | ✅ |
| FR-04 | Gövde, boyun, üst kol, ön kol, bilek ve diz açıları hesaplanmalıdır. | Z | ✅ (bilek yaklaşık) |
| FR-05 | Açılar kayan ortalama ile (pencere boyu ayarlanabilir) filtrelenmelidir. | Z | ✅ |
| FR-06 | Görünürlüğü eşiğin altında kalan kareler "geçersiz" işaretlenmeli ve istatistiklere katılmamalıdır. | Z | ✅ |
| FR-07 | Açılardan RULA alt puanları, A/B/C tabloları ve nihai RULA puanı hesaplanmalıdır. | Z | ✅ |
| FR-08 | Açılardan REBA puanı hesaplanmalıdır. | Ö | ❌ |
| FR-09 | Yük/kuvvet, kas kullanımı, bacak desteği gibi görüntüden ölçülemeyen girdiler yapılandırma dosyasından okunmalıdır. | Z | ✅ (sabit değer) |
| FR-10 | Anlık puan, risk seviyesi (renkli) ve iskelet görüntü üzerine çizilmelidir. | Z | ✅ |
| FR-11 | Oturum boyunca yüksek riskte (RULA ≥ 5) geçen sürenin yüzdesi **zaman tabanlı** hesaplanmalıdır. | Z | ✅ |
| FR-12 | En çok zorlanan uzuv (darboğaz) anlık ve oturum geneli için belirlenmelidir. | Z | ✅ (anlık) |
| FR-13 | Kare bazındaki tüm açı ve puanlar CSV dosyasına yazılmalıdır. | Z | ✅ |
| FR-14 | Oturum sonunda özet metrikler JSON dosyasına yazılmalıdır. | Ö | ❌ |
| FR-15 | İşaretli (overlay) görüntü isteğe bağlı olarak video dosyasına kaydedilebilmelidir. | Ö | ✅ |
| FR-16 | İki oturumun (As-Is ve To-Be) özetlerini karşılaştıran rapor ve grafik üretilmelidir. | Z | ❌ |
| FR-17 | Başlangıçta 3 saniyelik nötr duruş kalibrasyonu yapılabilmelidir (boyun açısı ofseti). | İ | ❌ |
| FR-18 | Analiz edilecek taraf (sol/sağ/otomatik) seçilebilmelidir. | Ö | ✅ |

## 2.2 Fonksiyonel Olmayan Gereksinimler

| ID | Gereksinim |
|---|---|
| NFR-01 | **Performans:** GPU'suz bir dizüstü bilgisayarda 640×480 çözünürlükte en az 15 FPS. |
| NFR-02 | **Determinizm:** Aynı girdi ve aynı yapılandırma her zaman aynı çıktıyı vermelidir. Puanlama kuralları saf fonksiyonlarla yazılır. |
| NFR-03 | **İzlenebilirlik:** Her puan, CSV'deki açılardan elle yeniden hesaplanabilmelidir. |
| NFR-04 | **Test edilebilirlik:** RULA/REBA tabloları birim testleriyle doğrulanmalıdır (bilinen örnek vakalar). |
| NFR-05 | **Taşınabilirlik:** Windows'ta Python 3.11 ile çalışmalı, bağımlılıklar `requirements.txt` dosyasında sabitlenmelidir. |
| NFR-06 | **Gizlilik:** Video kaydı varsayılan olarak kapalıdır. Yüz bulanıklaştırma seçeneği önerilir. |
| NFR-07 | **Kullanılabilirlik:** Tek komutla çalıştırılmalı, `q` ile çıkılmalı ve çıkışta loglar kapatılmalıdır. |

## 2.3 Kullanım Senaryoları

1. **Canlı izleme:** Ergonomi uzmanı kamerayı istasyonun yanına kurar ve `app.py --source 0` ile çalıştırır. Ekranda anlık puanı ve darboğazı görür.
2. **Kayıt analizi:** Çekilmiş bir vardiya videosu `app.py --source vardiya.mp4 --log out/asis` ile işlenir. CSV ve JSON çıktıları üretilir.
3. **İyileştirme kanıtı:** `analyze.py out/asis out/tobe` iki oturumu karşılaştırır, yüzde değişimleri ve grafikleri üretir.
