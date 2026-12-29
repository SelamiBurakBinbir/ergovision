# 11. Arayüz (Streamlit)

Komut satırı araçlarının (`app.py`, `analyze.py`, `validate.py`) hepsini tek bir tarayıcı arayüzünde toplar. Puanlama mantığı komut satırıyla aynı sınıftan gelir (`ergonomi/session.py` içindeki `AnalysisSession`). Bu yüzden aynı video iki yoldan da aynı sonucu verir. Gemini test videosunda bu kontrol edildi: ortalama RULA, seviye dağılımı ve darboğaz birebir aynı çıktı.

## Çalıştırma

```powershell
.venv\Scripts\activate
pip install -r requirements.txt      # streamlit + protobuf<5 sabitlemesi
streamlit run arayuz.py
```

Tarayıcıda `http://localhost:8501` açılır. Arayüz yalnızca bu bilgisayardan erişilebilir ve kullanım istatistiği gönderilmez (`.streamlit/config.toml`).

**Önemli:** Streamlit'i `pip install streamlit` diye tek başına kurma. Protobuf'u 5+ sürüme yükseltir ve MediaPipe bozulur. Ayrıca starlette 1.8 ve sonrası Streamlit 1.60 ile resim ve videoları gönderemiyor (grafikler boş, video açılmıyor). `requirements.txt` iki sürümü de sabitler. `tests/test_arayuz.py` içindeki `MediaServingTests` bu sorunu yakalar.

## Sayfalar

Arayüz bilerek sade tutuldu. Yalnızca iki sayfa var.

| Sayfa | Ne yapar |
|---|---|
| **Video Analizi** | Video yükle, 3 görev sorusunu cevapla, başlat. Sonuçta ortalama RULA ve REBA, en çok zorlanan bölge, risk seviyelerinin süre dağılımı, işaretli video, RULA ve REBA zaman grafikleri, bölge grafiği ve indirme düğmeleri (video, CSV, JSON) aynı ekranda görünür. |
| **Canlı Analiz** | Aynı 3 görev sorusu, Başlat ve Durdur. Kamera 0 açılır, arka uçlar (MSMF, DirectShow, varsayılan) sırayla denenir. İlk 3 saniyede nötr boyun kalibrasyonu kendiliğinden yapılır; ekranda önce kalibrasyon uyarısı, sonra kayıt süresi yazar. |

## Yerleşim

- **Sol panel:** bütün kontroller. Sayfa seçimi, video, görev bilgileri ve tek konumda Başlat / Durdur düğmesi.
- **Ana alan:** duruma göre üç görünümden biri.
  - Boş: ne yapılacağını söyleyen kısa bir açıklama.
  - Analiz sürüyor: ilerleme ve büyük önizleme (en fazla 960×600).
  - Sonuç: üstte oturum adı ve indirmeler, altında 3 kart ve RULA/REBA seviye dağılımı; solda video ve bölge grafiği, sağda RULA ve REBA grafikleri. 1440×900 ekrana kaydırmadan sığar.
- Grafiklerde imleç bir aralığın üstüne gelince puan ve süre görünür. Çizginin koptuğu yerler değerlendirilemeyen karelerdir.
- Renkler ve yazı boyutları `.streamlit/config.toml` içindeki `[theme]` bölümündedir.

As-Is/To-Be karşılaştırması (`analyze.py`) ve açı doğrulaması (`validate.py`) komut satırından çalıştırılır.

## Videodaki tablo

Yalnızca o anki kareyi anlatır (`ergonomi/overlay.py`). Oturum geneli değerler sonuç ekranındadır.

- **Üstte iki puan:** RULA (7 üzerinden) ve REBA (15 üzerinden) eşit boyuttadır. Her biri kendi risk seviyesinin rengini ve adını taşır.
- **Bölge satırları:** açı, RULA puanı ve REBA puanı. Aynı açı iki yöntemde farklı puan alabilir (ör. boyun 12°: RULA 2, REBA 1). Diz yalnızca REBA'yı etkiler ve bacak puanına ek olarak yazılır (+0, +1, +2).
- **İşaretler:** `*` ayardan gelen sabit değer, `~` tahmin, `▸` en çok zorlanan bölge. Bu bölge RULA alt puanlarına göre seçilir ve yalnızca RULA ≥ 3 iken işaretlenir.
- **Kol notu:** puan kameraya uzak koldan geliyorsa tablonun altında yazar. RULA ve REBA farklı kolları seçerse ikisi de belirtilir.

Bu tablo videoya işlenir. Eski oturumların videolarında eski tablo kalır, yenilemek için video yeniden analiz edilmelidir.

## Görev bilgileri (3 soru)

Görüntüden ölçülemeyen girdiler 15 teknik ayar yerine 3 soruyla alınır (`ergonomi/task.py`). **Duruş (oturma / ayakta) sorulmaz:** her karede uyluğun dikeyle açısından otomatik belirlenir (≥ 55° → oturuyor). Oturuyorsa REBA diz eki uygulanmaz. Bacak hiç görünmediyse ayakta kabul edilir. Çömelme görüntüde oturmaya benzediği için, çömelme içeren ayakta görevlerde `config.yaml`'da `posture: standing` yazılabilir.

| Soru | Seçenekler | RULA girdisi | REBA girdisi |
|---|---|---|---|
| İş tekrarlı mı? | Hayır / Evet | Kas kullanımı 0 / 1 | Aktivite 0 / 1 |
| Taşınan yük | < 2 kg / 2–5 kg / 5–10 kg / > 10 kg | Yük 0 / 1 / 1 / 3 | Yük 0 / 0 / 1 / 2 |
| Kavrama | İyi / Orta / Zayıf | — | Kavrama 0 / 1 / 2 |

RULA yükü "aralıklı" kabul edilir. "Statik/tekrarlı" seçeneği (+2) yükün taşınmadığı karelere de puan ekler ve riski olduğundan yüksek gösterir. Diğer tüm ayarlar `config.yaml`'dan okunur. Seçilen cevaplar her oturumun `summary.json` dosyasında `config.task` alanına yazılır.

Sabit değerler: taraf otomatik seçilir, MediaPipe modeli "Dengeli (1)" (daha doğru model gövdenin arkasındaki kolu kaçırıyordu), işaretli video her zaman kaydedilir, oturum adı videonun adından verilir (canlı: `canli_<tarih_saat>`).

## Teknik notlar

- **Durdurma:** Analiz sürerken Durdur dışındaki kontroller kilitlidir. Durdur'a basınca o ana kadarki sonuç kaydedilir ve gösterilir. Streamlit yeni betiği eskisi bitmeden başlattığı için sonuç ekranı önce kayıtların kapanmasını bekler (`wait_previous_run`).
- **Video codec'i:** İşaretli video önce H.264 (`avc1`) ile yazılır, olmazsa `mp4v`'ye düşer (`summary.json` → `video_codec`).
- **Yüklenen videolar** `data/uploads/` klasörüne kaydedilir (git dışında).
- **Canlı Analiz** gerçek kamerayla geliştirme makinesinde denenmedi.
- **Testler:** `tests/test_arayuz.py` iki sayfayı Streamlit AppTest ile çalıştırır, sonuç ekranını ve görev sorusu eşlemesini kontrol eder.

## Web sürümüne referans

Sayfa yapısı, akış ve gösterilen metrikler, ileride tarayıcıda çalışan (MediaPipe JS, GitHub Pages) sürümün taslağıdır. Ortak dosya formatı (`rula_log.csv`, `summary.json`) korunursa, web sürümünde kaydedilen oturumlar da bu araçlarla karşılaştırılabilir.
