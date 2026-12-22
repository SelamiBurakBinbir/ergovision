# 4. RULA / REBA Puanlama Kuralları Spesifikasyonu

Bu doküman, açılardan puana geçişi sağlayan **deterministik** kuralların tek kaynağıdır. Kod (`rula.py`, `reba.py`) bu dokümana birebir uymalıdır.

Kaynaklar:
- McAtamney, L., & Corlett, E. N. (1993). *RULA: a survey method for the investigation of work-related upper limb disorders.* Applied Ergonomics, 24(2), 91–99.
- Hignett, S., & McAtamney, L. (2000). *Rapid Entire Body Assessment (REBA).* Applied Ergonomics, 31(2), 201–205.

## Doğrulama (21.12.2026)

Bu dokümandaki ve koddaki (`ergonomi/rula.py`, `ergonomi/reba.py`) tüm tablolar, Alan Hedge'in orijinal makalelere dayanarak hazırladığı çalışma sayfalarıyla **hücre hücre karşılaştırıldı. Fark bulunmadı.**

| Tablo | Hücre | Sonuç |
|---|---|---|
| RULA Tablo A | 18 × 8 = 144 | Birebir aynı |
| RULA Tablo B | 6 × 12 = 72 | Birebir aynı |
| RULA Tablo C | 8 × 7 = 56 | Birebir aynı |
| REBA Tablo A | 5 × 12 = 60 | Birebir aynı |
| REBA Tablo B | 6 × 6 = 36 | Birebir aynı |
| REBA Tablo C | 12 × 12 = 144 | Birebir aynı |

Karşılaştırma kaynakları:
- RULA Employee Assessment Worksheet (Ergonomics Plus; A. Hedge'in çalışma sayfası, McAtamney & Corlett 1993'e dayanır): https://ergo-plus.com/wp-content/uploads/RULA.pdf
- REBA Employee Assessment Worksheet (Ergonomics Plus; A. Hedge, Hignett & McAtamney 2000'e dayanır): https://ergo-plus.com/wp-content/uploads/REBA.pdf
- NCSU Ergonomics Center, RULA Quick Reference Tables 2020: https://www.ergocenter.ncsu.edu/wp-content/uploads/sites/18/2020/07/RULA-Quick-Reference-Tables-2020.pdf

**Sınırlılık:** Orijinal makalelerin tam metnine (Applied Ergonomics, ücretli) erişilemedi. Karşılaştırma, makaleleri kaynak gösteren ve yaygın olarak kullanılan çalışma sayfalarıyla yapıldı. Üniversite kütüphanesinden makalelere erişilebiliyorsa son bir kontrol önerilir.

**Kaynaklar arası farklar ve verilen kararlar:**

| Konu | Hedge çalışma sayfası | Diğer kaynak / orijinal yöntem | Projede |
|---|---|---|---|
| RULA kas kullanımı: "statik" süresi | "> 10 dakika" | NCSU 2020 ve Cornell ders notu: "> 1 dakika" (McAtamney & Corlett 1993'e atıfla) | **> 1 dakika** |
| REBA boyun 1 puan aralığı | Görselde "10–20°" etiketi | Yöntem metni: 0–20° fleksiyon = 1, > 20° veya ekstansiyon = 2 | **0–20° = 1** |
| REBA gövde ekstansiyonu | Görselde yalnızca "ekstansiyon +2" | Orijinal yöntem: 0–20° ekst. = 2, > 20° ekst. = 3 | **> 20° ekst. = 3** |
| RULA yük +3 | "> 10 kg veya tekrarlı veya darbeli" | Orijinal: "10 kg+ statik/tekrarlı veya darbe/ani kuvvet" | Kullanıcı girdisi (`load_force`), açıklama buna göre |

---

## 4.1 RULA

### Grup A: Kol ve Bilek

**Üst kol**
| Açı | Puan |
|---|---|
| 20° ekstansiyon ile 20° fleksiyon arası | 1 |
| 20°'den fazla ekstansiyon | 2 |
| 20°–45° fleksiyon | 2 |
| 45°–90° fleksiyon | 3 |
| 90°'den fazla fleksiyon | 4 |

Düzeltmeler: omuz kalkık **+1**, kol abdüksiyonda **+1**, kol destekli veya kişi yaslanıyor **−1**.
→ *2B'de ölçülemez: varsayılan 0, `config.yaml` içinden verilebilir.*

**Ön kol (dirsek fleksiyonu)**
| Açı | Puan |
|---|---|
| 60°–100° | 1 |
| 60°'den az veya 100°'den fazla | 2 |

Düzeltme: kol vücut orta hattını geçiyor veya yana açık **+1** (*varsayılan 0*).

**Bilek**
| Açı | Puan |
|---|---|
| Nötr (yaklaşık 0°) | 1 |
| 0°–15° fleksiyon/ekstansiyon | 2 |
| 15°'den fazla | 3 |

Düzeltme: radyal/ulnar sapma **+1** (*varsayılan 0*). Nötr bölge için tolerans ±5° alınır.

**Bilek dönmesi:** orta aralıkta 1, uç noktaya yakın 2 (*2B'de ölçülemez, varsayılan 1*).

**Tablo A** (satır: üst kol, ön kol; sütun: bilek 1–4, her biri için bilek dönmesi 1/2)

| Üst kol | Ön kol | B1 D1 | B1 D2 | B2 D1 | B2 D2 | B3 D1 | B3 D2 | B4 D1 | B4 D2 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 2 | 2 | 2 | 2 | 3 | 3 | 3 |
| 1 | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 3 | 3 |
| 1 | 3 | 2 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |
| 2 | 1 | 2 | 3 | 3 | 3 | 3 | 4 | 4 | 4 |
| 2 | 2 | 3 | 3 | 3 | 3 | 3 | 4 | 4 | 4 |
| 2 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 5 | 5 |
| 3 | 1 | 3 | 3 | 4 | 4 | 4 | 4 | 5 | 5 |
| 3 | 2 | 3 | 4 | 4 | 4 | 4 | 4 | 5 | 5 |
| 3 | 3 | 4 | 4 | 4 | 4 | 4 | 5 | 5 | 5 |
| 4 | 1 | 4 | 4 | 4 | 4 | 4 | 5 | 5 | 5 |
| 4 | 2 | 4 | 4 | 4 | 4 | 4 | 5 | 5 | 5 |
| 4 | 3 | 4 | 4 | 4 | 5 | 5 | 5 | 6 | 6 |
| 5 | 1 | 5 | 5 | 5 | 5 | 5 | 6 | 6 | 7 |
| 5 | 2 | 5 | 6 | 6 | 6 | 6 | 7 | 7 | 7 |
| 5 | 3 | 6 | 6 | 6 | 7 | 7 | 7 | 7 | 8 |
| 6 | 1 | 7 | 7 | 7 | 7 | 7 | 8 | 8 | 9 |
| 6 | 2 | 8 | 8 | 8 | 8 | 8 | 9 | 9 | 9 |
| 6 | 3 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 |

**Skor A** = Tablo A değeri + kas kullanımı (statik duruş 1 dakikadan uzun veya dakikada 4'ten fazla tekrar ise **+1**) + yük/kuvvet (2 kg'dan az ve aralıklı: **0**, 2–10 kg aralıklı: **+1**, 2–10 kg statik/tekrarlı: **+2**, 10 kg'dan fazla veya darbeli: **+3**).

### Grup B: Boyun, Gövde, Bacak

**Boyun**
| Açı | Puan |
|---|---|
| 0°–10° fleksiyon | 1 |
| 10°–20° fleksiyon | 2 |
| 20°'den fazla fleksiyon | 3 |
| Ekstansiyon | 4 |

Düzeltmeler: boyun dönük **+1**, yana eğik **+1** (*varsayılan 0*).

**Gövde**
| Açı | Puan |
|---|---|
| Dik (yaklaşık 0°) veya oturuşta iyi destekli | 1 |
| 0°–20° fleksiyon | 2 |
| 20°–60° fleksiyon | 3 |
| 60°'den fazla fleksiyon | 4 |

Düzeltmeler: gövde burulmuş **+1**, yana eğik **+1** (*varsayılan 0*). Dik kabulü için tolerans ±5°.

**Bacak:** destekli ve dengeli **1**, değilse **2** (*config, varsayılan 1*).

**Tablo B** (satır: boyun; sütun: gövde 1–6, her biri için bacak 1/2)

| Boyun | G1 B1 | G1 B2 | G2 B1 | G2 B2 | G3 B1 | G3 B2 | G4 B1 | G4 B2 | G5 B1 | G5 B2 | G6 B1 | G6 B2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 3 | 2 | 3 | 3 | 4 | 5 | 5 | 6 | 6 | 7 | 7 |
| 2 | 2 | 3 | 2 | 3 | 4 | 5 | 5 | 5 | 6 | 7 | 7 | 7 |
| 3 | 3 | 3 | 3 | 4 | 4 | 5 | 5 | 6 | 6 | 7 | 7 | 7 |
| 4 | 5 | 5 | 5 | 6 | 6 | 7 | 7 | 7 | 7 | 7 | 8 | 8 |
| 5 | 7 | 7 | 7 | 7 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| 6 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 9 | 9 | 9 | 9 | 9 |

**Skor B** = Tablo B değeri + kas kullanımı + yük/kuvvet (Grup A ile aynı kurallar).

### Tablo C: Nihai RULA Puanı

| Skor A \ Skor B | 1 | 2 | 3 | 4 | 5 | 6 | 7+ |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 2 | 3 | 3 | 4 | 5 | 5 |
| 2 | 2 | 2 | 3 | 4 | 4 | 5 | 5 |
| 3 | 3 | 3 | 3 | 4 | 4 | 5 | 6 |
| 4 | 3 | 3 | 3 | 4 | 5 | 6 | 6 |
| 5 | 4 | 4 | 4 | 5 | 6 | 7 | 7 |
| 6 | 4 | 4 | 5 | 6 | 6 | 7 | 7 |
| 7 | 5 | 5 | 6 | 6 | 7 | 7 | 7 |
| 8+ | 5 | 5 | 6 | 7 | 7 | 7 | 7 |

### RULA Eylem Seviyeleri

| Puan | Seviye | Anlamı | Renk |
|---|---|---|---|
| 1–2 | 1 | Kabul edilebilir | Yeşil |
| 3–4 | 2 | İleri inceleme gerekli, değişiklik gerekebilir | Sarı |
| 5–6 | 3 | Kısa sürede inceleme ve değişiklik gerekli | Turuncu |
| 7 | 4 | Hemen inceleme ve değişiklik gerekli | Kırmızı |

**Yüksek risk tanımı (maruziyet için):** RULA ≥ 5, yani eylem seviyesi 3 ve üzeri.

---

## 4.2 REBA

**Gövde:** dik 1, 0°–20° fleksiyon veya ekstansiyon 2, 20°–60° fleksiyon veya 20°'den fazla ekstansiyon 3, 60°'den fazla fleksiyon 4. Burulma veya yana eğilme +1.
**Boyun:** 0°–20° fleksiyon 1, 20°'den fazla fleksiyon veya ekstansiyon 2. Burulma veya yana eğilme +1.
**Bacak:** iki ayak üzerinde, yürüme veya oturma 1, tek ayak veya dengesiz 2. Diz fleksiyonu 30°–60° ise +1, 60°'den fazlaysa +2 (oturmuyorsa).

*Uygulamada:* Diz açısı kameraya yakın bacakta kalça, diz ve ayak bileği noktaları görünürse her karede ölçülür (`knee_deg`), kullanılan ek `reba_knee_adj` sütununa yazılır. Oturma/ayakta durumu her karede uyluk açısından otomatik belirlenir (uyluk dikeyle ≥ 55° → oturuyor); oturuyorsa ek uygulanmaz. Çömelme oturmaya benzer, bu yüzden çömelme içeren görevlerde `config.yaml` → `posture: standing` kullanılabilir. Ayak bileği kadraj dışındaysa diz açısı uyluğun dikeyle yaptığı açıdan **alt sınır** olarak tahmin edilir (ayak yerdeyken baldır dikey veya öne eğik olduğundan gerçek diz açısı bu değerden küçük olamaz; çömelmede eksik tahmin edebilir). Panelde `~` ile, CSV'de `knee_src = estimated` ile işaretlenir. Diz de görünmüyorsa `config.yaml`'daki `reba_knee_adj` kullanılır (`knee_src = config`); kare yine geçerli sayılır.
**Üst kol:** 20° ekstansiyon ile 20° fleksiyon arası 1, 20°'den fazla ekstansiyon veya 20°–45° fleksiyon 2, 45°–90° fleksiyon 3, 90°'den fazla 4. Abdüksiyon veya rotasyon +1, omuz kalkık +1, destekli −1.
**Ön kol:** 60°–100° ise 1, değilse 2.
**Bilek:** 0°–15° ise 1, 15°'den fazlaysa 2. Yana sapma veya dönme varsa +1 (tek sefer; kodda `wrist_deviation = 1` veya `wrist_twist = 2`).

**Tablo A** (satır: gövde; sütun: boyun 1–3, her biri için bacak 1–4)

| Gövde | N1 L1 | N1 L2 | N1 L3 | N1 L4 | N2 L1 | N2 L2 | N2 L3 | N2 L4 | N3 L1 | N3 L2 | N3 L3 | N3 L4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 2 | 3 | 4 | 1 | 2 | 3 | 4 | 3 | 3 | 5 | 6 |
| 2 | 2 | 3 | 4 | 5 | 3 | 4 | 5 | 6 | 4 | 5 | 6 | 7 |
| 3 | 2 | 4 | 5 | 6 | 4 | 5 | 6 | 7 | 5 | 6 | 7 | 8 |
| 4 | 3 | 5 | 6 | 7 | 5 | 6 | 7 | 8 | 6 | 7 | 8 | 9 |
| 5 | 4 | 6 | 7 | 8 | 6 | 7 | 8 | 9 | 7 | 8 | 9 | 9 |

**Skor A** = Tablo A + yük/kuvvet (5 kg'dan az: 0, 5–10 kg: 1, 10 kg'dan fazla: 2; ani veya darbeli kuvvet +1).

**Tablo B** (satır: üst kol; sütun: ön kol 1–2, her biri için bilek 1–3)

| Üst kol | Ö1 B1 | Ö1 B2 | Ö1 B3 | Ö2 B1 | Ö2 B2 | Ö2 B3 |
|---|---|---|---|---|---|---|
| 1 | 1 | 2 | 2 | 1 | 2 | 3 |
| 2 | 1 | 2 | 3 | 2 | 3 | 4 |
| 3 | 3 | 4 | 5 | 4 | 5 | 5 |
| 4 | 4 | 5 | 5 | 5 | 6 | 7 |
| 5 | 6 | 7 | 8 | 7 | 8 | 8 |
| 6 | 7 | 8 | 8 | 8 | 9 | 9 |

**Skor B** = Tablo B + kavrama (iyi 0, orta 1, kötü 2, kabul edilemez 3; *config*).

**Tablo C** (satır: Skor A; sütun: Skor B)

| A\B | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 1 | 2 | 3 | 3 | 4 | 5 | 6 | 7 | 7 | 7 |
| 2 | 1 | 2 | 2 | 3 | 4 | 4 | 5 | 6 | 6 | 7 | 7 | 8 |
| 3 | 2 | 3 | 3 | 3 | 4 | 5 | 6 | 7 | 7 | 8 | 8 | 8 |
| 4 | 3 | 4 | 4 | 4 | 5 | 6 | 7 | 8 | 8 | 9 | 9 | 9 |
| 5 | 4 | 4 | 4 | 5 | 6 | 7 | 8 | 8 | 9 | 9 | 9 | 9 |
| 6 | 6 | 6 | 6 | 7 | 8 | 8 | 9 | 9 | 10 | 10 | 10 | 10 |
| 7 | 7 | 7 | 7 | 8 | 9 | 9 | 9 | 10 | 10 | 11 | 11 | 11 |
| 8 | 8 | 8 | 8 | 9 | 10 | 10 | 10 | 10 | 10 | 11 | 11 | 11 |
| 9 | 9 | 9 | 9 | 10 | 10 | 10 | 11 | 11 | 11 | 12 | 12 | 12 |
| 10 | 10 | 10 | 10 | 11 | 11 | 11 | 11 | 12 | 12 | 12 | 12 | 12 |
| 11 | 11 | 11 | 11 | 11 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 |
| 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 |

**REBA puanı** = Tablo C + aktivite (1 dakikadan uzun statik duruş +1, dakikada 4'ten fazla küçük aralıklı tekrar +1, ani ve büyük duruş değişimi +1).

| REBA | Risk | Eylem |
|---|---|---|
| 1 | İhmal edilebilir | Gerekmez |
| 2–3 | Düşük | Gerekebilir |
| 4–7 | Orta | Gerekli |
| 8–10 | Yüksek | Kısa sürede gerekli |
| 11–15 | Çok yüksek | Hemen gerekli |

**Yüksek risk tanımı:** REBA ≥ 8.

---

## 4.3 2B Kamera Varsayımları (Sınırlılıklar)

| Faktör | 2B'den ölçülebilir mi? | Uygulama |
|---|---|---|
| Gövde, boyun, üst kol, dirsek ve diz fleksiyonu | Evet (sagital düzlemde) | Otomatik |
| Bilek fleksiyonu | Kısmen (el noktaları gürültülü) | Otomatik, "yaklaşık" etiketiyle |
| Omuz abdüksiyonu, burulma, yana eğilme, bilek sapması/dönmesi | Hayır | `config.yaml` (varsayılan 0) |
| Yük/kuvvet, kavrama, kas kullanımı | Hayır | `config.yaml` |
| Statik duruş (1 dakikadan uzun) | Evet (zaman serisinden) | v1: açı değişimi 1 dakika boyunca belirli bir eşiğin altında kalırsa +1 |

Bu sınırlılıklar raporda açıkça belirtilir. Bu varsayımlar puanı genellikle **düşük tahmin** etme yönündedir.
