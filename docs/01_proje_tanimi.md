# 1. Proje Tanımı ve Kapsam Belgesi

## 1.1 Problem

İşle ilgili kas-iskelet sistemi rahatsızlıkları (KİSR), imalat ve montaj hatlarında en sık görülen iş sağlığı sorunlarındandır. Uygunsuz duruşu değerlendirmek için kullanılan RULA ve REBA yöntemleri bugün çoğunlukla **elle ve anlık gözlemle** uygulanır:

- Değerlendirici birkaç kareye bakıp puan verir, bu yüzden sonuç **öznel** olur ve kişiden kişiye değişir.
- Yöntem tek bir anı puanlar. Çalışanın vardiya boyunca **ne kadar süre** riskli duruşta kaldığı ölçülmez.
- Bir iyileştirmenin (masa yüksekliği, malzeme yeri vb.) işe yarayıp yaramadığı genellikle **sayıyla kanıtlanmaz**.

## 1.2 Amaç

Kamera görüntüsünden insan iskeletini çıkaran, eklem açılarını **deterministik** RULA/REBA kurallarıyla puanlayan bir sistem geliştirmek. Sistem:

1. anlık risk puanını hesaplar,
2. yüksek riskte geçen süre yüzdesini (maruziyet) hesaplar,
3. en çok zorlanan uzvu (darboğaz) belirler.

> **Not (29.12.2026):** As-Is / To-Be denemesi zaman kısıtı nedeniyle staj kapsamından çıkarılmıştır. Başlangıçtaki dördüncü amaç buydu. Karşılaştırma programı (`analyze.py`) hazırdır, gerçek düzenlerle denenmemiştir.

## 1.3 Disiplinlerin Katkısı

| Bilgisayar Mühendisliği | Endüstri Mühendisliği |
|---|---|
| Poz tahmini ile 33 eklem noktasının çıkarılması (MediaPipe Pose) | RULA/REBA kurallarının açı eşiklerine ve tablolara dönüştürülmesi |
| Vektör geometrisiyle eklem açılarının hesaplanması | Maruziyet metriği: yüksek riskte geçen süre yüzdesi |
| Kayan ortalama ile gürültü filtreleme, düşük güvenilirlikli karelerin elenmesi | Darboğaz analizi: en çok zorlanan vücut bölgesi |
| Gerçek zamanlı ekran üstü gösterim, video kaydı, CSV/JSON loglama | Görev bilgilerinin (yük, tekrar, kavrama) puana yansıtılması |
| Komut satırı arayüzü, yapılandırma dosyası, test | Sonuçların yorumlanması |

## 1.4 Kapsam

**Kapsam içi**
- Tek kamera ve tek kişi, 2B analiz (kamera çalışana yandan bakar, sagital düzlem).
- Kaynak olarak canlı web kamerası veya `.mp4` dosyası.
- RULA (ana yöntem) ve REBA (ikinci yöntem) puanlaması.
- Kare bazında CSV logu, oturum özetini veren JSON, isteğe bağlı işaretli video çıktısı.

**Kapsam dışı**
- As-Is / To-Be denemesi (29.12.2026'da çıkarıldı).
- 3B poz tahmini, birden fazla kamera, birden fazla kişiyi aynı anda takip.
- Kuvvet/yük ölçümü. Yük ve kas kullanımı değerleri kullanıcıdan **yapılandırma parametresi** olarak alınır.
- Bilek dönmesi, omuz abdüksiyonu, gövde burulması gibi 2B görüntüden güvenilir ölçülemeyen hareketlerin otomatik tespiti. Bunlar varsayılan değer veya manuel girdi olarak ele alınır.
- Klinik veya hukuki geçerliliği olan bir ölçüm aracı. Sistem bir **karar destek** prototipidir.

## 1.5 Başarı Ölçütleri

| Ölçüt | Hedef |
|---|---|
| Gerçek zamanlı çalışma | Dizüstü CPU'da en az 15 FPS |
| Açı doğruluğu | Elle ölçülen açılara göre ortalama mutlak hata (MAE) en fazla 10° (seçilmiş kareler üzerinde) |
| Puan tutarlılığı | Seçilmiş karelerde otomatik RULA ile elle hesaplanan RULA arasında en fazla ±1 fark |
| Tekrarlanabilirlik | Aynı video iki kez işlendiğinde aynı sonucun çıkması (deterministik) |

Açı doğruluğu ve puan tutarlılığı ölçülmemiştir; ikisi de gelecek çalışma olarak bırakılmıştır.

## 1.6 Varsayımlar ve Kısıtlar

- Proje süresi 2 hafta, geliştirici tek kişi.
- Kamera çalışana yaklaşık dik açıyla yandan bakar ve analiz edilen taraf (sağ veya sol) kameraya dönüktür.
- Ortam ışığı yeterlidir ve çalışanın vücudu büyük ölçüde görünür durumdadır.
- Denekler gönüllüdür ve kayıtlar yalnızca proje amacıyla kullanılır (KVKK: yüz bulanıklaştırma seçeneği önerilir).
