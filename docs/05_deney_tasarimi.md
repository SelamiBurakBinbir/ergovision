# 5. Deney Tasarımı: As-Is / To-Be Karşılaştırması ve Doğrulama

> **Not (29.12.2026):** As-Is / To-Be denemesi zaman kısıtı nedeniyle staj kapsamından çıkarılmıştır. Bu belge, denemenin nasıl yapılacağını anlatan plandır; uygulanmamıştır.

## 5.1 Örnek Görev

Ofis veya ev ortamında tekrarlanabilir bir **masa başı montaj ya da paketleme görevi**. Örnek: kutudan parça al, montajla, karşı taraftaki kutuya koy. Hafif yük (2 kg'dan az), çevrim süresi yaklaşık 15–30 saniye.

| | **As-Is (hatalı düzen)** | **To-Be (iyileştirilmiş düzen)** |
|---|---|---|
| Çalışma yüzeyi | Alçak, kişi öne eğilir | Dirsek yüksekliğine ayarlı (yükseltici veya kitap) |
| Malzeme yeri | Uzakta, kol uzanır (üst kol fleksiyonu 45°'den fazla) | Erişim mesafesinde (üst kol 20°'den az) |
| Ekran/talimat | Aşağıda, boyun fleksiyonu 20°'den fazla | Göz hizasında |
| Beklenen darboğaz | Üst kol ve boyun | Belirgin darboğaz yok |

İyileştirmeler, As-Is oturumunun **darboğaz analizinden** türetilir. Böylece "veri → teşhis → müdahale → doğrulama" döngüsü gösterilmiş olur. Bu EM tarafının ana katkısıdır.

## 5.2 Ölçüm Protokolü

1. Kamera çalışanın yanına, yaklaşık 2–3 m uzağa, kalça-omuz yüksekliğine ve vücuda dik açıyla yerleştirilir. Konumu bantla işaretlenir, iki düzen için aynı kalır.
2. Analiz edilen taraf kameraya bakar ve `config.yaml` içinde sabitlenir.
3. Her düzen için **3 deneme × 2 dakika** kayıt alınır. Denemeler arasında 1 dakika dinlenme verilir.
4. Mümkünse 2–3 farklı denek kullanılır. Değilse tek denekle yapılır ve bu sınırlılık olarak raporlanır.
5. Yük, kas kullanımı ve kavrama parametreleri iki düzende **aynı** tutulur. Böylece yalnızca duruş etkisi ölçülür.
6. Videolar kaydedilir ve tamamen aynı yapılandırmayla offline işlenir (tekrarlanabilirlik için).

## 5.3 Metrikler

| Metrik | Açıklama |
|---|---|
| Ortalama, medyan ve P90 RULA | Zaman ağırlıklı |
| **Yüksek risk süresi %** | RULA ≥ 5 olan sürenin geçerli süreye oranı |
| Eylem seviyesi dağılımı | Seviye 1, 2, 3 ve 4'te geçen sürenin yüzdeleri |
| Bölge bazında ortalama zorlanma oranı | Darboğazın değişimi |
| Bölge bazında ortalama açılar | Örnek: üst kol fleksiyonu 62° iken 18°'e düştü |
| Geçerli kare oranı | Ölçüm kalitesi göstergesi |

## 5.4 Karşılaştırma ve Analiz

- **Yüzde iyileşme:** `(As-Is − To-Be) / As-Is × 100`, tüm metrikler için.
- **İstatistiksel karşılaştırma:** Ardışık kareler bağımsız değildir (otokorelasyon), bu yüzden kare bazında test yapılmaz. Birim olarak **deneme ortalamaları** alınır: As-Is için 3, To-Be için 3 değer. Örneklem küçük olduğu için betimsel istatistik ve etki büyüklüğü raporlanır. İstenirse Mann-Whitney U testi eklenebilir, ancak yorumda dikkatli olunur.
- **Grafikler:**
  1. Zaman serisi: RULA puanı ve zaman, As-Is ile To-Be üst üste.
  2. Yığılmış çubuk grafik: eylem seviyesi dağılımı.
  3. Bölge bazında zorlanma oranı çubuk grafiği (darboğaz karşılaştırması).

## 5.5 Doğrulama (Sistemin Kendisi)

| Test | Yöntem | Kabul |
|---|---|---|
| Birim test | Tablo A/B/C hücreleri ve eşik sınırları (örnek: 20°, 45°, 90°) | %100 geçer |
| Açı doğruluğu | 20 kare seçilir, açılar ekran görüntüsü üzerinde açıölçerle (ör. bir görüntü aracı ya da online protractor) elle ölçülür ve sistemle karşılaştırılır | MAE ≤ 10° |
| Puan doğruluğu | Aynı 20 karede RULA elle (form üzerinde) hesaplanır | ±1 içinde, en az %80 uyum |
| Filtre etkisi | Filtreli ve filtresiz puanlarda saniyedeki puan değişim sayısı karşılaştırılır | Filtreli sinyal belirgin şekilde daha kararlı |
| Determinizm | Aynı video iki kez işlenir, CSV'ler karşılaştırılır | Birebir aynı |
