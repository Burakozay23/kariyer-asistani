"""AKÜ Bilgisayar Mühendisliği dersleri -> ilanlar.json becerileri eşlemesi.

Eşleme elle (Claude tarafından) ders kazanımları okunarak yazıldı; her satır dayanağını gösterir.
Bu betik eşlemeyi doğrular, JSON ve okunur tablo üretir, müfredatın karşılamadığı ilan becerilerini listeler.

Kullanım: python ders_beceri_eslesme.py
Çıktılar: mufredat/ders_beceri_eslesme.json, mufredat/ders_beceri_tablosu.txt

ALANLAR
  seviye : dersin o beceriyi ne derinlikte işlediği. temel = tanıtır/açıklatır, orta = uygulatır/geliştirtir.
           Bir ders tek başına 'ileri' kanıt sayılmaz.
  dayanak: K3 = 3. öğrenme çıktısı, H5 = 5. hafta konusu, icerik = dersin içerik metni.
  guven  : yuksek = kazanım açıkça söylüyor; orta = hafta/içerik söylüyor ya da kısmi; dusuk = dolaylı.
  Bu 'dersin kapsamı'dır, öğrencinin kazandığı seviye DEĞİL. Öğrencinin seviyesi notu ve diğer kanıtlarla birleşir.
"""
import json
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).parent
DERSLER = KOK / "mufredat" / "aku_bilmuh_dersler.json"
ILANLAR = KOK / "ilanlar.json"
CIKTI_JSON = KOK / "mufredat" / "ders_beceri_eslesme.json"
CIKTI_TXT = KOK / "mufredat" / "ders_beceri_tablosu.txt"

# (beceri, seviye, dayanak, guven, not)
E = {
    # ---------- 1. yarıyıl ----------
    "BM111": [("programlama_temelleri", "orta", "K2,K3,K4,H1-H15", "yuksek", "C dili ile"),
              ("cpp", "temel", "icerik", "orta", "ders C dili; C++ farkları anlatılıyor"),
              ("performans_analizi_hata_ayiklama", "temel", "K4", "orta", "kod hatalarını düzeltme")],
    "BM113": [("ag_temelleri", "temel", "K1,K3,H11,H12", "orta", ""),
              ("donanim_yazilim_sorun_giderme", "temel", "K1,H3", "dusuk", "donanım bileşenlerini tanıma, sorun giderme yok"),
              ("bulut_platformu", "temel", "H7,H14", "dusuk", "bulut depolama/hizmetler tanıtımı")],
    "TUR101": [("iletisim_takim", "temel", "K5", "dusuk", "topluluk önünde konuşma")],
    "YAD101": [("ingilizce_teknik_iletisim", "temel", "K1-K5", "orta", "genel İngilizce, başlangıç düzeyi")],
    "SD113": [("iletisim_takim", "temel", "K1-K8", "yuksek", "seçmeli")],
    "SD115": [("iletisim_takim", "temel", "K4", "dusuk", "seçmeli, mesleki terim")],
    # ---------- 2. yarıyıl ----------
    "BM114": [("csharp", "orta", "K1,K2,K3,H1-H12", "yuksek", "WinForms"),
              ("dotnet", "temel", "H1,H14", "orta", "Visual Studio, ADO.NET"),
              ("oop_solid_patterns", "temel", "K2,H7,H10", "orta", "class, interface"),
              ("sql_iliskisel_db", "temel", "H13", "orta", "C# içinden SQL")],
    "TUR102": [("iletisim_takim", "temel", "K5", "dusuk", "topluluk önünde konuşma"),
               ("dokumantasyon_yazma", "temel", "K6,H14", "dusuk", "bilimsel yazı")],
    "YAD102": [("ingilizce_teknik_iletisim", "temel", "K1-K4", "orta", "genel İngilizce, temel düzey")],
    # ---------- 3. yarıyıl ----------
    "BM213": [("veri_yapilari_algoritmalar", "temel", "H10,H12", "dusuk", "algoritma ve çizgeye giriş")],
    "BM215": [("oop_solid_patterns", "orta", "K1,K2,K4,H12-H14", "yuksek", "kalıtım, polimorfizm, arayüz"),
              ("csharp", "orta", "H6-H11", "yuksek", ""),
              ("cpp", "temel", "K2,H1-H5", "orta", "operatör aşırı yükleme, C++ ile başlıyor"),
              ("sql_iliskisel_db", "temel", "icerik", "dusuk", "görsel veritabanı araçları, SQL")],
    "BM217": [("veri_yapilari_algoritmalar", "orta", "K1-K6,H1-H15", "yuksek", ""),
              ("bellek_performans_akli", "temel", "K3,K6", "orta", "zaman/alan karmaşıklığı, bellek temsili")],
    "BM219": [("fpga_donanim_hizlandirma", "temel", "K6", "dusuk", "FPGA/deney seti üzerinde devre kurma")],
    "BM221": [("ingilizce_teknik_iletisim", "temel", "K2,K3,K4", "yuksek", "teknik metin okuma/çeviri")],
    # ---------- 4. yarıyıl ----------
    "BM206": [("istatistik_temelleri", "orta", "K2-K8,H2-H15", "yuksek", "betimsel, dağılımlar, hipotez testi, regresyon")],
    "BM214": [("sql_iliskisel_db", "orta", "K2,K3,K5,H2-H12", "yuksek", "ER, normalizasyon, JOIN, alt sorgu; MSSQL"),
              ("veritabani_programlama_sp", "orta", "K6,H13-H15", "yuksek", "T-SQL, saklı yordam, tetikleyici"),
              ("ofis_araclari", "temel", "icerik", "orta", "ödevler ofis programları gerektiriyor")],
    "BM218": [("html_css_scss", "temel", "K1", "yuksek", ""),
              ("javascript_es6", "temel", "K1,K3", "orta", ""),
              ("web_tarayici_temelleri", "temel", "K2", "orta", "istemci/sunucu mantığı")],
    # ---------- 5. yarıyıl ----------
    "BM309": [("ag_temelleri", "orta", "K1-K5,H2-H14", "yuksek", "LAN, switch/router yapılandırma, IP")],
    "BM313": [("isletim_sistemi_kavramlari", "orta", "K1,K2,K3,K5", "yuksek", ""),
              ("eszamanlilik_senkronizasyon", "orta", "K4,H9-H11", "yuksek", "kilit, semafor, kilitlenme"),
              ("sanallastirma", "temel", "H15", "orta", "sanal makineler"),
              ("docker", "temel", "H15", "dusuk", "konteyner kavramı, Docker adı geçmiyor")],
    "SD303": [("sinyal_isleme_ai", "temel", "K1-K3", "dusuk", "biyomedikal sinyal, AI yok; seçmeli")],
    "SD307": [("python", "orta", "H1,K1", "yuksek", "seçmeli"),
              ("python_veri_ml_kutuphaneleri", "orta", "K1,H2-H3", "yuksek", "NumPy, pandas"),
              ("python_veri_araclari", "orta", "K1,K2,H4-H5", "yuksek", "veri temizleme/dönüştürme"),
              ("veri_gorsellestirme_dashboard", "temel", "K3,H6,H7", "orta", "Matplotlib, Seaborn"),
              ("istatistik_temelleri", "orta", "K3,K4,K5", "yuksek", "")],
    "SD313": [("bulut_platformu", "temel", "K1,K2", "yuksek", "IaaS/PaaS/SaaS; seçmeli"),
              ("sanallastirma", "temel", "K3,H7,H9", "orta", "")],
    "SD315": [("api_entegrasyon", "temel", "K4,H10,H11", "dusuk", "REST, MQTT gibi IoT protokolleri; seçmeli")],
    "SD317": [("java", "orta", "K1-K8", "yuksek", "seçmeli"),
              ("oop_solid_patterns", "temel", "K5", "orta", ""),
              ("sql_iliskisel_db", "temel", "K7,H12", "orta", "JDBC"),
              ("eszamanlilik_senkronizasyon", "temel", "K8,H13", "orta", "thread, senkronizasyon")],
    "SD321": [("dotnet", "temel", "K1", "yuksek", "seçmeli"),
              ("aspnet_core", "temel", "K2-K6", "orta", "ASP.NET (Web Forms); Core olduğu yazmıyor"),
              ("soap_xml_entegrasyon", "temel", "H13,H14", "orta", "XML ve web servisleri"),
              ("sql_iliskisel_db", "temel", "H11,H12", "dusuk", "")],
    "SD323": [("oop_solid_patterns", "orta", "K1-K4,H3-H14", "yuksek", "tasarım desenleri; seçmeli"),
              ("java_build_araclari", "temel", "H2", "orta", "Maven"),
              ("git", "temel", "H2", "dusuk", "Subversion işleniyor, Git değil"),
              ("katmanli_temiz_mimari", "temel", "H3", "dusuk", "MVC")],
    # ---------- 6. yarıyıl ----------
    "BM308": [("yazilim_yasam_dongusu", "orta", "K1,H3,H4", "yuksek", ""),
              ("is_analizi_gereksinim", "temel", "H5", "orta", "yazılım isterleri"),
              ("otomatik_test", "temel", "H11", "orta", "yazılım testi teorisi"),
              ("proje_yonetimi_temel", "temel", "K3,H12", "orta", ""),
              ("agile_scrum", "temel", "H3,H4", "dusuk", "süreç modelleri; Scrum adı geçmiyor"),
              ("iletisim_takim", "temel", "K4", "orta", "")],
    "BM310": [("bellek_performans_akli", "temel", "K2,K4", "orta", "önbellek, pipeline")],
    "BM312": [("yazilim_yasam_dongusu", "temel", "K2", "orta", "proje dersi"),
              ("problem_cozme_analitik", "temel", "K1", "orta", "")],
    "SD302": [("istatistik_temelleri", "temel", "K2,H5", "orta", "seçmeli")],
    "SD304": [("veri_yapilari_algoritmalar", "orta", "K1-K7", "yuksek", "seçmeli"),
              ("bellek_performans_akli", "temel", "K8", "orta", "cache-optimizasyon")],
    "SD306": [("ml_temelleri", "orta", "K2,H3,H10-H14", "yuksek", "seçmeli"),
              ("python", "temel", "H8", "orta", ""),
              ("python_veri_ml_kutuphaneleri", "temel", "K2,H8", "orta", "YZ kütüphaneleri"),
              ("derin_ogrenme_temelleri", "temel", "H4,H16", "orta", "")],
    "SD310": [("isletim_sistemi_kavramlari", "temel", "H7,H11", "dusuk", "seçmeli")],
    "SD316": [("csharp", "orta", "K1,H2", "yuksek", "Unity; seçmeli"),
              ("git", "temel", "K4,H11", "yuksek", "Git/GitHub ile takım çalışması"),
              ("yazilim_yasam_dongusu", "temel", "K2", "orta", ""),
              ("iletisim_takim", "temel", "K4", "orta", "")],
    "SD318": [("soap_xml_entegrasyon", "temel", "H3,H4,H5", "orta", "ders adı paralel hesaplama, içerik web servisleri"),
              ("rest_api_tasarim", "temel", "H14", "orta", "REST tabanlı mimari"),
              ("mikroservis", "temel", "H9", "dusuk", "SOA")],
    "SD322": [("ag_temelleri", "orta", "K1-K5,H1-H13", "yuksek", "OSPF, ACL, VPN, QoS; seçmeli"),
              ("sanallastirma", "temel", "K5,H13", "orta", "ağ sanallaştırma"),
              ("script_otomasyon", "temel", "K6,H14", "orta", "ağ otomasyonu"),
              ("rest_api_entegrasyon", "temel", "K6", "dusuk", "RESTful API ile ağ otomasyonu")],
    # ---------- 7. yarıyıl ----------
    "BM403": [("react", "temel", "K2", "orta", "React (Native olduğu yazmıyor)"),
              ("rest_api_entegrasyon", "temel", "H8", "orta", "API, HTTP, JSON"),
              ("oop_tasarim_kaliplari_mobil_mimari", "temel", "H2,H3,H13", "orta", "MVC/MVP/MVVM"),
              ("firebase", "temel", "H10,H11", "dusuk", "bulut/gerçek zamanlı veritabanı; Firebase adı geçmiyor")],
    "BM405": [("yazilim_yasam_dongusu", "orta", "K2,K3,K4", "orta", "bitirme projesi"),
              ("dokumantasyon_yazma", "orta", "H12-H14", "yuksek", "tez yazımı"),
              ("akademik_arastirma_takibi", "temel", "K1,K6", "orta", "literatür taraması"),
              ("proje_yonetimi_temel", "temel", "K5", "orta", "")],
    "SD407": [("derin_ogrenme_temelleri", "orta", "K1-K5", "yuksek", "seçmeli; elle hesap ağırlıklı"),
              ("ml_temelleri", "temel", "K5", "orta", "veri bölme, kayıp, metrik")],
    "SD411": [("ag_temelleri", "temel", "H1,H10", "dusuk", "kablosuz duyarga ağları; seçmeli")],
    "SD413": [("ag_temelleri", "orta", "K1-K8", "yuksek", "OSI, TCP/IP; seçmeli"),
              ("ag_programlama_tcp_udp", "temel", "K4", "dusuk", "taşıma katmanı teorisi; soket programlama yazmıyor"),
              ("iletisim_takim", "temel", "K9", "dusuk", "ekip projesi")],
    "SD415": [("ml_temelleri", "orta", "K1,K4", "yuksek", "sınıflama, kümeleme; seçmeli"),
              ("veri_analizi_icgoru", "temel", "K3", "orta", "")],
    "SD419": [("fpga_donanim_hizlandirma", "temel", "H12-H14", "orta", "VHDL, Spartan FPGA; seçmeli")],
    "SD425": [("sinyal_isleme_ai", "temel", "K1-K4", "dusuk", "ders adı gerçek zamanlı sistemler, içerik sayısal filtre; seçmeli")],
    "SD429": [("veri_gizliligi_guvenlik", "temel", "K1,K2", "orta", "kriptografi; seçmeli"),
              ("auth_guvenlik", "temel", "H13,H14", "dusuk", "imza, sertifika, SSL")],
    "SD431": [("derin_ogrenme_temelleri", "orta", "K1-K4", "yuksek", "CNN, RNN, LSTM; seçmeli"),
              ("ml_temelleri", "temel", "H2", "orta", ""),
              ("model_egitimi_fine_tuning", "temel", "K3,H10", "orta", "transfer öğrenme")],
    "SD433": [("derin_ogrenme_temelleri", "temel", "K3,H7-H12", "orta", "RNN, Transformer; seçmeli"),
              ("model_egitimi_fine_tuning", "temel", "K4,H13", "yuksek", "ön eğitim, ince ayar"),
              ("derin_ogrenme_framework", "temel", "K2,icerik", "orta", "Transformers kütüphanesi"),
              ("python_veri_ml_kutuphaneleri", "temel", "K2,icerik", "orta", "NLTK, spaCy"),
              ("prompt_muhendisligi_llm_degerlendirme", "temel", "H6,H15", "orta", "metrikler, zero/few-shot"),
              ("ml_temelleri", "temel", "H5", "orta", "metin sınıflandırma")],
    "SD437": [("veri_gizliligi_guvenlik", "temel", "K1,K4", "yuksek", "CIA, mevzuat; seçmeli"),
              ("kimlik_erisim_yonetimi", "temel", "H9", "orta", "erişim kontrol mekanizmaları"),
              ("guvenli_kodlama_owasp", "temel", "H11", "dusuk", "zafiyet yönetimi"),
              ("izleme_gozlemlenebilirlik", "temel", "H12", "dusuk", "güvenlik izleme")],
}

# İlan becerisiyle eşleşmeyen dersler ve nedeni
ESLESMESIZ = {
    "AİİT101": "genel zorunlu", "AİİT102": "genel zorunlu", "BM109": "İSG", "BM110": "İSG",
    "BES101": "seçmeli, alan dışı", "GRS101": "seçmeli, alan dışı", "GS101": "seçmeli, alan dışı",
    "KP101": "seçmeli, kariyer planlama (beceri değil)", "SD101": "seçmeli, alan dışı",
    "ALN901": "alan dışı seçmeli (uzaktan algılama)", "ALN902": "alan dışı seçmeli (uzaktan algılama)",
    "BM105": "matematik/fen temeli", "BM106": "matematik/fen temeli", "BM107": "matematik/fen temeli",
    "BM108": "matematik/fen temeli", "BM116": "matematik temeli (ML için dolaylı)",
    "BM208": "matematik temeli", "BM311": "matematik temeli (sayısal yöntemler)",
    "BM216": "elektronik", "BM315": "gömülü sistem (ilanlarda karşılığı yok)",
    "BM304": "kuramsal bilgisayar bilimi", "SD301": "MATLAB (ilanlarda karşılığı yok)",
    "SD312": "optimizasyon (ilanlarda karşılığı yok)", "SD319": "OpenGL (ilanlarda karşılığı yok)",
    "SD320": "görüntü işleme, MATLAB (ilanlarda karşılığı yok)", "SD403": "RFID",
    "SD405": "gömülü sistem", "SD421": "blokzincir (ilanlarda karşılığı yok)",
    "SD423": "sayfa içeriği görüntü işleme kopyası, güvenilir eşleme yapılamadı",
    "SD427": "biyoinformatik", "SD435": "robotik (kazanımlar başka dersin kopyası)",
    "200": "staj: beceri değil, deneyim kanıtı", "300": "staj: beceri değil, deneyim kanıtı",
    "BM402": "işletmede mesleki eğitim: beceri değil, deneyim kanıtı",
}

# Bilgi Paketi sayfasında görülen veri kalitesi sorunları (eşleme güvenini etkiler)
UYARILAR = {
    "BM218": "haftalık konular Veri Yapıları dersinin kopyası; eşleme kazanım ve içerikten yapıldı",
    "BM310": "içerik ve haftalık konular sinyal işleme (başka ders); kazanımlar bilgisayar mimarisi",
    "BM403": "K1, K3, K4 programlama dersi kazanımlarına benziyor; haftalık konular mobil",
    "SD315": "içerik metni Java dersine ait; kazanımlar ve haftalar IoT",
    "SD318": "ders adı Paralel Hesaplama ama içerik/kazanım/haftalar web servisleri",
    "SD421": "içerik ve haftalar bulanık mantık; kazanımlar blokzincir",
    "SD423": "içerik/kazanım/haftalar görüntü işleme; ders adı bilgi erişim",
    "SD425": "ders adı Gerçek Zamanlı Sistemler ama içerik sayısal filtre",
    "SD435": "kazanımlar Kablosuz Algılayıcı Ağlar dersinin kopyası; haftalar robotik",
}

SEVIYE = {"temel", "orta"}
GUVEN = {"yuksek", "orta", "dusuk"}


def main():
    dersler = {d["kod"]: d for d in json.load(open(DERSLER, encoding="utf-8"))["dersler"]}
    ilanlar = json.load(open(ILANLAR, encoding="utf-8"))["ilanlar"]
    beceriler = {r["beceri"] for i in ilanlar for r in i["gereksinimler"]}

    hatalar = []
    for kod in set(E) | set(ESLESMESIZ) | set(UYARILAR):
        if kod not in dersler:
            hatalar.append(f"bilinmeyen ders kodu: {kod}")
    for kod in set(E) & set(ESLESMESIZ):
        hatalar.append(f"{kod} hem eşlemede hem eşleşmesiz listesinde")
    eksik = set(dersler) - set(E) - set(ESLESMESIZ)
    for kod in sorted(eksik):
        hatalar.append(f"karar verilmemiş ders: {kod} {dersler[kod]['ad']}")
    for kod, satirlar in E.items():
        gorulen = set()
        for b, s, dayanak, g, _ in satirlar:
            if b not in beceriler:
                hatalar.append(f"{kod}: ilanlarda olmayan beceri {b}")
            if s not in SEVIYE or g not in GUVEN:
                hatalar.append(f"{kod}/{b}: geçersiz seviye/güven {s}/{g}")
            if b in gorulen:
                hatalar.append(f"{kod}: {b} iki kez")
            gorulen.add(b)
            n_kaz = len(dersler[kod]["ogrenme_ciktilari"])
            for parca in dayanak.split(","):
                if parca.startswith("K"):
                    for k in parca.replace("K", "").split("-"):
                        if not (k.isdigit() and 1 <= int(k) <= n_kaz):
                            hatalar.append(f"{kod}/{b}: dayanak {parca} dersin {n_kaz} kazanımı dışında")

    print("HATA SAYISI:", len(hatalar))
    for h in hatalar:
        print("  -", h)
    if hatalar:
        return 1

    # ---- JSON ----
    cikti = []
    for kod, d in dersler.items():
        kayit = {"kod": kod, "ad": d["ad"], "yariyil": d["yariyil"], "tur": d["tur"], "akts": d["akts"],
                 "uyari": UYARILAR.get(kod)}
        if kod in E:
            kayit["eslesmeler"] = [{"beceri": b, "seviye": s, "dayanak": da, "guven": g, "not": n or None}
                                   for b, s, da, g, n in E[kod]]
        else:
            kayit["eslesmeler"] = []
            kayit["eslesmesiz_neden"] = ESLESMESIZ[kod]
        cikti.append(kayit)
    CIKTI_JSON.write_text(json.dumps({
        "aciklama": "Ders -> ilan becerisi eşlemesi. seviye = dersin kapsamı (öğrencinin seviyesi değil). "
                    "Üretici: ders_beceri_eslesme.py",
        "dersler": cikti}, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- Kapsam analizi: ana rollerin becerileri müfredatta var mı ----
    kapsam = defaultdict(lambda: {"zorunlu": [], "secmeli": []})
    for kod, satirlar in E.items():
        tur = "zorunlu" if dersler[kod]["tur"] == "Zorunlu" else "secmeli"
        for b, s, _, g, _ in satirlar:
            if g != "dusuk":
                kapsam[b][tur].append(f"{kod}({s[0]})")

    def durum(b):
        k = kapsam.get(b)
        if k and k["zorunlu"]:
            return "ZORUNLU DERS", ", ".join(k["zorunlu"] + k["secmeli"])
        if k and k["secmeli"]:
            return "sadece seçmeli", ", ".join(k["secmeli"])
        return "YOK", ""

    satir = []
    satir.append("DERS -> BECERİ EŞLEME TABLOSU (AKÜ Bilgisayar Mühendisliği, 2022-2023 müfredatı)")
    satir.append("=" * 78)
    satir.append("seviye: temel = tanıtır, orta = uygulatır. güven: yuksek/orta/dusuk. Bu dersin KAPSAMIDIR, öğrencinin seviyesi değil.")
    satir.append("Dayanak: K = öğrenme çıktısı no, H = hafta no.\n")
    for kod, d in dersler.items():
        bas = f"[{d['yariyil']}. yy] {kod} {d['ad']} ({d['tur']})"
        if kod in E:
            satir.append(bas)
            for b, s, da, g, n in E[kod]:
                satir.append(f"     {b:38s} {s:6s} güven={g:6s} {da}" + (f"  - {n}" if n else ""))
        else:
            satir.append(bas + f"  -> eşleşme yok: {ESLESMESIZ[kod]}")
        if kod in UYARILAR:
            satir.append(f"     ! VERİ UYARISI: {UYARILAR[kod]}")
    satir.append("\n\nANA ROLLERİN 'MUST' BECERİLERİ MÜFREDATTA VAR MI?")
    satir.append("=" * 78)
    satir.append("Sayı = bu beceriyi 'must' isteyen ilan sayısı (düşük yoğunluklu ilanlar ve 'X veya Y' alternatif satırları hariç).")
    satir.append("Müfredat sütunu sadece güveni orta/yüksek eşlemeleri sayar. (t)=temel, (o)=orta.\n")
    for rol, ad in [("ai", "AI"), ("backend", "BACKEND"), ("it_destek", "IT DESTEK")]:
        sayac = defaultdict(int)
        toplam = 0
        for i in ilanlar:
            if i["rol"] != rol or i.get("bilgi_yogunlugu") == "dusuk":
                continue
            toplam += 1
            for r in i["gereksinimler"]:
                if r["oncelik"] == "must" and not r.get("alternatif_grubu") and r["kategori"] != "yumusak":
                    sayac[r["beceri"]] += 1
        satir.append(f"--- {ad} ({toplam} ilan) ---")
        for b, n in sorted(sayac.items(), key=lambda x: (-x[1], x[0])):
            if n < 2:
                continue
            dur, kanit = durum(b)
            satir.append(f"  {n:2d}  {b:36s} {dur:15s} {kanit}")
        satir.append("")
    CIKTI_TXT.write_text("\n".join(satir), encoding="utf-8-sig")

    n_es = sum(len(v) for v in E.values())
    print(f"{len(E)} ders eşlendi ({n_es} satır), {len(ESLESMESIZ)} ders eşleşmesiz, {len(UYARILAR)} veri uyarısı")
    print("yazıldı:", CIKTI_JSON.name, CIKTI_TXT.name)


if __name__ == "__main__":
    raise SystemExit(main())
