Durmuş Talha İnan · Emirhan Çimen · Burak Şahin Özay


# 🎓 Kariyer Analiz Asistanı

Bilgisayar mühendisliği öğrencisinin **transkriptini, GitHub'ını, CV'sini ve staj defterlerini** okuyup gerçek iş ilanlarıyla karşılaştıran, **tamamen kendi bilgisayarında çalışan** bir makine öğrenmesi uygulaması.

Çıktısı "işe girer / giremez" gibi tek bir etiket değil, **kanıta dayalı bir beceri boşluğu raporu**dur:

- Üç rol için 0-4 arası **hazırlık puanı**: Yapay Zekâ (AI), Backend, IT Destek
- Puanın **neden** böyle olduğu (modelin kendi katkı dökümü)
- Hangi becerinin hangi belgeden kanıtlandığı (repo, staj günü, ders)
- En çok puan kaybettiren **eksikler** ve sana en yakın **ilanlar**
- **"Şunu yaparsan ne olur?"**: eksik bir beceride küçük bir proje yaparsan puanın ne kadar değişir
- Sade Türkçe **sözel özet** (yerel dil modeli yazar, sayılara dokunamaz)

> 🔒 **Gizlilik:** Öğrenci belgeleri hiçbir dış servise gönderilmez. Belgeleri bilgisayarındaki yerel dil modeli (Ollama + qwen3) okur, puanı yerelde çalışan eğitilmiş model verir.

---

## İçindekiler
1. [Nasıl çalışır?](#1-nasıl-çalışır)
2. [Kurulum (Windows)](#2-kurulum-windows)
3. [Kullanım](#3-kullanım)
4. [Model nasıl eğitildi?](#4-model-nasıl-eğitildi)
5. [Başarı metrikleri](#5-başarı-metrikleri)
6. [Proje yapısı](#6-proje-yapısı)
7. [Modeli kendin yeniden eğitmek](#7-modeli-kendin-yeniden-eğitmek)
8. [Gizlilik ve veri](#8-gizlilik-ve-veri)
9. [Sınırlamalar ve gelecek çalışmalar](#9-sınırlamalar-ve-gelecek-çalışmalar)

---

## 1. Nasıl çalışır?

```
 ÖĞRENCİ BELGELERİ                                  42 GERÇEK İŞ İLANI
 transkript · GitHub · CV · staj defteri            (179 beceri, rol başına must/nice)
        │                                                    │
        ▼                                                    │
 ① OKUYUCU                                                   │
   kural: transkript, GitHub (README + bağımlılık dosyaları),│
          CV bölümleri, sertifikalar                         │
   yerel qwen3: staj defteri cümleleri ("yaptı / izledi /    │
          eğitim"), serbest metinden beceri kanıtı           │
   → kanıt listesi: beceri · seviye 0-4 · kaynak · güven      │
        │                                                    │
        ▼                                                    ▼
 ② MOTOR (ölçüm)  ── kanıtları ilanlarla karşılaştırıp her rol için 31 sayı ölçer
        │             (ilan karşılama, rolün alan becerileri, kanıt kaynakları...)
        ▼
 ③ ML MODELİ (LightGBM, "kanıt artınca puan düşemez" kısıtlı)  ── 0-4 hazırlık puanı
        │
        ▼
 ④ ANLATICI (yerel qwen3) ── sayıları sade cümlelere çevirir; sayıyı DEĞİŞTİREMEZ
        │
        ▼
 PDF RAPOR
```

Benzetme: **① hemşire** dosyadaki bilgileri forma geçirir, **② tahlil cihazı** ölçer, **③ doktor** sonuçlara bakıp teşhis koyar, **④ epikriz** hastaya anlaşılır dille verilir.

Puanı veren, yüzlerce örnekten **öğrenmiş bir ML modelidir**. Kural tabanlı motorun kendi formül puanı da raporda yer alır, ama sadece **kıyas ve alarm** içindir: model ile formül 1 puandan fazla ayrışırsa raporun başında "bir insan gözden geçirmeli" uyarısı çıkar.

---

## 2. Kurulum (Windows)

### Gerekenler
| | Neden | Nereden |
|---|---|---|
| **Python 3.12+** | Uygulamanın kendisi | [python.org](https://www.python.org/downloads/) (kurulumda **"Add python.exe to PATH"** kutusunu işaretle) |
| **Ollama** | Belgeleri okuyan yerel dil modeli | [ollama.com](https://ollama.com/download) |
| **Microsoft Edge veya Google Chrome** | Raporu PDF'e çevirmek için (Windows'ta Edge zaten yüklü) | — |
| **Ekran kartı (önerilen)** | qwen3:8b için ~6 GB VRAM. Ekran kartı olmadan da çalışır ama okuma çok yavaşlar | — |

### Adımlar
1. Depoyu indir: **Code → Download ZIP** (sonra ZIP'i aç) ya da
   ```powershell
   git clone https://github.com/Burakozay23/kariyer-asistani.git
   ```
2. Klasördeki **`Kurulum.bat`** dosyasına çift tıkla. Bu dosya bir kez çalıştırılır ve:
   - Python kütüphanelerini kurar (`requirements.txt`),
   - Ollama ile `qwen3:8b` (~5 GB) ve `qwen3-embedding:0.6b` modellerini indirir,
   - öğrenci klasörünü (`veri/ogrenci/gercek/`) oluşturur.
3. Uygulamayı başlatmak için **`Kariyer_Asistani.bat`** dosyasına çift tıkla. Tarayıcıda `http://localhost:8501` açılır. Adres sadece senin bilgisayarında çalışır, internete açık değildir.

> macOS / Linux: `pip install -r requirements.txt`, `ollama pull qwen3:8b`, `ollama pull qwen3-embedding:0.6b`, sonra `streamlit run arayuz.py`. ("Klasörü aç" düğmeleri ve PDF üretimi şimdilik Windows için yazıldı.)

---

## 3. Kullanım

### Öğrenci belgelerini koymak
`veri/ogrenci/gercek/` içine **her öğrenci için bir klasör** aç ve belgelerini koy:

```
veri/ogrenci/gercek/
└── ogrenci_1/
    ├── transkript.pdf          ← adı "transkript" ya da "transcript" ile başlamalı (AKÜ tam döküm veya OBS kısa döküm)
    ├── Ad_Soyad_CV.pdf         ← adında "CV" geçen PDF ya da Word
    ├── github.txt              ← tek satır: GitHub kullanıcı adı ya da profil adresi
    └── Staj_Defteri/           ← (varsa) staj defteri; şu biçimlerden biri:
        ├── Gün_1.docx ...         • gün gün ayrı dosyalar (adında "Gün N" ya da sonda numara)
        └── ...                    • ya da klasör yerine tek bir "...staj....docx" dosyası
                                     (her gün ayrı sayfa/bölüm veya "Stajımın X. gününde..." ile başlayan paragraflar)
```

Gerekli olan sadece **transkript**. Diğer belgeler eksikse rapor bunu belirtir. Örneğin defter yoksa staj bilgisi CV'den alınır ve yarım güvenle sayılır.

### Analiz
1. Uygulamada soldan öğrenciyi seç.
2. **▶ Analiz et** düğmesine bas. İlerleme çubuğu hangi adımda olduğunu gösterir ("Staj defteri okunuyor: gün 12/30" gibi).
3. Bitince üç rolün puanı ekranda görünür. **📄 Raporu aç (PDF)** ile raporun tamamına ulaşırsın.

İlk analiz, belgeler yerel modelden geçtiği için birkaç dakika sürer; 30 günlük bir staj defteri birkaç dakika ekler. Okunan her şey önbelleğe alınır, ikinci analiz çok daha hızlıdır.

### Çıktılar (hepsi bilgisayarında kalır)
| Dosya | İçerik |
|---|---|
| `veri/ogrenci/gercek/sonuc/rapor_<öğrenci>.pdf` | Rapor |
| `veri/ogrenci/gercek/<öğrenci>/okunan/cv_kontrol.txt` | CV'den neyin okunduğu (gözle kontrol için) |
| `veri/ogrenci/gercek/<öğrenci>/okunan/staj_kontrol.txt` | Defterin her günü "YAPTI / İZLEDİ / EĞİTİM" diye nasıl ayrıldığı |

### Puan ölçeği
| Puan | Anlamı |
|---|---|
| 0 | Bu rolle ilgili neredeyse hiç iz yok |
| 1 | Ders düzeyinde bilgi, uygulama yok |
| 2 | Bir şeyler yapılmış ama ilanların temel istekleri belirgin şekilde eksik |
| 3 | Temel isteklerin çoğu kanıtlı; staj/junior ilanlarına başvurabilir |
| 4 | Güçlü aday: aynı seviyedeki adaylardan öne çıkar |

Puanlar ondalıklıdır. **Ölçek staj/junior seviyesine göredir; 4 "senior" demek değildir.**

---

## 4. Model nasıl eğitildi?

Gerçek öğrenci verisi hassastır (KVKK). Bu yüzden model, önce **kurgusal öğrencilerle** eğitildi, sonra az sayıda **gönüllü öğrencinin kendi değerlendirmesiyle** ayarlandı. Temel ilke: **"doğru cevabı" formül değil, bağımsız bir yargıç ya da insan verir.** Aksi hâlde model sadece formülü taklit eder.

| Aşama | Ne yapıldı |
|---|---|
| **1. Pazar verisi** | 42 gerçek iş ilanı (AI, backend, IT destek ve yedek roller) elle toplandı. Her gereksinim beceri, öncelik (must/nice) ve beklenen seviye olarak yapılandırıldı: 179 beceri |
| **2. Müfredat köprüsü** | Afyon Kocatepe Üniversitesi Bilgisayar Mühendisliği'nin herkese açık Bologna Bilgi Paketi'nden 82 ders ve 421 öğrenme çıktısı alındı; dersler ilan becerilerine eşlendi |
| **3. Kural motoru (baseline)** | Kanıtları ilanlarla karşılaştıran formül. Sonradan modelin girdilerini ölçen bir araca ve alarm sistemine dönüştü |
| **4. Sentetik öğrenci üreteci** | Gizli yetenek değişkenleri (kodlama pratiği, matematik, sistem/ağ yatkınlığı...) ve 7 öğrenci tipinin karışımından tutarlı belgeler üretildi: transkript, GitHub, staj, CV, sertifika |
| **5. Kör etiketleme (LLM yargıç)** | Kurgusal öğrencilerin sadece belgeleri, gizli bilgiler çıkarılarak Gemini (ve kontrol için GPT) yargıçlarına puanlatıldı. İki yargıç arasındaki uyum ağırlıklı kappa ile ölçüldü |
| **6. Kanıt okuyucu** | Kural ve yerel qwen3. Kilitler: beceri adı listeden seçilmeli, alıntı belgede birebir geçmeli, seviye ve güveni kural belirler |
| **7. ML karar modeli** | Monotonluk kısıtlı LightGBM, motorun ölçtüğü 31 sayıdan puanı öğrenir. Öğrenci gruplu 5 katlı çapraz doğrulamayla ölçüldü |
| **8. Aktif öğrenme** | Geniş bir aday havuzundan modelin en kararsız olduğu öğrenciler seçilip yargıca gönderildi, model yeniden eğitildi (2 tur) |
| **9. Gerçek belgelerle test** | Gönüllü öğrencilerin belgeleriyle denendi. Okuyucunun gerçek hayatta takıldığı her şey düzeltildi: iki transkript biçimi, üç staj defteri biçimi, Erasmus dersleri, GitHub README ve bağımlılık dosyaları, **edilgen yazılmış defterlerin "izledi" sayılması** (üslup değişmezlik testiyle doğrulandı), alıntı kayıpları |
| **10. Gerçekçi sentetik veri** | Gönüllülerin **yalnızca sayısal desenlerine** (defter uzunluğu, edilgen oranı, commit dağılımı, README oranı...) uyan 100 yeni kurgusal öğrenci üretildi ve puanlatıldı. Gerçek metin kullanılmadı |
| **11. İnsan ayarı** | Gönüllü öğrenciler kendi raporlarını onaylayıp her rol için kendi puanlarını verdi. Bu kararlar yerel eğitimde yüksek ağırlıkla kullanıldı. Model önceden ~0.1–0.2 puan cömertti; bu eğilim giderildi |

Eğitim ağırlıkları: eski sentetik veri ×0.5, gerçekçi sentetik veri ×1, insan kararları ×10 (sadece yerel modelde; bkz. [Gizlilik](#8-gizlilik-ve-veri)).

---

## 5. Başarı metrikleri

Bütün ölçümler modelin **o öğrenciyi hiç görmediği** durumda yapıldı.

**Sentetik öğrenciler (347 öğrenci, 1.041 karar, öğrenci gruplu 5 katlı çapraz doğrulama, etiket: LLM yargıç)**

| Yöntem | Birebir | ±1 içinde | Ağırlıklı kappa | Ort. mutlak hata | Sapma |
|---|---|---|---|---|---|
| Kural motoru (formül) | %51 | %91 | 0.76 | 0.59 | +0.44 |
| Basit kalibrasyon (karşılama → puan) | %56 | %97 | 0.77 | 0.47 | −0.04 |
| **LightGBM** | **%70** | **%99** | **0.88** | **0.31** | −0.03 |

> İlk 245 öğrenciyle bu değer %79 / 0.91'di. Gerçekçi ve daha zor öğrenciler eklenince ve etiketler farklı yargıç sürümlerinden gelince düştü. Asıl hedef yargıcı değil insanı tutturmak; o tarafta model iyi.

**Gerçek gönüllü öğrenciler (5 öğrenci, 15 karar, birini-dışarıda-bırak; etiket: öğrencinin kendi puanı)**

| Model | Ort. mutlak fark | En büyük fark | 0.5'ten yakın | Sapma |
|---|---|---|---|---|
| Yerel model (insan ayarlı, o öğrenci hariç eğitildi) | **0.22** | 0.41 | **15/15** | −0.10 |
| **Depodaki model** (sadece sentetik veriyle eğitildi, insan kararı görmedi) | **0.22** | 0.54 | **14/15** | −0.14 |
| Kural motoru (formül) | 0.55 | 1.40 | 8/15 | +0.52 |

Model ile formülün ayrıştığı ve alarm çıkan kararlarda öğrencilerin kendi puanı her seferinde **modelin** tarafında çıktı.

**Bileşen testleri**
| Test | Sonuç |
|---|---|
| İki LLM yargıç arasındaki uyum (Gemini–GPT, 75 karar) | ağırlıklı kappa 0.84 |
| Kanıt okuyucu (elle hazırlanmış kurgusal öğrenciler) | yakalama %82, isabet %50 |
| Üslup değişmezlik testi (edilgen defter ile aynı defterin 1. ağız hâli) | puan farkı 0.00 (test defterin 18/30 gününde yapılabildi) |
| Staj defteri okuma hızı (numaralı cümle etiketleme) | eski yönteme göre ~3 kat hızlı, alıntı kaybı yok |

> ⚠️ Gerçek öğrenci örneği küçüktür (5 öğrenci). Bu sonuçlar umut verici ama kesin değildir.

---

## 6. Proje yapısı

```
kariyer-asistani/
├── Kurulum.bat                  tek seferlik kurulum (kütüphaneler + yerel modeller)
├── Kariyer_Asistani.bat         uygulamayı başlatır
├── arayuz.py                    yerel web arayüzü (Streamlit)
├── requirements.txt
├── model/                       depoyla gelen eğitilmiş model (sadece sentetik veri)
│
├── kariyer/                     uygulamanın kodu
│   ├── gercek.py                gerçek belge okuyucuları: transkript, GitHub, CV, staj defteri
│   ├── cikarici.py              kanıt çıkarıcı (kural + yerel qwen3)
│   ├── motor.py                 ilanlarla karşılaştırma ve ölçüm (kural tabanlı; kıyas/alarm)
│   ├── model.py                 ML karar modeli (LightGBM): ölç / eğit / insan testi
│   ├── rapor.py                 rapor (PDF)
│   ├── anlatici.py              sözel özet (yerel qwen3, sayı kilidi)
│   ├── dogrulama.py             veri doğrulayıcıları
│   └── (eğitim araçları)        uretec.py, uretec_gercekci.py, etiketleme.py, degerlendirme.py,
│                                aktif.py, egitim_hatti.py, egitim_izle.py, uslup_testi.py
│
├── veri/
│   ├── ilanlar.json             42 iş ilanı (yapılandırılmış)
│   ├── egitim_verisi.csv        modelin eğitildiği tablo (kurgusal öğrenciler, etiketli)
│   ├── teknoloji_sozlugu.json   teknoloji, paket ve görev kalıbı → beceri sözlüğü
│   ├── mufredat/                82 ders + ders → beceri eşlemesi
│   └── ogrenci/gercek/          SENİN öğrenci belgelerin (depoya hiç girmez)
│
├── araclar/                     müfredatı yeniden çekme, beceri sözlüğü üretme
└── belgeler/                    öğrenci şeması, beceri sözlüğü, müfredat–piyasa tablosu
```

---

## 7. Modeli kendin yeniden eğitmek

Modelin eğitildiği tablo depoda: **`veri/egitim_verisi.csv`**. Tabloda 342 kurgusal öğrenci × 3 rol = 1.026 satır var; her satırda motorun ölçtüğü 31 sayı, LLM yargıcın puanı ve eğitim ağırlığı bulunuyor. Gerçek öğrenci satırı **içermez**.

Bu tablodan modeli saniyeler içinde yeniden eğitip çapraz doğrulamayı görebilirsin:
```powershell
python -m kariyer.model tablodan_egit        # tablo -> çapraz doğrulama + model/karar_modeli.txt
```
Model ayarlarını (`kariyer/model.py` → `yeni_model`) değiştirip sonucu karşılaştırmak, projeyi denemenin en kolay yolu.

Kendi verinle sıfırdan eğitmek istersen: `kariyer/uretec.py` ve `kariyer/uretec_gercekci.py` kurgusal öğrenci üretir, `kariyer/etiketleme.py` gizli bilgileri çıkarıp yargıç için kör paket hazırlar. Yargıç puanlarını `veri/ogrenci/yargic_etiketleri/` klasörüne koyduktan sonra `python -m kariyer.egitim_hatti` bütün okuma ve eğitim adımlarını yüzdelik ilerlemeyle çalıştırır. Gerçek öğrencilerden onaylı puan alırsan (`veri/ogrenci/gercek/insan_etiketleri.json`) yerel eğitim bunları yüksek ağırlıkla kullanır; `python -m kariyer.model dagitim` ise gerçek veri içermeyen dağıtım modelini üretir.

## 8. Gizlilik ve veri

| Veri | Depoda mı? | Neden |
|---|---|---|
| İlan veri seti, müfredat, eşleme, sözlük | ✅ | Herkese açık kaynaklardan; müfredatta öğretim elemanı adları yok |
| Eğitilmiş model (`model/`) | ✅ | **Sadece kurgusal öğrencilerle** eğitildi |
| Eğitim tablosu (`veri/egitim_verisi.csv`) | ✅ | Kurgusal öğrencilerin ölçümleri + LLM yargıç puanları; belge ve gerçek öğrenci içermez |
| Gerçek öğrenci belgeleri, okunan dosyalar, raporlar, insan etiketleri | ❌ | KVKK: hiçbir zaman depoya konmaz; sadece yerelde, yerel modelle işlenir |
| Kurgusal öğrenci belgeleri, etiketleme paketleri ve promptu | ❌ | Gerek yok; eğitim için tablo yeterli |
| Ham ilan metinleri | ❌ | Telif ve kaynak gizliliği |

Ek kurallar:
- Öğrenci bilgi sistemine (OBS) otomatik erişilmez; transkripti öğrenci kendisi indirir.
- LinkedIn, Kariyer.net vb. sitelerden otomatik veri çekilmez; ilanlar elle toplandı.
- Arayüz sadece `localhost` üzerinden çalışır, Streamlit kullanım istatistiği kapalıdır.

---

## 9. Sınırlamalar ve gelecek çalışmalar

**Sınırlamalar**
- Transkript okuyucu ve müfredat **Afyon Kocatepe Üniversitesi Bilgisayar Mühendisliği**'ne göre yazıldı. Başka bir bölümde kullanmak için `araclar/mufredat_cek.py` ve transkript biçimi uyarlanmalı.
- Sadece üç rol değerlendiriliyor (AI, backend, IT destek). Gömülü sistemler, oyun, veri mühendisliği gibi alanlar ilan setinde yok; bu alanlarda güçlü bir öğrencinin puanı düşük çıkar (rapor bunu not olarak belirtir).
- Eğitim etiketlerinin çoğu LLM yargıçtan geliyor; insan etiketi örneği küçük.
- Okuyucu yerel 8 milyarlık bir model kullanıyor; serbest metinde hata yapabilir. Bu yüzden kontrol dosyaları (`cv_kontrol.txt`, `staj_kontrol.txt`) üretilir.

**Gelecek çalışmalar**
- **"Toplu yükleme" sinyali:** çok dosyalı ama çok az commit'li repolar sistemde işaretleniyor, model henüz kullanmıyor.
- **Ders notu ile tutarlılık:** "defterde ML yaptım" diyen ama ilgili derslerden düşük alan öğrenciyi ayırt eden ölçümler modelde hazır. Öğretmen verisi bu farkı gösterdiğinde model öğrenebilir.
- Daha fazla ilan ve yeni roller; daha fazla gönüllü öğrenciyle insan ayarı.
- **Kariyer dijital ikizi:** öğrenciyi 1. sınıftan 4. sınıfa dönem dönem takip eden, mikro hedefler veren bir yapı.

---

*Bu proje bir bilgisayar mühendisliği öğrencisinin bitirme/kişisel projesi olarak geliştirildi. Lisans henüz belirlenmedi.*
