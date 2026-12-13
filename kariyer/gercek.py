"""Gerçek öğrenci belgelerini öğrenci şemasına (ogrenci-0.2, `belgeler` bölümü) çeviren okuyucular (Faz 9.0).

Benzetme: sentetik öğrencilerde belgeleri üreteç "yazıyordu"; gerçek öğrencide bu dosya belgeleri "okuyup"
aynı forma geçiriyor. Form aynı olduğu için sonrası (kanıt çıkarıcı → motor → LightGBM) hiç değişmeden çalışır.

GİZLİLİK (KVKK): belgeler yalnızca bu bilgisayarda, git dışı `veri/ogrenci/gercek/<öğrenci>/` klasöründe işlenir.
Ad, öğrenci no, TC gibi kimlik alanları OKUNMAZ ve kaydedilmez. Ekrana sadece sayılar/özetler basılır.

Klasör düzeni:
  veri/ogrenci/gercek/<öğrenci>/transkript*.pdf | transcript*.pdf
  veri/ogrenci/gercek/<öğrenci>/okunan/       (bu betiğin çıktıları)

Kullanım (proje kökünden):
  python -m kariyer.gercek transkript <öğrenci klasörü>     9.0.1
  python -m kariyer.gercek github <öğrenci klasörü>         9.0.2 (klasörde github.txt: profil adresi ya da kullanıcı adı)
  python -m kariyer.gercek cv <öğrenci klasörü>             9.0.3 (klasörde *CV*.pdf / *.docx; yerel qwen3 gerekir)
  python -m kariyer.gercek staj <öğrenci klasörü>           9.0.4 (alt klasörlerde gün gün staj defteri: .docx / .pdf)
  python -m kariyer.gercek birlestir                        9.0.5 bütün öğrenci klasörlerini tek dosyada birleştirir
                                                            -> veri/ogrenci/gercek/gercek_ogrenciler.json
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

from kariyer import DERSLER, oku

# ------------------------------------------------------------------ 9.0.1 transkript
# AKÜ not baremi (transkriptin sonundaki tablo): DC+ şartlı geçer; DC, DD, FD, FF başarısız; YT muaf (başarılı).
# Bizim şemada DC ve DD "geçer" sayıldığı için gerçek notlar geçme durumuna göre çevrilir; asıl not `ham_not` alanında kalır.
AKU_KATSAYI = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC+": 1.5, "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0}
DERS = re.compile(r"^([A-ZÇĞİÖŞÜ]{2,6}\d{3}[A-Z]?)\s+(.+?)\s+(Z|S)\s+(Tr|En|İng|Ing)\s+"
                  r"(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)\s+(\S+)\s+([\d.,]+)\s*(.*)$")
DONEM = re.compile(r"^(\d{4})-(\d{4})\s+(Güz|Bahar|Yaz)")
# Değişim programı (Erasmus) eşdeğerlik tablosu: "<yabancı kod> <ad> <AKTS> <not> <bizdeki eşdeğer kod>"
ESDEGER = re.compile(r"^(\S+)\s+(.+?)\s+(\d+(?:[.,]\d+)?)\s+(AA|BA|BB|CB|CC|DC\+|DC|DD|FD|FF|YT)\s+([A-ZÇĞİÖŞÜ]{2,6}\d{3}[A-Z]?)$")


def pdf_satirlari(yol):
    import pdfplumber
    with pdfplumber.open(yol) as p:
        return [s for pg in p.pages for s in (pg.extract_text() or "").splitlines()]


def bizim_not(ham, aciklama):
    """AKÜ notunu şemamızdaki nota çevirir. Kaldıysa (KL) şemamızda da başarısız olmalı."""
    kaldi = "KL" in aciklama.split()
    if ham == "YT":
        return "G"
    if ham == "DC+":
        return "DC"
    if kaldi and ham in ("DC", "DD"):
        return "FD"           # bizim şemada DC/DD geçer; AKÜ'de başarısız -> başarısız bir nota çevrilir
    return ham


# Biçim B: OBS kısa dökümü ("N. Yarı Yıl" başlıkları, satırda 1-2 ders: KOD AD YY-YY AKTS NOT)
KISA_DERS = re.compile(r"([A-ZÇĞİÖŞÜ]{2,6}\d{3}[A-Z]?)\s+(.+?)\s+(\d{2})-(\d{2})\s+(\d+(?:[.,]\d+)?)\s+([A-Z]{2}\+?|YT|MU|TR|DZ|DV|YZ)(?=\s|$)")
KISA_YARIYIL = re.compile(r"^(\d)\.\s*Yarı\s*Yıl", re.I)


def transkript_oku_kisa(satirlar, mufredat):
    metin = "\n".join(satirlar)
    dersler, disarida, devam, yy, ilk_yil = [], [], [], None, None
    for s in satirlar:
        m = KISA_YARIYIL.match(s.strip())
        if m:
            yy = int(m.group(1))
            continue
        for d in KISA_DERS.finditer(s):
            kod, ad, y1, y2, akts, ham = d.groups()
            if ilk_yil is None:
                ilk_yil = 2000 + int(y1)
            if ham == "DV":
                devam.append(kod)
                continue
            if kod not in mufredat:          # ör. ALN9xx üniversite ortak seçmelileri: bölüm müfredatında yok
                disarida.append(f"{kod} {ad}")
                continue
            dersler.append({"ders_kodu": kod, "alindigi_yariyil": yy,
                            "not": "G" if ham in ("YT", "MU") else ("DC" if ham == "DC+" else ham),
                            "ham_not": ham, "aciklama": None})
    gno = re.search(r"Genel Not Ortalaması\s*:\s*([\d.,]+)", metin)
    staj_gun = re.search(r"(\d+)\s*GÜN STAJINI TAMAMLAMIŞTIR", metin, re.I)
    tam = max((d["alindigi_yariyil"] for d in dersler), default=0)
    return {
        "transkript": dersler, "giris_yili": ilk_yil, "sinif": min(4, tam // 2 + 1), "tamamlanan_yariyil": tam,
        "gno_belge": float(gno.group(1).replace(",", ".")) if gno else None,
        "staj_gun_belge": int(staj_gun.group(1)) if staj_gun else None,
        "okuma_notlari": {"bicim": "obs_kisa", "mufredatta_olmayan": disarida, "devam_eden": devam, "ders_satiri": len(dersler),
                          "sinif_tahmini": "tamamlanan yarıyıldan hesaplandı"},
    }


def transkript_oku(yol):
    satirlar = pdf_satirlari(yol)
    if any(KISA_YARIYIL.match(s.strip()) for s in satirlar):
        return transkript_oku_kisa(satirlar, {d["kod"] for d in oku(DERSLER)["dersler"]})
    mufredat = {d["kod"] for d in oku(DERSLER)["dersler"]}
    metin = "\n".join(satirlar)
    giris = re.search(r"Kayıt Tarihi[\s\S]{0,40}?(\d{2})/(\d{2})/(\d{4})", metin)
    giris_yili = int(giris.group(3)) if giris else None
    sinif = re.search(r"(\d)\.\s*Sınıf\s*/\s*(\d+)\s*Dönem", metin)
    gno = re.findall(r"GNO:\s*([\d.,]+)", metin)

    dersler, bilinmeyen, devam, donem, degisim = [], [], [], None, False
    for s in satirlar:
        if "Erasmus" in s:
            degisim = True
        e = ESDEGER.match(s) if degisim else None
        if e:
            kod, ham = e.group(5), e.group(4)
            if kod not in mufredat:
                bilinmeyen.append(kod)
            dersler.append({"ders_kodu": kod, "alindigi_yariyil": donem, "not": bizim_not(ham, ""),
                            "ham_not": ham, "aciklama": "değişim programı (Erasmus) eşdeğer"})
            continue
        d = DONEM.match(s)
        if d:
            yil, ad = int(d.group(1)), d.group(3)
            donem = (yil - giris_yili) * 2 + (1 if ad == "Güz" else 2) if giris_yili else None
            degisim = False
            continue
        m = DERS.match(s)
        if not m:
            continue
        kod, ad, statu, dil, t, u, kredi, akts, ham, puan, aciklama = m.groups()
        if ham == "DV":
            devam.append(kod)
            continue
        if kod not in mufredat:
            bilinmeyen.append(kod)
        dersler.append({"ders_kodu": kod, "alindigi_yariyil": donem, "not": bizim_not(ham, aciklama),
                        "ham_not": ham, "aciklama": aciklama.strip() or None})
    # Erasmus dersleri ana tabloda da aynı dönemde yer alıyor: ana satır kalır, eşdeğerlik bilgisi ona eklenir
    ana = {(d["ders_kodu"], d["alindigi_yariyil"]): d for d in dersler if not (d["aciklama"] or "").startswith("değişim")}
    birlesik, not_farki = [], 0
    for d in dersler:
        k = (d["ders_kodu"], d["alindigi_yariyil"])
        if (d["aciklama"] or "").startswith("değişim") and k in ana:
            ana[k]["degisim_programi"] = True
            not_farki += ana[k]["ham_not"] != d["ham_not"]
            continue
        birlesik.append(d)
    dersler = birlesik
    return {
        "transkript": dersler,
        "giris_yili": giris_yili,
        "sinif": int(sinif.group(1)) if sinif else None,
        "tamamlanan_yariyil": int(sinif.group(2)) if sinif else None,
        "gno_belge": float(gno[-1].replace(",", ".")) if gno else None,
        "okuma_notlari": {"mufredatta_olmayan": sorted(set(bilinmeyen)), "devam_eden": devam,
                          "ders_satiri": len(dersler),
                          "degisim_programi_dersi": sum(1 for d in dersler if d.get("degisim_programi") or "Erasmus" in (d["aciklama"] or "")),
                          "degisim_not_farki": not_farki},
    }


def transkript_bul(klasor):
    for desen in ("transkript*.pdf", "transcript*.pdf", "Transkript*.pdf", "Transcript*.pdf"):
        bul = sorted(Path(klasor).glob(desen))
        if bul:
            return bul[0]
    return None


def kaydet(klasor, ad, veri):
    hedef = Path(klasor) / "okunan"
    hedef.mkdir(exist_ok=True)
    (hedef / f"{ad}.json").write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return hedef / f"{ad}.json"


def ozet_transkript(t):
    from collections import Counter
    notlar = Counter(d["not"] for d in t["transkript"])
    yy = Counter(d["alindigi_yariyil"] for d in t["transkript"])
    return (f"  ders satırı {len(t['transkript'])} | yarıyıl dağılımı {dict(sorted(yy.items()))}\n"
            f"  giriş yılı {t['giris_yili']} | sınıf {t['sinif']} | tamamlanan yarıyıl {t['tamamlanan_yariyil']} | belgedeki GNO var: {t['gno_belge'] is not None}\n"
            f"  not dağılımı (şemamıza çevrilmiş) {dict(sorted(notlar.items()))}\n"
            f"  biçim: {t['okuma_notlari'].get('bicim', 'tam_dokum')} | belgedeki staj günü: {t.get('staj_gun_belge')}\n"
            f"  müfredatta olmayan kod: {t['okuma_notlari']['mufredatta_olmayan'] or 'yok'} | devam eden: {t['okuma_notlari']['devam_eden'] or 'yok'}")


# ------------------------------------------------------------------ 9.0.2 GitHub
# Herkese açık GitHub API'si. Anahtarsız: saatte 60 istek. GITHUB_TOKEN ortam değişkeni varsa onu kullanır (isteğe bağlı).
# İstek sayısını düşük tutmak için repo başına: 1 commit listesi + 1 dosya ağacı; README API dışından (raw) okunur.
# Bütün cevaplar <klasör>/okunan/github_onbellek.json'a yazılır; tekrar çalıştırmada GitHub'a gidilmez.
API = "https://api.github.com"
TEST_DESEN = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$|Tests?\.(java|cs|kt)$", re.I)
CI_DESEN = re.compile(r"^\.github/workflows/|^\.gitlab-ci\.yml$|(^|/)Jenkinsfile$|^azure-pipelines\.yml$|^\.circleci/", re.I)
DOCKER_DESEN = re.compile(r"(^|/)Dockerfile[^/]*$|(^|/)(docker-)?compose\.ya?ml$", re.I)
# Başkasının kodu (kütüphane, sanal ortam, derleme çıktısı): test/Docker ararken bu klasörler sayılmaz
DIS_KLASOR = re.compile(r"(^|/)(node_modules|venv|\.venv|env|site-packages|vendor|packages|bin|obj|dist|build|lib|\.git)/", re.I)
GENEL_MESAJ = re.compile(r"^(initial commit|first commit|update|updated|fix|add files via upload|commit|changes|wip|\.|test)\b", re.I)


class GitHub:
    def __init__(self, onbellek_yolu):
        self.yol = Path(onbellek_yolu)
        self.onbellek = json.loads(self.yol.read_text(encoding="utf-8")) if self.yol.exists() else {}
        self.istek = 0

    def al(self, url, ham=False):
        if url in self.onbellek:
            return self.onbellek[url]
        baslik = {"User-Agent": "kariyer-asistani", "Accept": "application/vnd.github+json"}
        if os.environ.get("GITHUB_TOKEN") and not ham:
            baslik["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=baslik), timeout=30) as c:
                govde = c.read().decode("utf-8", "replace")
            veri = govde if ham else json.loads(govde)
        except urllib.error.HTTPError as h:
            if h.code == 403 and not ham:
                raise SystemExit("GitHub istek sınırı doldu (anahtarsız saatte 60). Önbellek kaydedildi; bir saat sonra tekrar çalıştır.")
            veri = None                      # 404 (boş repo, README yok) / 409 (boş repo) normal
        if not ham:
            self.istek += 1
        self.onbellek[url] = veri
        return veri

    def kaydet(self):
        self.yol.parent.mkdir(exist_ok=True)
        self.yol.write_text(json.dumps(self.onbellek, ensure_ascii=False), encoding="utf-8")


BAGIMLILIK_DOSYA = re.compile(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|Pipfile|environment\.ya?ml|package\.json|[^/]+\.csproj|pom\.xml|build\.gradle)$", re.I)


def bagimliliklari_cikar(ad, icerik):
    """Bağımlılık dosyasından paket adları (sürüm numaraları atılır). Kodun kendisini okumak yerine projenin
    hangi kütüphanelerle yazıldığını söyleyen kısa dosyalar okunur: hızlı, LLM gerektirmez."""
    if not icerik:
        return []
    ad = ad.lower()
    if ad.endswith("package.json"):
        try:
            j = json.loads(icerik)
        except json.JSONDecodeError:
            return []
        return list({**j.get("dependencies", {}), **j.get("devDependencies", {})})
    if ad.endswith(".csproj"):
        return re.findall(r'PackageReference\s+Include="([^"]+)"', icerik) + re.findall(r'Sdk="(Microsoft\.NET\.Sdk\.Web)"', icerik)
    if ad.endswith("pom.xml"):
        return re.findall(r"<artifactId>([^<]+)</artifactId>", icerik)
    if ad.endswith("build.gradle"):
        return [m.split(":")[1] for m in re.findall(r"['\"]([\w.\-]+:[\w.\-]+)(?::[^'\"]*)?['\"]", icerik)]
    if ad.endswith("pyproject.toml"):
        blok = re.findall(r"dependencies\s*=\s*\[([^\]]*)\]", icerik, re.S)
        adlar = re.findall(r"['\"]([A-Za-z0-9_.\-]+)", " ".join(blok))
        adlar += re.findall(r"^\s*([A-Za-z0-9_.\-]+)\s*=", icerik.split("[tool.poetry.dependencies]")[-1], re.M) if "[tool.poetry.dependencies]" in icerik else []
        return [x for x in adlar if x.lower() != "python"]
    # requirements.txt / Pipfile / environment.yml
    out = []
    for s in icerik.splitlines():
        s = s.strip().lstrip("- ").strip()
        if not s or s.startswith(("#", "-", "[")):
            continue
        m = re.match(r"([A-Za-z0-9_.\-]+)", s)
        if m:
            out.append(m.group(1))
    return out


def kullanici_adi(klasor):
    metin = (Path(klasor) / "github.txt").read_text(encoding="utf-8").strip()
    return metin.rstrip("/").split("/")[-1]


def readme_sinifi(metin):
    if not metin:
        return "yok"
    anlamli = [s for s in metin.splitlines() if len(s.strip()) > 3]
    return "iyi" if len(metin) >= 600 and len(anlamli) >= 8 else "varsayilan"


def mesaj_kalitesi(mesajlar):
    if not mesajlar:
        return "dusuk"
    iyi = sum(1 for m in mesajlar if len(m.split("\n")[0]) >= 15 and not GENEL_MESAJ.match(m.strip()))
    oran = iyi / len(mesajlar)
    return "iyi" if oran >= 0.6 else ("orta" if oran >= 0.3 else "dusuk")


def github_oku(klasor):
    ad = kullanici_adi(klasor)
    gh = GitHub(Path(klasor) / "okunan" / "github_onbellek.json")
    try:
        repolar_api = gh.al(f"{API}/users/{ad}/repos?per_page=100&type=owner&sort=pushed") or []
        repolar = []
        for r in repolar_api:
            isim, dal = r["name"], r.get("default_branch") or "main"
            commitler = gh.al(f"{API}/repos/{ad}/{isim}/commits?per_page=100") or []
            if isinstance(commitler, dict):
                commitler = []
            kendi = [c for c in commitler if (c.get("author") or {}).get("login", "").lower() == ad.lower()]
            yazarlar = {(c.get("author") or {}).get("login") or c["commit"]["author"].get("email") for c in commitler}
            tarihler = sorted(c["commit"]["author"]["date"][:10] for c in kendi)
            haftalar = {date.fromisoformat(d).isocalendar()[:2] for d in tarihler}
            agac = gh.al(f"{API}/repos/{ad}/{isim}/git/trees/{dal}?recursive=1") or {}
            tum_yollar = [x["path"] for x in agac.get("tree", []) if x.get("type") == "blob"] if isinstance(agac, dict) else []
            yollar = [y for y in tum_yollar if not DIS_KLASOR.search(y)]
            readme = None
            for dosya in ("README.md", "readme.md", "Readme.md", "README.MD", "README"):
                if any(y == dosya for y in yollar):
                    readme = gh.al(f"https://raw.githubusercontent.com/{ad}/{isim}/{dal}/{dosya}", ham=True)
                    break
            bagimlilik = []
            for y in [y for y in yollar if BAGIMLILIK_DOSYA.search(y)][:4]:
                icerik = gh.al(f"https://raw.githubusercontent.com/{ad}/{isim}/{dal}/{urllib.parse.quote(y)}", ham=True)
                bagimlilik += bagimliliklari_cikar(y, icerik)
            aciklama = r.get("description") or ""
            if not aciklama and readme:
                satir = [s.strip("# ").strip() for s in readme.splitlines() if len(s.strip("# ").strip()) > 20]
                aciklama = satir[0][:200] if satir else ""
            repolar.append({
                "ad": isim, "ana_dil": r.get("language") or "", "aciklama": aciklama,
                "konular": r.get("topics", []),
                "commit_sayisi": len(commitler), "kendi_commit_sayisi": len(kendi), "aktif_hafta": len(haftalar),
                "commit_listesi_kesildi": len(commitler) >= 100,
                "ilk_commit": tarihler[0] if tarihler else (r.get("created_at") or "")[:10],
                "son_commit": tarihler[-1] if tarihler else max((r.get("pushed_at") or "")[:10], (r.get("created_at") or "")[:10]),
                "readme": readme_sinifi(readme), "readme_metni": (readme or "")[:4000],
                "bagimliliklar": sorted({x.lower() for x in bagimlilik}),
                "test": any(TEST_DESEN.search(y) for y in yollar),
                "ci": any(CI_DESEN.search(y) for y in yollar),
                "dockerfile": any(DOCKER_DESEN.search(y) for y in yollar),
                "commit_mesaj_kalitesi": mesaj_kalitesi([c["commit"]["message"] for c in kendi]),
                # Gerçek repoda "kod yapay zekâyla mı üretildi" bilinemez (FAZLAR 9.0 kararı: tahmin edilemeyen alan işaretlenir).
                "ai_uretim_izi": "bilinmiyor",
                "fork_mu": bool(r.get("fork")),
                "takim_mi": len([y for y in yazarlar if y]) > 1,
                "dosya_sayisi": len(yollar), "dis_kutuphane_dosyasi": len(tum_yollar) - len(yollar),
                # Gerçek repolarda sık görülen desen: çok dosya, çok az commit (proje sonradan toplu yüklenmiş).
                # Şimdilik sadece kaydedilir; okuyucu/model kullanmıyor (karar: FAZLAR 9.0.2).
                "toplu_yukleme": len(kendi) <= 3 and len(yollar) >= 30,
            })
    finally:
        gh.kaydet()
    durum = "var" if any(r["kendi_commit_sayisi"] > 0 for r in repolar) else ("bos" if repolar else "yok")
    return {"github": {"durum": durum, "kaynak": "github_api", "okuma_tarihi": date.today().isoformat(),
                       "repolar": repolar}, "istek_sayisi": gh.istek}


def ozet_github(g):
    r = g["github"]["repolar"]
    dil = Counter(x["ana_dil"] or "?" for x in r)
    return (f"  durum {g['github']['durum']} | repo {len(r)} (fork {sum(x['fork_mu'] for x in r)}, takım {sum(x['takim_mi'] for x in r)}) | "
            f"API isteği {g['istek_sayisi']}\n"
            f"  diller {dict(dil.most_common())}\n"
            f"  kendi commit toplamı {sum(x['kendi_commit_sayisi'] for x in r)} | en uzun aktif hafta {max((x['aktif_hafta'] for x in r), default=0)}\n"
            f"  test {sum(x['test'] for x in r)}, CI {sum(x['ci'] for x in r)}, Docker {sum(x['dockerfile'] for x in r)} | "
            f"README {dict(Counter(x['readme'] for x in r))} | commit mesajı {dict(Counter(x['commit_mesaj_kalitesi'] for x in r))}\n"
            f"  açıklaması boş repo {sum(1 for x in r if not x['aciklama'])} | 100+ commit (liste kesildi) {sum(x['commit_listesi_kesildi'] for x in r)}")


# ------------------------------------------------------------------ 9.0.3 CV
# Kural: bölüm başlıklarını bulur, beceri listesini virgülden böler.
# Yerel qwen3: serbest yazılmış bölümleri (deneyim, projeler, sertifikalar) alanlara yerleştirir.
# Kilit: qwen3'ün yazdığı her "aciklama" CV metninde AYNEN geçmeli; geçmiyorsa bölümün ham metni kullanılır.
OLLAMA = "http://localhost:11434/api/generate"
YEREL_MODEL = "qwen3:8b"
BOLUMLER = [  # (başlık deseni, bölüm adı)
    (r"deneyim|experience|iş deneyimi|work|staj", "deneyim"),
    (r"proje|projects", "projeler"),
    (r"araştırma|research|yayın|publication", "arastirma"),
    (r"sertifika|certific|kurs|courses", "sertifikalar"),
    (r"yetkinlik|yetenek|beceri|skills|teknik", "beceriler"),
    (r"eğitim|education", "egitim"),
    (r"ders dışı|aktivite|gönüllü|volunteer|kulüp|topluluk", "aktiviteler"),
    (r"hakkımda|about|özet|summary|profil", "ozet"),
    (r"referans|reference|hobi|ilgi", "diger"),
]


def belge_satirlari(yol):
    yol = Path(yol)
    if yol.suffix.lower() == ".docx":
        import docx
        d = docx.Document(str(yol))
        satir = [p.text for p in d.paragraphs]
        for tb in d.tables:
            for r in tb.rows:
                satir.append(" | ".join(c.text for c in r.cells))
        return satir
    return pdf_satirlari(yol)


def bolumlere_ayir(satirlar):
    bolum, ad = {"bas": []}, "bas"
    for s in satirlar:
        L = s.strip()
        baslik = L.isupper() and 3 < len(L) < 40 and not re.search(r"\d|@|:", L)
        if baslik:
            for desen, isim in BOLUMLER:
                if re.search(desen, L.replace("İ", "i").replace("I", "ı").lower()):
                    ad = isim
                    bolum.setdefault(ad, [])
                    break
            else:
                ad = "diger"
                bolum.setdefault(ad, [])
            continue
        if L:
            bolum[ad].append(L)
    return bolum


def beceri_listesi(satirlar):
    """"Teknik: A, B, C" / "Diller: Türkçe (Ana dil), İngilizce (C1)" satırlarını öğelere böler. İlgi alanları beceri değildir."""
    out = []
    for s in satirlar:
        etiket, _, deger = s.partition(":") if ":" in s[:30] else ("", "", s)
        if re.search(r"(?i)ilgi|hobi|interest", etiket):
            continue
        for oge in re.split(r",|;|•|\|", deger):
            oge = oge.strip(" .-–")
            if not oge or re.search(r"(?i)ana dil|native|türkçe", oge):
                continue
            out.append(oge)
    return out


def normal_bosluk(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


class YerelLLM:
    def __init__(self, onbellek_yolu):
        self.yol = Path(onbellek_yolu)
        self.onbellek = json.loads(self.yol.read_text(encoding="utf-8")) if self.yol.exists() else {}
        self.cagri = 0

    def sor(self, istem, sema, num_predict=1500):
        anahtar = hashlib.sha1(f"{YEREL_MODEL}|{istem}".encode()).hexdigest()
        if anahtar not in self.onbellek:
            veri = {"model": YEREL_MODEL, "prompt": istem, "format": sema, "stream": False, "think": False,
                    "options": {"temperature": 0, "num_ctx": 8192, "num_predict": num_predict}}
            yanit = json.loads(urllib.request.urlopen(urllib.request.Request(
                OLLAMA, json.dumps(veri).encode(), {"Content-Type": "application/json"}), timeout=300).read())
            self.cagri += 1
            try:
                self.onbellek[anahtar] = json.loads(yanit["response"])
            except json.JSONDecodeError:
                self.onbellek[anahtar] = {}
            self.yol.parent.mkdir(exist_ok=True)
            self.yol.write_text(json.dumps(self.onbellek, ensure_ascii=False), encoding="utf-8")
        return self.onbellek[anahtar]


def _liste_sema(alanlar):
    return {"type": "object", "properties": {"girdiler": {"type": "array", "items": {
        "type": "object", "properties": {a: ({"type": "array", "items": {"type": "string"}} if a == "teknolojiler" else {"type": "string"})
                                          for a in alanlar}, "required": alanlar}}}, "required": ["girdiler"]}


ISTEM_BAS = ("Aşağıda bir bilgisayar mühendisliği öğrencisinin CV'sinden bir bölüm var. Bölümdeki her girdiyi ayrı bir nesne "
             "olarak çıkar. KURALLAR: (1) Metinde olmayan hiçbir şey uydurma; bilinmeyen alanı boş bırak. "
             "(2) 'aciklama' alanına o girdinin açıklama cümlelerini metinden AYNEN kopyala. "
             "(3) Kurum/şirket/kişi ADI yazma; kurumu sadece genel türüyle anlat (ör. 'yazılım firması', 'kamu kurumu', 'üniversite'). "
             "(4) Tarihleri YYYY-AA biçiminde yaz (sadece yıl varsa YYYY).\n")


def deneyim_yapilandir(llm, metin):
    sema = _liste_sema(["rol", "tur", "kurum_turu", "baslangic", "bitis", "aciklama", "teknolojiler"])
    istem = (ISTEM_BAS + "Alanlar: rol (pozisyon), tur ('staj', 'is', 'gonullu' ya da 'diger'), kurum_turu, baslangic, "
             "bitis (devam ediyorsa boş), aciklama, teknolojiler (metinde geçen araç/dil/teknoloji adları).\n\nBÖLÜM:\n" + metin)
    return llm.sor(istem, sema).get("girdiler", [])


def proje_yapilandir(llm, metin):
    sema = _liste_sema(["ad", "aciklama", "teknolojiler", "rol", "yil"])
    istem = (ISTEM_BAS + "Alanlar: ad (proje adı), aciklama, teknolojiler (metinde geçen araç/dil/teknoloji adları), "
             "rol (öğrencinin projedeki rolü; tek başınaysa 'tek kişi'), yil.\n\nBÖLÜM:\n" + metin)
    return llm.sor(istem, sema).get("girdiler", [])


def sertifika_bloklari(satirlar):
    """Bir sertifika CV'de çoğu zaman 2 satırdır: ad + alt satır ("İngilizce adı | Ocak 2025").
    Tarih/ayraç içeren ya da küçük harfle/bağlaçla başlayan satır bir öncekine eklenir; bloklar boş satırla ayrılır."""
    bloklar = []
    for s in satirlar:
        devam = bool(bloklar) and (re.search(r"\|\s*\S*\s*(19|20)\d\d\s*$", s) or re.match(r"^(partner|veren|issued|kurum)\b", s, re.I)
                                   or s[:1].islower() or s.startswith(("-", "(")))
        if devam and len(bloklar[-1]) < 3:
            bloklar[-1].append(s)
        else:
            bloklar.append([s])
    return "\n\n".join("\n".join(b) for b in bloklar)


AYLAR = {"ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
         "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9, "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
         "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
VERENLER = ["Cisco Networking Academy", "Cisco", "Coursera", "Udemy", "BTK Akademi", "Google", "Microsoft", "AWS", "Amazon",
            "Oracle", "IBM", "NDG", "Huawei", "Turkcell", "Patika", "freeCodeCamp", "HackerRank", "IELTS", "TOEFL", "Kaggle", "DeepLearning.AI"]


def tarih_bul(metin):
    m = re.search(r"(\d{1,2})[./](20\d\d)", metin)
    if m:
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    k = metin.lower().replace("İ", "i")
    for ay, no in AYLAR.items():
        m = re.search(rf"\b{ay}\w*\s+(20\d\d)", k)
        if m:
            return f"{m.group(1)}-{no:02d}"
    m = re.search(r"(20\d\d)", metin)
    return m.group(1) if m else None


def sertifika_kural(blok_metni):
    """Her blok tek sertifika (kural; qwen3 iki satırlık sertifikaları ikiye bölüyordu). Ad = ilk satır, tarih ve veren metinden."""
    out = []
    for blok in [b for b in blok_metni.split("\n\n") if b.strip()]:
        satir = blok.splitlines()
        blok = re.sub(r"^[\uf0b7•●▪\-–*]\s*", "", blok.strip())
        satir = blok.splitlines()
        veren = next((v for v in VERENLER if v.lower() in blok.lower()), None)
        ad = satir[0].strip()
        if " – " in ad or " - " in ad:                 # "Ad – Veren, 2026" ya da "Ad – açıklama..."
            ad, _, kalan = re.split(r"\s[–-]\s", ad, maxsplit=1)[0], None, re.split(r"\s[–-]\s", ad, maxsplit=1)[1]
            aday = re.sub(r",?\s*(19|20)\d\d.*$", "", kalan).strip()
            if not veren and aday and len(aday) <= 30:
                veren = aday
            satir = [ad]
        if len(satir) > 1:
            ek = re.sub(r"\|.*$", "", satir[1]).replace("Partner:", "").strip()
            if ek:
                ad += f" ({ek})"
        out.append({"ad": ad, "veren": veren, "tarih": tarih_bul(blok)})
    return out


def sertifika_yapilandir(llm, metin):
    sema = _liste_sema(["ad", "veren", "tarih"])
    istem = (ISTEM_BAS + "Alanlar: ad (sertifika/eğitim adı, puan varsa dahil), veren (veren kuruluş, ör. Coursera, Cisco, BTK Akademi), "
             "tarih. Boş satırla ayrılmış HER BLOK TEK bir sertifikadır; bloğun ikinci satırı (İngilizce ad, partner, tarih) aynı sertifikaya aittir.\n\nBÖLÜM:\n" + metin)
    return llm.sor(istem, sema).get("girdiler", [])


def aciklama_kilidi(girdiler, ham, sayac):
    """qwen3'ün 'aciklama'sı CV'de aynen geçmiyorsa (uydurma/özetleme), bölümün ham metni kullanılmaz; açıklama boşaltılır."""
    h = normal_bosluk(ham)
    for g in girdiler:
        a = g.get("aciklama", "")
        parcalar = [p for p in re.split(r"(?<=[.!?])\s+", a) if len(p.strip()) > 10]
        if a and not all(normal_bosluk(p).rstrip(".") in h for p in parcalar):
            sayac["kilit_aciklama"] += 1
            g["aciklama"] = " ".join(p for p in parcalar if normal_bosluk(p).rstrip(".") in h)
        g["teknolojiler"] = [x for x in g.get("teknolojiler", []) if normal_bosluk(x) and normal_bosluk(x) in h]
    return girdiler


def rolsuzleri_birlestir(girdiler, ad_alani):
    """qwen3 bazen bir girdinin madde işaretlerini ayrı girdi sanıyor (adı/rolü boş). Bunları bir öncekine ekler."""
    out = []
    for g in girdiler:
        ayni = (out and (g.get(ad_alani) or "").strip() == (out[-1].get(ad_alani) or "").strip()
                and g.get("baslangic") == out[-1].get("baslangic") and g.get("bitis") == out[-1].get("bitis"))
        if out and (not (g.get(ad_alani) or "").strip() or ayni):    # boş adlı ya da aynı ad+tarihli girdi: bir öncekinin devamı
            onceki = out[-1]
            onceki["aciklama"] = " ".join(x for x in (onceki.get("aciklama"), g.get("aciklama")) if x)
            onceki["teknolojiler"] = list(dict.fromkeys(onceki.get("teknolojiler", []) + g.get("teknolojiler", [])))
            for alan in ("baslangic", "bitis", "yil", "kurum_turu", "tur"):
                if not onceki.get(alan) and g.get(alan):
                    onceki[alan] = g[alan]
            continue
        out.append(g)
    return out


def yil(metin):
    m = re.search(r"(20\d\d)", metin or "")
    return int(m.group(1)) if m else None


def cv_bul(klasor):
    for desen in ("*CV*.pdf", "*cv*.pdf", "*Cv*.pdf", "*CV*.docx", "*cv*.docx", "*özgeçmiş*.pdf", "*ozgecmis*.pdf"):
        bul = sorted(Path(klasor).glob(desen))
        if bul:
            return bul[0]
    return None


def cv_oku(klasor):
    yol = cv_bul(klasor)
    if not yol:
        raise SystemExit("CV bulunamadı")
    satirlar = belge_satirlari(yol)
    bol = bolumlere_ayir(satirlar)
    llm = YerelLLM(Path(klasor) / "okunan" / "llm_onbellek.json")
    sayac = Counter()
    ham = "\n".join(satirlar)

    deneyim = rolsuzleri_birlestir(aciklama_kilidi(deneyim_yapilandir(llm, "\n".join(bol["deneyim"])) if bol.get("deneyim") else [], ham, sayac), "rol")
    projeler = rolsuzleri_birlestir(aciklama_kilidi(proje_yapilandir(llm, "\n".join(bol["projeler"])) if bol.get("projeler") else [], ham, sayac), "ad")
    arastirma = rolsuzleri_birlestir(aciklama_kilidi(proje_yapilandir(llm, "\n".join(bol["arastirma"])) if bol.get("arastirma") else [], ham, sayac), "ad")
    sertifika = sertifika_kural(sertifika_bloklari(bol["sertifikalar"])) if bol.get("sertifikalar") else []

    # GitHub repolarıyla eşle (repo adı proje adına benziyorsa)
    repolar = []
    g = Path(klasor) / "okunan" / "github.json"
    if g.exists():
        repolar = [r["ad"] for r in json.loads(g.read_text(encoding="utf-8"))["github"]["repolar"]]

    def repo_bul(ad):
        a = re.sub(r"[^a-z0-9]", "", normal_bosluk(ad).replace("ı", "i"))
        for r in repolar:
            b = re.sub(r"[^a-z0-9]", "", r.lower())
            if a and b and (a in b or b in a):
                return r
        return None

    proje_kayit = []
    for i, p in enumerate(projeler + arastirma, 1):
        proje_kayit.append({"id": f"p{i}", "ad": p.get("ad", ""), "tur": "arastirma" if p in arastirma else "kisisel",
                            "yil": yil(p.get("yil")), "ders_kodu": None, "aciklama": p.get("aciklama", ""),
                            "teknolojiler": p.get("teknolojiler", []), "rol": p.get("rol") or None,
                            "github_ref": repo_bul(p.get("ad", ""))})
    beceriler = beceri_listesi(bol.get("beceriler", []))
    return {
        "cv": {"baslik": None,          # başlık satırı adla karışabildiği için okunmaz (gizlilik)
               "beyan_edilen_beceriler": beceriler,
               "deneyim": [{"rol": d.get("rol", ""), "tur": d.get("tur") or "diger", "kurum_turu": d.get("kurum_turu", ""),
                            "baslangic": d.get("baslangic") or None, "bitis": d.get("bitis") or None,
                            "aciklama": d.get("aciklama", ""), "teknolojiler": d.get("teknolojiler", [])} for d in deneyim]},
        "projeler": proje_kayit,
        "sertifikalar": [{"id": f"s{i}", "ad": s.get("ad", ""), "veren": s.get("veren") or None,
                          "tarih": s.get("tarih") or None, "dogrulanabilir": None} for i, s in enumerate(sertifika, 1)],
        "okuma_notlari": {"bolumler": {k: len(v) for k, v in bol.items()}, "llm_cagri": llm.cagri, **sayac},
    }


def ozet_cv(c):
    cv = c["cv"]
    return (f"  bölümler (satır sayısı) {c['okuma_notlari']['bolumler']}\n"
            f"  beceri beyanı {len(cv['beyan_edilen_beceriler'])} | deneyim {len(cv['deneyim'])} "
            f"(tür {dict(Counter(d['tur'] for d in cv['deneyim']))}) | proje {len(c['projeler'])} "
            f"(GitHub'a bağlanan {sum(1 for p in c['projeler'] if p['github_ref'])}) | sertifika {len(c['sertifikalar'])}\n"
            f"  açıklaması boş kalan: deneyim {sum(1 for d in cv['deneyim'] if not d['aciklama'])}, proje {sum(1 for p in c['projeler'] if not p['aciklama'])} | "
            f"qwen3 çağrısı {c['okuma_notlari']['llm_cagri']} | açıklama kilidi devreye girdi {c['okuma_notlari'].get('kilit_aciklama', 0)}")


# ------------------------------------------------------------------ 9.0.4 staj defteri
# Defter = gün gün dosyalar (Gün_1.docx ... / GÜN1.pdf ...). Her gün yerel qwen3'e ayrı okutulur:
#   "öğrenci ne YAPTI" (uyguladi) ile "ne İZLEDİ / ne ANLATILDI" (gozlemledi/egitim) ayrılır; kanıt olarak sadece "uyguladi" sayılır.
# Kilit: her ifade o günün metninde AYNEN geçmeli; teknoloji adı metinde geçmeli. Başlık/imza/kaşe satırları atılır.
GUN_DOSYA = re.compile(r"g[üu]n[_\s-]*(\d+)", re.I)
SAYFA_GURULTU = re.compile(r"^(T\.C\.|Tarih\b|AFYON KOCATEPE|MÜHENDİSLİK FAKÜLTESİ|BİLGİSAYAR MÜHENDİSLİĞİ|Sayfa No|STAJ RAPORU|"
                           r"STAJ SORUMLUSU|Onay|\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4}$)", re.I)
STAJ_SEMA = {"type": "object", "properties": {
    "kurum_turu": {"type": "string"},
    "yapilanlar": {"type": "array", "items": {"type": "object", "properties": {
        "ifade": {"type": "string"}, "katilim": {"type": "string", "enum": ["uyguladi", "gozlemledi", "egitim"]}},
        "required": ["ifade", "katilim"]}},
    "teknolojiler": {"type": "array", "items": {"type": "string"}}},
    "required": ["kurum_turu", "yapilanlar", "teknolojiler"]}


# Öğrenme/tanıtım cümleleri: qwen3 bazen bunları "uyguladı" sayıyor. Süzgeç okuma sonrası çalışır (ek LLM çağrısı yok).
# Yapanın açıkça başkası olduğu edilgen cümleler ("ekip tarafından geliştirildi")
BASKASI = re.compile(r"(?i)\b(ekip|ekibi|ekibin|mentör\w*|yetkili\w*|çalışan\w*|sorumlu\w*|müdür\w*|uzman\w*|şirket\w*|personel\w*)\s+(\w+\s+)?tarafından")
OGRENME = re.compile(r"(?i)ne olduğu|ne işe yara|hakkında bilgi|bilgi ver|bilgi edin|öğren|anlatıl|gösteril|tanıtıl|"
                     r"sunum|eğitim al|izlen(di|ildi)|gözlemlen|incelemesi yapıldı|araştırma yapıldı|tanıştı")


def staj_istemi(metin):
    return ("Aşağıda bir bilgisayar mühendisliği öğrencisinin staj defterinden BİR GÜN var. Görevin:\n"
            "1. 'yapilanlar': o gün yapılan her işi metinden AYNEN kopyalanmış kısa bir ifadeyle yaz (en fazla 15 kelime). "
            "Her birine 'katilim' ver. ÖNEMLİ: defteri öğrencinin kendisi yazdı. Staj defterleri çoğu zaman EDİLGEN yazılır "
            "('kurulmuştur', 'yapılandırıldı', 'düzeltilmiştir'); edilgen yazılmış olması işi başkasının yaptığını GÖSTERMEZ. "
            "Fiilin ÇATISINA değil ANLAMINA bak: "
            "(a) bir şey kurma, yazma, geliştirme, yapılandırma, düzeltme, test etme, çözme, analiz etme -> 'uyguladi' "
            "(ister 'kurdum' ister 'kurulmuştur' yazsın); "
            "(b) gösterilme, anlatılma, tanıtılma, bilgi verilme, sunulma, izleme, gezme -> 'gozlemledi'; "
            "(c) eğitim, kurs, sunum, toplantıda öğrenme -> 'egitim'; "
            "(d) işi yapanın başkası olduğu açıkça yazıyorsa ('ekip tarafından geliştirildi', 'mentörüm kurdu') -> 'gozlemledi'.\n"
            "2. 'teknolojiler': metinde ADIYLA geçen yazılım, dil, araç, platform, protokol adları (ör. Python, SQL Server, Docker, Active Directory). Metinde yoksa yazma.\n"
            "3. 'kurum_turu': kurumun genel türü (ör. 'yazılım firması', 'banka teknoloji şirketi', 'kamu kurumu'); kurum ADINI yazma. Anlaşılmıyorsa boş bırak.\n"
            "Metinde olmayan hiçbir şeyi uydurma.\n\nGÜN METNİ:\n" + metin)


# ---- Hızlı yöntem (2026-12-13): kural günü cümlelere böler ve numaralar; qwen3 sadece her cümleye TEK HARF etiket yazar.
# Eski yöntemde qwen3 cümleleri kopyalıyordu: çıktı uzun (yavaş) ve kopyalarken cümleyi değiştirdiği için kilit çok ifade atıyordu.
ETIKET_HARF = {"u": "uyguladi", "g": "gozlemledi", "e": "egitim", "d": "diger"}
CUMLE_SINIR = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ0-9\"'(])|\s+[•▪●]\s*|\s+-\s+(?=[A-ZÇĞİÖŞÜ])")


def cumlelere_bol(metin, en_az_kelime=4, en_cok=60):
    parca = [c.strip(" .;-•") for c in CUMLE_SINIR.split(re.sub(r"\s+", " ", metin))]
    return [c for c in parca if len(c.split()) >= en_az_kelime][:en_cok]


def etiket_istemi(cumleler, kurum_sor):
    liste = "\n".join(f"[{i}] {c}" for i, c in enumerate(cumleler, 1))
    return ("Aşağıda bir bilgisayar mühendisliği öğrencisinin staj defterinden bir günün NUMARALI cümleleri var. "
            "Her cümleye TEK HARF etiket ver; 'etiketler' içinde cümle NUMARASINI anahtar olarak kullan, ör. {\"1\": \"u\", \"2\": \"g\"} "
            f"(toplam {len(cumleler)} cümle).\n"
            "u = öğrenci bir işi KENDİSİ yaptı (kurma, yazma, geliştirme, yapılandırma, düzeltme, test, çözme, analiz). "
            "DİKKAT: defterler çoğu zaman EDİLGEN yazılır ('kurulmuştur', 'yapılandırıldı'); edilgen olması işi başkasının yaptığını "
            "GÖSTERMEZ, fiilin ANLAMINA bak.\n"
            "g = sadece izledi / gösterildi / anlatıldı / tanıtıldı / gezdi; ya da işi yapanın başkası olduğu açıkça yazıyor "
            "('ekip tarafından geliştirildi').\n"
            "e = eğitim, kurs, sunum, toplantıda öğrenme.\n"
            "d = iş anlatmayan cümle (genel bilgi, şirket tanıtımı, duygu, plan).\n"
            "ÖRNEKLER (kurgusal):\n"
            "'Sunucu kurulumu gerçekleştirilmiştir.' -> u\n"
            "'Postman ile API testleri yapılmıştır.' -> u\n"
            "'Veritabanındaki hatalı kayıtlar düzeltildi.' -> u\n"
            "'Yeni rapor ekranı tasarlanıp kodlanmıştır.' -> u\n"
            "'Login servisini yazdım.' -> u\n"
            "'Şirketin departmanları gezilmiştir.' -> g\n"
            "'Projenin mimarisi hakkında bilgi verilmiştir.' -> g\n"
            "'Ekip tarafından geliştirilen modül gösterildi.' -> g\n"
            "'Git eğitimine katılınmıştır.' -> e\n"
            "'Şirket 2010 yılında kurulmuştur.' -> d\n"
            + ("Ayrıca 'kurum_turu': kurumun genel türü (ör. 'yazılım firması', 'kamu kurumu'); ADINI yazma, anlaşılmıyorsa boş bırak.\n" if kurum_sor else "")
            + "\nCÜMLELER:\n" + liste)


def etiket_semasi(n, kurum_sor):
    # Her etiket kendi cümle numarasına bağlı: {"1": "u", "2": "g", ...} (numarasız listede küçük model sırayı kaydırıyordu)
    p = {"etiketler": {"type": "object", "properties": {str(i): {"type": "string", "enum": list(ETIKET_HARF)} for i in range(1, n + 1)},
                       "required": [str(i) for i in range(1, n + 1)]}}
    if kurum_sor:
        p["kurum_turu"] = {"type": "string"}
    return {"type": "object", "properties": p, "required": list(p)}


def gun_etiketle(llm, metin, kurum_sor, sayac):
    """-> ({'uyguladi': [...], 'gozlemledi': [...], 'egitim': [...]}, kurum_turu). Cümleler her zaman metindeki hâliyle."""
    cumleler = cumlelere_bol(metin)
    yap = {"uyguladi": [], "gozlemledi": [], "egitim": []}
    if not cumleler:
        return yap, ""
    yanit = llm.sor(etiket_istemi(cumleler, kurum_sor), etiket_semasi(len(cumleler), kurum_sor),
                    num_predict=8 * len(cumleler) + 60)
    ham = yanit.get("etiketler", {})
    etiket = [ham.get(str(i), "d") for i in range(1, len(cumleler) + 1)] if isinstance(ham, dict) else list(ham)
    if len(etiket) != len(cumleler):
        sayac["etiket_sayisi_uyumsuz"] += 1
        etiket = (etiket + ["d"] * len(cumleler))[:len(cumleler)]
    for c, h in zip(cumleler, etiket):
        kat = ETIKET_HARF.get(h, "diger")
        if kat == "uyguladi" and OGRENME.search(c):
            kat, _ = "egitim", sayac.update(["ogrenme_suzgeci"])
        elif kat == "uyguladi" and BASKASI.search(c):
            kat, _ = "gozlemledi", sayac.update(["baskasi_suzgeci"])
        if kat in yap:
            yap[kat].append(c[:300])
        sayac[kat] += 1
    return yap, yanit.get("kurum_turu", "")


def gun_oku_kopyala(llm, metin, sayac):
    """Eski (doğru ama yavaş) yöntem: qwen3 yapılan işleri metinden kopyalayıp etiketler; kilit %80 kelime eşleşmesi."""
    yanit = llm.sor(staj_istemi(metin), STAJ_SEMA, num_predict=1200)
    h = normal_bosluk(metin)
    yap = {"uyguladi": [], "gozlemledi": [], "egitim": []}
    for y in yanit.get("yapilanlar", []):
        ifade = (y.get("ifade") or "").strip().rstrip(".")
        if not ifade:
            continue
        if normal_bosluk(ifade) not in h:
            kel = [w for w in re.findall(r"\w+", normal_bosluk(ifade)) if len(w) > 2]
            gun_kel = set(re.findall(r"\w+", h))
            if not kel or sum(w in gun_kel for w in kel) / len(kel) < 0.8:
                sayac["kilit_ifade"] += 1
                continue
            sayac["yakin_alinti"] += 1
        kat = y.get("katilim")
        if kat == "uyguladi" and OGRENME.search(ifade):
            kat = "egitim"
            sayac["ogrenme_suzgeci"] += 1
        elif kat == "uyguladi" and BASKASI.search(ifade):
            kat = "gozlemledi"
            sayac["baskasi_suzgeci"] += 1
        yap.setdefault(kat, []).append(ifade)
    tek = [x for x in yanit.get("teknolojiler", []) if normal_bosluk(x) and normal_bosluk(x) in h]
    sayac["kilit_teknoloji"] += len(yanit.get("teknolojiler", [])) - len(tek)
    return yap, yanit.get("kurum_turu", ""), tek


# Defter okuma yöntemi. "kopyala": eski, doğru (~14 dk / 60 gün). "harf": hızlı (~4 dk) ama 2026-12-13 testinde edilgen
# defterde "yaptı"ları "izledi" saydı (218 -> 58-77) -> KULLANILMIYOR. Kalıcı çözüm: eğitilmiş cümle sınıflandırıcı (FAZLAR 9.0.10).
DEFTER_YONTEMI = "harf"


SON_NUMARA = re.compile(r"(\d+)\D*$")


def gun_no(f):
    """Gün numarası: adda 'Gün 5' varsa o; yoksa adın sonundaki numara ('Staj_Defteri 5.docx')."""
    m = GUN_DOSYA.search(f.stem) or SON_NUMARA.search(f.stem)
    return int(m.group(1)) if m else None


def defter_klasorleri(klasor):
    out = []
    for alt in sorted(p for p in Path(klasor).iterdir() if p.is_dir() and p.name != "okunan"):
        belgeler = [f for f in alt.iterdir() if f.suffix.lower() in (".docx", ".pdf") and not f.name.startswith("~$")]
        gunler = [f for f in belgeler if GUN_DOSYA.search(f.stem)]
        if not gunler and len(belgeler) >= 5:          # "Gün" kelimesi yok ama numaralı dosyalar: numara = gün sırası
            gunler = [f for f in belgeler if SON_NUMARA.search(f.stem)]
        if gunler:
            out.append((alt, sorted(gunler, key=gun_no)))
    return out


def gun_metni(yol):
    satirlar = [s.strip() for s in belge_satirlari(yol) if s.strip()]
    govde = [s for s in satirlar if not SAYFA_GURULTU.match(s)]
    tarih_satiri = next((s for s in satirlar if re.match(r"(?i)^tarih\b", s)), " ".join(satirlar))
    tam = re.search(r"(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(20\d\d)", tarih_satiri)
    tarih = f"{tam.group(3)}-{int(tam.group(2)):02d}-{int(tam.group(1)):02d}" if tam else None
    return " ".join(govde), tarih


def dosya_tarihi(yol):
    """Belgede tarih yoksa Word dosyasının oluşturulma tarihi (TAHMİN)."""
    if Path(yol).suffix.lower() == ".docx":
        import docx
        c = docx.Document(str(yol)).core_properties.created
        return c.date().isoformat() if c else None
    return None


def cv_stajlari(klasor, defterden):
    """CV'deki staj girdileri. Defterden okunan bir stajla aynı aya düşüyorsa (aynı staj) eklenmez.
    Defter yoksa staj bilgisi tek kaynak olarak CV'den gelir (kanıt gücü defterden düşük: gün sayısı ve günlük ayrıntı yok)."""
    yol = Path(klasor) / "okunan" / "cv.json"
    if not yol.exists():
        return []
    out = []
    for d in json.loads(yol.read_text(encoding="utf-8"))["cv"]["deneyim"]:
        if d.get("tur") != "staj":
            continue
        bas = d.get("baslangic") or ""
        ayni = any(s["baslangic"] and bas and (s["baslangic"][:7] == bas[:7] or
                   (len(bas) == 7 and s["baslangic"][:7] <= bas <= (s["bitis"] or s["baslangic"])[:7]) or
                   (len(bas) == 4 and s["baslangic"][:4] == bas)) for s in defterden)   # CV'de sadece yıl: aynı yıldaki defter
        if ayni:
            continue
        cumleler = [c.strip(" -•.") for c in re.split(r"(?<=[.!?])\s+|\s-\s|•", d.get("aciklama") or "") if len(c.strip()) > 10]
        out.append({
            "ders_kodu": None, "yil": int(bas[:4]) if bas[:4].isdigit() else None,
            "baslangic": bas or None, "bitis": d.get("bitis"), "tarih_tahmini": len(bas) < 7,
            "kurum_turu": d.get("kurum_turu", ""), "gun": None, "rol": d.get("rol", ""),
            "gorevler": cumleler, "teknolojiler": d.get("teknolojiler", []), "teknoloji_gun_sayisi": {},
            "gozlem_ve_egitim": [], "kaynak": "cv", "gunluk": [],
        })
    return out


KAPAK = re.compile(r"T\.C\.|AFYON KOCATEPE|Doküman No|STAJ (I|II)?\s*RAPORU|İŞYERİ FAALİYET|PERSONEL TANITIMI", re.I)


SIRA_SOZ = r"ilk|birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|dokuzuncu|onuncu|yirminci|otuzuncu|son|" \
           r"(?:on|yirmi)\s+(?:birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|dokuzuncu)"
GUN_BASI = re.compile(rf"^(?:staj[ıi]m[ıi]n\s+)?({SIRA_SOZ})\s+gün", re.I)


def sirali_gunlere_bol(paragraflar):
    """Paragrafları "X. gün" sıra sözcükleriyle günlere böler. Aynı sıra sözcüğüyle art arda başlayan paragraflar aynı gündür."""
    gunler, son = [], None
    for s in paragraflar:
        m = GUN_BASI.match(s[:60])
        if m:
            soz = re.sub(r"\s+", " ", m.group(1).lower())
            if soz != son:
                gunler.append([])
                son = soz
        if gunler:
            gunler[-1].append(s)
    return gunler


def tek_dosya_defterler(klasor):
    """Tek Word dosyası hâlindeki defter: her gün ayrı bir Word bölümü (sayfa). Kapak/form bölümleri atılır.
    Günlerde tarih yoksa belgedeki ilk tarih başlangıç kabul edilir, günler iş günü olarak sıralanır (TAHMİN)."""
    from datetime import timedelta
    import docx
    from docx.oxml.ns import qn
    out = []
    for f in sorted(Path(klasor).glob("*.docx")):
        if not re.search(r"(?i)staj", f.stem) or re.search(r"(?i)cv|özgeçmiş", f.stem):
            continue
        d = docx.Document(str(f))
        bolumler, tum = [[]], []
        for el in d.element.body.iterchildren():
            if el.tag == qn("w:p"):
                s = "".join(x.text or "" for x in el.iter(qn("w:t"))).strip()
                if s:
                    bolumler[-1].append(s)
                ppr = el.find(qn("w:pPr"))
                if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
                    bolumler.append([])
            elif el.tag == qn("w:tbl"):
                tum += ["".join(x.text or "" for x in el.iter(qn("w:t")))]
        gunler = [b for b in bolumler if b and not any(KAPAK.search(s) for s in b[:3])]
        if len(gunler) < 5:
            # Biçim 3: bölüm/sayfa ayrımı yok, günler "Stajımın üçüncü gününde..." cümleleriyle başlıyor
            gunler = sirali_gunlere_bol([s for b in bolumler for s in b])
        if len(gunler) < 5:
            continue
        tarih = re.search(r"(\d{1,2})\s*/+\s*(\d{1,2})\s*/+\s*(20\d\d)", " ".join(tum + [s for b in bolumler for s in b]))
        bas = date(int(tarih.group(3)), int(tarih.group(2)), int(tarih.group(1))) if tarih else None
        if bas is None and d.core_properties.modified:
            # Belgede tarih yok. "Oluşturulma" tarihi eski bir şablondan gelebiliyor (ör. 2021); defter genelde staj biterken
            # son kez düzenlenir -> son değiştirme tarihi = son gün, günler iş günü olarak geriye sayılır (TAHMİN)
            bas = d.core_properties.modified.date()
            for _ in range(len(gunler) - 1):
                bas -= timedelta(days=1)
                while bas.weekday() >= 5:
                    bas -= timedelta(days=1)
        gunluk, g = [], bas
        for i, b in enumerate(gunler, 1):
            gunluk.append((i, " ".join(b), g.isoformat() if g else None))
            if g:
                g += timedelta(days=1)
                while g.weekday() >= 5:
                    g += timedelta(days=1)
        out.append((f.name, gunluk, True))
    return out


def defterler(klasor):
    """(ad, [(gün no, metin, tarih)], tarih_tahmini) — gün gün dosyalar ya da tek dosya."""
    out = []
    for alt, gunler in defter_klasorleri(klasor):
        liste, tahmini = [], False
        for f in gunler:
            metin, tarih = gun_metni(f)
            if not tarih:
                tarih, tahmini = dosya_tarihi(f), True
            liste.append((gun_no(f), metin, tarih))
        out.append((alt.name, liste, tahmini))
    return out + tek_dosya_defterler(klasor)


def staj_oku(klasor, defter_listesi=None, cv_ekle=True):
    llm = YerelLLM(Path(klasor) / "okunan" / "llm_onbellek.json")
    from kariyer.cikarici import Sozluk
    sozluk = Sozluk()
    sayac = Counter()
    stajlar = []
    for _, gunler, tarih_tahmini in (defter_listesi if defter_listesi is not None else defterler(klasor)):
        gunluk = []
        for i, (gun_no, metin, tarih) in enumerate(gunler):
            print(f"ILERLEME staj {len(stajlar) + 1} gün {i + 1}/{len(gunler)}", flush=True)
            if DEFTER_YONTEMI == "harf":
                yap, kurum = gun_etiketle(llm, metin, i < 3, sayac)      # kurum türü sadece ilk günlerde sorulur
                tek = list(dict.fromkeys(sozluk.tara(metin).values()))   # teknoloji adları: kural (sözlük)
            else:
                yap, kurum, tek = gun_oku_kopyala(llm, metin, sayac)
            gunluk.append({"gun": gun_no, "tarih": tarih,
                           "uyguladi": yap["uyguladi"], "gozlemledi": yap["gozlemledi"], "egitim": yap["egitim"],
                           "teknolojiler": tek, "kurum_turu": kurum})
        tarihler = sorted(g["tarih"] for g in gunluk if g["tarih"])
        tek_sayac = Counter(x for g in gunluk for x in dict.fromkeys(g["teknolojiler"]))
        kurum = Counter(g["kurum_turu"] for g in gunluk if g["kurum_turu"]).most_common(1)
        stajlar.append({
            "ders_kodu": None, "yil": int(tarihler[0][:4]) if tarihler else None,
            "baslangic": tarihler[0] if tarihler else None, "bitis": tarihler[-1] if tarihler else None,
            "tarih_tahmini": tarih_tahmini,
            "kurum_turu": kurum[0][0] if kurum else "", "gun": len(gunluk),
            "gorevler": list(dict.fromkeys(x for g in gunluk for x in g["uyguladi"])),
            "teknolojiler": [x for x, _ in tek_sayac.most_common()],
            "teknoloji_gun_sayisi": dict(tek_sayac),
            "gozlem_ve_egitim": list(dict.fromkeys(x for g in gunluk for x in g["gozlemledi"] + g["egitim"])),
            "kaynak": "staj_defteri", "gunluk": gunluk,
        })
    if cv_ekle:
        stajlar += cv_stajlari(klasor, stajlar)
    for i, s in enumerate(sorted(stajlar, key=lambda s: s["baslangic"] or "9999")):
        s["ders_kodu"] = "200" if i == 0 else "300"       # ilk staj = Staj I (200), ikinci = Staj II (300)
    return {"staj": sorted(stajlar, key=lambda s: s["ders_kodu"]), "okuma_notlari": {"llm_cagri": llm.cagri, **sayac}}


def ozet_staj(s):
    satir = []
    for x in s["staj"]:
        if x["kaynak"] == "cv":
            satir.append(f"  staj {x['ders_kodu']}: KAYNAK CV (defter yok) | {x['baslangic']} → {x['bitis']} | kurum türü '{x['kurum_turu']}' | "
                         f"görev cümlesi {len(x['gorevler'])} | teknoloji {len(x['teknolojiler'])}")
            continue
        k = Counter()
        for g in x["gunluk"]:
            k.update({a: len(g[a]) for a in ("uyguladi", "gozlemledi", "egitim")})
        satir.append(f"  staj {x['ders_kodu']}: {x['gun']} gün | {x['baslangic']} → {x['bitis']}{' (tarih TAHMİN)' if x['tarih_tahmini'] else ''} | "
                     f"kurum türü '{x['kurum_turu']}'\n    ifade: uyguladı {k['uyguladi']}, gözlemledi {k['gozlemledi']}, eğitim {k['egitim']} | "
                     f"farklı görev {len(x['gorevler'])} | teknoloji {len(x['teknolojiler'])}")
    return "\n".join(satir) + f"\n  qwen3 çağrısı {s['okuma_notlari']['llm_cagri']} | kilit: ifade {s['okuma_notlari'].get('kilit_ifade', 0)}, teknoloji {s['okuma_notlari'].get('kilit_teknoloji', 0)}"


def staj_kontrol_yaz(klasor, s):
    out = ["STAJ DEFTERİ OKUYUCU ÇIKTISI: KONTROL İÇİN (sadece bu bilgisayarda; git dışı)", "=" * 70,
           "Her gün için: öğrencinin KENDİ yaptıkları (kanıt sayılır) ve izledikleri/eğitim aldıkları (kanıt sayılmaz).", ""]
    for x in s["staj"]:
        if x["kaynak"] == "cv":
            out += [f"STAJ {x['ders_kodu']}  |  KAYNAK: CV (staj defteri yok)  |  {x['rol']}  |  {x['baslangic']} → {x['bitis']}  |  {x['kurum_turu']}",
                    f"Teknolojiler: {', '.join(x['teknolojiler']) or '-'}"] + [f"    [GÖREV]   {g}" for g in x["gorevler"]] + [""]
            continue
        out += [f"STAJ {x['ders_kodu']}  |  {x['gun']} gün  |  {x['baslangic']} → {x['bitis']}{'  (tarih TAHMİN: dosya tarihi)' if x['tarih_tahmini'] else ''}  |  {x['kurum_turu']}",
                f"Teknolojiler (kaç günde geçtiği): {', '.join(f'{k} ({v})' for k, v in x['teknoloji_gun_sayisi'].items()) or '-'}", ""]
        for g in x["gunluk"]:
            out.append(f"  Gün {g['gun']} ({g['tarih']}):")
            out += [f"    [YAPTI]   {i}" for i in g["uyguladi"]] + [f"    [İZLEDİ]  {i}" for i in g["gozlemledi"]] + [f"    [EĞİTİM]  {i}" for i in g["egitim"]]
        out.append("")
    (Path(klasor) / "okunan" / "staj_kontrol.txt").write_text("\n".join(out), encoding="utf-8-sig")


# ------------------------------------------------------------------ 9.0.5 birleştirme
GERCEK_DIZIN = Path(__file__).resolve().parents[1] / "veri" / "ogrenci" / "gercek"
GERCEK_DOSYA = GERCEK_DIZIN / "gercek_ogrenciler.json"


def birlestir():
    """okunan/*.json -> öğrenci şeması ogrenci-0.2 (gerçek öğrencide gizli değişken, arketip, altın kanıt YOK)."""
    GERCEK_DIZIN.mkdir(parents=True, exist_ok=True)
    ogrenciler = []
    for k in sorted(p for p in GERCEK_DIZIN.iterdir() if p.is_dir() and (p / "okunan").exists()):
        def al(ad):
            y = k / "okunan" / f"{ad}.json"
            return json.loads(y.read_text(encoding="utf-8")) if y.exists() else None
        t, g, c, s = al("transkript"), al("github"), al("cv"), al("staj")
        if not t:
            print(f"{k.name}: transkript okunmamış, atlandı")
            continue
        cv = dict(c["cv"]) if c else {"baslik": None, "beyan_edilen_beceriler": [], "deneyim": []}
        # CV'deki staj girdileri staj listesine taşındı (staj.json); deneyimde kalırsa "iş deneyimi" (en ağır kaynak) sayılırdı
        cv["deneyim"] = [d for d in cv.get("deneyim", []) if d.get("tur") != "staj"]
        # Gönüllü/takım/kulüp görevleri (ör. yarışma takımında birim liderliği) iş deneyimi değil takım projesidir:
        # iş deneyimi modelde en ağır kaynak olduğu için buraya taşınır (kaynak türü "proje")
        projeler = list(c["projeler"]) if c else []
        for d in [d for d in cv["deneyim"] if d.get("tur") == "gonullu"]:
            projeler.append({"id": f"p{len(projeler) + 1}", "ad": d.get("rol", ""), "tur": "takim", "yil": yil(d.get("bitis") or d.get("baslangic")),
                             "ders_kodu": None, "aciklama": d.get("aciklama", ""), "teknolojiler": d.get("teknolojiler", []),
                             "rol": d.get("rol") or None, "github_ref": None})
        cv["deneyim"] = [d for d in cv["deneyim"] if d.get("tur") != "gonullu"]
        ogrenciler.append({
            "ogrenci_id": f"gercek_{k.name.split('_')[-1].zfill(2)}", "tur": "gercek", "kurgusal": False,
            "klasor": k.name, "giris_yili": t["giris_yili"], "sinif": t["sinif"], "tamamlanan_yariyil": t["tamamlanan_yariyil"],
            "gno_belge": t["gno_belge"], "staj_gun_belge": t.get("staj_gun_belge"), "hedef_roller": [],
            "belgeler": {"transkript": [{a: v for a, v in d.items()} for d in t["transkript"]],
                         "github": g["github"] if g else {"durum": "yok", "repolar": []},
                         "projeler": projeler, "staj": s["staj"] if s else [],
                         "cv": cv, "sertifikalar": c["sertifikalar"] if c else [], "hoca_yorumlari": []},
            "altin_kanitlar": [],
            "uzman_etiketi": {"durum": "kullanici_bekliyor", "etiketleyen": None, "tarih": None,
                              "rol_hazirligi": {"ai": None, "backend": None, "it_destek": None}, "gerekce": None},
        })
    GERCEK_DOSYA.write_text(json.dumps({"sema_versiyonu": "ogrenci-0.2", "tur": "gercek",
                                        "aciklama": "GERÇEK öğrenci belgelerinden okunmuş (KVKK: yerel, git dışı).",
                                        "ogrenciler": ogrenciler}, ensure_ascii=False, indent=1), encoding="utf-8")
    return ogrenciler


def cv_kontrol_yaz(klasor, c):
    """Kullanıcının gözle kontrol etmesi için okunur dosya (git dışı klasörde kalır)."""
    s = ["CV OKUYUCU ÇIKTISI: KONTROL İÇİN (sadece bu bilgisayarda; git dışı)", "=" * 70, "",
         "Yanlış/eksik okunanları işaretle. 'açıklama' CV'den AYNEN alınmış olmalı.", "",
         f"BEYAN EDİLEN BECERİLER ({len(c['cv']['beyan_edilen_beceriler'])}):", "  " + ", ".join(c["cv"]["beyan_edilen_beceriler"]), "", "DENEYİM:"]
    for d in c["cv"]["deneyim"]:
        s += [f"  - rol: {d['rol']} | tür: {d['tur']} | kurum türü: {d['kurum_turu']} | {d['baslangic']} → {d['bitis']}",
              f"    teknolojiler: {', '.join(d['teknolojiler']) or '-'}", f"    açıklama: {d['aciklama'] or '(BOŞ)'}"]
    s += ["", "PROJELER:"]
    for p in c["projeler"]:
        s += [f"  - [{p['id']}] {p['ad']} | tür: {p['tur']} | yıl: {p['yil']} | rol: {p['rol']} | GitHub: {p['github_ref'] or '-'}",
              f"    teknolojiler: {', '.join(p['teknolojiler']) or '-'}", f"    açıklama: {p['aciklama'] or '(BOŞ)'}"]
    s += ["", "SERTİFİKALAR:"] + [f"  - {x['ad']} | veren: {x['veren']} | tarih: {x['tarih']}" for x in c["sertifikalar"]]
    (Path(klasor) / "okunan" / "cv_kontrol.txt").write_text("\n".join(s), encoding="utf-8-sig")


def main(argv):
    if len(argv) == 2 and argv[1] == "birlestir":
        o = birlestir()
        print(f"{len(o)} öğrenci -> {GERCEK_DOSYA.name}")
        for x in o:
            b = x["belgeler"]
            print(f"  {x['ogrenci_id']}: ders {len(b['transkript'])}, repo {len(b['github']['repolar'])}, proje {len(b['projeler'])}, "
                  f"staj {len(b['staj'])}, sertifika {len(b['sertifikalar'])}, CV beyanı {len(b['cv']['beyan_edilen_beceriler'])}, "
                  f"iş deneyimi {len(b['cv']['deneyim'])}")
        return 0
    if len(argv) < 3:
        print(__doc__)
        return 1
    komut, klasor = argv[1], argv[2]
    if komut == "transkript":
        yol = transkript_bul(klasor)
        if not yol:
            print("transkript PDF'i bulunamadı")
            return 1
        t = transkript_oku(yol)
        print(f"{Path(klasor).name}: {kaydet(klasor, 'transkript', t).relative_to(Path(klasor).parent)}")
        print(ozet_transkript(t))
        return 0
    if komut == "github":
        g = github_oku(klasor)
        print(f"{Path(klasor).name}: {kaydet(klasor, 'github', g).relative_to(Path(klasor).parent)}")
        print(ozet_github(g))
        return 0
    if komut == "cv":
        c = cv_oku(klasor)
        print(f"{Path(klasor).name}: {kaydet(klasor, 'cv', c).relative_to(Path(klasor).parent)}")
        cv_kontrol_yaz(klasor, c)
        print(ozet_cv(c))
        return 0
    if komut == "staj":
        s = staj_oku(klasor)
        if not s["staj"]:
            print(f"{Path(klasor).name}: ne staj defteri ne de CV'de staj var")
            return 0
        print(f"{Path(klasor).name}: {kaydet(klasor, 'staj', s).relative_to(Path(klasor).parent)}")
        staj_kontrol_yaz(klasor, s)
        print(ozet_staj(s))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
