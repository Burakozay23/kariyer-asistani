# Kariyer Analiz Asistanı

> 🚧 **Bu proje geliştirme aşamasındadır.** Şu an **Faz 9 / 10**'dayız: gerçek belge okuyucuları ve rapor (HTML/PDF) çalışıyor; ML karar modeli (LightGBM) sentetik öğrenciler ve LLM yargıç etiketleriyle eğitildi ve az sayıda gönüllü öğrencinin belgeleriyle **yerelde** denendi. Sırada insan etiketleriyle ölçüm ve gerçekçi sentetik veriyle yeniden eğitim var. Ayrıntılı yol haritası: [FAZLAR.md](FAZLAR.md)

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
| 4 | Çekirdek karşılaştırma motoru (kural tabanlı) | ✅ v1 (artık kıyas ve alarm) |
| 5 | Sentetik öğrenci üreteci | ✅ |
| 6 | Kanıt çıkarıcı (kural + yerel LLM) | ✅ |
| 7 | Etiketleme ve toplu değerlendirme | ✅ |
| 8 | ML karar modeli ve aktif öğrenme | ✅ |
| 9 | **Gerçek belge okuyucuları, rapor ve anlatıcı** | 🔄 **şu an burada** |
| 10 | Kariyer dijital ikizi | ⏳ |

Faz 1-7 projenin ilk "uçtan uca çalışan ince dilimidir". Her fazın amacı, adımları ve bitiş ölçütü [FAZLAR.md](FAZLAR.md) dosyasında.

## Şu ana kadar yapılanlar

- **İş ilanı veri seti:** 42 ilan (AI 10, backend 10, IT destek 8, fullstack 6, mobil 5, frontend 2, karma 1), 179 benzersiz beceri, şema v2.3. Doğrulayıcıdan 0 hatayla geçiyor.
- **Müfredat köprüsü:** Afyon Kocatepe Üniversitesi Bilgisayar Mühendisliği'nin herkese açık Bologna Bilgi Paketi'nden 82 ders ve 421 öğrenme çıktısı; her ders dayanağı ve güveniyle ilan becerilerine eşlendi.
  - **Bulgu:** AI ve backend ilanlarında en çok istenen becerilerden olan Git, müfredatta sadece bir seçmeli derste geçiyor. Docker, CI/CD, Linux ve ITIL zorunlu derslerde yok.
- **Sentetik öğrenci üreteci** (`kariyer/uretec.py`): gizli yetenek değişkenleri + 7 arketip karışımı → transkript, GitHub, staj, proje, CV, sertifika, hoca yorumu. Etiketi üreteç değil, kör paketlerle LLM yargıçlar koyar.
- **Kanıt çıkarıcı** (`kariyer/cikarici.py`): yapılandırılmış alanlarda kural ve sözlük, serbest metinde yerel qwen3. Kilitler: beceri adı listeden, alıntı belgede geçmeli, seviye/güveni kural belirler. Kanıt derinliği: bir beceri kaç farklı staj gününde / kaç farklı repoda geçiyor.
- **ML karar modeli** (`kariyer/model.py`): motordan ve çıkarıcıdan gelen 31 sayıdan rol başına 0-4 hazırlık puanı öğrenen, "kanıt artınca puan düşemez" kısıtlı LightGBM. Görmediği öğrencilerde (5 katlı, öğrenci gruplu çapraz doğrulama) LLM yargıçla birebir uyum ~%79, ağırlıklı kappa 0,91; kural motoru ~%64 / 0,84.
- **Aktif öğrenme** (`kariyer/aktif.py`): geniş bir aday havuzundan modelin en kararsız olduğu öğrenciler seçilip yargıca gönderildi (2 tur, toplam 245 kurgusal öğrenci).
- **Gerçek belge okuyucuları** (`kariyer/gercek.py`): iki transkript biçimi, GitHub (API + README + bağımlılık dosyaları), CV, üç farklı staj defteri biçimi. Staj defterinde yerel qwen3 her cümleyi "yaptı / izledi / eğitim" diye ayırır; edilgen yazılmış defter cezalandırılmasın diye üslup değişmezlik testi var (`kariyer/uslup_testi.py`).
- **Rapor** (`kariyer/rapor.py`): rol başına ondalık puan, en güçlü kanıtlar ve dayanakları, modelin puan gerekçesi (katkı dökümü), en yakın ilanlar, eksikler, "şunu yaparsan" senaryoları, model-formül ayrışması için insan kontrolü uyarısı. HTML ve PDF (ek kütüphane gerektirmez).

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
├── requirements.txt              numpy, scikit-learn, lightgbm, pdfplumber, python-docx
│
├── veri/                         SADECE VERİ (kod yok)
│   ├── ilanlar.json              iş ilanı veri seti (şema v2.3)
│   ├── teknoloji_sozlugu.json    teknoloji / paket adı / görev kalıbı → beceri sözlüğü
│   └── mufredat/                 82 ders + ders → beceri eşlemesi
│
├── kariyer/                      PROJENİN KODU (Python paketi)
│   ├── motor.py                  kural tabanlı karşılaştırma motoru (kıyas ve alarm)
│   ├── uretec.py, uretec_ayarlari.py   sentetik öğrenci üreteci
│   ├── cikarici.py               kanıt çıkarıcı (kural + yerel LLM)
│   ├── model.py                  ML karar modeli (LightGBM): değerlendir / eğit / altın
│   ├── aktif.py                  aktif öğrenme: aday havuzu, seçim, kör paket
│   ├── gercek.py                 gerçek belge okuyucuları (transkript, GitHub, CV, staj) + birleştirme
│   ├── rapor.py                  gerçek öğrenci raporu (HTML/PDF)
│   ├── uslup_testi.py            üslup değişmezlik testi
│   ├── dogrulama.py, etiketleme.py, degerlendirme.py
│
├── araclar/                      müfredat çekme, sözlük üretme
└── belgeler/                     sözlük, şema, etiketleme promptu, üreteç tarifleri
```

Sürüm geçmişi (ör. motorun ilk sürümü v0) dosya adlarıyla değil, **git geçmişiyle** tutulur.

## Çalıştırma

Gereksinim: **Python 3.12+**, `pip install -r requirements.txt`, yerel LLM için [Ollama](https://ollama.com) (`qwen3:8b`, `qwen3-embedding:0.6b`). Komutlar proje kökünden çalıştırılır.

```bash
python -m kariyer.dogrulama hepsi                 # ilan + eşleme doğrulaması; TOPLAM HATA 0 olmalı
python -m kariyer.uretec                          # sentetik öğrenciler -> veri/ogrenci/sentetik.json
python -m kariyer.cikarici calistir <öğrenci.json> --model qwen3:8b
python -m kariyer.model degerlendir --okuyucu qwen3_8b   # çapraz doğrulama
python -m kariyer.model egit --okuyucu qwen3_8b          # -> cikti/model/karar_modeli.txt
```

Gerçek öğrenci (belgeler `veri/ogrenci/gercek/<öğrenci>/` klasöründe, git dışı):

```bash
python -m kariyer.gercek transkript|github|cv|staj veri/ogrenci/gercek/<öğrenci>
python -m kariyer.gercek birlestir
python -m kariyer.rapor hazirla                   # çıkarıcı + motor + model + senaryolar
python -m kariyer.rapor yaz                       # -> veri/ogrenci/gercek/sonuc/rapor_<öğrenci>.html/.pdf
```

## Veri ve gizlilik

| Veri | Depoda mı? | Neden |
|---|---|---|
| İlan veri seti (`veri/ilanlar.json`) | ✅ | Gereksinimler yapılandırılmış hâlde; ilan metninden sadece kısa alıntılar var |
| Ham ilan metinleri | ❌ | Elle kopyalanmış tam ilan metinleri; telif ve kaynak gizliliği |
| Müfredat JSON'u | ✅ | Herkese açık Bilgi Paketi'nden; **öğretim elemanı adları bilerek alınmadı** |
| Resmi müfredat PDF'i | ❌ | Gerek yok; JSON hâli `araclar/mufredat_cek.py` ile yeniden üretilebilir |
| Kurgusal / sentetik öğrenci verisi, yargıç etiketleri, motor çıktıları | ❌ | Şimdilik paylaşılmıyor |
| Gerçek öğrenci verisi (belgeler, okunan dosyalar, puanlar, raporlar, test notları) | ❌ | Gönüllü öğrencilerin belgeleri yalnızca yerelde, yerel modelle işlendi; hiçbiri ve onlardan türeyen hiçbir sonuç depoya konmaz |

Ek kurallar:
- **Öğrenci bilgi sistemine (OBS) erişilmez.** Ders bilgisi giriş gerektirmeyen herkese açık katalogdan alınır.
- **LinkedIn, Kariyer.net vb. sitelerden otomatik veri çekilmez** (kullanım şartları). İlanlar elle toplanır.

## Sınırlamalar ve dürüst notlar

- **Model, LLM yargıçları taklit ediyor:** eğitim etiketleri Gemini'den (ve bir kısmı GPT'den) geliyor; insan uzman etiketi henüz yok. Modelin yargıçla uyumu yüksek, ama bu "doğru" olduğu anlamına gelmez.
- **Gerçek öğrenci testi çok küçük:** birkaç gönüllü öğrenci. Gerçek belgeler sentetik olanlardan çok daha çeşitli; okuyucu hatalarının çoğu bu testte ortaya çıktı ve düzeltildi. Puan ölçeğinin cömert olup olmadığı insan etiketleriyle ölçülecek.
- **Sentetik veri gerçeği tam yansıtmıyor:** örneğin gerçek staj defterleri sentetik olanlardan çok daha uzun; gerçekçi sentetik veri sıradaki adım.
- **Kapsam:** sadece AI, backend ve IT destek rolleri; gömülü sistemler gibi alanlar ilan setinde yok.
- **Müfredat tek bir bölüme dayanıyor** (2022-2023 müfredatı); 9 dersin Bilgi Paketi sayfasında başka dersin içeriği kopyalanmış, bu dersler işaretli.
- **İlan sayısı hâlâ az:** ana rol başına hedef 12-15.

---

*Lisans henüz belirlenmedi.*
