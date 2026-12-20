# 11. Arayüz (Streamlit)

Komut satırı araçlarının (`app.py`, `analyze.py`, `validate.py`) hepsini tek bir tarayıcı arayüzünde toplar. Puanlama mantığı komut satırıyla aynı sınıftan gelir (`ergonomi/session.py` içindeki `AnalysisSession`). Bu yüzden aynı video iki yoldan da aynı sonucu verir. Gemini test videosunda bu kontrol edildi: ortalama RULA, seviye dağılımı ve darboğaz birebir aynı çıktı.

## Çalıştırma

```powershell
.venv\Scripts\activate
pip install -r requirements.txt      # streamlit + protobuf<5 sabitlemesi
streamlit run arayuz.py
```

Tarayıcıda `http://localhost:8501` açılır. Arayüz yalnızca bu bilgisayardan erişilebilir ve kullanım istatistiği gönderilmez (`.streamlit/config.toml`).

**Önemli:** Streamlit'i `pip install streamlit` diye tek başına kurma. Protobuf'u 5+ sürüme yükseltir ve MediaPipe bozulur. `requirements.txt` bu sürümü sabitler.

## Sayfalar

| Sayfa | Ne yapar |
|---|---|
| **Video Analizi** | Video yükle veya yol yaz. İşlenirken canlı önizleme ve ilerleme çubuğu görünür. Sonuçta özet kartları, işaretli video (tarayıcıda oynar, H.264), RULA zaman grafiği, darboğaz grafiği ve CSV/JSON/MP4 indirme düğmeleri çıkar. |
| **Canlı Analiz** | Bilgisayar kamerasıyla canlı analiz. Başta 3 saniye nötr duruşla otomatik boyun kalibrasyonu yapılabilir. "Durdur" ile biter ve oturum kaydedilir. |
| **Oturumlar** | `out/` altındaki kayıtlı oturumların tablosu ve seçilen oturumun ayrıntıları. |
| **Karşılaştırma** | As-Is ve To-Be oturumlarını seç → `analyze.py` ile aynı rapor ve grafikler sayfada gösterilir, indirilebilir. Raporlar `out/_raporlar/<ad>/` altına yazılır. |
| **Doğrulama** | `validate.py measure` tıklama penceresini ayrı bir pencerede açar. Bitince rapor oluşturulur ve sayfada gösterilir. |
| **Ayarlar** | Analiz ayarları ve görüntüden ölçülemeyen girdiler (kas kullanımı, yük, kavrama...). Değişiklikler bu tarayıcı oturumunda geçerlidir ve her oturumun `summary.json` dosyasına yazılır. `config.yaml` değişmez. Ayarlar YAML olarak indirilebilir. |

## Teknik notlar

- **Durdurma:** Analiz sürerken sayfadaki herhangi bir düğmeye basmak işlemi durdurur. O ana kadarki sonuç kaydedilir ve özette `interrupted: true` yazar.
- **Video codec'i:** İşaretli video önce H.264 (`avc1`) ile yazılır, olmazsa `mp4v`'ye düşer. Kullanılan codec `summary.json` içinde `video_codec` alanında yazar. `mp4v` tarayıcıda oynamaz, indirip oynatıcıda açmak gerekir.
- **Yüklenen videolar** `data/uploads/` klasörüne kaydedilir (git dışında).
- **Doğrulama penceresi** OpenCV penceresidir. Tarayıcının arkasında açılabilir, görev çubuğundan bul.
- **Canlı Analiz** gerçek kamerayla geliştirme makinesinde denenmedi. Komut satırındaki kamera kodu ile aynı açma fonksiyonunu kullanır.
- **Testler:** `tests/test_arayuz.py`, her sayfayı Streamlit AppTest ile çalıştırır. Karşılaştırma raporunun oluştuğunu ve Ayarlar'ın `config.yaml`'ı değiştirmediğini kontrol eder.

## Web sürümüne referans

Sayfa yapısı, akış ve gösterilen metrikler, ileride tarayıcıda çalışan (MediaPipe JS, GitHub Pages) sürümün taslağıdır. Ortak dosya formatı (`rula_log.csv`, `summary.json`) korunursa, web sürümünde kaydedilen oturumlar da bu araçlarla karşılaştırılabilir.
