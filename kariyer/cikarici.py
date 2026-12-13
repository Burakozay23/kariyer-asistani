"""Kanıt çıkarıcı (Faz 6): öğrenci belgelerinden kanıt nesnelerini otomatik çıkarır. Altın kanıtlara ve gizli alanlara BAKMAZ.

Tasarım (kullanıcı onayı 2026-12-10): modeli sadece gerçekten gerektiği yerde kullan.
  Kural   : GitHub özellikleri (commit, hafta, test, CI, Dockerfile), sertifikalar, teknoloji listeleri, CV beyanları.
            Teknoloji adı -> beceri eşlemesi veri/teknoloji_sozlugu.json üzerinden.
  Yerel LLM: sadece serbest metin (staj görevleri, proje açıklaması/rolü, hoca yorumu, iş deneyimi açıklaması).
            Üç kilit: (1) beceri adı sadece ilan listesinden, (2) alıntı belgede birebir geçmeli yoksa reddedilir,
            (3) seviye ve güveni model DEĞİL kural verir (belge türüne göre).
  Transkript: çıkarıcı dokunmaz; ders kanıtlarını motor kendisi üretir.

Kullanım (proje kökünden):
  python -m kariyer.cikarici calistir <ogrenci.json> [--model qwen3:8b] [--ilk N] [--llmsiz]
        -> cikti/<dosya>_cikarilan_<model>.json  (altin_kanitlar alanı = çıkarılan kanıtlar; motor doğrudan okuyabilir)
  python -m kariyer.cikarici olc <ogrenci.json> <cikarilan.json>      altın kanıtlarla karşılaştırma
LLM cevapları cikti/cikarici_onbellek.json içinde saklanır; aynı metin aynı modelle tekrar sorulmaz.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from kariyer import CIKTI, ILANLAR, VERI, oku, yaz_json

OLLAMA = "http://localhost:11434/api/generate"
VARSAYILAN_MODEL = "qwen3:8b"
ONBELLEK = CIKTI / "cikarici_onbellek.json"
SOZLUK = VERI / "teknoloji_sozlugu.json"

# Belge türüne göre seviye ve güven (kural; LLM bunlara karar vermez)
LLM_KURAL = {"staj": (2, 0.65), "proje": (2, 0.55), "hoca": (2, 0.6), "deneyim": (3, 0.6),
             "github": (2, 0.6)}   # github: gerçek repoların README metni (Faz 9; sentetikte README metni yok)
README_SINIR = 2500   # karakter; büyük projeler ne yaptığını genelde README'nin başında anlatır
# Gerçek öğrenci (Faz 9.0, kullanıcı kararı 2026-12-11): staj defteri yoksa staj bilgisi sadece CV'den gelir.
# Asıl kanıt defterdir; CV'deki staj beyanı doğrulanmamış sayılır, bu yüzden güveni yarıya iner.
CV_STAJ_GUVEN_CARPANI = 0.5
# Staj derinliği (kullanıcı kararı 2026-12-12): defterde yazan her şey "biliyor" sayılmaz. Bir beceri kaç FARKLI günde
# "kendim yaptım" diye geçiyorsa kanıt o kadar güçlüdür. Tek günlük değinme zayıf kanıttır.
STAJ_DERINLIK = [(6, 3, 0.75), (4, 2, 0.75), (2, 2, 0.6), (1, 2, 0.4)]   # (en az gün, seviye, güven)


# GitHub derinliği (kullanıcı kararı 2026-12-12): bir teknoloji kaç FARKLI repoda kullanılmışsa kanıt o kadar güçlüdür.
# Tek repoda geçen bir kütüphane zayıf kanıttır. Seviye repoların en iyisinden (commit/hafta kuralı), güven repo sayısından.
GITHUB_DERINLIK = [(3, 0.85), (2, 0.7), (1, 0.55)]   # (en az repo, en fazla güven)
BAGIMLILIK_ESIK_COMMIT = 20   # sadece bağımlılık dosyasından gelen beceri: bundan az kendi commit'i olan repoda seviye 1


def github_derinligi(kanitlar):
    grup, diger = defaultdict(list), []
    for k in kanitlar:
        (grup[k["beceri"]] if k["kaynak_turu"] == "github" and k["beceri"] != "git" else diger).append(k)
    for beceri, liste in grup.items():
        repo = len({k["kaynak_ref"] for k in liste})
        tavan = next(g for esik, g in GITHUB_DERINLIK if repo >= esik)
        en = dict(max(liste, key=lambda k: (k["seviye"], k["guven"])))
        en.update(guven=round(min(en["guven"], tavan), 2), repo_sayisi=repo,
                  alinti=en["alinti"] + (f" (+{repo - 1} repoda daha)" if repo > 1 else ""))
        diger.append(en)
    return diger


def staj_derinligi(kanitlar, defter_refleri):
    """Defter stajlarında aynı becerinin gün gün kanıtlarını tek kanıtta birleştirir; seviye/güven gün sayısından."""
    grup, diger = defaultdict(list), []
    for k in kanitlar:
        (grup[(k["kaynak_ref"], k["beceri"])] if k["kaynak_turu"] == "staj" and k["kaynak_ref"] in defter_refleri else diger).append(k)
    for (ref, beceri), liste in grup.items():
        gun = max(len({k["tarih"] for k in liste if "gun_ipucu" not in k}), max((k.get("gun_ipucu", 0) for k in liste), default=0))
        sev, gv = next((s, g) for esik, s, g in STAJ_DERINLIK if gun >= esik)
        k = dict(liste[0])
        k.pop("gun_ipucu", None)
        k.update(seviye=sev, guven=gv, gun_sayisi=gun, tarih=max(x["tarih"] for x in liste),
                 alinti=k["alinti"] + (f" (+{gun - 1} gün daha)" if gun > 1 else ""))
        diger.append(k)
    return diger
BAYRAK_BECERI = {"test": "otomatik_test", "ci": "cicd", "dockerfile": "docker"}
BAYRAK_TAVAN = {"otomatik_test", "cicd", "docker"}   # bu beceriler repodan en fazla seviye 2 alır


# ------------------------------------------------------------------ yardımcılar
def kucuk(s):
    # Teknoloji adları İngilizce: "FastAPI" -> "fastapi" olmalı ("fastapı" değil). Türkçe İ -> i.
    return s.replace("İ", "i").lower()


def normal(s):
    """Alıntı kontrolü için: küçük harf, noktalama ve fazla boşluk temizlenmiş."""
    s = kucuk(s)
    s = re.sub(r"[\"'’`“”.,;:!?()\[\]{}]", " ", s)
    return " ".join(s.split())


class Sozluk:
    def __init__(self):
        veri = oku(SOZLUK)
        self.esle = {kucuk(k): v for k, v in veri["sozluk"].items()}
        self.kalip = {kucuk(k): v for k, v in veri.get("gorev_kaliplari", {}).items()}
        self.paket = {k.lower(): v for k, v in veri.get("kutuphaneler", {}).items()}
        anahtarlar = sorted(self.esle, key=len, reverse=True)          # uzun ifade önce ("spring boot" > "spring")
        self.desen = re.compile("|".join(r"(?<![\w+#.])" + re.escape(k) + r"(?![\w+#])" for k in anahtarlar))
        self.bilinmeyen = Counter()

    def tara(self, metin):
        """Metinde geçen teknolojileri bul -> {beceri: ilk eşleşen ifade}."""
        bulunan = {}
        for m in self.desen.finditer(kucuk(metin)):
            bulunan.setdefault(self.esle[m.group(0)], m.group(0))
        return bulunan

    def kutuphane(self, paketler):
        """Bağımlılık dosyasındaki paket adları -> {beceri: paket}."""
        out = {}
        for p in paketler:
            for b in self.paket.get(p.lower().replace("_", "-"), self.paket.get(p.lower(), [])):
                out.setdefault(b, p)
        return out

    def gorev(self, metin):
        """Serbest metinde görev kalıbı ara (alt dize; Türkçe ekleri tolere eder) -> {beceri: kalıp}."""
        m, bulunan = kucuk(metin), {}
        for kalip, beceriler in self.kalip.items():
            # kelime BAŞINDAN eşleşir (Türkçe ekler serbest): "rag" -> "RAG sistemi" evet, "storage" hayır
            if kalip in m and re.search(r"(?<![\w])" + re.escape(kalip), m):
                for b in beceriler:
                    bulunan.setdefault(b, kalip)
        return bulunan

    def liste(self, ogeler):
        """Teknoloji listesi (ör. ["Java", "Spring Boot"]) -> {beceri: öğe}. Tanınmayanları kaydeder."""
        sonuc = {}
        for oge in ogeler:
            b = self.tara(oge)
            if not b:
                self.bilinmeyen[oge] += 1
            for beceri in b:
                sonuc.setdefault(beceri, oge)
        return sonuc


def K(beceri, seviye, tur, ref, alinti, guven, tarih, yontem):
    return {"beceri": beceri, "seviye": seviye, "kaynak_turu": tur, "kaynak_ref": ref, "alinti": alinti,
            "guven": round(guven, 2), "tarih": str(tarih), "yontem": yontem}


# ------------------------------------------------------------------ KURAL TABANLI KISIM
def github_kanitlari(o, sz):
    kanit = []
    b = o["belgeler"]
    proje_tek = {p["github_ref"]: p.get("teknolojiler", []) for p in b["projeler"] if p.get("github_ref")}
    gercek = []
    for r in b["github"]["repolar"]:
        ad, ref = r["ad"], f"github:{r['ad']}"
        if r.get("kendi_commit_sayisi", 0) == 0:          # fork ya da başkasının kodu: öğrencinin kanıtı değildir
            continue
        aciklama = r.get("aciklama", "")
        tutorial = "video eğitim" in kucuk(aciklama) or "tutorial" in kucuk(aciklama)
        algoritma = "çözüm" in kucuk(aciklama) or "advent of code" in kucuk(aciklama)
        if not tutorial:
            gercek.append(r)
        if algoritma:
            kanit.append(K("veri_yapilari_algoritmalar", 2, "github", ref, aciklama, 0.6, r["son_commit"], "kural"))
            continue
        becer = {}
        becer.update(sz.liste([r.get("ana_dil", "")]))
        for k, v in sz.tara(aciklama).items():
            becer.setdefault(k, v)
        for k, v in sz.liste(proje_tek.get(ad, [])).items():
            becer.setdefault(k, v)
        for k, v in sz.kutuphane(r.get("bagimliliklar", [])).items():    # gerçek repo: requirements.txt, package.json...
            becer.setdefault(k, f"bağımlılık: {v}")
        kendi, hafta = r["kendi_commit_sayisi"], r["aktif_hafta"]
        if tutorial:
            sev, gv = (2, 0.5) if kendi >= 4 and r.get("ai_uretim_izi") != "belirgin" else (1, 0.35)
            alinti = "tutorial takibi"
        elif r.get("ai_uretim_izi") == "belirgin":
            sev, gv, alinti = 1, 0.4, f"{kendi} commit, AI üretim izi belirgin"
        else:
            sev = 3 if kendi >= 60 and hafta >= 10 else 2
            gv = 0.8 if r.get("takim_mi") else (0.85 if r.get("ai_uretim_izi", "yok") == "yok" else 0.75)
            alinti = f"{kendi} kendi commit'i, {hafta} aktif hafta" + (" (takım reposu, kendi payı)" if r.get("takim_mi") else "")
        for beceri, kaynak in becer.items():
            s = min(sev, 2) if beceri in BAYRAK_TAVAN else sev
            yalniz_bagimlilik = str(kaynak).startswith("bağımlılık:")
            if yalniz_bagimlilik and kendi < BAGIMLILIK_ESIK_COMMIT:
                # requirements.txt'ye kütüphane yazmak o alanı bildiğini göstermez: küçük repoda sadece farkındalık (seviye 1)
                s = 1
            kanit.append(K(beceri, s, "github", ref, alinti + (f"; {kaynak}" if yalniz_bagimlilik else ""), gv, r["son_commit"], "kural"))
        if not tutorial:
            for bayrak, beceri in BAYRAK_BECERI.items():
                if r.get(bayrak) and beceri not in becer:
                    gv2 = 0.5 if (r.get("takim_mi") and bayrak == "dockerfile") else 0.7
                    kanit.append(K(beceri, 2, "github", ref, f"repoda {bayrak} var", gv2, r["son_commit"], "kural"))
    if b["github"]["repolar"]:
        en = max(b["github"]["repolar"], key=lambda r: r["kendi_commit_sayisi"])
        toplam = sum(r["kendi_commit_sayisi"] for r in gercek)
        hafta = max((r["aktif_hafta"] for r in gercek), default=0)
        sev = 3 if toplam >= 100 and hafta >= 15 else (2 if toplam >= 20 and hafta >= 4 else 1)
        kanit.append(K("git", sev, "github", f"github:{en['ad']}", f"toplam {toplam} kendi commit'i, en uzun {hafta} hafta",
                       0.85 if sev > 1 else 0.7, en["son_commit"], "kural"))
    return kanit


def sertifika_kanitlari(o, sz):
    kanit = []
    for s in o["belgeler"]["sertifikalar"]:
        ad, ref, t = s["ad"], f"sertifika:{s['id']}", s["tarih"]
        m = re.search(r"(ielts|toefl)\D*(\d+(?:\.\d+)?)", kucuk(ad))
        if "ccna" in kucuk(ad):
            kanit.append(K("ag_temelleri", 3, "sertifika", ref, ad, 0.85, t, "kural"))
        elif m:
            puan = float(m.group(2))
            iyi = puan >= 6.5 if m.group(1) == "ielts" else puan >= 80
            kanit.append(K("ingilizce_teknik_iletisim", 3 if iyi else 2, "sertifika", ref, ad, 0.9, t, "kural"))
        else:
            for beceri in sz.tara(ad):
                kanit.append(K(beceri, 1, "sertifika", ref, ad, 0.3, t, "kural"))
    return kanit


def liste_kanitlari(o, sz):
    """Staj ve proje teknoloji listeleri (GitHub'a bağlı olmayan projeler)."""
    kanit = []
    b = o["belgeler"]
    for s in b["staj"]:
        gun_say = s.get("teknoloji_gun_sayisi", {})          # defter stajı: teknolojinin kaç günde geçtiği
        for beceri, oge in sz.liste(s.get("teknolojiler", [])).items():
            k = K(beceri, 2, "staj", f"staj:{s['ders_kodu']}", oge, 0.7, f"{s['yil']}-08-30", "kural")
            if gun_say:
                k["gun_ipucu"] = gun_say.get(oge, 1)
            kanit.append(k)
    for p in b["projeler"]:
        if p.get("github_ref"):
            continue
        for beceri, oge in sz.liste(p.get("teknolojiler", [])).items():
            kanit.append(K(beceri, 2, "proje", f"proje:{p['id']}", oge, 0.5, f"{p['yil']}-06-01", "kural"))
    return kanit


def cv_kanitlari(o, sz, diger):
    """CV'de yazan ama başka hiçbir belgeyle desteklenmeyen beceri = düşük güvenli beyan."""
    kanit = []
    destekli = {k["beceri"] for k in diger}
    for beyan in o["belgeler"]["cv"].get("beyan_edilen_beceriler", []):
        if "ingilizce" in kucuk(beyan):
            iyi = any(x in kucuk(beyan) for x in ("b2", "c1", "ileri", "advanced"))
            if "ingilizce_teknik_iletisim" not in destekli:
                kanit.append(K("ingilizce_teknik_iletisim", 2 if iyi else 1, "cv_beyani", "cv", beyan, 0.3, "2026-10-01", "kural"))
            continue
        for beceri in sz.liste([beyan]):
            if beceri not in destekli:
                kanit.append(K(beceri, 1, "cv_beyani", "cv", f"CV'de '{beyan}' yazıyor, belgelerde kanıt yok", 0.2, "2026-10-01", "kural"))
                destekli.add(beceri)
    return kanit


def gorev_kanitlari(o, sz):
    """Serbest metinlerdeki kalıp görev ifadeleri (ör. "kullanıcı bilgisayar sorunları") -> kanıt. Seviye/güven belge türünden."""
    kanit = []
    belge_gorulen = set()
    for tur, ref, tarih, metin in serbest_metinler(o):
        sev, gv = LLM_KURAL[tur]
        for beceri, kalip in sz.gorev(metin).items():
            anahtar = (ref, beceri, tarih) if tur == "staj" else (ref, beceri)
            if anahtar in belge_gorulen:
                continue
            belge_gorulen.add(anahtar)
            kanit.append(K(beceri, sev, "deneyim" if tur == "deneyim" else tur, ref, kalip, gv, tarih, "kural_gorev"))
    return kanit


# ------------------------------------------------------------------ YEREL LLM KISMI (sadece serbest metin)
def serbest_metinler(o):
    """(tür, ref, tarih, metin) listesi."""
    b = o["belgeler"]
    out = []
    for s in b["staj"]:
        if s.get("gunluk"):
            # Gerçek staj defteri (Faz 9.0): 30 günün görevleri tek metinde qwen3'ün okuma penceresine sığmıyor -> her gün ayrı okunur
            for g in s["gunluk"]:
                if g.get("uyguladi"):
                    out.append(("staj", f"staj:{s['ders_kodu']}", g.get("tarih") or f"{s['yil']}-08-30", "; ".join(g["uyguladi"])))
        elif s.get("gorevler"):
            out.append(("staj", f"staj:{s['ders_kodu']}", f"{s['yil']}-08-30", "; ".join(s["gorevler"])))
    for r in b["github"]["repolar"]:
        # Gerçek repo: README'yi yerel qwen3 okur (kodun tamamı yerine). Fork ve kendi commit'i olmayan repolar sayılmaz.
        if r.get("readme_metni") and not r.get("fork_mu") and r.get("kendi_commit_sayisi", 0) > 0:
            metin = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>|```.*?```", " ", r["readme_metni"], flags=re.S)   # resim, HTML, kod blokları
            metin = re.sub(r"\s+", " ", metin).strip()[:README_SINIR]
            if len(metin) > 80:
                out.append(("github", f"github:{r['ad']}", r["son_commit"], metin))
    for p in b["projeler"]:
        metin = " ".join(x for x in (p.get("aciklama"), p.get("rol")) if x and x != "tek kişi")
        if metin:
            out.append(("proje", f"proje:{p['id']}", f"{p['yil']}-06-01", metin))
    for h in b["hoca_yorumlari"]:
        out.append(("hoca", f"hoca:{h['ders_kodu']}", "2026-06-20", h["metin"]))
    for d in b["cv"].get("deneyim", []):
        out.append(("deneyim", "cv", "2026-10-01", f"{d.get('rol', '')}. {d.get('aciklama', '')}"))
    return out


SEMA = {"type": "object", "properties": {"kanitlar": {"type": "array", "items": {
    "type": "object", "properties": {"beceri": {"type": "string"}, "alinti": {"type": "string"}},
    "required": ["beceri", "alinti"]}}}, "required": ["kanitlar"]}


def istem(metin, beceriler):
    return ("Bir bilgisayar mühendisliği öğrencisinin belgesinden bir parça aşağıda. Bu parçanın öğrencinin hangi "
            "becerilerini KANITLADIĞINI bul.\nKurallar:\n"
            "1. Sadece BECERİ LİSTESİ'ndeki adları aynen kullan.\n"
            "2. 'alinti' alanına belgeden BİREBİR kopyalanmış kısa bir ifade yaz (2-8 kelime). Kendi cümleni yazma.\n"
            "3. Belgede açıkça olmayan beceriyi ekleme. Emin değilsen ekleme. Hiç yoksa boş liste döndür.\n"
            "4. En fazla 3 beceri seç; sadece metnin DOĞRUDAN gösterdiği becerileri.\n\n"
            f"BECERİ LİSTESİ: {', '.join(beceriler)}\n\nBELGE PARÇASI: {metin}\n\nJSON döndür: {{\"kanitlar\": [{{\"beceri\": ..., \"alinti\": ...}}]}}")


# Beceri eşleştirme yöntemi (2026-12-13): "numara" = kural metni numaralı cümlelere böler, adaylar da numaralıdır;
# qwen3 sadece {"cümle no": [beceri no, ...]} yazar (kısa cevap = hızlı; alıntı kuralın cümlesi olduğu için birebir doğru).
# "kopyala" = eski yöntem (qwen3 beceri adı + alıntıyı kopyalar).
ESLESTIRME_YONTEMI = "numara"    # 2026-12-13: yeniden eğitimle birlikte devreye girdi (sentetik + gerçek aynı yöntemle)
ILERLEME_CB = None               # eğitim hattı için: her serbest metin okununca çağrılır
CUMLE_AYIR = re.compile(r"(?<=[.!?;])\s+|\n+")


def cumleler(metin, en_az_kelime=3, en_cok=40):
    parca = [c.strip(" .;-•") for c in CUMLE_AYIR.split(metin)]
    parca = [c for c in parca if len(c.split()) >= en_az_kelime]
    return (parca or [metin.strip()])[:en_cok]


def istem_numarali(cumle, beceriler):
    c = "\n".join(f"[{i}] {x}" for i, x in enumerate(cumle, 1))
    b = "\n".join(f"{i}. {x}" for i, x in enumerate(beceriler, 1))
    return ("Bir bilgisayar mühendisliği öğrencisinin belgesinden NUMARALI cümleler ve NUMARALI bir beceri listesi aşağıda.\n"
            "Her cümle için, o cümlenin öğrencinin bir beceriyi KULLANDIĞINI/UYGULADIĞINI AÇIKÇA gösterdiği becerilerin "
            "NUMARALARINI yaz. Kurallar:\n"
            "1. Sadece listedeki numaralar. 2. Cümle bir beceriyi açıkça göstermiyorsa boş liste []. Emin değilsen ekleme.\n"
            "3. Bir cümle için en fazla 2 beceri. 4. Sadece adının geçmesi, öğrenilmesi ya da anlatılması kanıt değildir.\n"
            "Cevap biçimi: {\"1\": [3], \"2\": [], ...} (anahtar = cümle numarası).\n\n"
            f"BECERİ LİSTESİ:\n{b}\n\nCÜMLELER:\n{c}")


def sema_numarali(n, m):
    oge = {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": m}, "maxItems": 2}
    return {"type": "object", "properties": {str(i): oge for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}


EMBED_MODEL = "qwen3-embedding:0.6b"
ADAY_SAYISI = 8


class Adaylar:
    """Metne en yakın birkaç beceriyi seçer (embedding benzerliği). LLM'e 179 ad yerine bu kısa liste gösterilir.
    Beceri tanımı = beceri adı + ilanlardan en fazla 2 örnek cümle."""

    def __init__(self, ilanlar, onbellek):
        ornek = defaultdict(list)
        for i in ilanlar:
            for r in i["gereksinimler"]:
                if len(ornek[r["beceri"]]) < 2:
                    ornek[r["beceri"]].append(r["ham_metin"][:80])
        self.beceriler = sorted(ornek)
        self.onbellek = onbellek
        tanimlar = [f"{b.replace('_', ' ')}: {' | '.join(ornek[b])}" for b in self.beceriler]
        self.vektor = dict(zip(self.beceriler, self.gom(tanimlar)))

    def gom(self, metinler):
        eksik = [m for m in metinler if "emb|" + m not in self.onbellek]
        for i in range(0, len(eksik), 64):
            parca = eksik[i:i + 64]
            yanit = json.loads(urllib.request.urlopen(urllib.request.Request(
                "http://localhost:11434/api/embed", json.dumps({"model": EMBED_MODEL, "input": parca}).encode(),
                {"Content-Type": "application/json"}), timeout=300).read())
            for m, v in zip(parca, yanit["embeddings"]):
                self.onbellek["emb|" + m] = [round(x, 5) for x in v]
        return [self.onbellek["emb|" + m] for m in metinler]

    def sec(self, metin, zorunlu=()):
        v = self.gom([metin])[0]
        nv = sum(x * x for x in v) ** 0.5
        skor = {}
        for b, w in self.vektor.items():
            nw = sum(x * x for x in w) ** 0.5
            skor[b] = sum(x * y for x, y in zip(v, w)) / (nv * nw)
        en_yakin = sorted(skor, key=skor.get, reverse=True)[:ADAY_SAYISI]
        return list(dict.fromkeys(list(zorunlu) + en_yakin))


class LLM:
    def __init__(self, model):
        self.model = model
        self.onbellek = oku(ONBELLEK) if ONBELLEK.exists() else {}
        self.sayac = Counter()

    def sor(self, metin, beceriler):
        anahtar = hashlib.sha1(f"{self.model}|{metin}|{','.join(beceriler)}".encode()).hexdigest()
        if anahtar in self.onbellek:
            self.sayac["onbellek"] += 1
            return self.onbellek[anahtar]
        veri = {"model": self.model, "prompt": istem(metin, beceriler), "format": SEMA, "stream": False,
                "think": False, "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 600}}   # sonsuz döngüye karşı sınır
        t = time.time()
        try:
            yanit = json.loads(urllib.request.urlopen(urllib.request.Request(
                OLLAMA, json.dumps(veri).encode(), {"Content-Type": "application/json"}), timeout=180).read())
        except (TimeoutError, OSError) as e:          # takılan çağrı tüm işi durdurmasın; önbelleğe yazılmaz, sonra tekrar denenir
            self.sayac["zaman_asimi"] += 1
            self.sayac["sure_sn"] += round(time.time() - t)
            return []
        self.sayac["cagri"] += 1
        self.sayac["sure_sn"] += round(time.time() - t)
        try:
            liste = json.loads(yanit["response"]).get("kanitlar", [])
        except (json.JSONDecodeError, AttributeError):
            liste = []
            self.sayac["bozuk_json"] += 1
        self.onbellek[anahtar] = liste
        return liste

    def sor_numarali(self, cumle, beceriler):
        """-> [(cümle indeksi, beceri adı), ...]"""
        anahtar = "num|" + hashlib.sha1(f"{self.model}|{'|'.join(cumle)}|{','.join(beceriler)}".encode()).hexdigest()
        if anahtar in self.onbellek:
            self.sayac["onbellek"] += 1
            ham = self.onbellek[anahtar]
        else:
            veri = {"model": self.model, "prompt": istem_numarali(cumle, beceriler), "format": sema_numarali(len(cumle), len(beceriler)),
                    "stream": False, "think": False,
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 12 * len(cumle) + 40}}
            t = time.time()
            try:
                yanit = json.loads(urllib.request.urlopen(urllib.request.Request(
                    OLLAMA, json.dumps(veri).encode(), {"Content-Type": "application/json"}), timeout=180).read())
                ham = json.loads(yanit["response"])
                self.sayac["cagri"] += 1
            except (TimeoutError, OSError):
                self.sayac["zaman_asimi"] += 1
                return []
            except (json.JSONDecodeError, KeyError):
                self.sayac["bozuk_json"] += 1
                ham = {}
            finally:
                self.sayac["sure_sn"] += round(time.time() - t)
            self.onbellek[anahtar] = ham
        out = []
        for k, liste in (ham.items() if isinstance(ham, dict) else []):
            if str(k).isdigit() and 1 <= int(k) <= len(cumle):
                for no in liste if isinstance(liste, list) else []:
                    if isinstance(no, int) and 1 <= no <= len(beceriler):
                        out.append((int(k) - 1, beceriler[no - 1]))
        return out

    def kaydet(self):
        yaz_json(ONBELLEK, self.onbellek)


def llm_kanitlari(o, llm, adaylar, sz, kilit):
    kanit = []
    belge_gorulen = set()        # aynı belgede (ör. bir stajın 30 günü) aynı beceri bir kez kanıt sayılır
    metinler = serbest_metinler(o)
    for n, (tur, ref, tarih, metin) in enumerate(metinler, 1):
        if os.environ.get("KARIYER_ILERLEME"):
            print(f"ILERLEME kanıt {n}/{len(metinler)}", flush=True)
        if ILERLEME_CB:
            ILERLEME_CB()
        sev, gv = LLM_KURAL[tur]
        gorulen = set()
        beceriler = adaylar.sec(metin, zorunlu=list(sz.gorev(metin)) + list(sz.tara(metin)))   # ön eleme
        if ESLESTIRME_YONTEMI == "numara":
            cumle = cumleler(metin)
            cevap = [{"beceri": b, "alinti": cumle[i][:200]} for i, b in llm.sor_numarali(cumle, beceriler)]
        else:
            cevap = llm.sor(metin, beceriler)
        for k in cevap:
            beceri, alinti = str(k.get("beceri", "")).strip(), str(k.get("alinti", "")).strip()
            if beceri not in beceriler:                       # kilit 1 (aday listesi)
                kilit["listede_yok"] += 1
                continue
            if not alinti or normal(alinti) not in normal(metin):   # kilit 2
                kilit["alinti_belgede_yok"] += 1
                continue
            anahtar = (ref, beceri, tarih) if tur == "staj" else (ref, beceri)   # defter: her gün ayrı sayılır, sonra birleşir
            if beceri in gorulen or anahtar in belge_gorulen:
                continue
            gorulen.add(beceri)
            belge_gorulen.add(anahtar)
            kilit["kabul"] += 1
            kanit.append(K(beceri, sev, "deneyim" if tur == "deneyim" else tur, ref, alinti, gv, tarih, f"llm:{llm.model}"))
    return kanit


# ------------------------------------------------------------------ çalıştırma
def cikar(o, sz, llm, adaylar, kilit):
    kural = github_kanitlari(o, sz) + sertifika_kanitlari(o, sz) + liste_kanitlari(o, sz) + gorev_kanitlari(o, sz)
    model = llm_kanitlari(o, llm, adaylar, sz, kilit) if llm else []
    tum = kural + model
    tum = staj_derinligi(tum, {f"staj:{s['ders_kodu']}" for s in o["belgeler"]["staj"] if s.get("gunluk")})
    tum = github_derinligi(tum)
    cv_staj = {f"staj:{s['ders_kodu']}" for s in o["belgeler"]["staj"] if s.get("kaynak") == "cv"}
    for k in tum:
        if k["kaynak_ref"] in cv_staj:
            k["guven"] = round(k["guven"] * CV_STAJ_GUVEN_CARPANI, 2)
            k["not"] = "staj defteri yok, CV beyanı"
    tum += cv_kanitlari(o, sz, tum)
    tekil, gorulen = [], set()
    for k in tum:                                   # aynı (beceri, kaynak) için en yüksek seviyeli olanı tut
        anahtar = (k["beceri"], k["kaynak_ref"])
        if anahtar in gorulen:
            onceki = next(x for x in tekil if (x["beceri"], x["kaynak_ref"]) == anahtar)
            if k["seviye"] > onceki["seviye"]:
                tekil[tekil.index(onceki)] = k
            continue
        gorulen.add(anahtar)
        tekil.append(k)
    return tekil


def calistir(yol, model, ilk=None, llmsiz=False):
    veri = oku(yol)
    ilanlar = oku(ILANLAR)["ilanlar"]
    sz = Sozluk()
    llm = None if llmsiz else LLM(model)
    adaylar = None if llmsiz else Adaylar(ilanlar, llm.onbellek)
    kilit = Counter()
    ogrenciler = veri["ogrenciler"][:ilk] if ilk else veri["ogrenciler"]
    cikti = []
    t0 = time.time()
    for n, o in enumerate(ogrenciler, 1):
        yeni = {k: v for k, v in o.items() if k != "altin_kanitlar"}
        yeni["altin_kanitlar"] = cikar(o, sz, llm, adaylar, kilit)
        yeni["cikarici"] = {"model": None if llmsiz else model}
        cikti.append(yeni)
        if llm and n % 5 == 0:
            llm.kaydet()
            print(f"  {n}/{len(ogrenciler)} öğrenci, {time.time() - t0:.0f} sn", flush=True)
    if llm:
        llm.kaydet()
    etiket = "kural" if llmsiz else model.replace(":", "_").replace(".", "")
    hedef = CIKTI / f"{Path(yol).stem}_cikarilan_{etiket}.json"
    yaz_json(hedef, {**{k: v for k, v in veri.items() if k != "ogrenciler"}, "ogrenciler": cikti})
    print(f"yazıldı: cikti/{hedef.name}  ({len(cikti)} öğrenci, {time.time() - t0:.0f} sn)")
    if llm:
        print(f"LLM: {llm.sayac['cagri']} çağrı ({llm.sayac['sure_sn']} sn), önbellekten {llm.sayac['onbellek']}, "
              f"bozuk JSON {llm.sayac['bozuk_json']}, zaman aşımı {llm.sayac['zaman_asimi']}")
        print(f"Kilitler: kabul {kilit['kabul']}, listede olmayan beceri {kilit['listede_yok']}, "
              f"belgede geçmeyen alıntı {kilit['alinti_belgede_yok']}")
    if sz.bilinmeyen:
        print("Sözlükte olmayan teknolojiler:", ", ".join(f"{k} ({v})" for k, v in sz.bilinmeyen.most_common(15)))
    return hedef


# ------------------------------------------------------------------ ölçüm
def olc(altin_yol, cikarilan_yol):
    altin = {o["ogrenci_id"]: o["altin_kanitlar"] for o in oku(altin_yol)["ogrenciler"]}
    cik = {o["ogrenci_id"]: o["altin_kanitlar"] for o in oku(cikarilan_yol)["ogrenciler"]}
    tur_say = defaultdict(Counter)
    sev_fark = []
    toplam = Counter()
    beceri_duzeyi = Counter()
    for oid, ck in cik.items():
        a = {(k["beceri"], k["kaynak_ref"]): k for k in altin[oid] if k["kaynak_turu"] != "ders"}   # ders kanıtını motor üretir
        c = {(k["beceri"], k["kaynak_ref"]): k for k in ck}
        for key, k in a.items():
            t = k["kaynak_turu"]
            if key in c:
                tur_say[t]["dogru"] += 1
                sev_fark.append(c[key]["seviye"] - k["seviye"])
            else:
                tur_say[t]["kacirilan"] += 1
        for key, k in c.items():
            if key not in a:
                tur_say[k["kaynak_turu"]]["fazla"] += 1
        # beceri düzeyi: seviye>=2 altın beceriler (kaynaktan bağımsız) bulunmuş mu
        ab = {k["beceri"] for k in altin[oid] if k["seviye"] >= 2 and k["kaynak_turu"] != "ders"}
        cb = {k["beceri"] for k in ck if k["seviye"] >= 2}
        beceri_duzeyi["altin"] += len(ab)
        beceri_duzeyi["bulunan"] += len(ab & cb)
        beceri_duzeyi["fazla"] += len(cb - ab)
    print(f"Ölçüm: {Path(cikarilan_yol).name} vs {Path(altin_yol).name} ({len(cik)} öğrenci)")
    print("Eşleşme ölçütü: aynı beceri + aynı belge (kaynak_ref).")
    print(f"  {'kaynak':10s} {'doğru':>6s} {'kaçırılan':>10s} {'fazla':>6s} {'yakalama':>9s} {'isabet':>7s}")
    for t in sorted(tur_say, key=lambda x: -sum(tur_say[x].values())):
        s = tur_say[t]
        toplam.update(s)
        yak = s["dogru"] / max(1, s["dogru"] + s["kacirilan"])
        isa = s["dogru"] / max(1, s["dogru"] + s["fazla"])
        print(f"  {t:10s} {s['dogru']:6d} {s['kacirilan']:10d} {s['fazla']:6d} {yak:9.0%} {isa:7.0%}")
    yak = toplam["dogru"] / max(1, toplam["dogru"] + toplam["kacirilan"])
    isa = toplam["dogru"] / max(1, toplam["dogru"] + toplam["fazla"])
    print(f"  {'TOPLAM':10s} {toplam['dogru']:6d} {toplam['kacirilan']:10d} {toplam['fazla']:6d} {yak:9.0%} {isa:7.0%}")
    if sev_fark:
        c = Counter(sev_fark)
        print(f"  Doğru eşleşmelerde seviye farkı (çıkarılan - altın): {dict(sorted(c.items()))}")
    print(f"  Beceri düzeyinde (seviye>=2, kaynaktan bağımsız): altın {beceri_duzeyi['altin']}, bulunan "
          f"{beceri_duzeyi['bulunan']} (%{100 * beceri_duzeyi['bulunan'] / max(1, beceri_duzeyi['altin']):.0f}), fazladan {beceri_duzeyi['fazla']}")


def main(argv):
    if len(argv) >= 3 and argv[1] == "calistir":
        model = argv[argv.index("--model") + 1] if "--model" in argv else VARSAYILAN_MODEL
        ilk = int(argv[argv.index("--ilk") + 1]) if "--ilk" in argv else None
        calistir(argv[2], model, ilk, "--llmsiz" in argv)
        return 0
    if len(argv) >= 4 and argv[1] == "olc":
        olc(argv[2], argv[3])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
