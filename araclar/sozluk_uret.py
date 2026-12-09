"""Kullanıcı için sınıflandırma sözlüğü üretir: ilanlar.json alan/etiket adlarının anlamı + beceri listesi.

Sabit açıklamalar elle yazıldı; beceri listesi ve sayılar ilan dosyasından okunur. veri/ilanlar.json değişince yeniden çalıştır.
Kullanım (proje kökünden): python araclar/sozluk_uret.py   -> belgeler/siniflandirma_sozlugu.txt
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
kaynak = sys.argv[1] if len(sys.argv) > 1 else KOK / "veri" / "ilanlar.json"
hedef = sys.argv[2] if len(sys.argv) > 2 else KOK / "belgeler" / "siniflandirma_sozlugu.txt"
d = json.load(open(kaynak, encoding="utf-8"))
I = d["ilanlar"]

SABIT = """\
SINIFLANDIRMA SÖZLÜĞÜ - ilanlar.json
====================================
Bu dosya ilanlar.json içindeki alan adlarının ve etiketlerin ne anlama geldiğini anlatır.
Beceri listesi ve sayılar dosyadan otomatik üretildi (üretim anı: {n} ilan, {b} benzersiz beceri).
Yeniden üretmek için: Claude'a "sözlüğü güncelle" demen yeterli.

Kısa benzetme: ilanlar.json bir kütüphane kataloğu gibi. Her ilan bir kitap; "rol" rafı,
"alt_dal" raftaki bölmeyi, "gereksinimler" ise kitabın içindekiler listesini gösterir.


1) İLAN KİMLİĞİ (ilan_id)
-------------------------
Ön ek rolü söyler, sayı sıra numarasıdır:
  ai_     yapay zekâ ilanı                 (ANA ROL)
  be_     backend ilanı                    (ANA ROL)
  it_     IT destek ilanı                  (ANA ROL, 2026-12-08'de frontend'in yerini aldı)
  fs_     fullstack (hem ön yüz hem arka yüz). Ayrı toplanır, backend'i besler
  fe_     frontend ilanı                   (YEDEK: veri durur, raporun odağı değil)
  mo_     mobil ilanı                      (YEDEK)
  karma_  rolü belirsiz, karışık ilan      (sıklık hesabına katılmaz)


2) ALT DAL (alt_dal) - rolün içindeki uzmanlık kolu
---------------------------------------------------
AI
  llm_rag_mlops                 LLM + RAG (belge arayıp cevaplayan sistemler) + modeli canlıya alma/işletme
  llm_agent_otomasyon           LLM ajanları ve iş akışı otomasyonu (n8n, ajan, entegrasyon)
  lowcode_ai_otomasyon          Az kodlu Microsoft araçlarıyla AI (Copilot Studio, Power Platform)
  klasik_ml_veri_bilimi         Klasik makine öğrenmesi, istatistik, veri bilimi (scikit-learn vb.)
  derin_ogrenme_sinyal_isleme   Derin öğrenme ile ses/video/sensör sinyali işleme
BACKEND
  python_django_fastapi         Python web çatıları (Django, FastAPI, Flask)
  java_spring_boot              Java + Spring Boot
  csharp_dotnet                 C# + .NET / ASP.NET Core
  cpp_sistem_dusuk_gecikme      C++ ile düşük gecikmeli sistem programlama (finans vb.)
  backend_test_otomasyon        Backend geliştirme + test otomasyonu framework'ü yazma
IT DESTEK
  son_kullanici_destek          Helpdesk / L1: çalışanların bilgisayar, hesap, yazılım sorunları
  altyapi_sistem                Sunucu, ağ, veri merkezi, sistem yönetimi
  m365_kimlik_yonetimi          Microsoft 365, Active Directory / Entra ID, kullanıcı hesapları
  uygulama_musteri_destegi      Bir yazılım ürününün müşterilerine teknik destek
FULLSTACK (adlar = kullanılan teknoloji ikilisi)
  dotnet_react, java_react, node_angular_react, ts_react_python_veri,
  dotnet_python_react_azure, java_spring_js_ai
FRONTEND (yedek): angular, react
MOBİL (yedek):    android_native, ios_native


3) İLAN SEVİYESİ (seviye) ve deneyim_yili
-----------------------------------------
  intern   stajyer / öğrenci
  junior   0-2 yıl, yeni mezun
  mid      3-4 yıl
  senior   5+ yıl
deneyim_yili: ilanın istediği yıl. Aralık verilmişse alt sınır yazılır ve seviye ona göre
belirlenir ("2-3 yıl" -> 2 -> junior).
null = ilan yıl yazmıyor (o zaman seviye tahmindir, notlar'da "TAHMİN" yazar).


4) DİĞER İLAN ALANLARI
----------------------
dil               ilanın dili: tr / en
calisma_modeli    ofis / hibrit / uzaktan / belirtilmemis
sektor            ilanın sektörü (bankacilik, saglik, oyun, sigorta...). Metin söylemiyorsa belirtilmemis
sirket_tipi       şirket türü (kurumsal, startup, banka_teknoloji, klinik...). Yoksa belirtilmemis
istenen_kanit     ilanın beceriyi nasıl kanıtlamanı beklediği:
                    profesyonel_deneyim  iş deneyimi
                    proje                okul/kişisel proje
                    github_repo          GitHub'da görülebilir kod
                    demo                 çalışan demo / canlıya alınmış uygulama
                    yazi                 blog/teknik yazı
                    cv                   özgeçmiş
                    belirtilmemis        ilan söylemiyor
bilgi_yogunlugu   ilan ne kadar somut?
                    yuksek  teknoloji adları net
                    orta    kısmen net
                    dusuk   neredeyse hiç teknoloji adı yok -> SIKLIK HESABINA KATILMAZ
                  (Neden: "iletişimi güçlü" diyen boş ilan, piyasanın ne istediğini bozmasın.)
ham_metin_turu    birebir_kullanici = senin yapıştırdığın metinden aynen alıntı
                  ozet              = web'den okunan ilanın kısa özeti (kaynak_url ile doğrulanır)
kaynak_url        ilanın linki (varsa)
notlar            çeviride verilen kararlar, tahminler, beceri yapılmayan şartlar
                  (eğitim, şehir, haftalık gün, askerlik). Sondaki [kaynak: ... N. ilan] notu,
                  ilanın ilanlar_txt/ilanlar_txt.txt içindeki sırasını gösterir.


5) GEREKSİNİM ALANLARI (her ilanın "gereksinimler" listesindeki her satır)
--------------------------------------------------------------------------
beceri            becerinin standart adı (küçük harf, alt çizgili). Aynı beceri her ilanda
                  aynı adla yazılır ki sayılabilsin. Liste aşağıda (bölüm 6).
katman            cekirdek = o rol ailesinde neredeyse herkesin bilmesi gereken temel
                             (git, SQL, test, iletişim...)
                  stack    = belli bir teknolojiye özgü (Spring, React, Copilot Studio...)
                  Benzetme: çekirdek ehliyet, stack ise hangi marka arabayı kullandığın.
                  Rol içinde göreceli: "bulut" AI'da çekirdek, IT destekte stack olabilir.
kategori          dil           programlama ya da konuşma dili
                  framework     uygulama çatısı (Spring Boot, React)
                  kutuphane     kod kütüphanesi (PyTorch, ORM)
                  arac          araç (Git, Docker, ServiceNow)
                  kavram        bilgi/konu (REST, ağ temelleri, ITIL)
                  mimari        sistem tasarım yaklaşımı (mikroservis, katmanlı mimari)
                  platform      çalışılan ortam (bulut, Linux, Microsoft 365)
                  alan_bilgisi  sektör bilgisi (sigorta, bankacılık, sinyal işleme)
                  yumusak       sosyal/kişisel beceri (iletişim, problem çözme)
oncelik           ilanın KENDİ dili:  must = şart koşulmuş, nice = "tercihen/artı/plus"
                  (Not: piyasanın ortak must/nice kararı ileride ilan sıklığından ayrıca hesaplanacak.)
beklenen_seviye   temel          bilgi sahibi / aşina / familiar / basic
                  orta           deneyimli / solid / proficient / experience
                  ileri          hakim / derin / expert / strong / güçlü
                                 ("strong willingness to learn" seviye sayılmaz, öğrenme isteğidir)
                  belirtilmemis  ilan seviye söylemiyor
ham_metin         ilandaki ilgili cümle (birebir alıntı)
taraf             SADECE fullstack ilanlarda: on_yuz / arka_yuz / ortak
alternatif_grubu  ilan "X veya Y'den en az biri" dediğinde aynı gruptaki satırlar aynı etiketi taşır.
                  Benzetme: menüde "çorba veya salata" -> ikisi birden zorunlu değil.
                  Sıklık hesabında bir grup TEK gereksinim sayılır.
                    dil_1          programlama dili alternatifleri
                    yabanci_dil_1  yabancı dil alternatifleri (İngilizce veya Çince)
                    fw_1           framework alternatifleri
                    platform_1     platform alternatifleri
                    it_1           IT teknoloji listesi ("bir veya birkaçına ilgi")
                    ai_2den2       beş maddeden en az ikisi


6) BECERİ LİSTESİ
-----------------
Biçim: beceri_adi  [hangi rollerde]  (kaç ilanda)
       örnek ilan cümlesi
Kategoriye göre gruplu. Örnek cümle ilandan aynen alındı, anlamı oradan okunur.
"""

KATEGORI_SIRA = ["dil", "framework", "kutuphane", "arac", "kavram", "mimari", "platform",
                 "alan_bilgisi", "yumusak"]
KAT_BASLIK = {"dil": "DİLLER", "framework": "FRAMEWORK'LER", "kutuphane": "KÜTÜPHANELER",
              "arac": "ARAÇLAR", "kavram": "KAVRAMLAR", "mimari": "MİMARİ",
              "platform": "PLATFORMLAR", "alan_bilgisi": "ALAN BİLGİSİ",
              "yumusak": "YUMUŞAK BECERİLER"}

bilgi = defaultdict(lambda: {"roller": set(), "ilanlar": set(), "kat": None, "ornek": None})
for i in I:
    for r in i["gereksinimler"]:
        b = bilgi[r["beceri"]]
        b["roller"].add(i["rol"])
        b["ilanlar"].add(i["ilan_id"])
        b["kat"] = b["kat"] or r["kategori"]
        if b["ornek"] is None or len(r["ham_metin"]) < len(b["ornek"]):
            b["ornek"] = r["ham_metin"]

satirlar = [SABIT.format(n=len(I), b=len(bilgi))]
for kat in KATEGORI_SIRA:
    adlar = sorted((k for k, v in bilgi.items() if v["kat"] == kat),
                   key=lambda k: (-len(bilgi[k]["ilanlar"]), k))
    if not adlar:
        continue
    satirlar.append(f"\n--- {KAT_BASLIK[kat]} ({len(adlar)}) ---")
    for k in adlar:
        v = bilgi[k]
        ornek = v["ornek"] if len(v["ornek"]) <= 110 else v["ornek"][:107] + "..."
        satirlar.append(f"{k}  [{', '.join(sorted(v['roller']))}]  ({len(v['ilanlar'])})")
        satirlar.append(f"    \"{ornek}\"")

satirlar.append("""

7) ÇEVRİLMEYEN İLANLAR (ilanlar_txt/ilanlar_txt.txt içindeki sıra numarasıyla)
------------------------------------------------------------------------------
Kopya (zaten vardı): 10 (= fe_001, Angular)
Kapsam dışı, şimdilik çevrilmedi (12):
  oyun               2 (Unity yeni mezun), 25 (Unreal C++), 28 (Unity 2+ yıl)
  DevOps / sistem    30, 38, 42
  veri mühendisliği  29
  robotik            33
  ağ testi           34
  gömülü sistem      37
  karma              41 (Siemens stajı, teknoloji adı neredeyse yok)
  RPA                44 (VBA/UiPath, AI yok)
Txt'deki diğer ilanların hepsi ilanlar.json'da; her ilanın notlar alanında kaynak sıra no'su var.
""")

open(hedef, "w", encoding="utf-8-sig").write("\n".join(satirlar))
print("yazildi:", len(bilgi), "beceri")
