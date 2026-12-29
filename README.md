# ErgoVision: Görüntü Tabanlı Gerçek Zamanlı Ergonomik Risk Analizi

Canlı kamera görüntüsünden veya `.mp4` dosyasından çalışanın duruşunu analiz eden bir sistem. Eklem açılarını hesaplar, açıları **RULA/REBA** puanına çevirir ve şunları takip eder:

- anlık risk puanı,
- **yüksek riskte geçen sürenin yüzdesi** (maruziyet),
- en çok zorlanan uzuv (**darboğaz**).

İki kaydı karşılaştıran yardımcı bir program (`analyze.py`) da vardır.

> 2 haftalık, çok disiplinli zorunlu staj projesi (Bilgisayar Mühendisliği + Endüstri Mühendisliği).

## Durum (29.12.2026)

| Konu | Durum |
|---|---|
| RULA/REBA puanlama, maruziyet, en çok zorlanan bölge | Tamamlandı |
| Web arayüzü: video analizi ve canlı analiz | Tamamlandı |
| Otomatik testler | 106 test, hepsi geçiyor |
| Gerçek kamera denemesi | İki kısa kayıt, ortalama 14,6 ve 20,9 kare/sn |
| Açı doğruluğunun elle ölçümle karşılaştırılması | Yapılmadı (araç hazır: `validate.py`) |
| As-Is / To-Be denemesi | Kapsamdan çıkarıldı (araç hazır: `analyze.py`, gerçek düzenlerle denenmedi) |

Dokümanların bir bölümü geliştirme sırasındaki planı anlatır; güncel durum için bu tablo geçerlidir.

## Dokümanlar

| # | Doküman | İçerik |
|---|---------|--------|
| 1 | [Proje Tanımı ve Kapsam](docs/01_proje_tanimi.md) | Problem, amaç, disiplinlerin katkısı, kapsam, başarı ölçütleri |
| 2 | [Gereksinimler](docs/02_gereksinimler.md) | Fonksiyonel ve fonksiyonel olmayan gereksinimler (FR/NFR) |
| 3 | [Sistem Tasarımı](docs/03_sistem_tasarimi.md) | Mimari, modüller, açı tanımları, filtreleme, log formatı |
| 4 | [RULA/REBA Puanlama Kuralları](docs/04_rula_reba_kurallari.md) | Açılardan puana kural tabloları, 2B kamera varsayımları |
| 5 | [Deney Tasarımı (As-Is / To-Be)](docs/05_deney_tasarimi.md) | Ölçüm protokolü, metrikler, karşılaştırma yöntemi, doğrulama |
| 6 | [İş Planı ve Riskler](docs/06_is_plani.md) | Kalan süre için günlük plan, risk tablosu |
| 7 | [Prototip v0 Kapsamı](docs/07_prototip_v0.md) | İlk prototipte olacaklar ve olmayacaklar, demo video senaryosu, hocaya mesaj taslağı |
| 8 | [Prototip v1](docs/08_prototip_v1.md) | REBA, config.yaml, JSON özet, oturum darboğazı, birim testleri, kullanım |
| 9 | [Prototip v2](docs/09_prototip_v2.md) | As-Is/To-Be karşılaştırma raporu, açı doğrulama aracı, deney günü iş akışı |
| 10 | [Kod İncelemesi](docs/10_kod_incelemesi.md) | Bulunan 10 hata, düzeltmeleri, öncesi ve sonrası karşılaştırması, açık ödünleşimler |
| 11 | [Arayüz](docs/11_arayuz.md) | Sade Streamlit arayüzü: iki sayfa, 3 görev sorusu, teknik notlar |

## Hızlı Başlangıç

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run arayuz.py                  # arayüz: video analizi + canlı analiz
python -m unittest discover -s tests     # otomatik testler
python app.py --source 0                 # web kamerası
python app.py --source video.mp4 --save-video --log out/kayit_01
python analyze.py --asis out/kayit_01 --tobe out/kayit_02 --out out/karsilastirma   # iki kaydı karşılaştırır
python validate.py measure --session out/kayit_01                                    # açı doğrulama
```
