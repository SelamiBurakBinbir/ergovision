# ErgoVision: Görüntü Tabanlı Gerçek Zamanlı Ergonomik Risk Analizi

Canlı kamera görüntüsünden veya `.mp4` dosyasından çalışanın duruşunu analiz eden bir sistem. Eklem açılarını hesaplar, açıları **RULA/REBA** puanına çevirir ve şunları takip eder:

- anlık risk puanı,
- **yüksek riskte geçen sürenin yüzdesi** (maruziyet),
- en çok zorlanan uzuv (**darboğaz**).

Sonra hatalı çalışma düzeni (**As-Is**) ile iyileştirilmiş düzeni (**To-Be**) sayılarla karşılaştırır.

> 2 haftalık, çok disiplinli zorunlu staj projesi (Bilgisayar Mühendisliği + Endüstri Mühendisliği).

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
| 11 | [Arayüz](docs/11_arayuz.md) | Sade Streamlit arayüzü: iki sayfa, 4 görev sorusu, teknik notlar |

## Hızlı Başlangıç

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run arayuz.py                  # arayüz: video analizi + canlı analiz
python app.py --selftest                 # birim testleri
python app.py --source 0                 # web kamerası
python app.py --source data/asis.mp4 --save-video --log out/asis_01
python analyze.py --asis out/asis_01 --tobe out/tobe_01 --out out/rapor
python validate.py measure --session out/asis_01
```
