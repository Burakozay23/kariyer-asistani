# Kariyer Analiz Asistanı: Faz Planı

> Bu dosya projenin yol haritasıdır. Claude her işe başlamadan önce okur ve iş bitince günceller.
> Kullanıcı (proje sahibi) buradan neyin yapıldığını, neyin sırada olduğunu görür. Yanlış bir şey görürse düzeltir.
> **Kural:** Bir fazdan diğerine kullanıcı onayı olmadan geçilmez. Faz içindeki adımlar da sırayla gider.

Durum işaretleri: ✅ tamam · 🔄 devam ediyor · ⏸️ kullanıcı kararı bekliyor · ⏳ başlamadı

---

## Neredeyiz?

| Faz | Ad | Durum |
|---|---|---|
| 0 | Temel kararlar ve kapsam | ✅ |
| 1 | Pazar verisi (iş ilanları) | 🔄 büyük kısmı tamam, eksikler var |
| 2 | Müfredat ve ders→beceri köprüsü | ✅ |
| 3 | Öğrenci şeması ve altın tohum öğrenciler | ✅ (küçük eksikler Faz 4'te kapanacak) |
| 4 | Çekirdek karşılaştırma motoru (kural tabanlı) | 🔄 **ŞU AN BURADAYIZ**: v1 bitti, kullanıcı incelemesi bekleniyor |
| 5 | Sentetik öğrenci üreteci | ⏳ |
| 6 | Kanıt çıkarıcı (yerel LLM) | ⏳ |
| 7 | Etiketleme ve toplu değerlendirme | ⏳ |
| 8 | ML skorlayıcı ve kalibrasyon | ⏳ |
| 9 | Rapor ve anlatıcı (öğrenciye çıktı) | ⏳ |
| 10 | Kariyer dijital ikizi (uzun vade) | ⏳ |

**Dikey kesit:** Faz 1 → 7 projenin ilk "uçtan uca çalışan ince dilimi". Benzetme: önce bütün binayı değil, tek bir
odayı temelden çatıya kadar bitirip içinde yaşanabildiğini göstermek. Faz 8-10 bu oda çalıştıktan sonra genişletmedir.

---

## Genel mimari (sistem bittiğinde nasıl çalışacak)

```
 ÖĞRENCİ BELGELERİ                         İŞ İLANLARI
 (transkript, GitHub, CV,                  (ilanlar.json)
  staj, proje, hoca yorumu)                     │
        │                                       ▼
        ▼                               PAZAR BEKLENTİSİ
 [Faz 6] KANIT ÇIKARICI                  rol başına must/nice,
  yerel LLM + embedding                  çekirdek/stack, beklenen seviye
  → kanıt nesneleri                             │
  (beceri, seviye 0-4, kaynak, güven)           │
        │                                       │
        ├── ders kanıtları ◄── [Faz 2] müfredat + ders→beceri eşlemesi
        ▼                                       ▼
 [Faz 4] KARŞILAŞTIRMA MOTORU  ◄────────────────┘
  beceri seviyesi ↔ ilan beklentisi → karşılama oranı, eksik listesi
        │
        ▼
 [Faz 8] ML SKORLAYICI (monotonik)  ── kural motoru yanında "alarm" olarak kalır
        │
        ▼
 [Faz 9] ANLATICI (yerel LLM): sayıları DEĞİŞTİREMEZ, sadece açıklar
        │
        ▼
 BECERİ BOŞLUĞU RAPORU: "çekirdekte %X hazırsın, şu stack becerileri eksik, şu adımları at"
```

Öğrenci verisi KVKK açısından hassas olduğu için öğrenci verisine dokunan her model **yerelde** (Ollama) çalışır.
Bulut modelleri sadece kurgusal veriyle (sentetik/altın tohum) kullanılabilir.

---

## Faz 0: Temel kararlar ve kapsam ✅

**Amaç:** Ne inşa ettiğimizi ve neyi inşa etmediğimizi netleştirmek.
**Neden:** Temeli belirsiz bir binanın her katı eğri çıkar.

Verilen kararlar (ayrıntısı CLAUDE.md'de):
- Çıktı "iş bulur / bulamaz" değil, **kanıta dayalı beceri boşluğu + hazırlık raporu**.
- Pratik kanıt (GitHub, proje, staj) ders notundan ağır basar.
- Ana roller: **AI, backend, IT destek**. Frontend ve mobil yedekte, fullstack yardımcı.
- Beceriler iki katmanlı: **çekirdek** (git, sql, rest...) ve **stack** (Spring, React...).
- Skorlama sonunda ML olacak. Etiketi kural motoru yazmayacak (model onu taklit eder). Etiketler LLM yargıçlardan gelir.
- Öğrenci verisi sentetik üretilecek; gizli değişkenler + 6 arketip karışımı.
- Yerel çalışma, 8 GB VRAM, Ollama modelleri.

---

## Faz 1: Pazar verisi (iş ilanları) 🔄

**Amaç:** "Piyasa ne istiyor?" sorusunun cevabını gerçek ilanlardan çıkarmak.
**Neden:** Boşluğu ölçmek için önce hedefi bilmek gerekir. Hedef yanlışsa rapor da yanlış olur.

Tamamlananlar:
- [x] İlan şeması v2.3 (beceri, katman, kategori, öncelik, beklenen seviye, alternatif grubu, taraf)
- [x] 42 ilan (ai 10, backend 10, it_destek 8, fullstack 6, mobil 5, frontend 2, karma 1), 181 beceri → `veri/ilanlar.json`
- [x] Doğrulama → `python -m kariyer.dogrulama ilanlar`
- [x] Kullanıcı için etiket sözlüğü → `belgeler/siniflandirma_sozlugu.txt` (üretici: `araclar/sozluk_uret.py`)
- [x] Seviye kuralları kesinleşti (0-2 yıl junior, strong/güçlü = ileri)

Kalanlar:
- [ ] Rol başına en az 12-15 ilan (IT destek 8'de, backend'de junior/staj ilanı az) — *kullanıcı ilan getirdikçe*
- [ ] ⏸️ Beceri adı birleştirme kararı: 3 API becerisi (`rest_api_tasarim` / `rest_api_entegrasyon` / `api_entegrasyon`), 2 Redis becerisi
- [ ] "Pazar beklentisi" dosyası: becerileri ilan sıklığına göre must/nice/çekirdek olarak sınıflandıran tablo (kodla)

**Bitti sayılır:** 3 ana rolün her birinde ≥12 ilan, isim çakışmaları çözülmüş, pazar beklentisi tablosu üretilmiş.

---

## Faz 2: Müfredat ve ders→beceri köprüsü ✅

**Amaç:** Transkriptteki bir dersin hangi ilan becerisine kanıt sayılacağını bilmek.
**Neden:** "Veritabanı dersinden AA" bilgisinin "SQL becerisi var" anlamına gelmesi için bir köprü gerekir.

- [x] AKÜ Bilgisayar Mühendisliği müfredatı (82 ders, 421 kazanım), herkese açık Bilgi Paketi'nden → `veri/mufredat/aku_bilmuh_dersler.json`, `araclar/mufredat_cek.py`
- [x] Ders → beceri eşlemesi (48 ders, 120 satır; seviye, dayanak, güven) → `veri/mufredat/ders_beceri_eslesme.json` (kaynak veri), doğrulama `python -m kariyer.dogrulama eslesme`
- [x] Müfredat boşluk analizi: Git, Docker, CI/CD, Linux, ITIL gibi beceriler zorunlu derslerde yok → `belgeler/ders_beceri_tablosu.txt`
- [x] Bilgi Paketi'ndeki 9 bozuk ders sayfası işaretlendi
- [ ] (İsteğe bağlı) Kullanıcının eşlemeyi gözden geçirmesi

---

## Faz 3: Öğrenci şeması ve altın tohum öğrenciler ✅

**Amaç:** Bir öğrencinin sistemde nasıl temsil edileceğini belirlemek ve elle yazılmış örneklerle şemayı test etmek.
**Neden:** Sentetik veri üretmeden önce bir cetvel lazım. Altın tohumlar "gerçekçi öğrenci neye benzer" sorusunun cevabı.

- [x] Öğrenci şeması ogrenci-0.1: gizli değişkenler → belgeler → altın kanıtlar → `belgeler/sema_aciklama.txt`
- [x] 5 kurgusal altın tohum öğrenci → `veri/ogrenci/altin_tohum.json` (depoda yok)
- [x] Öğrenci doğrulayıcı (ön koşul, dönem, kanıt referansı kontrolleri) → `python -m kariyer.dogrulama ogrenci`
- [x] Kör etiketleme paketi ve prompt (gizli bilgiler çıkarılmış) → `python -m kariyer.etiketleme`, `belgeler/etiketleme_promptu.txt`
- [x] 2 LLM yargıç etiketi: Gemini ve GPT-6 (aralarında kappa 0,94) → `veri/ogrenci/yargic_etiketleri/` (depoda yok)
- [x] Kullanıcı kararı: referans etiket = iki yargıcın puanı (kullanıcı kendi puanını vermeyecek)

Bilinen eksikler (Faz 4 v1'de kapanacak):
- [ ] Altın kanıtlarda boşluk: ör. alt_005'in stajındaki SQL ve REST kanıtı yazılmamış
- [ ] Altın tohumlar uç profiller; "orta" (puan 2) öğrenci yok → Faz 5'te bilinçli üretilecek
- [ ] ⏸️ `python_pratik` gizli değişkeninin adı `kodlama_pratigi` olsun mu?

---

## Faz 4: Çekirdek karşılaştırma motoru (kural tabanlı) 🔄 ← ŞU AN BURADAYIZ

**Amaç:** Öğrencinin kanıtlarını ilan gereksinimleriyle karşılaştırıp rol başına hazırlık puanı ve eksik listesi üretmek.
**Neden:** Bu, sistemin kalbi. ML gelse bile bu motor "alarm" olarak kalır: ML saçmalarsa bu motorla çelişir, fark ederiz.

Benzetme: terzi provası. Öğrencinin ölçüsü (kanıtlar) ile kalıbın ölçüsü (ilan) karşılaştırılır; nerede bol, nerede dar görülür.

Tamamlananlar (v0):
- [x] Ders kanıtları otomatik üretiliyor (transkript + ders→beceri eşlemesi)
- [x] Kanıt birleştirme: beceri başına en güçlü kanıt (kaynak ağırlığı: GitHub/iş > staj > proje > ders > CV beyanı)
- [x] İlan karşılama oranı: "X veya Y" grupları, must/nice, staj/junior ağırlığı
- [x] 0-4 puan + en çok puan kaybettiren eksikler, çekirdek/stack ayrı (v0, git geçmişinde)
- [x] Yargıçlarla karşılaştırma: 15 kararın 10'u yakın, kappa ≈ 0,69 → `python -m kariyer.degerlendirme motor`

Bulunan sorunlar:
1. En hazır öğrencileri 1-2 puan düşük veriyor (sıralama doğru, seviye düşük).
2. Çekirdek beceriler roller arasında taşıyor: Java geliştiricisi AI'de puan alıyor (yargıçlar 0 diyor).
3. Altın kanıt boşlukları yanlış "eksik" üretiyor.

v1 (2026-12-09) → `kariyer/motor.py`, çıktı `cikti/motor_rapor.txt`:
- [x] Altın kanıt boşlukları bir kuralla dolduruldu: stajdaki her teknoloji/görev ve her anlamlı repo için kanıt yazılır. Kör paket değişmedi, yani yargıç etiketleri hâlâ geçerli.
- [x] İlan bazlı değerlendirme: rol puanı = öğrenciye **en uygun 3 ilanın** ortalaması (öğrenci her ilana değil, kendi stack'ine uyanlara başvurur)
- [x] Ayırt edici beceri kapısı: rolü o rol yapan beceriler (ilan sıklığından **hesaplanır**) yoksa ortak beceriler puanı taşıyamaz
- [x] Çoklu kaynak bonusu: farklı türden kaynaklar aynı beceriyi destekliyorsa en fazla +0,5
- [x] Junior tavanı: staj/junior ilanında beklenen seviye en fazla 3
- [x] Okunur rapor: beceri dayanakları, rol puanı, çekirdek/stack %, en uygun ilanlar, öncelikli eksikler
- [x] Puan eşikleri v0 ile aynı bırakıldı (ayarlanmadı)
- Sonuç (yargıç ortalamasına göre): 13/15 karar yarım puandan yakın (v0'da 9/15); kappa 0,93 / 0,95 (v0'da 0,74 / 0,73).
  **Uyarı:** v1'deki değişiklikler, aynı 15 kararda görülen hatalara bakılarak yapıldı. Bu yüzden v1'in bu 15 kararda iyi çıkması beklenen bir şey. Asıl sınav Faz 5-7'de, motorun hiç görmediği öğrencilerde olacak.

Kalan / açık:
- [ ] ⏸️ Kullanıcının raporu incelemesi ve Faz 5'e geçiş onayı
- [ ] Eksik listesi iki bakış açısı istiyor: motor "en yakın olduğun ilanlara göre" eksik veriyor (ör. alt_005 için Python backend araçları), yargıçlar "piyasa geneline göre" eksik veriyor (ör. Java/Spring). Rapora ikinci liste olarak "piyasa geneli eksikler" eklenebilir.
- [ ] Yumuşak beceriler puana girmiyor (belgelerden güvenilir çıkmıyor); raporda ayrı gösterilebilir

**Bitti sayılır:** v1 çalışır; sıralama ve eksik listeleri yargıçlarla tutarlı; her puanın dayanağı izlenebilir; rapor okunur.

---

## Faz 5: Sentetik öğrenci üreteci ⏳

**Amaç:** 100-200 gerçekçi, kurgusal öğrenci üretmek (gerçek öğrenci verisi kullanmadan).
**Neden:** 5 öğrenciyle ne motor ayarlanır ne ML eğitilir. Gerçek veri ise KVKK nedeniyle kullanılamaz.

Plan:
- [ ] Arketip tarifleri: 6 arketip için gizli değişken ortalamaları (varsayım; kullanıcıyla birlikte)
- [ ] Arketip sıklıkları: hangi tip ne kadar yaygın (kullanıcı gözlemi: AA notlu + GitHub'ı boş öğrenci yaygın)
- [ ] Karışım ağırlıkları (Dirichlet) + ilişkili gizli değişkenler (çok değişkenli normal)
- [ ] Belgeleri türetme, her biri kendi doğal dağılımıyla:
  - transkript: dersin ilgili gizli değişkenleri → harf notu (sıralı eşikler), ön koşul ve tekrar kuralları
  - GitHub: hesap var mı (lojistik), repo/commit sayısı (çok sıfır + az sayıda büyük değer), kalite özellikleri
  - staj, proje, CV (abartı payıyla), sertifika, hoca yorumu
- [ ] Özel tipler: GitHub'sız, özel repolu, vibe coder, takım projesi, araştırmacı, çalışan öğrenci
- [ ] Gürültü ve eksiklik (zayıf öğrencinin GitHub'ını saklama olasılığı daha yüksek)
- [ ] **Orta seviye öğrencileri bilinçli doldurmak** (Faz 3 bulgusu)
- [ ] Doğrulama: dağılım grafikleri, korelasyonlar, `python -m kariyer.dogrulama ogrenci` ile 0 hata
- [ ] Üreteç hazırlık etiketi KOYMAZ

**Bitti sayılır:** 100-200 öğrenci, doğrulayıcıdan geçer, dağılımlar makul, altın tohumlara benzer gerçekçilikte.

---

## Faz 6: Kanıt çıkarıcı (yerel LLM) ⏳

**Amaç:** Belgelerden (CV metni, proje açıklaması, staj görevleri, hoca yorumu, GitHub özellikleri) kanıt nesnelerini otomatik çıkarmak.
**Neden:** Şu an motor "kusursuz çıkarıcı" varsayımıyla elle yazılmış altın kanıtları kullanıyor. Gerçek sistemde bunu bir model yapmalı.

Plan:
- [ ] Yerel model (Ollama, ör. qwen3:8b) ile belge → kanıt nesnesi (beceri, seviye, kaynak, alıntı, güven)
- [ ] Embedding (qwen3-embedding) ile serbest metindeki teknolojiyi doğru beceri adına eşleme
- [ ] CV beyanı ile kanıtlı beceriyi ayırma; takım projesinde kişisel katkıyı ayırma
- [ ] Ölçüm: altın kanıtlarla karşılaştırma (doğru bulunan / kaçırılan / uydurulan kanıt oranları)
- [ ] 8 GB VRAM'de hız kontrolü

**Bitti sayılır:** Çıkarıcı altın tohumlarda kabul edilebilir isabetle çalışır; motor altın kanıt yerine bunu kullanabilir.

---

## Faz 7: Etiketleme ve toplu değerlendirme ⏳

**Amaç:** Sentetik öğrencileri etiketleyip motorun (ve çıkarıcının) uçtan uca ne kadar iyi çalıştığını ölçmek.
**Neden:** Ölçmediğin şeyi iyileştiremezsin. "İyi görünüyor" demek ölçüm değildir.

Plan:
- [ ] Kör etiketleme paketiyle sentetik öğrencileri 2-3 farklı LLM ailesine etiketletmek
- [ ] Yargıçlar arası uyum (ağırlıklı Cohen kappa); anlaşmazlıkların incelenmesi
- [ ] Motor vs yargıç uzlaşısı; arketip bazında hata analizi ("Teorik Akademisyenleri hep fazla mı puanlıyor?")
- [ ] Gizli değişkenlerle karşılaştırma (sentetikte "doğru cevabı" biliyoruz)
- [ ] ⏸️ Açık karar: 100-150 öğrencilik kullanıcı (insan) etiketi yapılacak mı? (Kullanıcı altın tohumlarda yapmamayı seçti)

**Bitti sayılır:** Ölçüm tablosu var; motorun güçlü/zayıf olduğu öğrenci tipleri biliniyor.

---

## Faz 8: ML skorlayıcı ve kalibrasyon ⏳

**Amaç:** Hazırlık puanını kurallar yerine veriden öğrenen bir modelle üretmek; eşikleri ve ağırlıkları kalibre etmek.
**Neden:** Kural motorundaki ağırlıklar tahmin. Model, yargıç etiketlerinden daha iyi ağırlıkları öğrenebilir.

Plan:
- [ ] Özellikler: motorun ürettiği karşılama oranları, beceri seviyeleri, kanıt türleri
- [ ] Monotonik model (LightGBM benzeri): "kanıt artınca puan düşemez" kuralını garanti eder
- [ ] Eğitim/test ayrımı; etiket = yargıç uzlaşısı (kural motoru DEĞİL)
- [ ] Kural motoru alarm olarak kalır: ikisi çok farklıysa işaretlenir
- [ ] Kural motoru eşiklerinin kalibrasyonu da burada yapılır

**Bitti sayılır:** ML modeli test setinde kural motorundan anlamlı ölçüde iyi; alarm mekanizması çalışıyor.

---

## Faz 9: Rapor ve anlatıcı ⏳

**Amaç:** Sayıları öğrencinin anlayacağı bir beceri boşluğu raporuna çevirmek.
**Neden:** Puan tek başına işe yaramaz; öğrenci "ne yapmalıyım?" sorusunun cevabını ister.

Plan:
- [ ] Rapor şablonu: rol başına hazırlık, çekirdek/stack yüzdesi, eksikler, dayanaklar, öneriler
- [ ] Yerel LLM anlatıcı: sadece açıklar, **sayıları değiştiremez** (sayılar şablona koddan girer)
- [ ] Mikro hedefler: "önümüzdeki dönem şu 2 beceri için şu küçük projeyi yap"
- [ ] Basit yerel arayüz (dosya yükle → rapor gör)

---

## Faz 10: Kariyer dijital ikizi (uzun vade) ⏳

**Amaç:** 1-4. sınıf boyunca öğrenciye eşlik eden, dönem dönem güncellenen bir profil.
**Neden:** Projenin uzun vadeli vizyonu: tek seferlik rapor değil, sürekli yol arkadaşı.

Fikirler:
- [ ] Dönem sonu güncelleme: yeni notlar, yeni repolar, yeni staj
- [ ] Kanıtların zamanla değer kaybı (3 yıl önceki tek commit ≠ bugünkü beceri)
- [ ] Mikro hedef takibi ve ilerleme grafiği
- [ ] Pazarın değişimini izleme (ilanlar güncellendikçe beklenti güncellenir)

---

## Değişiklik günlüğü

| Tarih | Ne oldu |
|---|---|
| 2026-12-08 | Faz 1-3 büyük ölçüde yapıldı: 42 ilan, IT destek ana rol oldu, müfredat çekildi, ders→beceri eşlemesi, öğrenci şeması, 5 altın tohum |
| 2026-12-09 | 2 LLM yargıç etiketi (Gemini, GPT-6); referans etiket kararı; motor v0 + karşılaştırma; bu faz planı oluşturuldu |
| 2026-12-09 | Motor v1: ilan bazlı değerlendirme, ayırt edici beceri kapısı, çoklu kaynak bonusu, junior tavanı, okunur rapor; altın kanıt boşlukları kuralla dolduruldu |
| 2026-12-09 | Özel GitHub deposu açıldı (README + ilk commit); kurgusal öğrenci verisi, yargıç etiketleri, çıktılar ve ham ilan metinleri depoya konmadı |
| 2026-12-09 | Proje yeniden düzenlendi: `veri/`, `kariyer/` (motor, dogrulama, etiketleme, degerlendirme), `araclar/`, `belgeler/`. 9 betik 4 modüle indi, motor_v0 silindi (git geçmişinde). Bütün çıktıların düzenleme öncesiyle birebir aynı olduğu doğrulandı |
