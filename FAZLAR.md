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
| 4 | Çekirdek karşılaştırma motoru (kural tabanlı) | ✅ v1 (açık iyileştirmeler aşağıda) |
| 5 | Sentetik öğrenci üreteci | ✅ 150 öğrenci (bilinen notlar Faz 5'te) |
| 6 | Kanıt çıkarıcı (yerel LLM) | ✅ kural + isteğe bağlı qwen3 (ML okuyucu ertelendi) |
| 7 | Etiketleme ve toplu değerlendirme | ✅ 149 öğrenci Gemini, 25 öğrenci GPT (ilk tur) |
| 8 | ML karar modeli, aktif öğrenme ve kalibrasyon | ✅ LightGBM %78 / kappa 0,91 (motor %60 / 0,82), 245 öğrenci, 2 aktif öğrenme turu |
| 9 | Gerçek belge okuyucuları + rapor ve anlatıcı | 🔄 **ŞU AN BURADAYIZ**: okuyucular ve rapor tamam; insan etiketleri ve gerçekçi sentetik veri sırada |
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
- [x] 42 ilan (ai 10, backend 10, it_destek 8, fullstack 6, mobil 5, frontend 2, karma 1), 181 beceri (birleştirme sonrası 179) → `veri/ilanlar.json`
- [x] Doğrulama → `python -m kariyer.dogrulama ilanlar`
- [x] Kullanıcı için etiket sözlüğü → `belgeler/siniflandirma_sozlugu.txt` (üretici: `araclar/sozluk_uret.py`)
- [x] Seviye kuralları kesinleşti (0-2 yıl junior, strong/güçlü = ileri)

Kalanlar:
- [ ] Rol başına en az 12-15 ilan (IT destek 8'de, backend'de junior/staj ilanı az) — *kullanıcı ilan getirdikçe*
- [x] Beceri adı birleştirme (kullanıcı kararı 2026-12-10, kural: "aynı şeyi anlatıyorsa birleştir"): `rest_api_entegrasyon` → `api_entegrasyon` (hazır API'yi kullanmak); iki Redis becerisi → `redis_onbellek`. `rest_api_tasarim` (API'yi tasarlayıp yazmak) farklı beceri olduğu için ayrı kaldı. Beceri sayısı 181 → 179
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

## Faz 4: Çekirdek karşılaştırma motoru (kural tabanlı) ✅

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

Kalan / açık (sonraki sürümlerde, Faz 5-7 sonuçlarına göre):
- [x] Kullanıcı Faz 5'e geçişi onayladı (2026-12-10)
- [ ] Eksik listesi iki bakış açısı istiyor: motor "en yakın olduğun ilanlara göre" eksik veriyor (ör. alt_005 için Python backend araçları), yargıçlar "piyasa geneline göre" eksik veriyor (ör. Java/Spring). Rapora ikinci liste olarak "piyasa geneli eksikler" eklenebilir.
- [ ] Yumuşak beceriler puana girmiyor (belgelerden güvenilir çıkmıyor); raporda ayrı gösterilebilir

**Bitti sayılır:** v1 çalışır; sıralama ve eksik listeleri yargıçlarla tutarlı; her puanın dayanağı izlenebilir; rapor okunur.

---

## Faz 5: Sentetik öğrenci üreteci ✅

**Amaç:** 100-200 gerçekçi, kurgusal öğrenci üretmek (gerçek öğrenci verisi kullanmadan).
**Neden:** 5 öğrenciyle ne motor ayarlanır ne ML eğitilir. Gerçek veri ise KVKK nedeniyle kullanılamaz.
**Benzetme:** Önce her öğrencinin "DNA"sı (gizli değişkenler) üretilir, sonra transkript, GitHub, staj ve CV bu DNA'nın farklı fotoğrafları olarak türetilir.

Adımlar:
- [x] **5.1 Tarifler ve oranlar** (kullanıcı onayladı 2026-12-10) (öneri `belgeler/uretec_tarifleri.txt`):
  arketip başına gizli değişken ortalamaları, arketip sıklıkları, özel tip oranları, sınıf ve hedef rol dağılımı,
  `python_pratik` → `kodlama_pratigi` adı, yeni gizli alan `yonelim` (öğrencinin ilgisinin gittiği alan)
- [x] 5.2 Gizli katman: arketip karışımı (Dirichlet) + ilişkili gizli değişkenler (çok değişkenli normal) + yönelim
- [x] 5.3 Transkript: dersin ilgili gizli değişkenleri → harf notu (sıralı eşikler); ön koşul, tekrar, devamsızlık kuralları; geç uyananlarda zamanla yükselen notlar
- [x] 5.4 GitHub ve projeler: hesap var mı / özel mi, repo ve commit sayıları (çok sıfır + az sayıda büyük değer), kalite özellikleri, takım repoları, AI üretim izi
- [x] 5.5 Staj, CV (abartı payıyla), sertifika, hoca yorumu
- [x] 5.6 Altın kanıtlar: üreteç doğruyu bildiği için kanıt nesnelerini belgelerle tutarlı biçimde kendisi yazar (Faz 6 çıkarıcısının cevap anahtarı)
- [x] 5.7 Gürültü ve eksiklik (zayıf öğrencinin GitHub'ını saklama olasılığı daha yüksek, eksik belgeler)
- [x] 5.8 Doğrulama: `python -m kariyer.dogrulama ogrenci` ile 0 hata + dağılım/korelasyon raporu + **orta seviye öğrenci var mı** kontrolü (Faz 3 bulgusu)
- [x] 5.9 Motoru 150 öğrencide çalıştırıp ilk izlenim (ölçüm Faz 7'de) → `cikti/sentetik_motor_ozet.txt`
- [x] Kullanıcı incelemesi (2026-12-10): bu hâliyle kabul edildi. Şüpheler üreteci sezgiyle ayarlayarak değil, Faz 7'de yargıç etiketleriyle sınanacak.
  Bilinen notlar: matematik~AGNO ilişkisi çok güçlü (0,82); CV abartısı %59 öğrencide (varsayım); AI ve IT'de motor puanı ile gizli yetenek ilişkisi zayıf (0,25 / 0,29); takım projesinde 60+ commit'i olan herkes seviye 3 sayılıyor (cömert olabilir); iki raporda 'kodu görünmeyen' sayısı farklı tanımla sayılıyor (14/13).
- Kural: üreteç hazırlık etiketi KOYMAZ. Bütün parametreler varsayımdır ve tek bir ayar dosyasında durur.
- Sentetik veri `veri/ogrenci/` altında; git dışı (kullanıcı kararı).

**Bitti sayılır:** 100-200 öğrenci, doğrulayıcıdan geçer, dağılımlar makul, altın tohumlara benzer gerçekçilikte, orta seviye öğrenciler de var.

---

## Faz 6: Kanıt çıkarıcı (yerel LLM) ✅

**Amaç:** Belgelerden (CV, proje açıklaması, staj görevleri, hoca yorumu, GitHub özellikleri) kanıt nesnelerini otomatik çıkarmak.
**Neden:** Şu an motor "kusursuz çıkarıcı" varsayımıyla altın kanıtları kullanıyor. Gerçek öğrencide altın kanıt olmayacak; bunu bir model yapmalı.
**Kural:** Öğrenci verisine dokunan model YEREL (Ollama). Bulut modeli yok.

Adımlar:
- [x] 6.1 Ortam ve hız (2026-12-10): Ollama 0.40.21 çalışıyor; RTX 4060 8 GB.
  - qwen3:8b ~46 token/sn, llama3.1:8b ~49 token/sn. Bir staj kaydı yaklaşık 7 sn sürüyor (modelin ilk yüklenmesi +6 sn). Embedding modeli (qwen3-embedding) çalışıyor, 1024 boyut.
  - İlk deneme gözlemi: qwen3 alıntıyı belgede olmayan cümlelerle "uydurdu" ve seviyeyi 3 verdi; llama alıntıyı belgeden aldı ama seviyeyi metin olarak döndürdü.
- [x] 6.2 Kural tabanlı çıkarıcı → `kariyer/cikarici.py`, sözlük `veri/teknoloji_sozlugu.json` (tasarım kullanıcı tarafından onaylandı 2026-12-10): yapılandırılmış alanlar (GitHub özellikleri, sertifikalar, teknoloji listeleri) LLM'siz, kuralla kanıta çevrilir. Teknoloji adı → beceri sözlüğü (embedding yardımıyla, elle kontrol)
- [x] 6.3 LLM çıkarıcı (önbellekli, uzunluk sınırlı, zaman aşımında atlar): sadece serbest metin (staj görevleri, proje açıklaması, hoca yorumu, iş deneyimi açıklaması) → beceri + alıntı. Seviye ve güven kuralla verilir; alıntı belgede birebir geçmiyorsa kanıt reddedilir
- [x] 6.4 Ölçüm (ilk tur, 2026-12-10): altın kanıtlarla karşılaştırma (doğru bulunan / kaçırılan / uydurulan), qwen3 ve llama karşılaştırması; 5 altın tohum + 150 sentetik
- [x] 6.5 Motoru çıkarıcı kanıtlarıyla çalıştırma (ilk tur)
  Sonuçlar. Kanıt düzeyi, altın tohum (5 öğrenci; ders kanıtları hariç çünkü onları motor üretir):
  - Sadece kural: yakalama %64, isabet %63.
  - Kural + qwen3: %68 / %51.
  - Kural + llama: %68 / %40.
  Kanıt düzeyi, sentetik (150 öğrenci, sadece kural): yakalama %76, isabet %88 (şablon metin; kolay).
  Motor uçtan uca, altın tohum (yargıçlara yakın karar / kappa):
  - Altın kanıt: 13/15, 0,93/0,95.
  - Sadece kural: 11/15, 0,89/0,91.
  - Kural + qwen3: 13/15, 0,92/0,95.
  - Kural + llama: 10/15, 0,80/0,85.
  Sentetik 450 kararda kural çıkarıcı, altın kanıtlı sonuçla %83 aynı puanı veriyor; farkların çoğu -1 (stajdaki görev metinlerinden gelen kanıtlar kaçıyor).
  Gözlemler:
  - "Alıntı belgede geçmeli" kilidi uydurma alıntıyı engelliyor, ama YANLIŞ EŞLEMEYİ engellemiyor. Örnekler: "Active Directory" → ağ temelleri; "literatür taraması" → derin öğrenme; llama bir cümleye 10 farklı LLM becerisi yapıştırdı.
  - llama elendi. qwen3 kanıt düzeyinde gürültülü ama uçtan uca altın kanıt kadar iyi (sadece 15 karar).
- [x] 6.6 İyileştirme (kullanıcı onayı 2026-12-10):
  - görev kalıpları sözlüğü (`veri/teknoloji_sozlugu.json` → `gorev_kaliplari`, kuralla);
  - LLM'e 179 ad yerine embedding ile seçilmiş 8 aday + sözlük/kalıp bulguları; "en fazla 3 beceri".
  Kanıt düzeyi, altın tohum (yakalama / isabet):
  - Sadece kural: %64/%63 → %82/%60.
  - Kural + qwen3: %68/%51 → %84/%53.
  Beceri düzeyinde: kural %89, qwen3 %91.
  Kanıt düzeyi, sentetik (150, sadece kural): %76/%88 → %87/%89.
  Sentetik 150, kural + qwen3: %88/%76 (kurala göre +1 puan yakalama, -13 puan isabet); motor puanı altın kanıtlı sonuçla %92 aynı (kuralda %93). Şablon metinler tekrar ettiği için yalnızca 36 benzersiz LLM çağrısı yapıldı (211 sn).
  Motor uçtan uca: altın tohumda kural 12/15 (kappa 0,91/0,93), qwen3 13/15 (0,93/0,95). Sentetik 450 kararda kural çıkarıcı, altın kanıtlı sonuçla %93 aynı.
  UYARI 1 (aşırı uyum): görev kalıplarını altın tohum metinlerini ve üretecin şablonlarını gördükten sonra yazdım. Bu iki veri setindeki iyileşme abartılı olabilir; gerçek ölçüm, görülmemiş ve doğal yazılmış metinde yapılmalı.
  UYARI 2 (LLM hâlâ hatalı eşliyor): hocanın "Devamsızlıktan kaldı" yorumu "bağımsız çalışma" kanıtına dönüştü; yani olumsuz cümle olumlu kanıt oldu. Başka hatalı eşlemeler: "literatür taraması" → derin öğrenme, "testlerden sorumlu" → izleme. LLM'in kurala katkısı küçük (+1 doğru kanıt, +14 fazla).
- [x] 6.7 Karar (kullanıcı, 2026-12-10): okuyucu bu hâliyle yeterli; mükemmeli kovalamayacağız. Varsayılan kural (`--llmsiz`); qwen3 isteğe bağlı. ML gücü KARAR modeline (Faz 7-8) verilecek.
  Ertelenenler: öğrenen (ML) okuyucu (embedding + sınıflandırıcı, aktif öğrenme); hoca yorumu olumsuzluk koruması; LLM'i sadece bilinmeyen ifadede çalıştırmak.
  Not: %93 "aynı puan" oranı doğruluk değil, altın kanıtlı motorla benzerliktir; şablon metin olduğu için iyimser.

**Bitti sayılır:** Çıkarıcı altın tohumlarda kabul edilebilir isabetle çalışır; motor altın kanıt yerine bunu kullanabilir.

Kullanıcının fikirleri (2026-12-10). Şimdi değil; ölçüm sonuçlarına göre değerlendirilecek:
- [ ] Okuyucu modeli kendi verimizle eğitmek (ince ayar). Belgeleri büyük bir modelle doğal dilde, çeşitli üsluplarla yazdırıp binlerce "metin → doğru kanıt" örneği üretmek. Sentetik verinin en değerli kullanımı burası
- [ ] Daha güçlü bir yerel model (14B-32B; daha fazla VRAM ister) aynı ölçümle denenir. Model değişikliği ayar dosyasında tek satır
- [ ] (Faz 8) Uçtan uca eğitilmiş bir LLM'i (oku + puanla) düzeneğimize RAKİP olarak denemek; yargıçlarla hangisi daha çok uyuşuyorsa o seçilir
- Not: sentetik öğrenci sayısını artırmak KARAR için yeni bilgi getirmez (model üretecin varsayımlarını öğrenir). Asıl bilgi gerçek veri ve insan etiketinden gelir

---

## Faz 7: Etiketleme ve toplu değerlendirme ✅ (ilk tur; aktif öğrenme turlarında yeni etiketler eklenecek)

**Amaç:** Sentetik öğrencileri etiketleyip motorun (ve çıkarıcının) uçtan uca ne kadar iyi çalıştığını ölçmek.
**Neden:** Ölçmediğin şeyi iyileştiremezsin. "İyi görünüyor" demek ölçüm değildir.

Plan:
- [x] 7.1 150 sentetik öğrenci için kör etiketleme paketleri (25'erli, `veri/ogrenci/etiketleme_paketleri/`)
- [x] 7.2 Yöntem kararı (kullanıcı, 2026-12-10): ilk tur ELLE. Kullanıcı 6 paketi Gemini ve GPT'ye ayrı sohbetlerde verir, cevaplar `veri/ogrenci/yargic_etiketleri/<model>_paketNN.json` adıyla kaydedilir. Aktif öğrenme turlarında API yeniden düşünülecek.
- [x] 7.3 Yargıç dosyaları geldi (2026-12-10). Gemini 6 paketin hepsini puanladı, 149 öğrenci: 2. pakette sen_0029 eksik. GPT kotası bittiği için sadece paket 01'i puanladı (25 öğrenci). Biçim hatası yok.
  UYARI: Gemini paketleri farklı modellerle puanlanmış olabilir: paket 01 "gemini-3-flash", paket 02 "gemini-3.1-pro", 03-06 sadece "Gemini Pro" yazıyor (kullanıcı hangi model olduğundan emin değil). Yani "tek bir Gemini yargıcı" aslında birden çok model olabilir.
- [x] 7.4 İlk gerçek ölçüm (motor bu öğrencilere göre AYARLANMADI):
  - Gemini ile GPT, paket 01'de (75 karar): 47 karar birebir aynı, hepsi en fazla 1 puan farkla; kappa 0,84; GPT ortalama +0,27 daha cömert.
  - Motor (altın kanıt) ile Gemini (447 karar): %59 birebir, %97 en fazla 1 puan farkla, kappa 0,83, motor ortalama +0,20 cömert.
    Spearman: AI 0,81, backend 0,86, IT 0,87.
    Cömertlik en çok 4. sınıfta (+0,35), AI rolünde (+0,35), Alaylı Pratikçi (+0,36) ve Yanlış Yöne Odaklanan (+0,33) öğrencilerde.
  - Motor (kural çıkarıcı) ile Gemini: %62 birebir, kappa 0,83, ortalama +0,15.
- [ ] Kör etiketleme paketiyle sentetik öğrencileri 2-3 farklı LLM ailesine etiketletmek
- [ ] Yargıçlar arası uyum (ağırlıklı Cohen kappa); anlaşmazlıkların incelenmesi
- [ ] Motor vs yargıç uzlaşısı; arketip bazında hata analizi ("Teorik Akademisyenleri hep fazla mı puanlıyor?")
- [ ] Gizli değişkenlerle karşılaştırma (sentetikte "doğru cevabı" biliyoruz)
- [ ] ⏸️ Açık karar: 100-150 öğrencilik kullanıcı (insan) etiketi yapılacak mı? (Kullanıcı altın tohumlarda yapmamayı seçti)

**Bitti sayılır:** Ölçüm tablosu var; motorun güçlü/zayıf olduğu öğrenci tipleri biliniyor.

---

## Faz 8: ML karar modeli, aktif öğrenme ve kalibrasyon ✅

Adımlar (2026-12-10):
- [x] 8.1 Özellik tablosu (`kariyer/model.py`, 24 özellik): her (öğrenci, rol) satırı. Girdiler: kural çıkarıcının kanıtları ve motorun ürettiği sayılar (karşılama, çekirdek/stack, kapı, en uygun ilanlar, rol becerilerinin seviyeleri, kanıt kaynağı sayıları, AGNO, sınıf). Etiket: Gemini puanı
- [x] 8.2 LightGBM, monotonluk kısıtıyla. 5 katlı çapraz doğrulama; aynı öğrencinin 3 rolü aynı katta (sızıntı olmasın)
- [x] 8.3 Karşılaştırma: motorun puanı, basit kalibrasyon (motorun karşılama oranından öğrenilmiş eşikler) ve LightGBM; ölçütler birebir isabet, ±1, kappa, ortalama hata, sapma
- [x] 8.4 Altın tohumlarda deneme (model bu 5 öğrenciyi hiç görmedi; referans Gemini + GPT)
  SONUÇLAR (2026-12-10). Çapraz doğrulama, 149 öğrenci, 447 karar, etiket Gemini (birebir / ±1 / kappa / ortalama hata / sapma):
  - motor (formül): %62 / %97 / 0,83 / 0,42 / +0,15
  - kalibrasyon (sadece karşılama oranından öğrenilmiş eşikler): %68 / %98 / 0,84 / 0,34 / -0,01
  - **LightGBM: %73 / %99 / 0,88 / 0,28 / 0,00**
  Rol bazında LightGBM (birebir / kappa): AI %79 / 0,90, backend %72 / 0,85, IT %68 / 0,87.
  En çok kullandığı işaretler: rolü ayırt eden becerilerin toplam seviyesi %25, kapı %24, ikinci en uygun ilan %13, karşılama %12.
  Altın tohumda: model 13/15 (ortalama mutlak fark 0,27), motor 12/15 (0,33).
  Model kaydedildi: `cikti/model/karar_modeli.txt` (git dışı).
  UYARILAR:
  - Etiket tek bir yargıcın (Gemini) tarzı; model kappası (0,88) iki yargıcın kendi arasındaki uyumdan (0,84) yüksek. Bu, modelin "gerçeği" değil Gemini'nin tarzını öğrendiğini gösterir.
  - Gemini paketleri farklı modellerle puanlanmış olabilir.
  - 447 satır az; sonuçlar küçük değişikliklere duyarlı.
  - Özelliklerin çoğu motordan geliyor; yani model şu an motoru DÜZELTEN bir katman.
- [x] 8.4b Okuyucu karşılaştırması (2026-12-10): ML modeli iki farklı okuyucunun kanıtlarıyla eğitildi.
  - Kural okuyucu: birebir %73, kappa 0,88.
  - Kural + qwen3 (serbest metni yerel LLM de okur): %74, 0,89.
  Fark gürültü düzeyinde; sentetik metinler şablon olduğu için kalıplar zaten aynı bilgiyi yakalıyor. Doğal yazılmış metinde fark büyüyebilir.
  Komut: `python -m kariyer.model degerlendir --okuyucu qwen3_8b`
- [x] 8.5 Ölçümleri inceltmek (2026-12-11): rolü ayıran becerilerin toplamı türe göre ayrıldı (ilan kategorisinden: dil / alan bilgisi / araç-framework). 4 yeni özellik: ayirt_dil, ayirt_alan, ayirt_alan_en_yuksek, ayirt_arac (toplam 28).
  Çapraz doğrulama (qwen3 okuyucu, 447 karar): LightGBM birebir %74 → **%78**, kappa 0,89 → **0,91**, ortalama hata 0,27 → 0,23.
  Rol bazında: AI %82 / 0,93, backend %80 / 0,89, IT %72 / 0,89. Kural okuyucuyla: %77 / 0,91.
  Model artık en çok "rolün alan becerilerinde en yüksek seviye"ye bakıyor (%56). Örnek: sen_0024 AI 3 → 2 (Gemini 1), sen_0042 AI 2 → 1 (Gemini 0).
  Altın tohum (görülmemiş 5 öğrenci, yargıç ortalaması): model 15/15 (ort. fark 0,13), motor 13/15 (0,27).
  Son model qwen3 okuyucuyla eğitildi: `python -m kariyer.model egit --okuyucu qwen3_8b`.
- [ ] 8.6 Aktif öğrenme döngüsü. `kariyer/aktif.py` (havuz / sec / paket).
  - [x] Tur 1 hazırlandı (2026-12-11): 1500 adaylık havuz (tohum 20261211, sen_1001-2500) → model en "öğretici" 50 öğrenciyi seçti.
    Seçim ölçütleri: 10 modellik topluluğun kararsızlığı, iki puanın sınırına yakınlık, çapraz doğrulamada yanılınan satırlara benzerlik, motor-model farkı, nadir yüksek puan.
    Seçilenlerin en öğretici rolü: IT 23, AI 15, backend 12. Tahmini puanları çoğunlukla 2-3 (sınır bölgesi). Liste: `cikti/aktif_tur1_secim.txt`.
    Dosyalar (git dışı): `veri/ogrenci/aktif_tur1.json`, paketler `etiketleme_paketleri/paket_07.json`, `paket_08.json` (sızıntı temiz, doğrulama 0 hata).
  - [x] Gemini etiketleri geldi (2026-12-11): `gemini-3.1-pro_07.json`, `gemini-3-pro08.json` (iki farklı Gemini sürümü). Yeni 50'nin Gemini dağılımı: 0:19, 1:51, 2:35, 3:41, 4:4.
  - [x] Ölçüm 1, eski model (149 öğrenciyle eğitilmiş) seçilen zor 50 öğrencide: birebir %67, kappa 0,86 (ortalamasındaki %78'in altında, beklendiği gibi zor vakalar). IT'de %56, sapma -0,40 (IT'yi düşük tahmin ediyordu). Motor: %59 / 0,77.
  - [x] Ölçüm 2, yeniden eğitim (199 öğrenci, 597 karar, çapraz doğrulama): LightGBM **%80 / kappa 0,92 / hata 0,20** (motor %60 / 0,83).
    Rol bazında: AI %80 / 0,92, backend %83 / 0,90, **IT %78 / 0,92** (önce %72 / 0,89).
    Eski 149 öğrencide %79 / 0,91 (önce %78 / 0,91: yeni veri eskileri bozmadı). Yeni 50'de %83 / 0,93; yeni 50'nin IT'sinde %92.
    Altın tohum: 15/15 (ort. fark 0,13). Son model 597 satırla kaydedildi.
  - Hâlâ yanıldığı: sen_0118 IT (G3/M1), sen_0132 IT (3/1), sen_0121 AI (1/3), sen_0100 backend (4/2). Bu dördü birkaç turdur değişmiyor; yargıç tutarsızlığı da olabilir, ayrıca incelenmeli.
  - Not: GEMINI dosya deseni `gemini*` yapıldı (dosya adlarındaki farklılıklar yüzünden).
  - [x] Tur 2 hazırlandı (2026-12-11, kullanıcı isteği): aynı havuzdan 46 yeni öğretici öğrenci (tur 1'dekiler hariç; en öğretici rol IT 21, AI 19, backend 6)
    + inatçı 4 öğrenci (sen_0118, sen_0132, sen_0121, sen_0100) **kör yeniden puanlatma** için karışık sırayla eklendi. Amaç: Gemini kendi puanında tutarlı mı?
    Paketler: `paket_09.json` (içinde sen_0118, sen_0132), `paket_10.json` (sen_0121, sen_0100). Doğrulama 0 hata, sızıntı temiz.
    Model değişikliği: aynı öğrenci birden çok kez puanlanırsa eğitim etiketi ortalamadır; ölçüm yuvarlanmış puanla yapılır.
  - [x] Gemini etiketleri: `gemini-3-flash_paket_09.json` (Flash), `gemini-3.1-pro_10.json`.
  - [x] (a) Kör yeniden puanlatma: sen_0118 ve sen_0132 IT puanı aynı (3 → 3): Gemini tutarlı, model gerçekten yanılıyor.
    sen_0121 AI 1 → 2 (model 3 demişti), sen_0100 backend 4 → 3 (model 2 demişti): bu ikisinde sorunun bir kısmı yargıç tutarsızlığı.
    sen_0118/0132'nin sebebi: ikisi de yarı zamanlı IT destek elemanı olarak ÇALIŞIYOR (iş deneyimi + CV'de Active Directory, PowerShell).
    Okuyucu bu iş deneyimini IT kanıtına çevirmiyor (kanit_deneyim 0), yani bilgi modele hiç ulaşmıyor. Model değil okuyucu eksiği → Faz 9.0'da `cv_oku` iş deneyimini kanıta çevirmeli.
  - [x] (b) 199 öğrenciyle eğitilmiş model yeni 46 öğrencide: birebir %69, kappa 0,86 (motor %57 / 0,78).
  - [x] (c) 245 öğrenci, 735 karar, çapraz doğrulama: LightGBM **%78 / kappa 0,91 / hata 0,22** (motor %60 / 0,82). Rol: AI %79 / 0,92, backend %82 / 0,89, IT %73 / 0,90.
    Toplam başarı %80'den %78'e indi; çünkü veri setine bilerek zor vakalar eklendi (sınav zorlaştı), karşılaştırma birebir değil. Altın tohum 15/15 (0,13).
    Son model 735 satırla kaydedildi: `cikti/model/karar_modeli.txt`.
- **Faz 8 kapandı (2026-12-11, kullanıcı kararı: "bu kadar eğitim yeter, gerçek öğrenciyle teste geçelim").** Kalan fikirler (ikinci yargıç ortalaması, daha fazla aktif öğrenme turu, alarm) gerçek testten sonra gerekirse açılır.
  Önceki en büyük hatalar: sen_0118 IT (G3/M1), sen_0121 AI (1/3), sen_0100 backend (4/2), sen_0132 IT (3/2). Güncel en büyük hatalar: sen_0118 IT (G3/M1), sen_0121 AI (1/3), sen_0100 backend (4/2), sen_0132 IT (3/2)


**Amaç:** Hazırlık puanını kurallar yerine veriden öğrenen bir modelle üretmek; eşikleri ve ağırlıkları kalibre etmek.
**Neden:** Kural motorundaki ağırlıklar tahmin. Model, yargıç etiketlerinden daha iyi ağırlıkları öğrenebilir.

Plan:
- [ ] Özellikler: motorun ürettiği karşılama oranları, beceri seviyeleri, kanıt türleri
- [ ] Monotonik model (LightGBM benzeri): "kanıt artınca puan düşemez" kuralını garanti eder
- [ ] Eğitim/test ayrımı; etiket = yargıç uzlaşısı (kural motoru DEĞİL)
- [ ] Kural motoru alarm olarak kalır: ikisi çok farklıysa işaretlenir
- [ ] Kural motoru eşiklerinin kalibrasyonu da burada yapılır
- [ ] AKTİF ÖĞRENME DÖNGÜSÜ (kullanıcı isteği 2026-12-10): modelin yanıldığı ya da kararsız kaldığı öğrenci tiplerinden yeni sentetik öğrenci üret → yargıçlara puanlat → yeniden eğit → her turda hata oranını ölç. "Doğru cevap" üreteçten ya da formülden DEĞİL, yargıçlardan (veya kullanıcıdan) gelir; aksi hâlde model formülü taklit eder
- Kütüphaneler kuruldu (2026-12-10): numpy 2.5, scikit-learn 1.10, lightgbm 4.7 (`requirements.txt`)

**Bitti sayılır:** ML modeli test setinde kural motorundan anlamlı ölçüde iyi; alarm mekanizması çalışıyor.

---

## Faz 9: Gerçek belge okuyucuları, rapor ve anlatıcı 🔄 ← ŞU AN BURADAYIZ

**Amaç:** Gerçek öğrenci belgelerini okuyup sayıları öğrencinin anlayacağı bir beceri boşluğu raporuna çevirmek.
**Gizlilik:** Gerçek belgeler ve onlardan türeyen HER ŞEY (okunan dosyalar, puanlar, raporlar, test notları) git dışı
`veri/ogrenci/gercek/` klasöründe kalır. Gerçek öğrencilere ait ayrıntılı sonuçlar `veri/ogrenci/gercek/GERCEK_TEST_NOTLARI.md`
dosyasındadır (depoya gitmez). Bu bölüm sadece YÖNTEMİ anlatır.

Plan ve durum:
- [x] **9.0 Gerçek belge okuyucuları** (`kariyer/gercek.py`; çıktı `<öğrenci klasörü>/okunan/`):
  - [x] 9.0.1 `transkript`: iki biçim (AKÜ tam döküm ve OBS kısa döküm), Erasmus eşdeğerlik tablosu, AKÜ not baremi (DC+ şartlı geçer; kalınan DC/DD başarısız sayılır), belgedeki GNO. Kimlik alanları okunmaz.
  - [x] 9.0.2 `github`: herkese açık API (anahtarsız), repo başına 2 istek + önbellek; README ve bağımlılık dosyaları (requirements.txt, pyproject.toml, package.json, .csproj, pom.xml) ham adresten; kütüphane/derleme klasörleri test/Docker aramasında sayılmaz; "toplu yükleme" deseni kaydedilir (henüz kullanılmıyor); "AI ile üretildi mi" bilinemez → `bilinmiyor`.
  - [x] 9.0.3 `cv`: bölüm başlıkları kuralla; deneyim/proje yerel qwen3 ile alanlara; sertifikalar kuralla; açıklama ve teknoloji kilitleri; kurum/kişi adı ve başlık satırı okunmaz; aynı ad+tarihli tekrar girdiler birleşir; gönüllü/takım görevleri iş deneyimi değil takım projesi sayılır.
  - [x] 9.0.4 `staj`: üç defter biçimi (gün gün dosyalar; tek Word, her gün ayrı bölüm; tek Word, "Stajımın X. gününde" sıra sözcükleri). Tarih yoksa tahmin (belgedeki ilk tarih / dosya tarihi) ve işaretlenir. Defter yoksa staj CV'den alınır ve güveni yarıya iner (kullanıcı kararı: asıl kanıt defterdir).
  - [x] 9.0.5 `birlestir` + doğrulama (gerçek öğrenciye uyarlandı) + `kariyer/rapor.py hazirla|yaz` (HTML + PDF, Edge headless).
  - [x] 9.0.6-9.0.8 Kanıt kalitesi: staj derinliği (bir beceri kaç farklı günde "yaptım" diye geçiyor), GitHub derinliği (kaç farklı repoda), kendi commit'i olmayan repo sayılmaz, sadece bağımlılık dosyasından gelen beceri küçük repoda seviye 1; AI görev kalıpları; öğrenme cümlesi süzgeci; kalıplar kelime başından eşleşir; tutarlılık özellikleri (iddia vs ders notu / bağımsız kaynak; model şimdilik kullanmıyor, öğretmen verisi gerekiyor).
  - [x] 9.0.9 Üslup önyargısı: edilgen yazılmış defter cezalandırılıyordu → talimat "fiilin çatısına değil anlamına bak"; `kariyer/uslup_testi.py` (defteri 1. ağza çevirip iki sürümü puanlar; fark ≤ 0,3 ise geçer).
  - [x] 9.0.10 Hızlı defter okuma: kural cümleleri numaralar, qwen3 her cümleye numarasıyla tek harf (yaptı/izledi/eğitim/diğer) yazar; teknolojiler sözlükten. Numarasız listede sıra kayıyordu; numaralı hâli eski yöntemle uyumlu ve ~3 kat hızlı (`DEFTER_YONTEMI = "harf"`). Cümle sınıflandırıcı fikri ertelendi.
- [x] 9.1 Rapor şablonu: rol kartları (0-4 ondalık puan, sürekli çubuk, ara kademe, ilan karşılama), belge özeti, en güçlü kanıtlar + dayanak, "model neden bu puanı verdi" (LightGBM katkı dökümü), en yakın ilanlar, eksikler, uyarılar (kapsam dışı alan, CV stajı, tarih tahmini...).
- [x] 9.2 "Şunu yaparsan": eksik bir beceride küçük GitHub projesi varmış gibi modele yeniden sorulur.
- [x] Güvenlik kilidi: model (ondalık) ile formül ≥ 1,0 ayrışırsa raporun başında "bir insan gözden geçirmeli" uyarısı.
- [x] İlk gerçek test: 5 gönüllü öğrenci uçtan uca puanlandı (ayrıntılar git dışı notlarda). Genel gözlemler: defter puanı en çok etkileyen belge; model kararının büyük kısmını "rolün alan bilgisinde en yüksek seviye"ye dayandırıyor; ~%55-60 ilan karşılaması 3-4 puana karşılık geliyor (kullanıcı bunu cömert buluyor); bilgi kaybının çoğu okuyucudaydı (belge biçimleri, uzun metin, alıntı kilidi, sıra kayması).
- [ ] ⏸️ Sahipler raporları etiketleyecek (0-4 ondalık puan + not) → ölçüm (model/formül vs insan).
- [ ] Gerçekçi sentetik veri (uzun ve farklı üsluplu defterler, README'li/toplu yüklenmiş repolar, CV stajı, kapsam dışı alanlar) → Gemini etiketi → yeniden eğitim (gerçek etiketler ağırlıklı).
- [ ] Beceri eşleştirme adımını da numaralı yöntemle hızlandırmak.
- [ ] 9.3 Yerel LLM anlatıcı: sadece açıklar, **sayıları değiştiremez**.
- [ ] 9.4 Basit yerel arayüz (dosya yükle → rapor gör).
- GİZLİLİK KURALI (2026-12-13, kullanıcı kararı): Claude gerçek öğrenci belgelerinin içeriğini okumaz/incelemez; sadece sayısal özet görür.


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
| 2026-12-10 | Faz 4 kapatıldı (v1), Faz 5 başladı; adım 5.1 tarif önerisi hazırlandı |
| 2026-12-10 | Üreteç yazıldı (`kariyer/uretec.py`, ayarlar `kariyer/uretec_ayarlari.py`); 150 sentetik öğrenci 0 hatayla üretildi; python_pratik→kodlama_pratigi, yonelim, Ortalama arketipi eklendi; motor 150 öğrencide çalıştırıldı |
| 2026-12-10 | Beceri adları birleştirildi: rest_api_entegrasyon → api_entegrasyon, iki Redis becerisi → redis_onbellek (179 beceri); doğrulama 0 hata, altın tohum motor sonuçları değişmedi |
| 2026-12-10 | Faz 5 kabul edildi (notlarıyla); Faz 6 başladı: Ollama ortamı ve hız ölçüldü (6.1), tasarım önerisi hazırlandı |
| 2026-12-10 | Faz 6: kanıt çıkarıcı yazıldı (kural + yerel LLM, üç kilit); altın tohum ve sentetikte ölçüldü; llama elendi; motor çıkarılan kanıtlarla 11-13/15 |
| 2026-12-10 | Faz 6.6: görev kalıpları + embedding ön eleme; kural çıkarıcı altın tohumda %82 yakalama, sentetikte motor puanı %93 aynı; aşırı uyum uyarısı |
| 2026-12-10 | Kullanıcı: proje ML odaklı. Faz 6 kapatıldı (okuyucu yeterli); ML kütüphaneleri kuruldu; Faz 7 başladı, 150 sentetik öğrenci için etiketleme paketleri hazırlandı |
| 2026-12-10 | Faz 7: 149 sentetik öğrenci Gemini ile (25'i ayrıca GPT ile) etiketlendi; motor ile Gemini kappa 0,83, %97'si en fazla 1 puan farkla; motor hafif cömert |
| 2026-12-10 | Faz 8: ilk ML karar modeli (LightGBM, monotonluk kısıtlı) eğitildi; çapraz doğrulamada birebir %73, kappa 0,88 (motor: %62, 0,83); altın tohumda 13/15 |
| 2026-12-11 | Faz 9'un başına 9.0 eklendi: gerçek belge okuyucuları (transkript, GitHub, CV, serbest belge) |
| 2026-12-11 | 8.5: ayırt edici beceriler dil/alan/araç diye ayrıldı; LightGBM %78 birebir, kappa 0,91; altın tohum 15/15 |
| 2026-12-11 | 8.6 aktif öğrenme turu 1 hazırlandı: 1500 aday → 50 öğretici öğrenci, paket 07-08 Gemini'yi bekliyor |
| 2026-12-11 | 8.6 tur 1 tamam: 50 öğretici öğrenci Gemini'yle etiketlendi; 199 öğrenciyle LightGBM %80, kappa 0,92; IT %72 → %78 |
| 2026-12-11 | 8.6 tur 2 hazırlandı: 46 yeni öğrenci + 4 inatçı vaka kör yeniden puanlatma; paket 09-10 Gemini'yi bekliyor |
| 2026-12-11 | Faz 8 kapandı (tur 2: 245 öğrenci, %78 / 0,91; inatçı vakaların ikisi okuyucu eksiği, ikisi yargıç tutarsızlığı). Faz 9.0 başladı; `veri/ogrenci/gercek/` açıldı |
| 2026-12-11 | 9.0 tamam + 9.1/9.2 ilk sürüm: gerçek belge okuyucuları ve HTML/PDF rapor (ayrıntılar git dışı notlarda) |
| 2026-12-11 | Transkript 2. biçim, takım projesi, kapsam dışı alan notu, model-formül alarmı |
| 2026-12-12 | Tek dosyalık staj defteri desteği (her gün ayrı Word bölümü) |
| 2026-12-12 | Sıra sözcüklü tek dosya defter; tarih tahmini son değiştirme tarihinden |
| 2026-12-12 | 9.0.6: GitHub bağımlılık + README okuma, staj derinliği (gün sayısı), tutarlılık özellikleri (model kullanmıyor); GitHub artık stajla yarışıyor |
| 2026-12-12 | 9.0.7: GitHub derinliği (repo sayısı), fork kanıtı hatası, bağımlılık-tek kanıt seviye 1; sentetik yeniden okundu, model yeniden eğitildi (%79 / 0,91) |
| 2026-12-12 | 9.0.8: AI görev kalıpları, öğrenme cümlesi süzgeci, kalıp kelime-başı eşleşmesi |
| 2026-12-12 | 9.0.9 başladı (yarım): üslup önyargısı bulundu, talimat düzeltildi, üslup değişmezlik testi yazıldı; yeniden okuma sabaha kaldı |
| 2026-12-13 | 9.0.9 tamam (üslup testi), ondalık puanlı rapor, alarm eşiği 1,0; gizlilik kuralı |
| 2026-12-13 | 9.0.10a: hızlı (tek harf) defter okuma 3,6x hızlı ama edilgen önyargısı geri geldi; varsayılan eski yöntem; cümle sınıflandırıcı önerildi |
| 2026-12-13 | 9.0.10b: numaralı harf etiketleme (sıra kayması düzeltildi): doğru + ~3x hızlı, varsayılan oldu |
