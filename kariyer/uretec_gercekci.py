"""Gerçekçi sentetik öğrenci üreteci (Faz 9.5): gerçek öğrencilerin SAYISAL desenlerine uyan kurgusal öğrenciler.

Benzetme: gerçek öğrencilerin fotoğrafını kopyalamak değil, boy-kilo-yaş dağılımına bakıp yeni ve hayalî insanlar çizmek.
Gerçek belgelerden HİÇBİR metin kullanılmaz; sadece yerelde hesaplanan sayılar (defter uzunluğu, edilgen oranı, commit
dağılımı, README oranı, CV beyan sayısı...) hedef alınır. Bütün cümleler aşağıdaki kurgusal şablonlardan üretilir.
Bu yüzden öğrenciler etiketlenmek için Gemini'ye gönderilebilir.

Temel öğrenci (gizli yetenekler, arketip, transkript) mevcut üreteçten (uretec.py) gelir; bu modül staj, GitHub, proje,
CV ve sertifika kısımlarını gerçek desenlere göre yeniden yazar.

Hedef desenler (5 gönüllü öğrencinin sayısal özeti, 2026-12-13):
  defter 27-30 gün, gün başına ~9-23 cümle; edilgen oranı öğrenciye göre %5-95; staj sayısı 1-2, stajların ~%70'inin defteri var
  repo 3-10, repo başına kendi commit 0-24 (çoğu 1-9), aktif hafta 1-4, ara sıra fork; README'siz repo ~%35
  CV beyanı 15-42, proje 1-9, sertifika 0-3, hoca yorumu yok; 4. sınıf, 6 yarıyıl

Kullanım:  python -m kariyer.uretec_gercekci [sayı]     (varsayılan 100) -> veri/ogrenci/gercekci_tur1.json
"""
import json
import math
import random
import sys
from datetime import date, timedelta

from kariyer import DERSLER, OGRENCI_DIZIN, oku, yaz_json
from kariyer import uretec as U
from kariyer import uretec_ayarlari as A

TOHUM = 20261213
ILK_NO = 3001
HEDEF = OGRENCI_DIZIN / "gercekci_tur1.json"

# ------------------------------------------------------------------ staj defteri şablonları (KURGUSAL)
# Her iş: (1. ağız, edilgen, beceriler, teknolojiler). {x} yerine o türün havuzundan bir öğe gelir.
ISLER = {
    "backend": [
        ("{servis} servisine yeni bir uç nokta ekledim", "{servis} servisine yeni bir uç nokta eklenmiştir", ["rest_api_tasarim"], []),
        ("{servis} servisindeki hatalı doğrulama kurallarını düzelttim", "{servis} servisindeki hatalı doğrulama kuralları düzeltilmiştir", ["performans_analizi_hata_ayiklama"], []),
        ("Postman ile {servis} uç noktalarının testlerini yaptım", "Postman ile {servis} uç noktalarının testleri yapılmıştır", ["api_dokumantasyon_test_araclari"], ["Postman"]),
        ("{tablo} tablosu için SQL sorguları yazdım", "{tablo} tablosu için SQL sorguları yazılmıştır", ["sql_iliskisel_db"], ["SQL"]),
        ("{tablo} tablosuna ait saklı yordamı güncelledim", "{tablo} tablosuna ait saklı yordam güncellenmiştir", ["veritabani_programlama_sp"], ["SQL Server"]),
        ("{dil} ile {servis} için birim testleri yazdım", "{dil} ile {servis} için birim testleri yazılmıştır", ["otomatik_test"], []),
        ("Servisi Docker ile paketleyip test ortamına aldım", "Servis Docker ile paketlenip test ortamına alınmıştır", ["docker"], ["Docker"]),
        ("Katmanlı mimariye uygun yeni bir servis sınıfı oluşturdum", "Katmanlı mimariye uygun yeni bir servis sınıfı oluşturulmuştur", ["katmanli_temiz_mimari"], []),
        ("Kod incelemesinde gelen yorumlara göre değişiklikleri Git'e gönderdim", "Kod incelemesinde gelen yorumlara göre değişiklikler Git'e gönderilmiştir", ["git"], ["Git"]),
        ("{servis} için hata kayıtlarını inceleyip sorunun kaynağını buldum", "{servis} için hata kayıtları incelenip sorunun kaynağı bulunmuştur", ["log_analizi"], []),
    ],
    "ai": [
        ("{veri} veri setini temizleyip eksik değerleri doldurdum", "{veri} veri seti temizlenip eksik değerler doldurulmuştur", ["python_veri_araclari"], ["pandas"]),
        ("{veri} üzerinde bir sınıflandırma modeli eğittim", "{veri} üzerinde bir sınıflandırma modeli eğitilmiştir", ["ml_temelleri"], ["scikit-learn"]),
        ("Modelin başarısını karışıklık matrisi ile değerlendirdim", "Modelin başarısı karışıklık matrisi ile değerlendirilmiştir", ["ml_temelleri"], []),
        ("PyTorch ile küçük bir sinir ağı kurup denedim", "PyTorch ile küçük bir sinir ağı kurulup denenmiştir", ["derin_ogrenme_framework"], ["PyTorch"]),
        ("Belgeleri parçalara bölüp embedding vektörlerini çıkardım", "Belgeler parçalara bölünüp embedding vektörleri çıkarılmıştır", ["vektor_db_embedding_arama"], []),
        ("Bir RAG akışı kurup sorulara belgelerden cevap ürettim", "Bir RAG akışı kurulup sorulara belgelerden cevap üretilmiştir", ["llm_uygulama_rag"], []),
        ("LLM için istem şablonlarını yazıp çıktıları karşılaştırdım", "LLM için istem şablonları yazılıp çıktılar karşılaştırılmıştır", ["prompt_muhendisligi_llm_degerlendirme"], []),
        ("Modeli FastAPI ile küçük bir servise dönüştürdüm", "Model FastAPI ile küçük bir servise dönüştürülmüştür", ["model_deployment_uretim", "python_web_framework"], ["FastAPI"]),
        ("Deney sonuçlarını grafiklerle raporladım", "Deney sonuçları grafiklerle raporlanmıştır", ["veri_gorsellestirme_dashboard"], ["matplotlib"]),
        ("Yerel bir dil modelini çalıştırıp yanıt sürelerini ölçtüm", "Yerel bir dil modeli çalıştırılıp yanıt süreleri ölçülmüştür", ["yerel_model_calistirma"], ["Ollama"]),
    ],
    "it": [
        ("{birim} biriminde yazıcı bağlantı sorununu çözdüm", "{birim} biriminde yazıcı bağlantı sorunu çözülmüştür", ["donanim_yazilim_sorun_giderme", "son_kullanici_destegi"], []),
        ("Yeni gelen bir bilgisayara Windows kurulumu yaptım", "Yeni gelen bir bilgisayara Windows kurulumu yapılmıştır", ["masaustu_isletim_sistemleri"], ["Windows"]),
        ("Active Directory üzerinde yeni kullanıcı hesabı açtım", "Active Directory üzerinde yeni kullanıcı hesabı açılmıştır", ["kimlik_erisim_yonetimi"], ["Active Directory"]),
        ("Uzak masaüstü ile bir kullanıcının e-posta sorununu giderdim", "Uzak masaüstü ile bir kullanıcının e-posta sorunu giderilmiştir", ["son_kullanici_destegi"], []),
        ("{birim} biriminde ağ kablosunu test edip arızalı portu değiştirdim", "{birim} biriminde ağ kablosu test edilip arızalı port değiştirilmiştir", ["ag_temelleri"], []),
        ("Çağrı sisteminden gelen talepleri karşılayıp kapattım", "Çağrı sisteminden gelen talepler karşılanıp kapatılmıştır", ["itsm_ticket_araci"], []),
        ("Sunucunun yedekleme görevlerini kontrol edip eksik yedeği aldım", "Sunucunun yedekleme görevleri kontrol edilip eksik yedek alınmıştır", ["sunucu_sistem_yonetimi"], []),
        ("PowerShell ile kullanıcı listesini dışa aktaran bir betik yazdım", "PowerShell ile kullanıcı listesini dışa aktaran bir betik yazılmıştır", ["script_otomasyon"], ["PowerShell"]),
        ("Modem ayarlarında kablosuz kanalı değiştirip bağlantıyı iyileştirdim", "Modem ayarlarında kablosuz kanal değiştirilip bağlantı iyileştirilmiştir", ["ag_temelleri"], []),
        ("Ofis programlarının lisans güncellemelerini yaptım", "Ofis programlarının lisans güncellemeleri yapılmıştır", ["yazilim_kurulum_yapilandirma"], []),
    ],
    "web": [
        ("Kurumsal sitenin ana sayfasındaki tasarım hatalarını düzelttim", "Kurumsal sitenin ana sayfasındaki tasarım hataları düzeltilmiştir", ["html_css_scss"], ["HTML", "CSS"]),
        ("Sitenin mobil görünümünü düzenledim", "Sitenin mobil görünümü düzenlenmiştir", ["responsive_tasarim"], []),
        ("İletişim formuna doğrulama kodu ekledim", "İletişim formuna doğrulama kodu eklenmiştir", ["javascript_es6"], ["JavaScript"]),
        ("Ürün sayfaları için yeni içerikleri panele yükledim", "Ürün sayfaları için yeni içerikler panele yüklenmiştir", ["ofis_araclari"], []),
    ],
    "ofis": [
        ("Aylık satış verileri için Excel raporu hazırladım", "Aylık satış verileri için Excel raporu hazırlanmıştır", ["ofis_araclari"], ["Excel"]),
        ("Gelen evrakların sisteme veri girişini yaptım", "Gelen evrakların sisteme veri girişi yapılmıştır", ["ofis_araclari"], []),
        ("Basit SQL sorgularıyla müşteri listesini çektim", "Basit SQL sorgularıyla müşteri listesi çekilmiştir", ["sql_iliskisel_db"], ["SQL"]),
    ],
}
HAVUZ = {"servis": ["sipariş", "kullanıcı", "ödeme", "bildirim", "stok", "raporlama"],
         "tablo": ["müşteri", "sipariş", "fatura", "ürün"], "dil": ["Java", "C#", "Python"],
         "veri": ["müşteri yorumları", "satış", "sensör", "e-posta"], "birim": ["muhasebe", "insan kaynakları", "satış", "üretim"]}
GOZLEM = [("Şirketin departmanlarını gezdim", "Şirketin departmanları gezilmiştir"),
          ("Ekibin kullandığı geliştirme süreci bana anlatıldı", "Ekibin kullandığı geliştirme süreci anlatılmıştır"),
          ("Mentörüm projenin mimarisini gösterdi", "Projenin mimarisi mentör tarafından gösterilmiştir"),
          ("Toplantıda sprint planlamasını izledim", "Toplantıda sprint planlaması izlenmiştir"),
          ("Ekip tarafından geliştirilen modülün nasıl çalıştığını inceledim", "Ekip tarafından geliştirilen modülün nasıl çalıştığı gösterilmiştir")]
EGITIM = [("Şirket içi güvenlik eğitimine katıldım", "Şirket içi güvenlik eğitimine katılınmıştır"),
          ("Kullanılan araçlarla ilgili bir sunum dinledim", "Kullanılan araçlarla ilgili bir sunum dinlenmiştir"),
          ("Versiyon kontrolü üzerine kısa bir eğitim aldım", "Versiyon kontrolü üzerine kısa bir eğitim alınmıştır")]
DOLGU = ["Gün boyunca ekip arkadaşlarımla iletişim halinde oldum", "Günün sonunda yapılan işler mentöre özetlendi",
         "Öğle arasından sonra çalışmalara devam edildi", "Şirket yaklaşık elli kişilik bir ekipten oluşmaktadır",
         "Bir sonraki gün için yapılacaklar planlandı"]
KURUM = {"backend": "yazılım firması", "ai": "yazılım firması", "it": "kamu kurumu bilgi işlem birimi",
         "web": "dijital ajans", "ofis": "üretim firması idari birimi", "karma": "yazılım firması"}


def doldur(rng, sablon):
    for k, v in HAVUZ.items():
        sablon = sablon.replace("{" + k + "}", rng.choice(v))
    return sablon[:1].upper() + sablon[1:]


def defter(rng, tur, edilgen, gun_sayisi, bas, ref, kanit):
    """Gün gün kurgusal defter metni + altın kanıtlar (beceri kaç farklı günde yapıldıysa o kadar güçlü)."""
    isler = ISLER["backend"] + ISLER["it"] if tur == "karma" else ISLER[tur]
    gunler, beceri_gun, tek = [], {}, set()
    g = bas
    for i in range(1, gun_sayisi + 1):
        n = int(U.kirp(round(rng.gauss(14, 4)), 6, 24))
        ilk = i <= rng.choice([1, 2, 3])
        dagilim = ([("g", .4), ("e", .3), ("u", .15), ("d", .15)] if ilk else [("u", .72), ("g", .07), ("e", .08), ("d", .13)])
        cumle, gun_isleri = [], rng.sample(isler, len(isler))      # gün içinde aynı iş tekrar edilmez
        for _ in range(n):
            tip = U.secim(rng, dict(dagilim))
            pasif = rng.random() < edilgen
            if tip == "u":
                if not gun_isleri:
                    tip = "d"
                    cumle.append(rng.choice(DOLGU))
                    continue
                a, p, bec, tk = gun_isleri.pop()
                cumle.append(doldur(rng, p if pasif else a))
                for b in bec:
                    beceri_gun.setdefault(b, set()).add(i)
                tek.update(tk)
            elif tip == "g":
                a, p = rng.choice(GOZLEM)
                cumle.append(p if pasif else a)
            elif tip == "e":
                a, p = rng.choice(EGITIM)
                cumle.append(p if pasif else a)
            else:
                cumle.append(rng.choice(DOLGU))
        gunler.append({"gun": i, "tarih": g.isoformat(), "metin": ". ".join(cumle) + "."})
        g += timedelta(days=1)
        while g.weekday() >= 5:
            g += timedelta(days=1)
    for b, gs in beceri_gun.items():
        sev, gv = (3, 0.75) if len(gs) >= 6 else (2, 0.75 if len(gs) >= 4 else (0.6 if len(gs) >= 2 else 0.4))
        kanit.append(U.K(b, sev, "staj", ref, f"{len(gs)} gün", gv, gunler[-1]["tarih"]))
    return gunler, sorted(tek)


def staj_turu(rng, yonelim, gizli, ikinci):
    s = U.staj_sablonu(rng, yonelim, gizli, ikinci)
    tur = {"bilgi_islem": "it"}.get(s, s)
    # gerçek gönüllülerin stajları çoğunlukla yazılım firmasında: ajans/ofis stajını seyrelt
    if tur == "web" and rng.random() < 0.6:
        tur = "backend" if yonelim != "ai" else "ai"
    if tur == "ofis" and rng.random() < 0.6:
        tur = "it" if yonelim == "it" else ("ai" if yonelim == "ai" else "backend")
    if tur in ("backend", "ai") and rng.random() < 0.2:
        tur = "karma"                                    # yazılım firmasında destek işleri de yapılan staj
    return tur


def stajlar(rng, o, yonelim, gizli, giris, kanit):
    tam = o["tamamlanan_yariyil"]
    adet = 0 if tam < 4 else (1 if tam < 6 else (1 if rng.random() < 0.45 else 2))
    out = []
    for j in range(adet):
        kod = "200" if j == 0 else "300"
        yil = giris + 2 + j
        tur = staj_turu(rng, yonelim, gizli, j == 1)
        ref = f"staj:{kod}"
        if rng.random() < 0.72:                         # defter var
            gun = rng.randint(27, 30)
            edilgen = rng.choice([rng.uniform(0.03, 0.2), rng.uniform(0.45, 0.7), rng.uniform(0.85, 0.97)])
            bas = date(yil, rng.choice([6, 7, 8]), rng.randint(1, 10))
            gunler, tek = defter(rng, tur, edilgen, gun, bas, ref, kanit)
            out.append({"ders_kodu": kod, "yil": yil, "kurum_turu": KURUM[tur], "gun": gun, "gorevler": [],
                        "teknolojiler": tek, "kaynak": "staj_defteri", "gunler": gunler})
        else:                                            # sadece CV'de yazıyor
            isler = ISLER["backend"] + ISLER["it"] if tur == "karma" else ISLER[tur]
            secilen = rng.sample(isler, k=min(len(isler), rng.randint(1, 4)))
            for a, _, bec, _ in secilen:
                for b in bec:
                    kanit.append(U.K(b, 2, "staj", ref, "CV'de staj görevi", 0.3, f"{yil}-08-30"))
            out.append({"ders_kodu": kod, "yil": yil, "kurum_turu": KURUM[tur], "gun": None,
                        "gorevler": [doldur(rng, a) for a, _, _, _ in secilen],
                        "teknolojiler": sorted({t for *_, tk in secilen for t in tk}), "kaynak": "cv"})
    return out


# ------------------------------------------------------------------ GitHub (gerçek desenlerle)
PAKET = {"ai": [["pandas", "numpy", "scikit-learn", "matplotlib"], ["langchain", "chromadb", "openai", "fastapi"],
                ["torch", "transformers", "datasets"], ["sentence-transformers", "faiss-cpu", "streamlit"]],
         "backend": [["fastapi", "uvicorn", "sqlalchemy", "pydantic"], ["flask", "psycopg2-binary"], ["express", "mongoose", "jest"],
                     ["Microsoft.EntityFrameworkCore", "Swashbuckle.AspNetCore"], ["spring-boot-starter-web", "spring-boot-starter-data-jpa"]],
         "it": [["paramiko", "psutil"], ["requests"]], "web_on_yuz": [["react", "react-dom", "tailwindcss"], ["next", "react", "typescript"]],
         "oyun": [[]], "gomulu": [[]]}
README_GIRIS = {"ai": "Bu proje {k} için geliştirilmiş küçük bir yapay zekâ denemesidir.",
                "backend": "Bu proje {k} için REST API sunan bir arka uç uygulamasıdır.",
                "it": "Bu depo {k} sırasında tuttuğum notları ve betikleri içerir.",
                "web_on_yuz": "Bu proje {k} için hazırlanmış bir web arayüzüdür.",
                "oyun": "Bu proje {k} amacıyla yapılmış basit bir oyundur.", "gomulu": "Bu proje {k} için mikrodenetleyici kodu içerir."}


def github(rng, o, gizli, yonelim, giris, kanit, ozel):
    if "github_yok" in ozel and rng.random() < 0.25:     # gerçek gönüllülerin hepsinde GitHub var: GitHub'sız öğrenci seyrek
        return {"durum": "yok", "repolar": []}
    kod, hij = gizli["kodlama_pratigi"], gizli["kod_hijyeni"]
    n = int(U.kirp(round(rng.gauss(5 + 1.5 * kod, 2)), 2, 10))
    repolar, kullanilan = [], set()
    for _ in range(n):
        alan = U.repo_alani(rng, yonelim)
        dil, bec = rng.choice(A.STACKLER[alan])
        ad = U.benzersiz_ad(rng.choice(A.REPO_ADLARI[alan]), kullanilan)
        fork = rng.random() < 0.1
        kendi = 0 if fork else int(U.kirp(round(math.exp(1.4 + 0.45 * kod + rng.gauss(0, 0.7))), 1, 60))
        hafta = 0 if fork else int(U.kirp(round(kendi / rng.uniform(2.5, 6)), 1, 8))
        toplam = kendi + (rng.randint(5, 60) if fork else rng.choice([0, 0, 0, rng.randint(1, 5)]))
        ilk, son = U.tarih_araligi(rng, giris, max(1, hafta))
        readme = U.secim(rng, {"iyi": U.kirp(0.35 + 0.1 * hij, 0.1, 0.7), "varsayilan": 0.25, "yok": 0.4})
        dosya = int(U.kirp(round(math.exp(rng.gauss(3.6, 1.1))), 4, 400))
        paket = rng.choice(PAKET.get(alan, [[]])) if rng.random() < 0.5 else []
        k = ad.replace("-", " ")
        metin = ""
        if readme != "yok":
            metin = README_GIRIS.get(alan, "Bu proje {k} denemesidir.").format(k=k)
            if readme == "iyi":
                metin += f" Kullanılan teknolojiler: {dil}" + (", " + ", ".join(paket) if paket else "") + ". Kurulum ve çalıştırma adımları aşağıdadır."
        repolar.append({
            "ad": ad, "ana_dil": dil, "aciklama": "" if rng.random() < 0.3 else f"{dil} ile {k}",
            "commit_sayisi": toplam, "kendi_commit_sayisi": kendi, "aktif_hafta": hafta,
            "ilk_commit": str(ilk), "son_commit": str(son), "readme": readme, "readme_metni": metin,
            "bagimliliklar": [p.lower() for p in paket], "test": rng.random() < 0.3, "ci": rng.random() < 0.04,
            "dockerfile": rng.random() < 0.13, "commit_mesaj_kalitesi": U.secim(rng, {"iyi": 0.35 + 0.1 * hij, "orta": 0.3, "dusuk": 0.35}),
            "ai_uretim_izi": "bilinmiyor", "fork_mu": fork, "takim_mi": False, "dosya_sayisi": dosya,
            "toplu_yukleme": kendi <= 3 and dosya >= 30})
        if not fork:
            for b in bec:
                kanit.append(U.K(b, 2 if kendi >= 8 else 1, "github", f"github:{ad}", f"{kendi} kendi commit'i", 0.75, son))
    return {"durum": "var" if any(r["kendi_commit_sayisi"] for r in repolar) else "yok", "repolar": repolar}


# ------------------------------------------------------------------ projeler, sertifika, CV
SERTIFIKA = [("Siber Güvenliğe Giriş (Introduction to Cybersecurity)", "Cisco Networking Academy", None),
             ("Linux Sertifikası (NDG Linux Unhatched)", "Cisco Networking Academy", ("linux_gelistirme", 1)),
             ("Python ile Programlamaya Giriş", "BTK Akademi", ("python", 1)),
             ("Siber Vatan Programı", "Siber Vatan", None), ("Özgür Yazılım Kampı", "Özgür Yazılım Derneği", ("linux_gelistirme", 1)),
             ("Machine Learning", "Coursera", ("ml_temelleri", 1)), ("SQL Temelleri", "BTK Akademi", ("sql_iliskisel_db", 1))]


def projeler_ve_cv(rng, o, gizli, yonelim, gh, staj, kanit):
    projeler = []
    kendi = [r for r in gh["repolar"] if not r["fork_mu"]]
    n = int(U.kirp(round(rng.gauss(5.5, 2)), 1, 9))
    for i in range(n):
        if kendi and rng.random() < 0.3:
            r = kendi.pop(0)
            projeler.append({"id": f"p{i + 1}", "ad": r["ad"].replace("-", " ").capitalize(), "tur": "kisisel", "yil": int(r["son_commit"][:4]),
                             "ders_kodu": None, "aciklama": f"{r['ana_dil']} ile geliştirilmiş {r['ad'].replace('-', ' ')} projesi.",
                             "teknolojiler": [r["ana_dil"]] + [p for p in r["bagimliliklar"][:2]], "rol": "tek kişi", "github_ref": r["ad"]})
            continue
        alan = U.repo_alani(rng, yonelim)
        dil, bec = rng.choice(A.STACKLER[alan])
        ad = rng.choice(A.REPO_ADLARI[alan]).replace("-", " ").capitalize()
        takim = rng.random() < 0.15
        projeler.append({"id": f"p{i + 1}", "ad": ad, "tur": "takim" if takim else "kisisel", "yil": rng.randint(2024, 2026),
                         "ders_kodu": None, "aciklama": f"{ad} için {dil} kullanılarak geliştirilmiş proje." + (" Ekipte arka uç kısmından sorumluydum." if takim else ""),
                         "teknolojiler": sorted({U.TEKNOLOJI_ADI.get(b, b) for b in bec[:3]}), "rol": "ekip üyesi" if takim else "tek kişi", "github_ref": None})
        for b in bec[:2]:
            kanit.append(U.K(b, 2, "proje", f"proje:p{i + 1}", "proje açıklaması", 0.55, f"{projeler[-1]['yil']}-06-01"))
    sert = []
    for j, (ad, veren, b) in enumerate(rng.sample(SERTIFIKA, k=rng.choice([0, 1, 1, 2, 2, 3]))):
        sert.append({"id": f"s{j + 1}", "ad": ad, "veren": veren, "tarih": f"{rng.randint(2024, 2026)}-{rng.randint(1, 11):02d}-15", "dogrulanabilir": None})
        if b:
            kanit.append(U.K(b[0], b[1], "sertifika", f"sertifika:s{j + 1}", ad, 0.3, sert[-1]["tarih"]))
    # CV beyanı: projelerden/repolardan/stajdan teknoloji adları + şişirme, hedef 15-42
    beyan = {t for p in projeler for t in p["teknolojiler"]} | {r["ana_dil"] for r in gh["repolar"]} | {t for s in staj for t in s.get("teknolojiler", [])}
    hedef = int(U.kirp(round(rng.gauss(25, 8)), 12, 44))
    ek = sorted(set(U.TEKNOLOJI_ADI.values()) - beyan)
    rng.shuffle(ek)
    for t in ek[:max(0, hedef - len(beyan))]:
        beyan.add(t)
        b = next((k for k, v in U.TEKNOLOJI_ADI.items() if v == t), None)
        if b:
            kanit.append(U.K(b, 1, "cv_beyani", "cv", f"CV'de '{t}' yazıyor", 0.15, "2026-10-01"))
    if gizli["ingilizce"] > 0.3:
        beyan.add(rng.choice(["İngilizce (B2)", "İngilizce (C1)", "İngilizce (B1)"]))
    return projeler, sert, {"baslik": None, "beyan_edilen_beceriler": sorted(beyan), "deneyim": []}


# ------------------------------------------------------------------ defteri "okuma" (eğitim hattı için)
def _desenler():
    """Her şablon cümlesi için düzenli ifade -> (etiket, beceriler). {x} yuvaları havuzdaki seçeneklerle eşleşir."""
    import re
    def rx(s):
        s = re.escape(s)
        for k, v in HAVUZ.items():
            s = s.replace(re.escape("{" + k + "}"), "(?:" + "|".join(re.escape(x) for x in v) + ")")
        return re.compile("^" + s + "$", re.I)
    out = []
    for tur, isler in ISLER.items():
        for a, p, bec, _ in isler:
            out += [(rx(a), "uyguladi", bec), (rx(p), "uyguladi", bec)]
    out += [(rx(x), "gozlemledi", []) for ikili in GOZLEM for x in ikili]
    out += [(rx(x), "egitim", []) for ikili in EGITIM for x in ikili]
    return out


def defterleri_oku(o, desen=None):
    """Sentetik defter günlerini gerçek okuyucunun ürettiği biçime (gunluk) çevirir. Cümleler kurgusal şablonlardan
    geldiği için etiket şablon eşleşmesiyle bulunur (qwen3 gerekmez; gerçek öğrencide bu işi qwen3 yapar)."""
    from collections import Counter
    from kariyer.cikarici import Sozluk
    desen = desen or _desenler()
    sz = Sozluk()
    for s in o["belgeler"]["staj"]:
        if not s.get("gunler"):
            continue
        gunluk = []
        for g in s["gunler"]:
            yap = {"uyguladi": [], "gozlemledi": [], "egitim": []}
            for c in [x.strip() for x in g["metin"].split(". ") if x.strip()]:
                c = c.rstrip(".")
                et = next((e for r, e, _ in desen if r.match(c)), None)
                if et:
                    yap[et].append(c)
            gunluk.append({"gun": g["gun"], "tarih": g["tarih"], **yap,
                           "teknolojiler": list(dict.fromkeys(sz.tara(g["metin"]).values())), "kurum_turu": s["kurum_turu"]})
        tek = Counter(x for d in gunluk for x in dict.fromkeys(d["teknolojiler"]))
        s.update(gunluk=gunluk, gorevler=list(dict.fromkeys(x for d in gunluk for x in d["uyguladi"])),
                 teknolojiler=[x for x, _ in tek.most_common()], teknoloji_gun_sayisi=dict(tek),
                 baslangic=gunluk[0]["tarih"], bitis=gunluk[-1]["tarih"], tarih_tahmini=False)
    return o


# ------------------------------------------------------------------ ana
def uret(n):
    rng = random.Random(TOHUM)
    k = len(A.GIZLI)
    m = [[1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    for (a, b), r in A.KORELASYON.items():
        i, j = A.GIZLI.index(a), A.GIZLI.index(b)
        m[i][j] = m[j][i] = r
    L = U.cholesky(m)
    mufredat = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    eski_sinif = A.SINIF_DAGILIMI
    A.SINIF_DAGILIMI = {3: 0.15, 4: 0.85}                # gerçek gönüllüler 4. sınıf; biraz 3. sınıf da
    ogr = []
    try:
        for i in range(n):
            o = U.ogrenci_uret(rng, ILK_NO + i, L, mufredat)
            gizli, yonelim = o["gizli_degiskenler"], o["yonelim"]
            kanit = []
            b = o["belgeler"]
            b["transkript"] = [s for s in b["transkript"] if s["ders_kodu"] not in ("200", "300")]   # AKÜ transkriptinde staj yok
            b["staj"] = stajlar(rng, o, yonelim, gizli, o["giris_yili"], kanit)
            b["github"] = github(rng, o, gizli, yonelim, o["giris_yili"], kanit, o["ozel_tipler"])
            b["projeler"], b["sertifikalar"], b["cv"] = projeler_ve_cv(rng, o, gizli, yonelim, b["github"], b["staj"], kanit)
            b["hoca_yorumlari"] = []
            o["altin_kanitlar"] = kanit
            o["tur"] = "sentetik_gercekci"
            o["ozet"] = o["ozet"] + " Gerçekçi mod (Faz 9.5)."
            ogr.append(o)
    finally:
        A.SINIF_DAGILIMI = eski_sinif
    yaz_json(HEDEF, {"sema_versiyonu": "ogrenci-0.2", "tur": "sentetik_gercekci", "uretec_tohum": TOHUM,
                     "aciklama": "KURGUSAL. Gerçek öğrencilerin sayısal desenlerine uyan sentetik öğrenciler (Faz 9.5). Gerçek metin içermez.",
                     "ogrenciler": ogr})
    return ogr


if __name__ == "__main__":
    o = uret(int(sys.argv[1]) if len(sys.argv) > 1 else 100)
    print(f"{len(o)} öğrenci -> {HEDEF.name}")
