"""Sentetik öğrenci üreteci (Faz 5). Ayarlar: kariyer/uretec_ayarlari.py (hepsi varsayım).

Kullanım (proje kökünden): python -m kariyer.uretec
Çıktı: veri/ogrenci/sentetik.json (git dışı) + cikti/uretec_raporu.txt (dağılım ve gerçekçilik raporu)

Akış (benzetme: önce DNA, sonra o DNA'nın fotoğrafları):
  5.2 gizli katman   arketip karışımı (Dirichlet) + ilişkili gizli değişkenler (çok değişkenli normal) + yönelim
  5.3 transkript     ders profili x gizli değişkenler + erteleme + gürültü -> harf notu; ön koşul, tekrar, devamsızlık
  5.4 GitHub/proje   hesap var/yok/gizli; repo ve commit sayıları (çok sıfır + az sayıda büyük); kalite özellikleri
  5.5 staj/CV/...    staj şablonları, CV (kanıtsız beyan = abartı), sertifika, hoca yorumu
  5.6 altın kanıt    üreteç doğruyu bildiği için kanıt nesnelerini belgelerle tutarlı biçimde kendisi yazar
                     (ders kanıtları YAZILMAZ: motor onları transkriptten otomatik üretir)
  5.7 gürültü        eksik staj teknolojisi, zayıf kodlayıcının GitHub'ı saklaması, rastgele sapmalar
Üreteç hazırlık etiketi KOYMAZ.
"""
import json
import math
import random
import statistics as ist
from collections import Counter, defaultdict
from datetime import date, timedelta

from kariyer import CIKTI, DERSLER, ILANLAR, OGRENCI_DIZIN, oku, yaz_json
from kariyer import uretec_ayarlari as A

SENTETIK = OGRENCI_DIZIN / "sentetik.json"
BUGUN = date.fromisoformat(A.BUGUN)
GECER = {"AA", "BA", "BB", "CB", "CC", "DC", "DD", "G"}
TEKNOLOJI_ADI = {
    "python": "Python", "java": "Java", "csharp": "C#", "cpp": "C++", "javascript_es6": "JavaScript",
    "spring_boot": "Spring Boot", "dotnet": ".NET", "aspnet_core": "ASP.NET Core", "python_web_framework": "FastAPI",
    "nodejs_backend": "Node.js", "react": "React", "html_css_scss": "HTML/CSS", "nextjs": "Next.js",
    "sql_iliskisel_db": "SQL", "nosql_veritabani": "MongoDB", "orm_deneyimi": "JPA/ORM", "rest_api_tasarim": "REST",
    "python_veri_ml_kutuphaneleri": "pandas/scikit-learn", "ml_temelleri": "Makine öğrenmesi",
    "llm_uygulama_rag": "RAG", "vektor_db_embedding_arama": "Chroma", "llm_saglayici_api": "OpenAI API",
    "derin_ogrenme_framework": "PyTorch", "derin_ogrenme_temelleri": "Derin öğrenme", "docker": "Docker",
    "script_otomasyon": "PowerShell", "kimlik_erisim_yonetimi": "Active Directory", "sanallastirma": "Proxmox",
    "sunucu_sistem_yonetimi": "Windows Server", "linux_gelistirme": "Linux", "ag_temelleri": "Ağ (TCP/IP, VLAN)",
    "git": "Git", "otomatik_test": "Birim test", "cicd": "CI/CD", "veri_yapilari_algoritmalar": "Algoritmalar",
}


# =============================================================== küçük yardımcılar
def secim(rng, dagilim):
    r, top = rng.random(), 0.0
    for k, p in dagilim.items():
        top += p
        if r < top:
            return k
    return k


def cholesky(m):
    n = len(m)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                deger = m[i][i] - s
                if deger <= 0:
                    raise ValueError("korelasyon matrisi pozitif tanımlı değil")
                L[i][j] = math.sqrt(deger)
            else:
                L[i][j] = (m[i][j] - s) / L[j][j]
    return L


def poisson(rng, lam):
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def kirp(x, a, b):
    return max(a, min(b, x))


def tarih_arasi(rng, bas, son):
    if son <= bas:
        return son
    return bas + timedelta(days=rng.randint(0, (son - bas).days))


def K(beceri, seviye, kaynak_turu, ref, alinti, guven, tarih):
    return {"beceri": beceri, "seviye": seviye, "kaynak_turu": kaynak_turu, "kaynak_ref": ref,
            "alinti": alinti, "guven": round(guven, 2), "tarih": str(tarih)}


# =============================================================== 5.2 gizli katman
def gizli_katman(rng, L):
    baskin = secim(rng, A.ARKETIP_SIKLIK)
    g = {a: rng.gammavariate(A.DIRICHLET_BASKIN if a == baskin else A.DIRICHLET_DIGER, 1.0) for a in A.TARIF}
    en_buyuk = max(g, key=g.get)
    if en_buyuk != baskin:          # seçilen baskın tip en büyük payı alsın (sıklıklar hedefe uysun)
        g[baskin], g[en_buyuk] = g[en_buyuk], g[baskin]
    s = sum(g.values())
    w = {a: v / s for a, v in g.items() if v / s >= A.KUCUK_AGIRLIK_ESIGI}
    s = sum(w.values())
    w = {a: round(v / s, 2) for a, v in sorted(w.items(), key=lambda x: -x[1])}
    ilk = next(iter(w))
    w[ilk] = round(1 - sum(v for a, v in w.items() if a != ilk), 2)

    ort = [sum(w.get(a, 0) * A.TARIF[a][i] for a in A.TARIF) for i in range(len(A.GIZLI))]
    z = [rng.gauss(0, 1) for _ in A.GIZLI]
    sapma = [A.KISISEL_SAPMA * sum(L[i][k] * z[k] for k in range(i + 1)) for i in range(len(A.GIZLI))]
    gizli = {ad: round(kirp(ort[i] + sapma[i], -3, 3), 2) for i, ad in enumerate(A.GIZLI)}
    uyanis = rng.choice(A.UYANIS_YARIYILLARI) if w.get("gec_uyanan", 0) >= A.GEC_UYANAN_ESIK else None
    return baskin, w, gizli, uyanis


def erteleme_etkin(gizli, w, uyanis, yy):
    ek = A.GEC_UYANAN_ERKEN_ERTELEME * w.get("gec_uyanan", 0) if uyanis and yy < uyanis else 0.0
    return gizli["erteleme_egilimi"] + ek


# =============================================================== 5.3 transkript
def ders_profili(kod):
    for agirlik, kayma, kodlar in A.DERS_PROFILI.values():
        if kod in kodlar:
            return agirlik, kayma
    return A.GENEL_DERS


def harf(p):
    for alt, h in A.NOT_ESIKLERI:
        if p >= alt:
            return h
    return "FF"


def transkript(rng, gizli, w, uyanis, tam, yonelim, mufredat):
    zorunlu = defaultdict(list)
    for kod, d in mufredat.items():
        if d["tur"] == "Zorunlu" and kod not in ("200", "300"):
            zorunlu[d["yariyil"]].append(kod)
    satirlar, bekleyen = [], []          # bekleyen: kalınan ya da ön koşul yüzünden alınamayan dersler
    gecilen = {}                         # kod -> geçtiği yarıyıl

    def gecti_once(kod, yy):
        return kod in gecilen and gecilen[kod] < yy

    for yy in range(1, tam + 1):
        alinacak = [k for k in bekleyen if mufredat[k]["yariyil"] % 2 == yy % 2]
        bekleyen = [k for k in bekleyen if k not in alinacak]
        alinacak += zorunlu[yy]
        for adet, adaylar in A.SECMELI.get(yy, []):
            tercih = A.SECMELI_TERCIH.get(yonelim, set())
            havuz = list(adaylar)
            for _ in range(min(adet, len(havuz))):
                agirlik = [5.0 if k in tercih else 1.0 for k in havuz]
                k = rng.choices(havuz, weights=agirlik)[0]
                havuz.remove(k)
                alinacak.append(k)
        ert = erteleme_etkin(gizli, w, uyanis, yy)
        for kod in alinacak:
            engel = [o for o in A.ON_KOSUL.get(kod, []) if not gecti_once(o, yy)]
            if kod in A.TUM_ILK4:
                engel += [k for y in range(1, 5) for k in zorunlu[y] if not gecti_once(k, yy)]
            if engel:
                bekleyen.append(kod)
                continue
            agirlik, kayma = ders_profili(kod)
            tekrar = any(s["ders_kodu"] == kod for s in satirlar)
            p = (kayma + sum(a * gizli[v] for v, a in agirlik.items()) - A.ERTELEME_ETKISI * ert
                 + (0.2 if tekrar else 0) + rng.gauss(0, A.NOT_GURULTUSU))
            h = harf(p)
            if h == "FF" and ert > 0.8 and rng.random() < A.DEVAMSIZLIK_OLASILIGI:
                h = "DZ"
            satirlar.append({"ders_kodu": kod, "alindigi_yariyil": yy, "not": h})
            if h in GECER:
                gecilen[kod] = yy
            else:
                bekleyen.append(kod)
        if yy == 4:
            satirlar.append({"ders_kodu": "200", "alindigi_yariyil": 4, "not": "G"})
        if yy == 6:
            satirlar.append({"ders_kodu": "300", "alindigi_yariyil": 6, "not": "G"})
    return satirlar


def son_notlar(satirlar):
    son = {}
    for s in sorted(satirlar, key=lambda x: x["alindigi_yariyil"]):
        son[s["ders_kodu"]] = s["not"]
    return son


# =============================================================== 5.4 GitHub ve projeler
def repo_alani(rng, yonelim):
    if yonelim in A.STACKLER and rng.random() < 0.8:
        return yonelim
    return rng.choice(list(A.STACKLER))


def benzersiz_ad(ad, kullanilan):
    aday, i = ad, 2
    while aday in kullanilan:
        aday, i = f"{ad}-{i}", i + 1
    kullanilan.add(aday)
    return aday


def tarih_araligi(rng, giris, haftalar, bas_alt=None):
    bas = bas_alt or date(giris, 10, 1)
    ilk = tarih_arasi(rng, bas, BUGUN - timedelta(days=20))
    son = min(BUGUN - timedelta(days=rng.randint(0, 15)), ilk + timedelta(days=int(haftalar * 7 * rng.uniform(1.0, 2.5))))
    return ilk, max(son, ilk)


def kalite(rng, gizli, alan, vibe):
    kod, hij = gizli["kodlama_pratigi"], gizli["kod_hijyeni"]
    r = hij + rng.gauss(0, 0.6)
    m = hij + rng.gauss(0, 0.6)
    return {
        "readme": "iyi" if r > 0.4 else ("varsayilan" if r > -0.6 else "yok"),
        "test": rng.random() < sigmoid(-1.2 + 1.5 * hij + 0.5 * kod),
        "ci": rng.random() < sigmoid(-2.5 + 1.2 * hij + 0.8 * kod),
        "dockerfile": alan in ("ai", "backend") and rng.random() < sigmoid(-1.5 + 0.9 * kod),
        "commit_mesaj_kalitesi": "iyi" if m > 0.5 else ("orta" if m > -0.5 else "dusuk"),
        "ai_uretim_izi": ("belirgin" if rng.random() < 0.6 else "olasi") if vibe
        else ("olasi" if rng.random() < 0.15 else "yok"),
    }


def github_ve_projeler(rng, o, gizli, w, ozel, yonelim, sinif, giris, notlar):
    kanit, projeler = [], []
    if "github_yok" in ozel:
        return {"durum": "yok", "repolar": []}, projeler, kanit
    if "ozel_repo" in ozel:
        return {"durum": "ozel", "repolar": [], "not": "Repolar gizli; içerik görülemiyor."}, projeler, kanit
    kod, mat, ert = gizli["kodlama_pratigi"], gizli["matematik_temeli"], gizli["erteleme_egilimi"]
    vibe = "vibe_coder" in ozel
    repolar, kullanilan = [], set()

    def ekle_repo(ad, dil, aciklama, commit, kendi, hafta, ilk, son, kal, takim=False, katki=None):
        r = {"ad": ad, "ana_dil": dil, "aciklama": aciklama, "commit_sayisi": commit, "kendi_commit_sayisi": kendi,
             "aktif_hafta": hafta, "ilk_commit": str(ilk), "son_commit": str(son), **kal, "fork_mu": False, "takim_mi": takim}
        if katki:
            r["kendi_katkisi"] = katki
        repolar.append(r)
        return r

    # kendi projeleri
    n_oz = min(6, poisson(rng, math.exp(A.OZ_PROJE_ORT_LOG + 0.8 * kod + 0.25 * (sinif - 3))))
    for _ in range(n_oz):
        alan = repo_alani(rng, yonelim)
        dil, beceriler = rng.choice(A.STACKLER[alan])
        ad = benzersiz_ad(rng.choice(A.REPO_ADLARI[alan]), kullanilan)
        commit = int(kirp(round(math.exp(2.3 + 0.8 * kod + 0.3 * gizli["kod_hijyeni"] + rng.gauss(0, 0.5))), 2, 400))
        hafta = int(kirp(round(commit / rng.uniform(3, 8) / (1 + max(0, ert))), 1, 52))
        ilk, son = tarih_araligi(rng, giris, hafta)
        kal = kalite(rng, gizli, alan, vibe)
        r = ekle_repo(ad, dil, f"{dil} ile {ad.replace('-', ' ')}", commit, commit, hafta, ilk, son, kal)
        pid = f"p{len(projeler) + 1}"
        projeler.append({"id": pid, "ad": ad.replace("-", " ").capitalize(), "tur": "kisisel", "yil": son.year,
                         "ders_kodu": None, "aciklama": f"{dil} ile geliştirilmiş kişisel proje.",
                         "teknolojiler": sorted({TEKNOLOJI_ADI.get(b, b) for b in beceriler}), "rol": "tek kişi",
                         "github_ref": ad})
        if kal["ai_uretim_izi"] == "belirgin":
            sev, gv = 1, 0.4
        else:
            sev = 3 if commit >= 60 and hafta >= 10 and kod > 0 else 2
            gv = 0.85 if kal["ai_uretim_izi"] == "yok" else 0.75
        for b in beceriler:
            kanit.append(K(b, sev, "github", f"github:{ad}", f"{commit} commit, {hafta} aktif hafta", gv, son))
        for bayrak, b in (("test", "otomatik_test"), ("ci", "cicd"), ("dockerfile", "docker")):
            if kal[bayrak]:
                kanit.append(K(b, 2, "github", f"github:{ad}", f"repoda {bayrak} var", 0.7, son))

    # tutorial repoları
    n_tut = min(8, poisson(rng, A.TUTORIAL_ORT * w.get("tutorial_avcisi", 0) + 0.3 + (1.0 if vibe else 0)))
    for _ in range(n_tut):
        taban = rng.choice(A.REPO_ADLARI["tutorial"])
        ad = benzersiz_ad(taban, kullanilan)
        if taban == "chatgpt-clone":
            dil, beceriler = "TypeScript", ["nextjs", "llm_saglayici_api"]
        elif taban == "flappy-clone":
            dil, beceriler = "C#", ["csharp"]
        else:
            dil, beceriler = "JavaScript", ["react", "javascript_es6", "html_css_scss"]
        commit = rng.randint(1, 6)
        ilk, son = tarih_araligi(rng, giris, 1)
        kal = {"readme": "varsayilan", "test": False, "ci": False, "dockerfile": False, "commit_mesaj_kalitesi": "dusuk",
               "ai_uretim_izi": "belirgin" if (vibe and taban == "chatgpt-clone") else ("olasi" if vibe else "yok")}
        ekle_repo(ad, dil, f"{ad.replace('-', ' ')} (video eğitim)", commit, commit, rng.randint(1, 2), ilk, son, kal)
        sev = 2 if commit >= 4 and kal["ai_uretim_izi"] != "belirgin" else 1
        for b in beceriler:
            kanit.append(K(b, sev, "github", f"github:{ad}", "tutorial takibi", 0.5 if sev == 2 else 0.35, son))

    # algoritma reposu
    if rng.random() < A.ALGORITMA_REPO_OLASILIGI + 0.15 * max(0.0, mat):
        ad = benzersiz_ad(rng.choice(A.REPO_ADLARI["algoritma"]), kullanilan)
        dil = {"backend": "Java", "ai": "Python"}.get(yonelim, "C++")
        commit = int(kirp(round(math.exp(3 + 0.6 * mat + 0.4 * kod + rng.gauss(0, 0.5))), 5, 400))
        hafta = int(kirp(round(commit / rng.uniform(4, 9)), 1, 52))
        ilk, son = tarih_araligi(rng, giris, hafta)
        ekle_repo(ad, dil, "Algoritma soru çözümleri", commit, commit, hafta, ilk, son,
                  {"readme": "varsayilan", "test": False, "ci": False, "dockerfile": False,
                   "commit_mesaj_kalitesi": "dusuk", "ai_uretim_izi": "yok"})
        kanit.append(K("veri_yapilari_algoritmalar", 2, "github", f"github:{ad}", f"{commit} commit algoritma çözümü", 0.6, son))

    # takım projesi
    if "takim_projesi" in ozel:
        alan = yonelim if yonelim in A.STACKLER else rng.choice(["ai", "backend"])
        dil, beceriler = rng.choice(A.STACKLER[alan])
        ad = benzersiz_ad(rng.choice(A.REPO_ADLARI[alan]) + "-takim", kullanilan)
        toplam = rng.randint(120, 320)
        pay = kirp(0.25 + 0.15 * kod + rng.gauss(0, 0.08), 0.1, 0.6)
        kendi = max(1, round(toplam * pay))
        hafta = rng.randint(10, 22)
        ilk, son = tarih_araligi(rng, giris, hafta, bas_alt=date(2025, 9, 1))
        kal = kalite(rng, gizli, alan, vibe)
        kal["test"] = kal["test"] or rng.random() < 0.4
        modul = TEKNOLOJI_ADI.get(beceriler[min(1, len(beceriler) - 1)], beceriler[0])
        ekle_repo(ad, dil, f"{dil} ile takım projesi", toplam, kendi, hafta, ilk, son, kal, takim=True,
                  katki=f"{modul} kısmı" + (" ve testler" if kal["test"] else ""))
        ders = "BM312" if notlar.get("BM312") in GECER else None
        pid = f"p{len(projeler) + 1}"
        projeler.append({"id": pid, "ad": ad.replace("-", " ").capitalize(), "tur": "takim", "yil": son.year,
                         "ders_kodu": ders, "aciklama": "3-4 kişilik takım projesi.",
                         "teknolojiler": sorted({TEKNOLOJI_ADI.get(b, b) for b in beceriler}),
                         "rol": f"{modul} kısmından sorumlu", "github_ref": ad})
        sev = 3 if kendi >= 60 else 2
        for b in beceriler:
            kanit.append(K(b, sev, "github", f"github:{ad}", f"takım reposu, {kendi} kendi commit'i (kendi payı)", 0.8, son))
        if kal["test"]:
            kanit.append(K("otomatik_test", 2, "github", f"github:{ad}", "testler (kendi payı)", 0.7, son))
        if kal["dockerfile"]:
            kanit.append(K("docker", 2, "github", f"github:{ad}", "Dockerfile var; kimin yazdığı belli değil", 0.5, son))

    # git: kendi commit'lerinin toplamı ve en uzun aktif süre
    gercek = [r for r in repolar if "video eğitim" not in r["aciklama"]]
    if repolar:
        en = max(repolar, key=lambda r: r["kendi_commit_sayisi"])
        toplam = sum(r["kendi_commit_sayisi"] for r in gercek)
        hafta = max((r["aktif_hafta"] for r in gercek), default=0)
        sev = 3 if toplam >= 100 and hafta >= 15 else (2 if toplam >= 20 and hafta >= 4 else 1)
        kanit.append(K("git", sev, "github", f"github:{en['ad']}", f"toplam {toplam} kendi commit'i",
                       0.85 if sev > 1 else 0.7, en["son_commit"]))
    return {"durum": "var", "repolar": repolar}, projeler, kanit


# =============================================================== 5.5 staj, CV, sertifika, hoca
def staj_sablonu(rng, yonelim, gizli, ikinci):
    kod, mat = gizli["kodlama_pratigi"], gizli["matematik_temeli"]
    uyumlu = rng.random() < (0.75 if ikinci else 0.55)
    if yonelim == "backend" and kod > -0.3 and uyumlu:
        return "backend"
    if yonelim == "ai" and kod > -0.3 and mat > -0.3 and uyumlu:
        return "ai"
    # IT stajı bulma olasılığı yatkınlığa bağlı (ilk sürümde sabit 0.85 idi: IT puanı yatkınlıktan bağımsız çıkıyordu)
    if yonelim == "it" and rng.random() < kirp(0.45 + 0.25 * gizli["sistem_ag_yatkinligi"] + (0.15 if ikinci else 0), 0.15, 0.9):
        return "bilgi_islem"
    if yonelim in ("web_on_yuz", "oyun") and rng.random() < 0.5:
        return "web"
    return rng.choice(["ofis", "bilgi_islem", "web", "backend" if kod > 0.5 else "ofis"])


def staj_uret(rng, kod_no, yil, sablon, gizli, kanit):
    guclu = gizli["kodlama_pratigi"] > 1.0
    eksik_tek = rng.random() < 0.15                       # gürültü: teknoloji listesi boş bırakılmış
    if sablon == "backend":
        dil, bec = rng.choice(A.STACKLER["backend"][:3])
        kurum, gorev = "yazılım firması", ["mevcut servislere uç nokta ekleme", "hata düzeltme"]
        tek = [TEKNOLOJI_ADI.get(b, b) for b in bec[:2]] + ["SQL"]
        liste = [(bec[0], 3 if guclu else 2), (bec[1], 2), ("rest_api_tasarim", 2), ("sql_iliskisel_db", 2)]
    elif sablon == "ai":
        kurum = rng.choice(["yazılım firması", "üniversite yapay zekâ laboratuvarı"])
        gorev = ["veri temizleme ve model deneyleri", "deney sonuçlarının raporlanması"]
        tek = ["Python", "pandas", "scikit-learn"]
        liste = [("python", 3 if guclu else 2), ("python_veri_ml_kutuphaneleri", 2), ("ml_temelleri", 2)]
    elif sablon == "bilgi_islem":
        kurum = rng.choice(["üniversite bilgi işlem daire başkanlığı", "hastane bilgi işlem birimi",
                            "belediye bilgi işlem müdürlüğü"])
        ad_var, glpi = rng.random() < 0.5, rng.random() < 0.5
        gorev = ["kullanıcı bilgisayar ve yazıcı sorunları", "ağ kablolama ve switch port takibi"]
        tek = ["Windows 10/11"]
        sev = 3 if gizli["sistem_ag_yatkinligi"] > 1.0 else 2
        liste = [("son_kullanici_destegi", sev), ("donanim_yazilim_sorun_giderme", sev),
                 ("masaustu_isletim_sistemleri", 2), ("ag_temelleri", 2)]
        if ad_var:
            gorev.append("Active Directory'de kullanıcı açma/kapatma")
            tek.append("Active Directory")
            liste.append(("kimlik_erisim_yonetimi", 2))
        if glpi:
            gorev.append("çağrı sistemi üzerinden talep karşılama")
            tek.append("GLPI")
            liste.append(("itsm_ticket_araci", 2))
    elif sablon == "web":
        kurum, gorev, tek = "dijital ajans", ["WordPress sitelerinde içerik ve tema düzenleme"], ["WordPress", "HTML", "CSS"]
        liste = [("html_css_scss", 2)]
    else:
        kurum = rng.choice(["kamu kurumu bilgi işlem", "üretim firması idari birimi"])
        sql = rng.random() < 0.4
        gorev = ["Excel ile rapor hazırlama", "veri girişi"] + (["basit SQL sorguları ile veri çekme"] if sql else [])
        tek = ["Excel"] + (["SQL"] if sql else [])
        liste = [("ofis_araclari", 2)] + ([("sql_iliskisel_db", 2)] if sql else [])
    son = date(yil, 8, 30)
    for b, s in liste:
        kanit.append(K(b, s, "staj", f"staj:{kod_no}", f"{kurum}: {gorev[0]}", 0.7 if not eksik_tek else 0.55, son))
    return {"ders_kodu": kod_no, "yil": yil, "kurum_turu": kurum, "gun": 30, "gorevler": gorev,
            "teknolojiler": [] if eksik_tek else tek}


UDEMY = {"ai": ("Machine Learning A-Z", "ml_temelleri"), "backend": ("Spring Boot Masterclass", "spring_boot"),
         "web_on_yuz": ("The Complete Web Developer Bootcamp", "html_css_scss"),
         "it": ("CompTIA A+ Hazırlık", "donanim_yazilim_sorun_giderme"), "oyun": ("Unity ile Oyun Geliştirme", "csharp")}


def sertifikalar(rng, gizli, w, ozel, yonelim, notlar, kanit):
    liste = []
    if (yonelim == "it" or gizli["sistem_ag_yatkinligi"] > 0.8) and notlar.get("BM309") in GECER and rng.random() < 0.5:
        liste.append({"id": f"s{len(liste) + 1}", "ad": "CCNA: Introduction to Networks", "veren": "Cisco Networking Academy",
                      "tarih": "2026-01-15", "dogrulanabilir": True})
        kanit.append(K("ag_temelleri", 3, "sertifika", f"sertifika:{liste[-1]['id']}", "CCNA: Introduction to Networks", 0.85, "2026-01-15"))
    for _ in range(min(3, poisson(rng, 1.5 * w.get("tutorial_avcisi", 0) + (0.3 if "vibe_coder" in ozel else 0)))):
        ad, b = UDEMY.get(yonelim, UDEMY["web_on_yuz"])
        if any(s["ad"] == ad for s in liste):
            continue
        t = str(tarih_arasi(rng, date(2025, 1, 1), date(2026, 10, 1)))
        liste.append({"id": f"s{len(liste) + 1}", "ad": ad, "veren": "Udemy", "tarih": t, "dogrulanabilir": True})
        kanit.append(K(b, 1, "sertifika", f"sertifika:{liste[-1]['id']}", f"Udemy: {ad}", 0.3, t))
    if gizli["ingilizce"] > 0.8 and rng.random() < 0.5:
        puan = kirp(round((5.5 + gizli["ingilizce"]) * 2) / 2, 5.5, 8.5)
        t = str(tarih_arasi(rng, date(2024, 6, 1), date(2026, 9, 1)))
        liste.append({"id": f"s{len(liste) + 1}", "ad": f"IELTS Academic {puan}", "veren": "IELTS", "tarih": t,
                      "dogrulanabilir": True})
        kanit.append(K("ingilizce_teknik_iletisim", 3 if puan >= 6.5 else 2, "sertifika",
                       f"sertifika:{liste[-1]['id']}", f"IELTS Academic {puan}", 0.9, t))
    return liste


def hoca_yorumlari(rng, gizli, notlar, mufredat, kanit):
    yorumlar = []
    teknik = [k for k, h in notlar.items() if h == "AA" and ders_profili(k)[0]]
    if teknik and rng.random() < 0.35:
        kod = rng.choice(teknik)
        yorumlar.append({"ders_kodu": kod, "metin": "Derste çok başarılı; uygulama ödevlerini zamanında ve eksiksiz yaptı, soruları derinlemesine soruyor."})
        sev = 3 if gizli["matematik_temeli"] + gizli["kodlama_pratigi"] > 1.5 else 2
        kanit.append(K("problem_cozme_analitik", sev, "hoca", f"hoca:{kod}", "uygulama ödevlerini eksiksiz yaptı", 0.7, "2026-06-20"))
    dz = [k for k, h in notlar.items() if h == "DZ"]
    if dz and rng.random() < 0.3:
        yorumlar.append({"ders_kodu": rng.choice(dz), "metin": "Devamsızlıktan kaldı."})
    return yorumlar


def cv_uret(rng, gizli, w, ozel, yonelim, sinif, kanit):
    kanitli = {k["beceri"] for k in kanit if k["seviye"] >= 2 and k["kaynak_turu"] != "cv_beyani"}
    beyan = sorted({TEKNOLOJI_ADI.get(b, b) for b in kanitli if b in TEKNOLOJI_ADI})
    vibe = "vibe_coder" in ozel
    n_sisirme = poisson(rng, A.CV_SISIRME_ORT + 2 * w.get("tutorial_avcisi", 0) + (1.5 if vibe else 0))
    alanlar = [yonelim] if yonelim in A.STACKLER else list(A.STACKLER)
    adaylar = sorted({b for a in alanlar for _, bl in A.STACKLER[a] for b in bl} | {"docker", "git", "cicd"})
    adaylar = [b for b in adaylar if b not in kanitli and b in TEKNOLOJI_ADI]
    rng.shuffle(adaylar)
    for b in adaylar[:n_sisirme]:
        beyan.append(TEKNOLOJI_ADI[b])
        kanit.append(K(b, 1, "cv_beyani", "cv", f"CV'de '{TEKNOLOJI_ADI[b]}' yazıyor, belgelerde kanıt yok", 0.15, "2026-10-01"))
    deneyim = []
    if "calisan_ogrenci" in ozel:
        alan = yonelim if yonelim in A.STACKLER else "backend"
        rol = {"backend": "Yarı zamanlı backend geliştirici", "ai": "Yarı zamanlı veri analisti",
               "it": "Yarı zamanlı IT destek elemanı"}.get(alan, "Yarı zamanlı web geliştirici")
        _, bec = A.STACKLER[alan][0]
        deneyim.append({"rol": rol, "kurum_turu": "küçük firma", "baslangic": f"{2026 - rng.randint(0, 1)}-02", "bitis": None,
                        "aciklama": "Yarı zamanlı çalışma; kodlar şirketin özel deposunda."})
        for b in bec[:3]:
            kanit.append(K(b, 3 if gizli["kodlama_pratigi"] > 0.8 else 2, "deneyim", "cv", rol, 0.6, "2026-10-01"))
            if TEKNOLOJI_ADI.get(b) and TEKNOLOJI_ADI[b] not in beyan:
                beyan.append(TEKNOLOJI_ADI[b])
    if gizli["ingilizce"] > 0.5:
        beyan.append("İngilizce (B2+)")
    gosterisli = vibe or w.get("tutorial_avcisi", 0) > 0.5
    baslik = "Full Stack Developer | AI Enthusiast" if gosterisli else f"Bilgisayar Mühendisliği {sinif}. sınıf öğrencisi"
    return {"baslik": baslik, "beyan_edilen_beceriler": beyan, "deneyim": deneyim}


# =============================================================== ana üretim
def ogrenci_uret(rng, no, L, mufredat):
    baskin, w, gizli, uyanis = gizli_katman(rng, L)
    sinif = secim(rng, A.SINIF_DAGILIMI)
    tam, giris = 2 * (sinif - 1), A.GIRIS_YILI[sinif]
    hedef = secim(rng, A.HEDEF_ROL_DAGILIMI)
    if rng.random() < A.YANLIS_YONE_SAPMA * w.get("yanlis_yone_odaklanan", 0):
        yonelim = rng.choice([y for y in A.BASKA_YONELIMLER if y != A.ROL_YONELIM[hedef]])
    else:
        yonelim = A.ROL_YONELIM[hedef]
    ozel = []
    for tip, p in A.ozel_tip_olasiliklari(w, sinif, gizli).items():
        if tip == "ozel_repo" and "github_yok" in ozel:
            continue
        if rng.random() < p:
            ozel.append(tip)

    satirlar = transkript(rng, gizli, w, uyanis, tam, yonelim, mufredat)
    notlar = son_notlar(satirlar)
    github, projeler, kanit = github_ve_projeler(rng, None, gizli, w, ozel, yonelim, sinif, giris, notlar)
    if notlar.get("BM214") in ("AA", "BA", "BB", "CB", "CC") and rng.random() < 0.5:
        projeler.append({"id": f"p{len(projeler) + 1}", "ad": "Veritabanı ders projesi", "tur": "ders",
                         "yil": giris + 2, "ders_kodu": "BM214",
                         "aciklama": "ER diyagramı, tablolar ve saklı yordamlar; rapor teslim edildi.",
                         "teknolojiler": ["MSSQL", "T-SQL"], "rol": "tek kişi", "github_ref": None})
        kanit.append(K("veritabani_programlama_sp", 2, "proje", f"proje:{projeler[-1]['id']}", "saklı yordamlar", 0.5,
                       date(giris + 2, 6, 1)))
    if "arastirmaci" in ozel:
        projeler.append({"id": f"p{len(projeler) + 1}", "ad": "Öğrenci sempozyumu posteri", "tur": "yarisma",
                         "yil": 2026, "ders_kodu": None, "aciklama": "Öğrenci sempozyumunda poster sunumu.",
                         "teknolojiler": [], "rol": "ilk yazar", "github_ref": None})
        kanit.append(K("akademik_arastirma_takibi", 2, "proje", f"proje:{projeler[-1]['id']}", "sempozyum posteri", 0.6,
                       "2026-05-15"))
    staj = []
    if tam >= 4:
        staj.append(staj_uret(rng, "200", giris + 2, staj_sablonu(rng, yonelim, gizli, False), gizli, kanit))
    if tam >= 6:
        staj.append(staj_uret(rng, "300", giris + 3, staj_sablonu(rng, yonelim, gizli, True), gizli, kanit))
    sert = sertifikalar(rng, gizli, w, ozel, yonelim, notlar, kanit)
    hoca = hoca_yorumlari(rng, gizli, notlar, mufredat, kanit)
    cv = cv_uret(rng, gizli, w, ozel, yonelim, sinif, kanit)

    return {
        "ogrenci_id": f"sen_{no:04d}", "tur": "sentetik", "kurgusal": True,
        "ozet": f"Sentetik öğrenci: baskın arketip {baskin}, yönelim {yonelim}.",
        "giris_yili": giris, "sinif": sinif, "tamamlanan_yariyil": tam, "hedef_roller": [hedef],
        "arketip_karisimi": w, "ozel_tipler": ozel, "gizli_degiskenler": gizli,
        "yonelim": yonelim, "uyanis_yariyili": uyanis,
        "belgeler": {"transkript": satirlar, "github": github, "projeler": projeler, "staj": staj, "cv": cv,
                     "sertifikalar": sert, "hoca_yorumlari": hoca},
        "altin_kanitlar": kanit,
        "uzman_etiketi": {"durum": "kullanici_bekliyor", "etiketleyen": None, "tarih": None,
                          "rol_hazirligi": {"ai": None, "backend": None, "it_destek": None}, "gerekce": None},
    }


def beceri_kontrolu():
    """Üretecin kullandığı her beceri adı ilanlar.json'da olmalı (yoksa motor eşleştiremez)."""
    var = {r["beceri"] for i in oku(ILANLAR)["ilanlar"] for r in i["gereksinimler"]}
    kullanilan = {b for st in A.STACKLER.values() for _, bl in st for b in bl}
    kullanilan |= {b for _, b in UDEMY.values()} | {
        "otomatik_test", "cicd", "docker", "git", "veri_yapilari_algoritmalar", "nextjs", "llm_saglayici_api",
        "rest_api_tasarim", "sql_iliskisel_db", "python", "python_veri_ml_kutuphaneleri", "ml_temelleri",
        "son_kullanici_destegi", "donanim_yazilim_sorun_giderme", "masaustu_isletim_sistemleri", "ag_temelleri",
        "kimlik_erisim_yonetimi", "itsm_ticket_araci", "html_css_scss", "ofis_araclari", "veritabani_programlama_sp",
        "akademik_arastirma_takibi", "ingilizce_teknik_iletisim", "problem_cozme_analitik"}
    eksik = kullanilan - var
    if eksik:
        raise SystemExit(f"ilanlar.json'da olmayan beceri adları: {sorted(eksik)}")


# =============================================================== 5.8 rapor
def korelasyon(x, y):
    if len(x) < 3 or ist.pstdev(x) == 0 or ist.pstdev(y) == 0:
        return float("nan")
    mx, my = ist.mean(x), ist.mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (len(x) * ist.pstdev(x) * ist.pstdev(y))


def rapor(ogrenciler, mufredat):
    from kariyer.dogrulama import KATSAYI
    s = [f"SENTETİK ÖĞRENCİ RAPORU ({len(ogrenciler)} öğrenci, tohum {A.TOHUM}) — bütün ayarlar varsayımdır", "=" * 78]
    baskin = Counter(max(o["arketip_karisimi"], key=o["arketip_karisimi"].get) for o in ogrenciler)
    s.append("Baskın arketip: " + ", ".join(f"{a} {n}" for a, n in baskin.most_common()))
    s.append("Baskın payın ortalaması: %{:.0f}".format(100 * ist.mean(max(o["arketip_karisimi"].values()) for o in ogrenciler)))
    s.append("Sınıf: " + ", ".join(f"{k}. sınıf {n}" for k, n in sorted(Counter(o["sinif"] for o in ogrenciler).items())))
    s.append("Hedef rol: " + ", ".join(f"{k} {n}" for k, n in Counter(o["hedef_roller"][0] for o in ogrenciler).most_common()))
    uyumsuz = sum(1 for o in ogrenciler if A.ROL_YONELIM[o["hedef_roller"][0]] != o["yonelim"])
    s.append(f"Yönelim hedeften farklı: {uyumsuz} öğrenci (%{100 * uyumsuz / len(ogrenciler):.0f})")
    s.append("Özel tipler: " + ", ".join(f"{k} {n}" for k, n in Counter(t for o in ogrenciler for t in o["ozel_tipler"]).most_common()))

    agno, kendi, mat, kod, repo_n = [], [], [], [], []
    for o in ogrenciler:
        notlar = son_notlar(o["belgeler"]["transkript"])
        top = sum(KATSAYI[h] * float(mufredat[k]["akts"]) for k, h in notlar.items() if h in KATSAYI)
        akts = sum(float(mufredat[k]["akts"]) for k, h in notlar.items() if h in KATSAYI)
        agno.append(top / akts)
        rp = o["belgeler"]["github"]["repolar"]
        kendi.append(sum(r["kendi_commit_sayisi"] for r in rp if "video eğitim" not in r["aciklama"]))
        repo_n.append(len(rp))
        mat.append(o["gizli_degiskenler"]["matematik_temeli"])
        kod.append(o["gizli_degiskenler"]["kodlama_pratigi"])
    a_sirali = sorted(agno)
    s += ["", "AGNO (varsayımsal 4'lük katsayılar):",
          f"  ortalama {ist.mean(agno):.2f}, std {ist.pstdev(agno):.2f}, en düşük {a_sirali[0]:.2f}, "
          f"%25 {a_sirali[len(agno) // 4]:.2f}, medyan {ist.median(agno):.2f}, %75 {a_sirali[3 * len(agno) // 4]:.2f}, en yüksek {a_sirali[-1]:.2f}"]
    for alt in (1.5, 2.0, 2.5, 3.0, 3.5):
        n = sum(1 for a in agno if alt <= a < alt + 0.5)
        s.append(f"  {alt:.1f}-{alt + 0.5:.1f}  {'#' * n} {n}")
    kalan = sum(1 for o in ogrenciler if any(h in ("FF", "DZ") for h in son_notlar(o["belgeler"]["transkript"]).values()))
    s.append(f"  Geçilmemiş dersi olan öğrenci: {kalan}")
    gh = Counter(o["belgeler"]["github"]["durum"] for o in ogrenciler)
    s += ["", f"GitHub durumu: {dict(gh)}"]
    var_n = [n for o, n in zip(ogrenciler, repo_n) if o["belgeler"]["github"]["durum"] == "var"]
    s.append(f"  hesabı olanlarda repo sayısı: medyan {ist.median(var_n) if var_n else 0}, en çok {max(var_n) if var_n else 0}, "
             f"0 repo {sum(1 for n in var_n if n == 0)}")
    k_sirali = sorted(kendi)
    s.append(f"  kendi commit toplamı (tutorial hariç): medyan {ist.median(kendi):.0f}, %90 {k_sirali[int(0.9 * len(kendi))]}, en çok {k_sirali[-1]}"
             f", sıfır olan {sum(1 for k in kendi if k == 0)}")
    lk = [math.log1p(k) for k in kendi]
    s += ["", "İlişkiler (Pearson; beklenen yön parantezde):",
          f"  matematik  ~ AGNO               {korelasyon(mat, agno):+.2f}   (pozitif, belirgin)",
          f"  kodlama    ~ log(kendi commit)  {korelasyon(kod, lk):+.2f}   (pozitif, belirgin)",
          f"  AGNO       ~ log(kendi commit)  {korelasyon(agno, lk):+.2f}   (zayıf: 'AA not ≠ dolu GitHub' gözlemi)"]
    yuksek_bos = sum(1 for o, a, k in zip(ogrenciler, agno, kendi) if a >= 3.0 and k == 0)
    yuksek = sum(1 for a in agno if a >= 3.0)
    s.append(f"  AGNO >= 3.0 olan {yuksek} öğrencinin {yuksek_bos}'inin kendi kodu görünmüyor (GitHub yok/gizli/boş)")
    s.append(f"\nAltın kanıt sayısı: ortalama {ist.mean(len(o['altin_kanitlar']) for o in ogrenciler):.1f}, "
             f"CV abartısı (kanıtsız beyan) olan öğrenci {sum(1 for o in ogrenciler if any(k['kaynak_turu'] == 'cv_beyani' for k in o['altin_kanitlar']))}")
    metin = "\n".join(s)
    (CIKTI / "uretec_raporu.txt").parent.mkdir(exist_ok=True)
    (CIKTI / "uretec_raporu.txt").write_text(metin, encoding="utf-8-sig")
    return metin


def main():
    beceri_kontrolu()
    rng = random.Random(A.TOHUM)
    n = len(A.GIZLI)
    m = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for (a, b), r in A.KORELASYON.items():
        i, j = A.GIZLI.index(a), A.GIZLI.index(b)
        m[i][j] = m[j][i] = r
    L = cholesky(m)
    mufredat = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    ogrenciler = [ogrenci_uret(rng, i + 1, L, mufredat) for i in range(A.OGRENCI_SAYISI)]
    yaz_json(SENTETIK, {"sema_versiyonu": "ogrenci-0.2", "tur": "sentetik", "uretec_tohum": A.TOHUM,
                        "aciklama": "KURGUSAL sentetik öğrenciler. Üretici: python -m kariyer.uretec (ayarlar: kariyer/uretec_ayarlari.py)",
                        "olusturma_tarihi": "2026-12-10", "ogrenciler": ogrenciler})
    print(rapor(ogrenciler, mufredat))
    print(f"\nyazıldı: {SENTETIK.relative_to(SENTETIK.parents[2])}, cikti/uretec_raporu.txt")


if __name__ == "__main__":
    main()
