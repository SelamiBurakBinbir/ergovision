# 9. Prototip v2: As-Is / To-Be Karşılaştırması ve Açı Doğrulaması

> **Not (29.12.2026):** As-Is / To-Be denemesi zaman kısıtı nedeniyle staj kapsamından çıkarılmıştır. Aşağıdaki iki araç hazır ve testlidir, gerçek düzenlerle ve elle açı ölçümüyle denenmemiştir.

v2, projenin endüstri mühendisliği tarafındaki ana kanıtını üretir: **iyileştirmenin sayısal olarak gösterilmesi** (FR-16) ve **sistemin doğruluğunun ölçülmesi** (docs/05 §5.5).

| Araç | Ne yapar | Çıktı |
|---|---|---|
| `analyze.py` | As-Is ve To-Be denemelerini karşılaştırır: risk metrikleri, yüzde değişim, Cohen d, darboğaz değişimi, eklem açıları, girdi tutarlılığı kontrolü | `rapor.md`, `comparison.json`, 5 grafik (PNG) |
| `validate.py measure` | Oturumdan eşit aralıklı N kare seçer. Her karede KULAK → OMUZ → KALÇA → DİRSEK → EL BİLEĞİ noktalarına tıklarsın. Bacak görünüyorsa isteğe bağlı olarak DİZ → AYAK BİLEĞİ de tıklanır (diz doğrulaması) | `validation/validation.csv`, işaretli kare görüntüleri |
| `validate.py report` | Elle ve sistem açılarını karşılaştırır: MAE, RMSE, en büyük hata, sapma, RULA uyumu | `validation/dogrulama_raporu.md` |

CSV loguna iki sütun eklendi: `facing` ve `neck_raw_deg`. Doğrulama için gerekli. **v1 ile kaydedilen oturumlar `analyze.py` ile kullanılabilir, ama `validate.py` için oturumu v2 ile yeniden kaydetmek gerekir.**

## Deney günü iş akışı (docs/05)

```powershell
# 1) As-Is: 3 deneme x 2 dk. Kamera konumunu bantla işaretle, deneme aralarında değiştirme.
python app.py --source 0 --log out/asis_01 --save-video
python app.py --source 0 --log out/asis_02 --save-video
python app.py --source 0 --log out/asis_03 --save-video

# 2) As-Is darboğazına bak (konsol özeti / summary.json), To-Be düzenini buna göre tasarla.

# 3) To-Be: aynı kamera konumu, aynı config.yaml
python app.py --source 0 --log out/tobe_01 --save-video
python app.py --source 0 --log out/tobe_02 --save-video
python app.py --source 0 --log out/tobe_03 --save-video

# 4) Karşılaştırma raporu
python analyze.py --asis out/asis_01 out/asis_02 out/asis_03 --tobe out/tobe_01 out/tobe_02 out/tobe_03 --out out/rapor

# 5) Açı doğrulaması (20 kare, ~15 dk)
python validate.py measure --session out/asis_01 --n 20
python validate.py report --session out/asis_01
```

**Kalibrasyon tutarlılığı:** Boyun kalibrasyonu için `c` tuşunu her denemenin başında aynı nötr duruşta kullan ya da hiç kullanma. Yarı yarıya kullanmak denemeler arasında tutarsızlık yaratır.

## Doğrulama hakkında

- Mümkünse ham video kullan. Telefonla kamerayla aynı anda yandan çekim yapılabilir, ama o zaman kare numaraları uyuşmaz. En basit yol `--save-video` ile kaydedilen `overlay.mp4` üzerinde ölçmek. Bu durumda **çizili iskelete değil, anatomik noktalara** tıkla, yoksa sistemi kendisiyle karşılaştırmış olursun.
- Elle işaretlenen noktalar sistemle aynı geometri fonksiyonundan geçer. Ölçülen hata, poz tahmininin (eklem noktalarının) ve 7 karelik filtrenin hatasıdır.
- Bilek doğrulanmaz (yaklaşık değer).

## Sınırlar

- İstatistik birimi denemedir. 3'e 3 denemeyle Cohen d yalnızca kaba bir göstergedir.
- Kare bazında hipotez testi yapılmaz (otokorelasyon).
- Testlerde ve örnek raporda kullanılan veriler **sentetiktir** (`tests/synth.py`). Rapordaki sonuçlar gerçek deneylerden gelmelidir.
