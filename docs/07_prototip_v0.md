# 7. Prototip v0: Kapsam ve Demo Planı

**Amaç:** Bir gecede yapılabilecek, uçtan uca çalışan en küçük sistemi kurmak (kamera → iskelet → açı → RULA → ekran + CSV) ve hocaya "doğru yolda mıyım?" sorusunu somut bir videoyla sormak.

**Temel ilke:** Az ama **uçtan uca** çalışan bir sistem, yarım kalmış birçok modülden iyidir. REBA, raporlama ve As-Is/To-Be karşılaştırması v0'da yoktur. Bunlar videoda "sonraki adımlar" olarak gösterilir.

## 7.1 Kapsam İçi (v0'da olmazsa olmaz)

| # | Özellik | İlgili gereksinim |
|---|---|---|
| 1 | `--source 0` (web kamerası) veya `--source video.mp4` | FR-01, FR-02 |
| 2 | MediaPipe Pose ile iskeletin görüntü üzerine çizilmesi | FR-03 |
| 3 | Tek taraf (sol/sağ, görünürlüğe göre otomatik) için gövde, boyun, üst kol, ön kol ve bilek (yaklaşık) açıları | FR-04, FR-18 |
| 4 | Açılara kayan ortalama (N = 7), görünürlüğü 0.5'in altındaki karelerin geçersiz sayılması | FR-05, FR-06 |
| 5 | **Tam RULA**: alt puanlar ve A/B/C tabloları. Yük ve kas kullanımı kodda sabit (0), 2B'den ölçülemeyen düzeltmeler 0 | FR-07, FR-09 |
| 6 | Ekran üstü panel: açılar, alt puanlar, **nihai RULA ve eylem seviyesi rengi**, **anlık darboğaz uzvu** | FR-10, FR-12 |
| 7 | Ekranda canlı sayaç: **yüksek riskte (RULA ≥ 5) geçen süre %**, zaman tabanlı | FR-11 |
| 8 | Kare bazında CSV logu | FR-13 |
| 9 | `--save-video` ile işaretli MP4 çıktısı | FR-15 |

## 7.2 Kapsam Dışı (v1 ve sonrasına)

- REBA (FR-08)
- `config.yaml` (v0'da sabitler kodun başında)
- JSON oturum özeti, oturum geneli darboğaz (FR-14)
- `analyze.py`, As-Is / To-Be karşılaştırması ve grafikler (FR-16)
- Nötr duruş kalibrasyonu (FR-17), statik duruş tespiti
- Birim testleri. v0'da Tablo A/B/C 3–4 örnek değerle elle kontrol edilir.
- Modüler paket yapısı. v0 tek `app.py` dosyası olabilir, refactor G6 öğleden sonra yapılır.

## 7.3 Kabul Kriterleri (videoyu çekmeden önce kontrol et)

- [ ] Web kamerasında akıcı çalışıyor (en az 15 FPS, ekranda FPS yazıyor).
- [ ] Dik oturunca/durunca puan yeşil veya sarı (1–4) çıkıyor.
- [ ] Öne eğilip kolu uzatınca puan turuncu veya kırmızıya (5–7) çıkıyor ve darboğaz etiketi değişiyor.
- [ ] Yüksek risk % sayacı mantıklı artıp azalıyor.
- [ ] Bir `.mp4` dosyası baştan sona hatasız işleniyor.
- [ ] CSV açıldığında açı ve puan sütunları dolu, geçersiz kareler `valid=0`.
- [ ] RULA, 2–3 karede elle hesaplanan değerle tutarlı.

## 7.4 Gece Çalışma Planı (time-box)

| Süre | İş |
|---|---|
| 30 dk | Python 3.11 kurulumu, sanal ortam, `pip install mediapipe opencv-python numpy`, iskeleti kamerada görmek |
| 60 dk | Açı fonksiyonları ve kayan ortalama, açıların ekrana yazılması |
| 60 dk | RULA alt puanları ve A/B/C tabloları (docs/04 tablolarından kopyala), 3–4 elle kontrol |
| 45 dk | Panel, renkler, darboğaz, yüksek risk %, CSV, video kaydı |
| 30 dk | Kabul kriterleri, örnek `.mp4` çekimi (telefonla 30–60 sn, yandan) |
| 30 dk | Demo videosunun kaydı (ekran kaydı: Windows'ta `Win + Alt + R` veya OBS) |

**Toplam yaklaşık 4,5 saat.** Bir adımda 1,5 katından fazla süre aşılırsa o özellik kesilir. Kesme sırası: video kaydı → bilek → darboğaz.

## 7.5 Demo Videosu Senaryosu (2–3 dakika)

| Süre | Görüntü | Anlatım |
|---|---|---|
| 0:00–0:20 | README veya tek slayt: başlık, amaç, iki disiplin | "Kameradan RULA puanı ve maruziyet süresi hesaplayan sistem..." |
| 0:20–1:10 | **Canlı kamera, yandan.** Önce dik duruş (yeşil), sonra öne eğilme ve uzanma (kırmızı) | Açıların ve alt puanların değiştiğini, darboğazın "üst kol" veya "boyun" olduğunu, yüksek risk %'sinin arttığını göster |
| 1:10–1:40 | `.mp4` dosyasının işlenmesi | "Kayıtlı vardiya videoları da analiz edilebiliyor" |
| 1:40–2:00 | CSV dosyasını Excel'de aç | "Her kare loglanıyor, puanlar elle doğrulanabilir" |
| 2:00–2:30 | "Sonraki adımlar" slaytı | REBA, oturum özeti, As-Is/To-Be deneyi, doğrulama planı (docs/06 plan tablosu) |

İpuçları: Kamerayı vücuda dik ve tüm üst gövdeyi görecek şekilde yerleştir. Arka plan sade, ışık önden gelsin. Videoyu sıkıştırıp (ör. 720p) WhatsApp veya Drive linkiyle gönder.

## 7.6 Hocaya Mesaj Taslağı

> Hocam merhaba,
>
> Staj projem olan "Görüntü tabanlı gerçek zamanlı ergonomik risk analizi" için ilk prototipin kısa videosunu ekte paylaşıyorum.
>
> Prototipte şu anda: canlı kamera veya video dosyasından iskelet çıkarma, eklem açılarının hesaplanması ve filtrelenmesi, RULA puanının anlık hesaplanması, yüksek riskte geçen süre yüzdesi, en çok zorlanan uzvun gösterilmesi ve kare bazında CSV loglama çalışıyor.
>
> Bu hafta için planım: REBA'nın eklenmesi, hatalı (As-Is) ve iyileştirilmiş (To-Be) bir masa başı çalışma düzeninin kaydedilip sayısal olarak karşılaştırılması ve açı doğruluğunun elle ölçümle doğrulanması. Proje dokümanlarını da (kapsam, gereksinimler, tasarım, puanlama kuralları, deney planı) hazırladım, isterseniz iletebilirim.
>
> Bu yönde devam etmemi uygun görür müsünüz? Özellikle şu iki konuda görüşünüzü almak isterim:
> 1. Yöntem olarak RULA'yı ana, REBA'yı ikincil tutmam uygun mu?
> 2. As-Is / To-Be deneyini ofis ortamında masa başı bir montaj göreviyle yapmam yeterli olur mu, yoksa gerçek bir iş istasyonu mu tercih edersiniz?
>
> Saygılarımla,
> [Ad Soyad]

Hocaya iki somut soru sormak cevap almayı kolaylaştırır. Ayrıca yönlendirmeyi erkenden alırsın, böylece kalan günleri yanlış işe harcamazsın.
