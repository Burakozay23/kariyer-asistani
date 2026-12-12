"""Çekirdek karşılaştırma motoru v1 (kural tabanlı baseline). FAZLAR.md -> Faz 4.

Ne yapar: Öğrencinin kanıtlarını (ders notları, GitHub, staj, proje, CV, sertifika, hoca yorumu) iş ilanlarının
gereksinimleriyle karşılaştırır; rol başına 0-4 hazırlık puanı, karşılama yüzdeleri, en uygun ilanlar ve eksik
becerileri çıkarır. Her sayının dayanağı izlenebilir.

v0'dan farkları (v0'ın yargıç karşılaştırmasında görülen sorunlara göre):
  1. İLAN BAZLI DEĞERLENDİRME: öğrenci rolün bütün ilanlarına değil, kendine en uygun ilanlara başvurur.
     Rol puanı = en uygun 3 ilanın ortalaması. (v0: rolün tüm ilanlarının ortalaması. Java bilen öğrenci
     Python ilanlarında da "eksik" sayılıyordu.)
  2. AYIRT EDİCİ BECERİ KAPISI: bir rolü o rol yapan beceriler (AI için python/ML, IT için ağ/sorun giderme...)
     yoksa, ortak beceriler (git, sql) puanı taşıyamaz. Ayırt edicilik ilanlardan HESAPLANIR, elle seçilmez.
  3. ÇOKLU KAYNAK BONUSU: aynı beceriyi farklı türden kaynaklar destekliyorsa küçük artış (en fazla +0.5).
  4. JUNIOR TAVANI: staj/junior ilanı "ileri" dese bile beklenen seviye 3'ü (bağımsız uygulama) geçmez;
     4 ("üretimde, başkasına öğretir") tanımı gereği junior çıtası değildir.
  Puan eşikleri v0 ile AYNI bırakıldı (5 öğrenciye göre ayar yapılmadı).

Kanıt kaynakları:
  - Ders kanıtları OTOMATİK: transkript + mufredat/ders_beceri_eslesme.json
  - Diğerleri şimdilik altın kanıtlardan (= "kanıt çıkarıcı kusursuz olsaydı"). Faz 6'da yerel LLM çıkarıcı gelecek.

Kullanım (proje kökünden): python -m kariyer.motor [öğrenci_dosyası.json]   (varsayılan: veri/ogrenci/altin_tohum.json)
Çıktı: cikti/<ad>_sonuc.json (makine için), cikti/<ad>_rapor.txt (insan için); <ad> varsayılan "motor".
Örnek: python -m kariyer.motor veri/ogrenci/sentetik.json sentetik   -> cikti/sentetik_sonuc.json
Sürüm geçmişi (v0 vb.) git geçmişinde tutulur.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

from kariyer import ALTIN_TOHUM, CIKTI, ESLEME, ILANLAR, oku

MOTOR_SURUMU = "v1"

# ======================= AYARLAR (hepsi VARSAYIM, Faz 8'de kalibre edilecek) =======================
ANA_ROLLER = ("ai", "backend", "it_destek")
ROL_ADI = {"ai": "Yapay zekâ (AI)", "backend": "Backend", "it_destek": "IT destek"}

# Kanıt kaynağı ağırlığı. Karar: pratik kanıt (GitHub, iş, staj) ders notundan ağır basar.
KAYNAK_AGIRLIK = {"github": 1.0, "deneyim": 1.0, "staj": 0.9, "proje": 0.85, "sertifika": 0.75,
                  "hoca": 0.7, "ders": 0.6, "cv_beyani": 0.3}
COKLU_KAYNAK_ORAN = 0.15    # her ek bağımsız kaynak türünün en iyi kanıtından alınan pay
COKLU_KAYNAK_TAVAN = 0.5    # bonus üst sınırı

# Ders kanıtı: dersin kapsamı -> seviye; eşleme güveni x harf notu -> güven
DERS_KAPSAM_SEVIYE = {"temel": 1, "orta": 2}
ESLEME_GUVEN = {"yuksek": 0.8, "orta": 0.6, "dusuk": 0.35}
NOT_CARPAN = {"AA": 1.0, "BA": 1.0, "BB": 0.9, "CB": 0.85, "CC": 0.8, "DC": 0.7, "DD": 0.65}
GECER = set(NOT_CARPAN)

# İlanın beklediği seviye (0-4) ve ilan seviyesine göre tavan
BEKLENEN = {"temel": 2, "orta": 3, "ileri": 4, "belirtilmemis": 2}
SEVIYE_TAVANI = {"intern": 3, "junior": 3, "mid": 4}
DAHIL_ILAN_SEVIYELERI = {"intern", "junior", "mid"}      # senior ilanlar öğrenci için hedef değil
ONCELIK_AGIRLIK = {"must": 1.0, "nice": 0.4}
HARIC_KATEGORI = {"yumusak"}   # yumuşak beceriler belgelerden güvenilir çıkmıyor; puana girmiyor

EN_UYGUN_ILAN = 3              # rol puanı = en uygun bu kadar ilanın ortalaması
AYIRT_ESIK = 0.20              # bir beceri, rolün ilanlarında diğer rollerden en az bu kadar sık geçiyorsa "ayırt edici"
KAPI_ESIK = 0.30               # ilanın ayırt edici becerilerinin bu kadarı karşılanırsa kapı tam açık

# Karşılama oranı -> 0-4 puan. v0 ile aynı; çalıştırmadan önce sabitlendi.
PUAN_ESIKLERI = [(0.10, 0), (0.25, 1), (0.40, 2), (0.55, 3)]
PUAN_ANLAMI = {0: "neredeyse hiç iz yok", 1: "sadece ders düzeyinde", 2: "eksikleri belirgin",
               3: "başvurabilir", 4: "güçlü aday"}
# ==================================================================================================


# ---------------------------------------------------------------- 1. KANIT TOPLAMA
def ders_kanitlari(ogrenci, eslesme):
    """Geçilen her ders (son deneme) için ders->beceri eşlemesinden kanıt üretir."""
    son = {}
    for s in sorted(ogrenci["belgeler"]["transkript"], key=lambda x: x["alindigi_yariyil"]):
        son[s["ders_kodu"]] = s["not"]
    kanitlar = []
    for kod, harf in son.items():
        if harf not in GECER:
            continue
        for e in eslesme.get(kod, []):
            kanitlar.append({"beceri": e["beceri"], "seviye": DERS_KAPSAM_SEVIYE[e["seviye"]],
                             "kaynak_turu": "ders", "kaynak_ref": f"transkript:{kod} ({harf})",
                             "guven": round(ESLEME_GUVEN[e["guven"]] * NOT_CARPAN[harf], 3), "otomatik": True})
    return kanitlar


def kanit_puani(k):
    """Tek kanıtın etkin seviyesi = seviye x (0.5 + 0.5 x güven) x kaynak ağırlığı. Monoton."""
    return k["seviye"] * (0.5 + 0.5 * k["guven"]) * KAYNAK_AGIRLIK[k["kaynak_turu"]]


# ---------------------------------------------------------------- 2. BECERİ SEVİYESİ
def beceri_seviyeleri(kanitlar):
    """Beceri başına: en güçlü kanıt + diğer kaynak TÜRLERİNİN en iyi kanıtlarından küçük bonus."""
    turlere_gore = defaultdict(lambda: defaultdict(list))
    for k in kanitlar:
        turlere_gore[k["beceri"]][k["kaynak_turu"]].append((kanit_puani(k), k))
    sonuc = {}
    for beceri, turler in turlere_gore.items():
        en_iyiler = sorted((max(lst, key=lambda x: x[0]) for lst in turler.values()), key=lambda x: -x[0])
        ana_puan, ana_k = en_iyiler[0]
        bonus = min(COKLU_KAYNAK_TAVAN, COKLU_KAYNAK_ORAN * sum(p for p, _ in en_iyiler[1:]))
        sonuc[beceri] = {
            "seviye": round(min(4.0, ana_puan + bonus), 2),
            "ana_dayanak": f"{ana_k['kaynak_turu']}: {ana_k['kaynak_ref']} (seviye {ana_k['seviye']}, güven {ana_k['guven']})",
            "destek_kaynaklari": [k["kaynak_turu"] for _, k in en_iyiler[1:]],
            "bonus": round(bonus, 2),
        }
    return sonuc


# ---------------------------------------------------------------- 3. PAZAR
def rol_ilanlari(ilanlar):
    """Rol -> [(ilan, satırlar)]. Backend'e fullstack ilanlarının arka_yuz/ortak satırları da girer."""
    roller = defaultdict(list)
    for i in ilanlar:
        if i.get("bilgi_yogunlugu") == "dusuk" or i["seviye"] not in DAHIL_ILAN_SEVIYELERI:
            continue
        hedefler = []
        if i["rol"] in ANA_ROLLER:
            hedefler.append((i["rol"], i["gereksinimler"]))
        if i["rol"] == "fullstack":
            hedefler.append(("backend", [r for r in i["gereksinimler"] if r.get("taraf") in ("arka_yuz", "ortak")]))
        for rol, satirlar in hedefler:
            satirlar = [r for r in satirlar if r["kategori"] not in HARIC_KATEGORI]
            if satirlar:
                roller[rol].append((i, satirlar))
    return roller


def ayirt_edici_beceriler(roller):
    """Bir beceri, rolün ilanlarında diğer ana rollerin ilanlarından en az AYIRT_ESIK kadar daha sık geçiyorsa
    o rol için ayırt edicidir. Örn. git her rolde geçer -> ayırt edici değil; python AI'de çok, IT'de yok -> ayırt edici."""
    siklik = {}
    for rol, liste in roller.items():
        sayac = defaultdict(int)
        for _, satirlar in liste:
            for b in {r["beceri"] for r in satirlar}:
                sayac[b] += 1
        siklik[rol] = {b: n / len(liste) for b, n in sayac.items()}
    sonuc = {}
    for rol in roller:
        sonuc[rol] = {b for b, f in siklik[rol].items()
                      if f - max((siklik[d].get(b, 0) for d in roller if d != rol), default=0) >= AYIRT_ESIK}
    return sonuc


def ilan_birimleri(satirlar):
    """Satırları birimlere çevir: tek beceri ya da 'X veya Y' grubu (grup tek birim)."""
    gruplar, birimler = defaultdict(list), []
    for r in satirlar:
        if r.get("alternatif_grubu"):
            gruplar[r["alternatif_grubu"]].append(r)
        else:
            birimler.append([r])
    return birimler + list(gruplar.values())


# ---------------------------------------------------------------- 4. KARŞILAMA
def beklenen(r, ilan_seviye):
    return min(BEKLENEN[r["beklenen_seviye"]], SEVIYE_TAVANI[ilan_seviye])


def birim_karsilama(birim, sev, ilan_seviye):
    """Birimin karşılanma oranı 0-1 ve grupta en iyi seçenek."""
    en_iyi, en_r = -1.0, None
    for r in birim:
        o = min(1.0, sev.get(r["beceri"], {}).get("seviye", 0) / beklenen(r, ilan_seviye))
        if o > en_iyi:
            en_iyi, en_r = o, r
    return en_iyi, en_r


def ilan_degerlendir(ilan, satirlar, sev, ayirt):
    pay = payda = 0.0
    k_pay, k_payda = defaultdict(float), defaultdict(float)
    a_pay = a_payda = 0.0
    eksikler = []
    for birim in ilan_birimleri(satirlar):
        w = ONCELIK_AGIRLIK[birim[0]["oncelik"]]
        o, r = birim_karsilama(birim, sev, ilan["seviye"])
        pay += w * o
        payda += w
        k_pay[birim[0]["katman"]] += w * o
        k_payda[birim[0]["katman"]] += w
        if any(x["beceri"] in ayirt for x in birim):
            a_pay += w * o
            a_payda += w
        if o < 1:
            eksikler.append({"beceri": r["beceri"], "oncelik": r["oncelik"],
                             "alternatifler": [x["beceri"] for x in birim if x is not r],
                             "mevcut": round(sev.get(r["beceri"], {}).get("seviye", 0), 2),
                             "beklenen": beklenen(r, ilan["seviye"]), "kayip": round(w * (1 - o), 3)})
    oran = pay / payda if payda else 0
    ayirt_oran = a_pay / a_payda if a_payda else None
    kapi = 1.0 if ayirt_oran is None else min(1.0, ayirt_oran / KAPI_ESIK)
    return {"ilan_id": ilan["ilan_id"], "alt_dal": ilan["alt_dal"], "seviye": ilan["seviye"],
            "ham_karsilama": round(oran, 3), "ayirt_edici_karsilama": None if ayirt_oran is None else round(ayirt_oran, 3),
            "kapi": round(kapi, 3), "skor": round(oran * kapi, 3),
            "cekirdek": round(k_pay["cekirdek"] / k_payda["cekirdek"], 3) if k_payda["cekirdek"] else None,
            "stack": round(k_pay["stack"] / k_payda["stack"], 3) if k_payda["stack"] else None,
            "eksikler": sorted(eksikler, key=lambda e: -e["kayip"])}


def puan(oran):
    for ust, p in PUAN_ESIKLERI:
        if oran < ust:
            return p
    return 4


def rol_degerlendir(liste, sev, ayirt):
    ilanlar = sorted((ilan_degerlendir(i, s, sev, ayirt) for i, s in liste), key=lambda x: -x["skor"])
    secili = ilanlar[:EN_UYGUN_ILAN]
    ort = lambda alan: round(sum(x[alan] for x in secili if x[alan] is not None) /
                             max(1, sum(1 for x in secili if x[alan] is not None)), 3)
    kayip = defaultdict(lambda: {"kayip": 0.0, "ilanlar": [], "mevcut": 0, "beklenen": 0})
    for x in secili:
        for e in x["eksikler"]:
            k = kayip[e["beceri"]]
            k["kayip"] += e["kayip"]
            k["ilanlar"].append(x["ilan_id"])
            k["mevcut"], k["beklenen"] = e["mevcut"], max(k["beklenen"], e["beklenen"])
            k["oncelik"] = e["oncelik"]
            k["alternatifler"] = e["alternatifler"]
    skor = ort("skor")
    return {
        "karsilama": skor, "puan": puan(skor), "puan_anlami": PUAN_ANLAMI[puan(skor)],
        "cekirdek_karsilama": ort("cekirdek"), "stack_karsilama": ort("stack"),
        "kapi_ortalama": ort("kapi"),
        "ilan_sayisi": len(ilanlar),
        "en_uygun_ilanlar": [{k: x[k] for k in ("ilan_id", "alt_dal", "seviye", "ham_karsilama", "kapi", "skor")}
                             for x in secili],
        "kritik_eksikler": [dict(beceri=b, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in d.items()})
                            for b, d in sorted(kayip.items(), key=lambda x: -x[1]["kayip"])][:8],
    }


# ---------------------------------------------------------------- 5. RAPOR
def rapor_yaz(sonuclar, ayirt, yol):
    s = [f"MOTOR {MOTOR_SURUMU} RAPORU (kural tabanlı baseline; ayarlar varsayım, kalibre edilmedi)",
         "=" * 78,
         "Okuma kılavuzu:",
         "  karşılama  = en uygun 3 ilanın isteklerinin ağırlıklı karşılanma oranı (kapı uygulanmış)",
         "  çekirdek   = rol ailesinde ortak beceriler (git, sql, rest...) ; stack = teknolojiye özgü olanlar",
         "  kapı       = rolü o rol yapan becerilerin karşılanma durumu; 1 = tam açık, 0 = kapalı",
         "  seviye     = 0-4 (1 farkındalık, 2 temel uygulama, 3 bağımsız uygulama, 4 ileri)",
         ""]
    for rol in ANA_ROLLER:
        s.append(f"Rol ayırt edici beceriler [{ROL_ADI[rol]}]: {', '.join(sorted(ayirt[rol]))}")
    for o in sonuclar:
        s += ["", "#" * 78, f"ÖĞRENCİ {o['ogrenci_id']}   (kanıt: {o['kanit_sayisi']['otomatik_ders']} otomatik ders, "
                                  f"{o['kanit_sayisi']['diger']} diğer)", "#" * 78]
        s.append("En güçlü 8 beceri:")
        for b, v in list(o["beceri_seviyeleri"].items())[:8]:
            destek = f" + destek: {', '.join(v['destek_kaynaklari'])} (+{v['bonus']})" if v["destek_kaynaklari"] else ""
            s.append(f"   {b:34s} {v['seviye']:4.2f}  <- {v['ana_dayanak']}{destek}")
        for rol in ANA_ROLLER:
            r = o["roller"][rol]
            s += ["", f"  [{ROL_ADI[rol]}]  PUAN {r['puan']} ({r['puan_anlami']})   karşılama %{r['karsilama'] * 100:.0f}"
                      f"   çekirdek %{(r['cekirdek_karsilama'] or 0) * 100:.0f}   stack %{(r['stack_karsilama'] or 0) * 100:.0f}"
                      f"   kapı {r['kapi_ortalama']:.2f}"]
            s.append("    En uygun ilanlar: " + "; ".join(
                f"{x['ilan_id']} ({x['alt_dal']}, {x['seviye']}) %{x['skor'] * 100:.0f}" for x in r["en_uygun_ilanlar"]))
            s.append("    Öncelikli eksikler (bu ilanlara göre):")
            for e in r["kritik_eksikler"][:5]:
                alt = f"  [veya: {', '.join(e['alternatifler'])}]" if e.get("alternatifler") else ""
                s.append(f"      - {e['beceri']:32s} şu an {e['mevcut']:.1f} / beklenen {e['beklenen']}  "
                         f"({e['oncelik']}, {len(e['ilanlar'])} ilanda){alt}")
    Path(yol).write_text("\n".join(s), encoding="utf-8-sig")


def main(ogrenci_yolu, ad="motor", sessiz=False):
    ilanlar = oku(ILANLAR)["ilanlar"]
    eslesme = {d["kod"]: d["eslesmeler"] for d in oku(ESLEME)["dersler"]}
    ogrenciler = json.load(open(ogrenci_yolu, encoding="utf-8"))["ogrenciler"]
    roller = rol_ilanlari(ilanlar)
    ayirt = ayirt_edici_beceriler(roller)
    sonuclar = []
    for o in ogrenciler:
        kanitlar = ders_kanitlari(o, eslesme) + o.get("altin_kanitlar", [])
        sev = beceri_seviyeleri(kanitlar)
        sonuclar.append({
            "ogrenci_id": o["ogrenci_id"],
            "kanit_sayisi": {"otomatik_ders": sum(1 for k in kanitlar if k.get("otomatik")),
                             "diger": sum(1 for k in kanitlar if not k.get("otomatik"))},
            "beceri_seviyeleri": dict(sorted(sev.items(), key=lambda x: -x[1]["seviye"])),
            "roller": {rol: rol_degerlendir(roller[rol], sev, ayirt[rol]) for rol in ANA_ROLLER},
        })
    CIKTI.mkdir(exist_ok=True)
    (CIKTI / f"{ad}_sonuc.json").write_text(json.dumps(
        {"motor": MOTOR_SURUMU, "ayarlar_varsayimdir": True, "ayirt_edici": {r: sorted(v) for r, v in ayirt.items()},
         "ogrenciler": sonuclar}, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(sonuclar, ayirt, CIKTI / f"{ad}_rapor.txt")
    if sessiz:
        return sonuclar
    print(f"{'öğrenci':8s} {'rol':10s} karşılama çekirdek stack kapı puan  ilk 3 eksik")
    for s in sonuclar:
        for rol, r in s["roller"].items():
            print(f"{s['ogrenci_id']:8s} {rol:10s} {r['karsilama']:8.2f} {r['cekirdek_karsilama']:8.2f} "
                  f"{r['stack_karsilama']:5.2f} {r['kapi_ortalama']:4.2f} {r['puan']:4d}  "
                  + ", ".join(e["beceri"] for e in r["kritik_eksikler"][:3]))
    print(f"yazıldı: cikti/{ad}_sonuc.json, cikti/{ad}_rapor.txt")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(ALTIN_TOHUM), sys.argv[2] if len(sys.argv) > 2 else "motor")
