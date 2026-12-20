# 8. Prototip v1: Kapsam ve Kullanım

v0'ın üzerine eklenenler (6. dokümandaki G6 öğleden sonra ve G7 işleri):

| Özellik | Gereksinim | Nerede |
|---|---|---|
| REBA puanlaması (hesaplanır, loglanır, ekranda ikinci puan olarak görünür; `--method reba` ile ana puan olur) | FR-08 | `ergonomi/reba.py` |
| `config.yaml`: görüntüden ölçülemeyen girdiler ve eşikler | FR-09 | `config.yaml`, `ergonomi/config.py` |
| Oturum özeti JSON: ortalama/medyan/P90/en yüksek puan, yüksek risk %, seviye dağılımı, geçerli kare oranı | FR-14 | `ergonomi/exposure.py`, `ergonomi/logger.py` |
| Oturum geneli darboğaz (zaman ağırlıklı) | FR-12 | `ergonomi/exposure.py` (`PartStats`) |
| Birim testleri (36 test): açı geometrisi, RULA/REBA tabloları ve eşikleri, maruziyet, filtre, analiz hattı | NFR-04 | `tests/` |
| Kod `ergonomi/` paketine bölündü | NFR-02/03 | bkz. docs/03 §3.2 |

## Kullanım

```powershell
pip install -r requirements.txt        # pyyaml eklendi
python app.py --selftest               # 36 birim testi (kamera gerekmez)
python app.py --source 0 --log out/asis_01 --save-video
python app.py --source data/tobe.mp4 --log out/tobe_01 --no-display
python app.py --source 0 --method reba
```

`--log <klasor>` verildiğinde klasörde şunlar oluşur:

- `rula_log.csv`: kare başına açılar, RULA ve REBA alt puanları, darboğaz
- `summary.json`: oturum özeti (v2'de `analyze.py` iki özeti karşılaştıracak)
- `overlay.mp4`: `--save-video` ile

## Bilinen sınırlar (v1)

- Diz açısı ölçülmez; bacak puanı `config.yaml` içindeki `legs` ve `reba_knee_adj` değerlerinden gelir.
- Statik duruş (1 dakikadan uzun) otomatik algılanmaz; `muscle_use` ve `reba_activity` elle girilir.
- Tek kamera ve yandan görünüm varsayımı sürer; omuz abdüksiyonu, burulma gibi faktörler 2B'den ölçülemez.
- RULA ve REBA tabloları kaynak çalışma sayfalarıyla hücre hücre doğrulandı (bkz. docs/04 "Doğrulama").

## v2 planı

`analyze.py` (As-Is/To-Be karşılaştırması ve grafikler), açı doğrulama tablosu, gerekirse statik duruş algısı.
