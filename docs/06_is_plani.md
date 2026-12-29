# 6. İş Planı ve Risk Yönetimi

> **Not (29.12.2026):** As-Is / To-Be denemesi zaman kısıtı nedeniyle staj kapsamından çıkarılmıştır. Aşağıdaki plan 21–22 Aralık tarihlidir. Güncel durum için [README](../README.md) dosyasına bakın.

Proje 2 hafta sürüyor ve 1. hafta geride kaldı. Plan, kalan 5 iş gününe sıkıştırılmıştır. Tarihler 21–25 Aralık 2026 varsayımıyla yazıldı. Staj takvimin farklıysa günleri kaydır.

## 6.1 Günlük Plan

| Gün | Hedef | Çıktı |
|---|---|---|
| **G6 (Pzt 21.12), sabah** | **Prototip v0** ve demo videosu, hocaya gönderim | `app.py` canlı/video RULA, CSV, demo videosu (bkz. [07_prototip_v0.md](07_prototip_v0.md)) |
| G6, öğleden sonra | Hocadan gelen geri bildirimi işleme. RULA tablo birim testleri | `tests/test_rula.py` |
| G7 (Sal 22.12) | REBA modülü, `config.yaml`, JSON oturum özeti, oturum geneli darboğaz | FR-08, FR-09, FR-12, FR-14 |
| G8 (Çar 23.12) | As-Is düzeninin kurulması ve kaydı (3 × 2 dk). Açı doğrulama (20 kare) | `data/asis_*.mp4`, doğrulama tablosu |
| G9 (Per 24.12) | Darboğaza göre To-Be tasarımı ve kaydı. `analyze.py` ve grafikler | `data/tobe_*.mp4`, karşılaştırma raporu |
| G10 (Cum 25.12) | Final rapor, sunum, final demo videosu | Rapor (PDF), sunum, video |

**Tampon:** REBA ve kalibrasyon (FR-17) kesilebilecek işlerdir. Takvim kayarsa önce bunlar ertelenir. As-Is / To-Be karşılaştırması projenin ana kanıtı olduğu için **kesilmez**.

### Güncel durum (22.12.2026)

| Tamamlandı | Kalan |
|---|---|
| v0–v2, REBA, `config.yaml`, JSON özet, karşılaştırma (`analyze.py`), doğrulama aracı (`validate.py`) | Canlı Analiz'in gerçek kamerayla denenmesi |
| Kod incelemesi (10 hata) ve düzeltmeler | **Gerçek As-Is / To-Be deneyi** (3 + 3 kayıt, tüm vücut kadrajda) |
| Sade arayüz: Video Analizi + Canlı Analiz, 3 görev sorusu, duruş otomatik (docs/11) | Karşılaştırma raporu (gerçek veriyle) |
| Diz açısı ölçümü (REBA), ayak bileği görünmezse uyluk açısından tahmin | Açı doğrulaması (20 kare, gövde/boyun/kol + isteğe bağlı diz) |
| 100 otomatik test | Staj raporu ve sunum |

## 6.2 Risk Tablosu

| Risk | Olasılık | Etki | Önlem |
|---|---|---|---|
| MediaPipe kurulum veya sürüm uyumsuzluğu (Python sürümü) | Orta | Yüksek | Python 3.11 kullan, sürümü sabitle. Gerekirse Tasks API'ye geç |
| Bilek ve el noktaları gürültülü | Yüksek | Orta | "Yaklaşık" olarak etiketle, daha büyük filtre penceresi kullan, gerekirse bilek puanını config'ten sabitle |
| Gövde/kol kendi kendini örttüğünde nokta kaybı | Orta | Orta | Görünürlük eşiği, geçersiz kare oranını raporlama, kamera açısını iyileştirme |
| 2B'den ölçülemeyen faktörler puanı düşük tahmin ettirir | Kesin | Orta | Sınırlılık olarak raporla, config ile manuel girdi |
| Zaman yetersizliği | Yüksek | Yüksek | Önceliklendirilmiş kapsam (v0 → v1 → final), kesilebilir işler listesi |
| Hocanın kapsamı değiştirmesi | Orta | Orta | v0 videosunda net soru sor (bkz. 07) |
| Kişisel veri (yüz görüntüsü) | Düşük | Orta | Gönüllü onayı, video kaydı varsayılan kapalı, gerekirse yüz bulanıklaştırma |
