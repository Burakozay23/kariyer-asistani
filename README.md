# Kariyer Analiz Asistanı

> 🚧 **Bu proje geliştirme aşamasındadır.** Şu an **Faz 4 / 10**'dayız: kural tabanlı karşılaştırma motorunun ikinci sürümü (v1) tamamlandı. Henüz hiçbir ML modeli eğitilmedi, sistem gerçek öğrenci verisiyle kullanılmadı. Ayrıntılı yol haritası: [FAZLAR.md](FAZLAR.md)

Bilgisayar mühendisliği öğrencisinin **transkriptini, GitHub'ını, stajlarını, projelerini, CV'sini ve hoca değerlendirmelerini** gerçek iş ilanlarıyla karşılaştırıp **kanıta dayalı bir beceri boşluğu raporu** üreten, tamamen **yerelde** çalışacak bir sistem.

Çıktısı "iş bulur / bulamaz" gibi ikili bir etiket değildir. Şöyle bir rapordur:

> *"Backend rolüne hazırlığın 4/5. Çekirdek becerilerin %60'ı, stack'e özgü becerilerin %46'sı karşılanıyor. En yakın olduğun ilanlar Java/Spring junior ilanları. Öncelikli eksiklerin: CI/CD (CV'nde yazıyor ama hiçbir repoda kanıtı yok), NoSQL, nesne yönelimli tasarım. Bu puanın dayanakları: `stok-takip-api` reposu (142 commit), stajdaki pazaryeri entegrasyonu, Güncel Programlama Dilleri dersi (AA)…"*

Uzun vadeli hedef: öğrenciye 1. sınıftan 4. sınıfa kadar dönem dönem eşlik eden bir **"kariyer dijital ikizi"**.

---

## İçindekiler
- [Neden?](#neden)
- [Temel ilkeler](#temel-ilkeler)
- [Mimari](#mimari)
- [Yol haritası ve mevcut durum](#yol-haritası-ve-mevcut-durum)
- [Şu ana kadar yapılanlar](#şu-ana-kadar-yapılanlar)
- [Karşılaştırma motoru nasıl çalışıyor?](#karşılaştırma-motoru-nasıl-çalışıyor)
- [Proje yapısı](#proje-yapısı)
- [Çalıştırma](#çalıştırma)
- [Veri ve gizlilik](#veri-ve-gizlilik)
- [Sınırlamalar ve dürüst notlar](#sınırlamalar-ve-dürüst-notlar)

---

## Neden?

- Not ortalaması, bir öğrencinin işe hazır olup olmadığını tek başına anlatmıyor. Dersleri AA olup hiç projesi olmayan öğrenci de var, notları zayıf ama yıllardır kod yazan öğrenci de.
- Öğrenciler "ne eksik, sırada ne öğrenmeliyim?" sorusuna genelde **somut ilanlara dayanmayan** cevaplar alıyor.
- Bu proje cevabı **kanıttan** (repo, staj, ders kazanımı) ve **piyasadan** (gerçek ilan gereksinimleri) çıkarmayı hedefliyor. Her sayının nereden geldiği izlenebilir olmalı.

## Temel ilkeler

| İlke | Açıklama |
|---|---|
| **Pratik kanıt nottan ağır basar** | GitHub, iş ve staj kanıtları ders notundan daha yüksek ağırlık alır. CV'de yazan ama hiçbir belgeyle desteklenmeyen beceri çok düşük ağırlık alır. |
| **Yerel ve gizli** | Öğrenci verisi KVKK kapsamında hassas veridir. Öğrenci verisine dokunan her model yerelde (Ollama) çalışacak. Bulut modelleri sadece kurgusal veriyle kullanılır. |
| **Piyasa belirler** | Bir becerinin "zorunlu" mu "artı" mı olduğuna ilan sıklığı karar verir. |
| **İki katmanlı beceri** | *Çekirdek* (rol ailesinde ortak: git, sql, rest…) ve *stack* (teknolojiye özgü: Spring, React…). |
| **LLM sayıyı değiştiremez** | Puanları kod üretir. Dil modeli sadece açıklar. |
| **Etiketi motor yazmaz** | Referans etiketleri, öğrenciyi üretenden farklı model ailelerinden gelen yargıçlar koyar. Böylece model kendi kurallarını taklit etmeyi öğrenmez. |

Odaklanılan roller: **Yapay zekâ (AI)**, **Backend**, **IT destek**. Frontend ve mobil yedekte. Fullstack ilanlarının arka yüz maddeleri backend'i besler.

## Mimari

```
 ÖĞRENCİ BELGELERİ                         İŞ İLANLARI
 (transkript, GitHub, CV,                  (ilanlar.json)
  staj, proje, hoca yorumu)                     │
        │                                       ▼
        ▼                               PAZAR BEKLENTİSİ
 [Faz 6] KANIT ÇIKARICI                  rol başına zorunlu/artı,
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
 [Faz 9] ANLATICI (yerel LLM): sayıları değiştiremez, sadece açıklar
        │
        ▼
 BECERİ BOŞLUĞU RAPORU
```

## Yol haritası ve mevcut durum

| Faz | Ad | Durum |
|---|---|---|
| 0 | Temel kararlar ve kapsam | ✅ |
| 1 | Pazar verisi (iş ilanları) | 🔄 büyük kısmı tamam |
| 2 | Müfredat ve ders→beceri köprüsü | ✅ |
| 3 | Öğrenci şeması ve altın tohum öğrenciler | ✅ |
| 4 | **Çekirdek karşılaştırma motoru (kural tabanlı)** | 🔄 **şu an burada**: v1 tamam |
| 5 | Sentetik öğrenci üreteci | ⏳ |
| 6 | Kanıt çıkarıcı (yerel LLM) | ⏳ |
| 7 | Etiketleme ve toplu değerlendirme | ⏳ |
| 8 | ML skorlayıcı ve kalibrasyon | ⏳ |
| 9 | Rapor ve anlatıcı | ⏳ |
| 10 | Kariyer dijital ikizi | ⏳ |

Faz 1-7 projenin ilk "uçtan uca çalışan ince dilimidir". Her fazın amacı, adımları ve bitiş ölçütü [FAZLAR.md](FAZLAR.md) dosyasında.

## Şu ana kadar yapılanlar

- **İş ilanı veri seti:** 42 ilan (AI 10, backend 10, IT destek 8, fullstack 6, mobil 5, frontend 2, karma 1), 181 benzersiz beceri, şema v2.3. Her gereksinim satırında katman, kategori, öncelik, beklenen seviye ve "X veya Y" alternatif grupları var. Doğrulayıcıdan 0 hatayla geçiyor.
- **Müfredat köprüsü:** Afyon Kocatepe Üniversitesi Bilgisayar Mühendisliği'nin herkese açık Bologna Bilgi Paketi'nden 82 ders ve 421 öğrenme çıktısı çekildi. Her ders, dayanağı (kazanım / hafta) ve güveniyle ilan becerilerine eşlendi.
  - **Bulgu:** AI ve backend ilanlarında en çok istenen becerilerden olan Git, müfredatta sadece bir seçmeli derste geçiyor. Docker, CI/CD, Linux ve ITIL zorunlu derslerde yok.
- **Öğrenci şeması:** üç katman var. (1) Gizli değişkenler: sistemin görmediği "doğru cevap". (2) Belgeler. (3) Kanıt nesneleri: beceri, seviye 0-4, kaynak, alıntı, güven, tarih.
- **Kör etiketleme hattı:** öğrenci dosyasından gizli bilgileri çıkarıp sadece belgeleri içeren bir paket üreten betik ve hazır prompt. İki farklı LLM ailesi (Gemini, GPT) 5 kurgusal öğrenciyi puanladı. Aralarındaki uyum (ağırlıklı Cohen kappa) 0,94.
- **Karşılaştırma motoru v1:** yargıç ortalamasıyla karşılaştırıldığında 15 kararın 13'ü yarım puandan yakın, kappa ≈ 0,94. *(Bu sayının neden iyimser olduğu için [Sınırlamalar](#sınırlamalar-ve-dürüst-notlar) bölümüne bakın.)*

## Karşılaştırma motoru nasıl çalışıyor?

Benzetme: **terzi provası.** Önce ölçü alınır (kanıtlar), sonra kalıpla (ilanlar) karşılaştırılır, nerenin dar nerenin bol olduğu söylenir.

1. **Kanıt toplama.** Ders kanıtları otomatik üretilir: transkript + ders→beceri eşlemesi. Not düştükçe kanıtın güveni de düşer. GitHub, staj, proje ve CV kanıtları şimdilik elle hazırlanmış kanıtlardan gelir; Faz 6'da yerel LLM çıkarıcı bu işi devralacak.
2. **Beceri seviyesi.** Her kanıtın gücü = `seviye × (0,5 + 0,5 × güven) × kaynak ağırlığı` (GitHub/iş 1,0 · staj 0,9 · proje 0,85 · sertifika 0,75 · hoca 0,7 · ders 0,6 · CV beyanı 0,3). Beceri başına en güçlü kanıt alınır. Farklı türden destekleyen kaynaklar varsa en fazla +0,5 bonus eklenir.
3. **Pazar.** Staj, junior ve mid ilanları dahil edilir, senior ilanlar hariç tutulur. Zorunlu maddeler 1, artı maddeler 0,4 ağırlık alır. Staj/junior ilanlarında beklenen seviye en fazla 3'tür. Rolü ayırt eden beceriler ilan sıklığından **hesaplanır**, elle seçilmez.
4. **Karşılaştırma.** Her ilan için karşılama oranı hesaplanır. Rolü ayırt eden becerilerin karşılanma oranı %30'un altındaysa bir **kapı** puanı kısar: Git ve SQL bilmek bir Java geliştiricisini AI mühendisi yapmaz. Rol puanı, öğrenciye **en uygun 3 ilanın** ortalamasıdır.
5. **Puan ve eksikler.** Karşılama oranından 0-4 hazırlık puanı çıkar; eşikler önceden sabitlenmiştir. En çok puan kaybettiren beceriler "şu anki / beklenen seviye" bilgisiyle listelenir.

Tüm ayar sayıları `kariyer/motor.py` dosyasının başında toplanmıştır. Hepsi **varsayımdır** ve Faz 8'de kalibre edilecek.

## Proje yapısı

```
kariyer-asistani/
├── README.md                     bu dosya
├── FAZLAR.md                     faz faz yol haritası ve ilerleme günlüğü
│
├── veri/                         SADECE VERİ (kod yok)
│   ├── ilanlar.json              iş ilanı veri seti (şema v2.3, 42 ilan, 181 beceri)
│   └── mufredat/
│       ├── aku_bilmuh_dersler.json     82 ders: amaç, içerik, öğrenme çıktıları, haftalık konular
│       └── ders_beceri_eslesme.json    ders → beceri eşlemesi (dayanak + güven), elle düzenlenen kaynak veri
│
├── kariyer/                      PROJENİN KODU (Python paketi)
│   ├── motor.py                  karşılaştırma motoru: kanıt → beceri seviyesi → ilan karşılama → puan + eksikler
│   ├── dogrulama.py              ilan, ders→beceri eşlemesi ve öğrenci dosyası doğrulayıcıları
│   ├── etiketleme.py             kör etiketleme paketi (gizli bilgileri çıkarır, sızıntı kontrolü yapar)
│   └── degerlendirme.py          LLM yargıç dosyası kontrolü + motoru yargıçlarla karşılaştırma (kappa, Spearman)
│
├── araclar/                      TEK SEFERLİK / ARA SIRA ÇALIŞAN ARAÇLAR
│   ├── mufredat_cek.py           müfredatı herkese açık Bologna Bilgi Paketi'nden çeker
│   └── sozluk_uret.py            belgeler/siniflandirma_sozlugu.txt'yi ilan verisinden üretir
│
└── belgeler/                     İNSANIN OKUYACAĞI DOSYALAR
    ├── siniflandirma_sozlugu.txt alan/etiket adlarının anlamı, 181 becerinin örnek cümleleri
    ├── ders_beceri_tablosu.txt   eşleme + "piyasa istiyor, müfredatta yok" tablosu
    ├── sema_aciklama.txt         öğrenci şeması (ogrenci-0.1)
    └── etiketleme_promptu.txt    LLM yargıçlar için hazır prompt
```

Sürüm geçmişi (ör. motorun ilk sürümü v0) dosya adlarıyla değil, **git geçmişiyle** tutulur.

## Çalıştırma

Gereksinim: **Python 3.12+**. Şu ana kadarki bütün kod yalnızca standart kütüphaneyi kullanıyor. Komutlar proje kökünden çalıştırılır.

```bash
python -m kariyer.dogrulama hepsi          # ilan + eşleme (+ varsa öğrenci) doğrulaması; TOPLAM HATA 0 olmalı
python -m kariyer.dogrulama ilanlar        # sadece ilan veri seti: şema, beceri sıklığı, rol/alt dal dağılımı
python -m kariyer.dogrulama eslesme        # ders→beceri eşlemesi + belgeler/ders_beceri_tablosu.txt
python araclar/sozluk_uret.py              # ilanlar değişince sözlüğü yeniden üret
python araclar/mufredat_cek.py             # (isteğe bağlı) müfredatı yeniden çek, ~6-8 dk
```

Motor, etiketleme ve değerlendirme bir **öğrenci dosyası** bekler (varsayılan `veri/ogrenci/altin_tohum.json`). Kurgusal öğrenci verisi bu depoda **paylaşılmadığı** için ([aşağıya bakın](#veri-ve-gizlilik)), şemaya (`belgeler/sema_aciklama.txt`) uyan kendi öğrenci dosyanızla çalıştırın:

```bash
python -m kariyer.dogrulama ogrenci <ogrenci_dosyasi.json>
python -m kariyer.motor <ogrenci_dosyasi.json>          # -> cikti/motor_sonuc.json, cikti/motor_rapor.txt
python -m kariyer.etiketleme <ogrenci_dosyasi.json>     # -> kör etiketleme paketi
python -m kariyer.degerlendirme motor                    # motor vs veri/ogrenci/yargic_etiketleri/*.json
```

## Veri ve gizlilik

| Veri | Depoda mı? | Neden |
|---|---|---|
| İlan veri seti (`veri/ilanlar.json`) | ✅ | Gereksinimler yapılandırılmış hâlde; ilan metninden sadece kısa alıntılar var |
| Ham ilan metinleri | ❌ | Elle kopyalanmış tam ilan metinleri; telif ve kaynak gizliliği |
| Müfredat JSON'u | ✅ | Herkese açık Bilgi Paketi'nden; **öğretim elemanı adları bilerek alınmadı** |
| Resmi müfredat PDF'i | ❌ | Gerek yok; JSON hâli `araclar/mufredat_cek.py` ile yeniden üretilebilir |
| Kurgusal / sentetik öğrenci verisi, yargıç etiketleri, motor çıktıları | ❌ | Şimdilik paylaşılmıyor |
| Gerçek öğrenci verisi | ❌ | Hiç kullanılmadı. Kullanıldığında yalnızca yerelde işlenecek |

Ek kurallar:
- **Öğrenci bilgi sistemine (OBS) erişilmez.** Ders bilgisi giriş gerektirmeyen herkese açık katalogdan alınır.
- **LinkedIn, Kariyer.net vb. sitelerden otomatik veri çekilmez** (kullanım şartları). İlanlar elle toplanır.

## Sınırlamalar ve dürüst notlar

- **Henüz hiçbir model eğitilmedi.** Motor kural tabanlıdır; ağırlıkları ve eşikleri varsayımdır.
- **Değerlendirme çok küçük bir örnekle yapıldı:** 5 kurgusal öğrenci, 15 karar. v1'deki değişiklikler, v0'ın aynı 15 karardaki hatalarına bakılarak yapıldı. Yani v1'in bu kararlarda iyi çıkması beklenen bir sonuç. Asıl sınav, motorun hiç görmediği sentetik öğrencilerle Faz 5-7'de yapılacak.
- **Referans etiketler LLM yargıçlardan geliyor**, insan uzmandan değil. İki modelin birbiriyle anlaşması, ikisinin de doğru olduğu anlamına gelmez.
- **Kanıt çıkarıcı henüz yok.** Motor şimdilik "kusursuz çıkarıcı" varsayımıyla çalışıyor.
- **Müfredat tek bir bölüme dayanıyor** (2022-2023 müfredatı). Bilgi Paketi'nde 9 dersin sayfasında başka bir dersin içeriği kopyalanmış; bu dersler işaretlendi ve eşlemede güvenleri düşürüldü.
- **İlan sayısı hâlâ az:** ana rol başına hedef 12-15. Backend'de staj/junior ilanı az.

---

*Lisans henüz belirlenmedi.*
