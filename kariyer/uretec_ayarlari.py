"""Sentetik öğrenci üretecinin BÜTÜN ayarları (Faz 5). Hepsi VARSAYIMDIR, ölçülmüş istatistik değildir.

Kullanıcı 2026-12-10'da onayladı (belgeler/uretec_tarifleri.txt). Bir sayıyı değiştirmek için sadece bu dosyayı düzenle,
sonra `python -m kariyer.uretec` ile yeniden üret. Rastgelelik tohumu sabit: aynı ayarlar = aynı öğrenciler.
"""

OGRENCI_SAYISI = 150
TOHUM = 20261210
BUGUN = "2026-12-08"          # üretilen tarihler bundan sonra olamaz (doğrulayıcıyla aynı)

GIZLI = ["matematik_temeli", "kodlama_pratigi", "kod_hijyeni", "ingilizce", "erteleme_egilimi", "sistem_ag_yatkinligi"]

# ------------------------------------------------------------------ arketip tarifleri (z puanı ortalamaları)
#                              mat   kod   hij   ing   ert   sis
TARIF = {
    "teorik_akademisyen":    [+1.2, -0.6, +0.3, +0.5, -0.8, 0.0],
    "alayli_pratikci":       [-0.6, +1.3, +0.2, 0.0, +0.4, +0.3],
    "tutorial_avcisi":       [-0.2, +0.1, -1.0, +0.2, +0.6, -0.2],
    "gec_uyanan":            [-0.3, +0.3, 0.0, -0.2, 0.0, 0.0],   # erteleme uyanıştan önce + GEC_UYANAN_ERKEN_ERTELEME
    "dengeli_yildiz":        [+0.9, +1.1, +1.0, +0.8, -1.0, +0.3],
    "yanlis_yone_odaklanan": [0.0, +0.6, 0.0, 0.0, 0.0, 0.0],    # + yönelim çoğunlukla hedef rolden farklı
    "ortalama":              [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
}
GEC_UYANAN_ERKEN_ERTELEME = 1.2      # uyanış yarıyılından önce eklenir (gec_uyanan ağırlığıyla çarpılır)
UYANIS_YARIYILLARI = [3, 4, 5]
GEC_UYANAN_ESIK = 0.3                # bu ağırlığın altında uyanış etkisi yok sayılır

# Baskın arketip sıklıkları (toplam 1)
ARKETIP_SIKLIK = {"ortalama": 0.25, "teorik_akademisyen": 0.20, "tutorial_avcisi": 0.15, "gec_uyanan": 0.12,
                  "alayli_pratikci": 0.10, "yanlis_yone_odaklanan": 0.10, "dengeli_yildiz": 0.08}
DIRICHLET_BASKIN = 2.0
DIRICHLET_DIGER = 0.3
KUCUK_AGIRLIK_ESIGI = 0.05           # bunun altındaki karışım payları sıfırlanır (okunabilirlik)

# Kişisel sapma: standart sapma ve değişkenler arası ilişki (korelasyon)
KISISEL_SAPMA = 0.6
KORELASYON = {
    ("matematik_temeli", "kodlama_pratigi"): 0.2,
    ("kodlama_pratigi", "kod_hijyeni"): 0.4,
    ("ingilizce", "matematik_temeli"): 0.2,
    ("ingilizce", "kodlama_pratigi"): 0.2,
    ("erteleme_egilimi", "kod_hijyeni"): -0.3,
    ("erteleme_egilimi", "matematik_temeli"): -0.2,
    ("sistem_ag_yatkinligi", "kodlama_pratigi"): 0.2,
}

# ------------------------------------------------------------------ nüfus
SINIF_DAGILIMI = {2: 0.15, 3: 0.35, 4: 0.50}           # sınıf -> oran ; tamamlanan yarıyıl = 2 x (sınıf - 1)
GIRIS_YILI = {2: 2025, 3: 2024, 4: 2023}               # 2026 güz döneminde
HEDEF_ROL_DAGILIMI = {"ai": 0.40, "backend": 0.35, "it_destek": 0.25}
ROL_YONELIM = {"ai": "ai", "backend": "backend", "it_destek": "it"}
YANLIS_YONE_SAPMA = 0.9              # yönelim ≠ hedef olasılığı = bu x yanlis_yone ağırlığı
BASKA_YONELIMLER = ["oyun", "web_on_yuz", "gomulu", "belirsiz", "ai", "backend", "it"]

# ------------------------------------------------------------------ özel tipler (olasılıklar)
def ozel_tip_olasiliklari(w, sinif, gizli):
    """w: arketip ağırlıkları, gizli: gizli değişkenler sözlüğü."""
    zayif_kodlayici = 0.20 if gizli["kodlama_pratigi"] < -0.5 else 0.0   # eksik veri rastgele değil: zayıflar saklar
    return {
        "github_yok": 0.15 + 0.50 * w.get("teorik_akademisyen", 0) + zayif_kodlayici,
        "ozel_repo": 0.05,
        "calisan_ogrenci": 0.08 + 0.35 * w.get("alayli_pratikci", 0),
        "vibe_coder": 0.05 + 0.40 * w.get("tutorial_avcisi", 0),
        "takim_projesi": {2: 0.05, 3: 0.20, 4: 0.45}[sinif],
        "arastirmaci": 0.04 + 0.15 * (w.get("teorik_akademisyen", 0) + w.get("dengeli_yildiz", 0)),
    }

# ------------------------------------------------------------------ transkript
# Ders profili: hangi gizli değişken notu ne kadar belirler + zorluk kayması (eksi = zor ders)
DERS_PROFILI = {
    "matematik": ({"matematik_temeli": 0.7}, -0.3,
                  ["BM105", "BM106", "BM107", "BM108", "BM116", "BM208", "BM213", "BM206", "BM311", "BM304", "BM216",
                   "BM219", "BM310", "SD302", "SD312", "SD303"]),
    "programlama": ({"kodlama_pratigi": 0.45, "matematik_temeli": 0.3}, 0.0,
                    ["BM111", "BM114", "BM215", "BM217", "BM214", "BM218", "BM308", "BM312", "SD301", "SD307", "SD317",
                     "SD321", "SD323", "SD316", "SD306", "SD304", "SD319", "SD318", "SD310", "SD320"]),
    "sistem": ({"sistem_ag_yatkinligi": 0.45, "matematik_temeli": 0.25, "kodlama_pratigi": 0.1}, 0.0,
               ["BM309", "BM313", "BM315", "SD313", "SD315", "SD322"]),
    "ingilizce": ({"ingilizce": 0.7}, 0.1, ["YAD101", "YAD102", "BM221"]),
}
GENEL_DERS = ({}, 0.6)                # diğer dersler (Atatürk İlkeleri, Türk Dili, İSG, seçmeli I, alan dışı): kolay
ERTELEME_ETKISI = 0.35                # performans -= bu x erteleme
NOT_GURULTUSU = 0.55
# performans -> harf notu (alt sınırlar, büyükten küçüğe). Altı FF.
# Gerçekçilik ayarı (2026-12-10): ilk üretimde eşikler 0.3 daha yüksekti; AGNO ortalaması 2.35 ve öğrencilerin
# %49'unda geçilmemiş ders çıktı (fazla sert). Eşikler 0.3 aşağı çekildi. Bu ayar hazırlık etiketlerine göre DEĞİL,
# not dağılımının makul görünmesi için yapıldı; gerçek bölüm istatistiği olmadığı için hâlâ varsayımdır.
NOT_ESIKLERI = [(1.0, "AA"), (0.55, "BA"), (0.15, "BB"), (-0.2, "CB"), (-0.55, "CC"), (-0.9, "DC"), (-1.25, "DD")]
DEVAMSIZLIK_OLASILIGI = 0.25         # FF alan ve ertelemesi > 0.8 olan öğrencide FF yerine DZ olasılığı
ON_KOSUL = {"BM106": ["BM105"], "BM108": ["BM107"], "BM114": ["BM111"]}
TUM_ILK4 = {"BM312", "BM405"}

# Seçmeli grupları: yarıyıl -> (adet, aday dersler)
SECMELI = {
    1: [(1, ["YAD101"]), (1, ["BES101", "GRS101", "GS101", "KP101", "SD101", "SD113", "SD115"])],
    2: [(1, ["YAD102"])],
    3: [(1, ["ALN901"])],
    4: [(1, ["ALN902"])],
    5: [(2, ["SD301", "SD303", "SD307", "SD313", "SD315", "SD317", "SD319", "SD321", "SD323"])],
    6: [(2, ["SD302", "SD304", "SD306", "SD310", "SD312", "SD316", "SD318", "SD320", "SD322"])],
}
# Yönelime göre tercih edilen seçmeliler (ağırlık x5)
SECMELI_TERCIH = {
    "ai": {"SD307", "SD301", "SD303", "SD306", "SD304", "SD320"},
    "backend": {"SD317", "SD321", "SD323", "SD318", "SD304"},
    "it": {"SD313", "SD315", "SD322", "SD310"},
    "oyun": {"SD319", "SD317", "SD316", "SD320"},
    "web_on_yuz": {"SD321", "SD317", "SD318"},
    "gomulu": {"SD315", "SD303", "SD310", "SD312"},
    "belirsiz": set(),
}

# ------------------------------------------------------------------ GitHub ve projeler
# Alan -> olası stack'ler: (görünen dil, [beceriler]). Beceri adları ilanlar.json'dan; üreteç başta kontrol eder.
STACKLER = {
    "ai": [("Python", ["python", "python_veri_ml_kutuphaneleri", "ml_temelleri"]),
           ("Python", ["python", "llm_uygulama_rag", "vektor_db_embedding_arama", "llm_saglayici_api"]),
           ("Jupyter Notebook", ["python", "derin_ogrenme_framework", "derin_ogrenme_temelleri"])],
    "backend": [("Java", ["java", "spring_boot", "rest_api_tasarim", "sql_iliskisel_db", "orm_deneyimi"]),
                ("C#", ["csharp", "dotnet", "aspnet_core", "rest_api_tasarim", "sql_iliskisel_db"]),
                ("Python", ["python", "python_web_framework", "rest_api_tasarim", "sql_iliskisel_db"]),
                ("JavaScript", ["nodejs_backend", "javascript_es6", "rest_api_tasarim", "nosql_veritabani"])],
    "it": [("PowerShell", ["script_otomasyon", "kimlik_erisim_yonetimi"]),
           ("Markdown", ["sanallastirma", "sunucu_sistem_yonetimi", "linux_gelistirme", "ag_temelleri"]),
           ("Shell", ["script_otomasyon", "linux_gelistirme"])],
    "oyun": [("C#", ["csharp"])],
    "web_on_yuz": [("JavaScript", ["react", "javascript_es6", "html_css_scss"]),
                   ("HTML", ["html_css_scss", "javascript_es6"])],
    "gomulu": [("C++", ["cpp"])],
}
REPO_ADLARI = {
    "ai": ["duygu-analizi", "ders-notu-asistani", "fiyat-tahmini", "goruntu-siniflandirma", "metin-ozetleme", "rag-deneme"],
    "backend": ["stok-takip-api", "kutuphane-servisi", "randevu-sistemi", "e-ticaret-backend", "blog-api", "not-sistemi-api"],
    "it": ["homelab-notlar", "ad-scriptleri", "yedekleme-scriptleri", "ag-izleme", "sunucu-kurulum-notlari"],
    "oyun": ["unity-platform-oyunu", "2d-shooter", "bulmaca-oyunu"],
    "web_on_yuz": ["portfolio", "hava-durumu-app", "todo-app", "film-arama"],
    "gomulu": ["arduino-sera", "sensor-okuma", "led-matris"],
    "tutorial": ["netflix-clone", "todo-app-tutorial", "weather-app", "crypto-tracker", "chatgpt-clone", "flappy-clone"],
    "algoritma": ["leetcode-cozumleri", "advent-of-code", "algoritma-calismalari"],
}
OZ_PROJE_ORT_LOG = 0.0               # kendi proje sayısı ~ Poisson(exp(bu + 0.8 x kodlama + 0.25 x (sınıf-3)))
TUTORIAL_ORT = 3.0                   # tutorial repo sayısı ~ Poisson(bu x tutorial ağırlığı + 0.3)
ALGORITMA_REPO_OLASILIGI = 0.15      # + 0.15 x matematik (pozitifse)

# ------------------------------------------------------------------ CV ve sertifika
CV_SISIRME_ORT = 0.6                 # kanıtsız beyan edilen beceri sayısı ~ Poisson(bu + 2 x tutorial + 1.5 x vibe)
