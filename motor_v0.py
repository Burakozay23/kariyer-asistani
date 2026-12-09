"""Çekirdek karşılaştırma motoru v0 (kural tabanlı baseline).

Dikey kesitin 3. adımı. Amaç: öğrenci kanıtlarını ilan gereksinimleriyle karşılaştırıp rol başına hazırlık ve
beceri boşluğu çıkarmak. Bu motor ileride ML modelinin yanında "baseline ve alarm" olarak kalacak (CLAUDE.md kararı).

Akış (benzetme: terzi provası)
  1. KANIT TOPLA    öğrencinin ölçüleri: hangi beceri hangi seviyede, ne kadar güvenilir kaynaktan
                    - ders kanıtları OTOMATİK: transkript + mufredat/ders_beceri_eslesme.json
                    - diğer kanıtlar (GitHub, staj, proje, CV...): şimdilik altın kanıtlardan okunur
                      (= "kanıt çıkarıcı kusursuz olsaydı" varsayımı; ileride yerel LLM çıkarıcı gelecek)
  2. BECERİ SEVİYESİ her beceri için kanıtlardan tek bir etkin seviye (0-4)
  3. PAZAR          ilanlar.json'dan rol başına gereksinimler (staj/junior ağırlıklı)
  4. KARŞILAMA      her ilanın isteklerinin yüzde kaçını karşılıyor; rol için ortalaması; çekirdek/stack ayrı
  5. PUAN + EKSİK   karşılama oranından 0-4 hazırlık puanı; en çok puan kaybettiren eksikler

Tüm ayar sayıları aşağıda AYARLAR bölümünde ve hepsi VARSAYIMDIR (ölçülmedi). Kalibrasyon dikey kesitin 5. adımında.

Kullanım: python motor_v0.py [ogrenci/altin_tohum.json]   -> cikti/motor_v0_sonuc.json
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).parent

# ------------------------------- AYARLAR (hepsi varsayım) -------------------------------
ANA_ROLLER = ("ai", "backend", "it_destek")
# Kaynağa göre kanıt ağırlığı. Karar: pratik kanıt dersten ağır basar.
KAYNAK_AGIRLIK = {"github": 1.0, "deneyim": 1.0, "staj": 0.9, "proje": 0.85, "sertifika": 0.75,
                  "hoca": 0.7, "ders": 0.6, "cv_beyani": 0.3}
# Ders kanıtı: dersin kapsamı -> seviye; eşleme güveni ve harf notu -> güven
DERS_KAPSAM_SEVIYE = {"temel": 1, "orta": 2}
ESLEME_GUVEN = {"yuksek": 0.8, "orta": 0.6, "dusuk": 0.35}
NOT_CARPAN = {"AA": 1.0, "BA": 1.0, "BB": 0.9, "CB": 0.85, "CC": 0.8, "DC": 0.7, "DD": 0.65}
# İlanın beklediği seviye (0-4 ölçeğinde). Öğrenci için çıta staj/junior.
BEKLENEN = {"temel": 2, "orta": 3, "ileri": 4, "belirtilmemis": 2}
ONCELIK_AGIRLIK = {"must": 1.0, "nice": 0.4}
ILAN_SEVIYE_AGIRLIK = {"intern": 1.0, "junior": 1.0, "mid": 0.5, "senior": 0.0}
HARIC_KATEGORI = {"yumusak"}  # yumuşak beceriler hazırlık puanına girmiyor (kanıtı belgelerden zor çıkar)
# Karşılama oranı -> 0-4 puan. ÇALIŞTIRMADAN ÖNCE sabitlendi; 15 yargıç puanına göre ayarlanmadı.
PUAN_ESIKLERI = [(0.10, 0), (0.25, 1), (0.40, 2), (0.55, 3)]  # (üst sınır, puan); üstü 4
# ----------------------------------------------------------------------------------------

GECER = {"AA", "BA", "BB", "CB", "CC", "DC", "DD"}


def yukle(ad):
    return json.load(open(KOK / ad, encoding="utf-8"))


def ders_kanitlari(ogrenci, eslesme):
    """Transkriptteki her geçilen ders için ders->beceri eşlemesinden kanıt üretir (son deneme geçerli)."""
    son = {}
    for s in sorted(ogrenci["belgeler"]["transkript"], key=lambda x: x["alindigi_yariyil"]):
        son[s["ders_kodu"]] = s["not"]
    kanitlar = []
    for kod, harf in son.items():
        if harf not in GECER:
            continue
        for e in eslesme.get(kod, []):
            kanitlar.append({"beceri": e["beceri"], "seviye": DERS_KAPSAM_SEVIYE[e["seviye"]],
                             "kaynak_turu": "ders", "kaynak_ref": f"transkript:{kod}",
                             "guven": round(ESLEME_GUVEN[e["guven"]] * NOT_CARPAN[harf], 3), "otomatik": True})
    return kanitlar


def kanit_puani(k):
    """Bir kanıtın etkin seviyesi: seviye x güven etkisi x kaynak ağırlığı. Monoton: hiçbiri artınca puan düşmez."""
    return k["seviye"] * (0.5 + 0.5 * k["guven"]) * KAYNAK_AGIRLIK[k["kaynak_turu"]]


def beceri_seviyeleri(kanitlar):
    """Her beceri için en güçlü kanıtın puanı (v0: kanıtlar toplanmaz, en iyisi alınır)."""
    sev, dayanak = defaultdict(float), {}
    for k in kanitlar:
        p = kanit_puani(k)
        if p > sev[k["beceri"]]:
            sev[k["beceri"]] = p
            dayanak[k["beceri"]] = f"{k['kaynak_ref']} (seviye {k['seviye']}, güven {k['guven']})"
    return sev, dayanak


def rol_ilanlari(ilanlar, rol):
    """Rolün ilanları + backend için fullstack ilanlarının arka_yuz/ortak satırları. Düşük yoğunluklu ilanlar hariç."""
    sonuc = []
    for i in ilanlar:
        if i.get("bilgi_yogunlugu") == "dusuk" or ILAN_SEVIYE_AGIRLIK.get(i["seviye"], 0) == 0:
            continue
        if i["rol"] == rol:
            satirlar = i["gereksinimler"]
        elif rol == "backend" and i["rol"] == "fullstack":
            satirlar = [r for r in i["gereksinimler"] if r.get("taraf") in ("arka_yuz", "ortak")]
        else:
            continue
        satirlar = [r for r in satirlar if r["kategori"] not in HARIC_KATEGORI]
        if satirlar:
            sonuc.append((i, satirlar))
    return sonuc


def ilan_birimleri(satirlar):
    """Gereksinim satırlarını birimlere çevirir: tek beceri ya da 'X veya Y' grubu (grup tek birim sayılır)."""
    gruplar, birimler = defaultdict(list), []
    for r in satirlar:
        if r.get("alternatif_grubu"):
            gruplar[r["alternatif_grubu"]].append(r)
        else:
            birimler.append([r])
    return birimler + list(gruplar.values())


def karsilama(birim, sev):
    """Birimin karşılanma oranı (0-1): gruptaki en iyi seçenek; etkin seviye / beklenen seviye, 1'de kesilir."""
    return max(min(1.0, sev.get(r["beceri"], 0) / BEKLENEN[r["beklenen_seviye"]]) for r in birim)


def puan(oran):
    for ust, p in PUAN_ESIKLERI:
        if oran < ust:
            return p
    return 4


def rol_degerlendir(rol, ilanlar, sev):
    toplam_oran = toplam_agirlik = 0.0
    katman_pay = defaultdict(float)
    katman_payda = defaultdict(float)
    kayip = defaultdict(float)  # beceri -> kaybettirdiği ağırlıklı puan
    ilan_sonuclari = []
    for ilan, satirlar in rol_ilanlari(ilanlar, rol):
        a_ilan = ILAN_SEVIYE_AGIRLIK[ilan["seviye"]]
        pay = payda = 0.0
        for birim in ilan_birimleri(satirlar):
            w = ONCELIK_AGIRLIK[birim[0]["oncelik"]]
            o = karsilama(birim, sev)
            pay += w * o
            payda += w
            katman = birim[0]["katman"]
            katman_pay[katman] += a_ilan * w * o
            katman_payda[katman] += a_ilan * w
            if o < 1:
                # grupta en kolay tamamlanacak seçenek (en yüksek karşılanan) eksik sayılır
                en_iyi = max(birim, key=lambda r: sev.get(r["beceri"], 0))
                kayip[en_iyi["beceri"]] += a_ilan * w * (1 - o)
        oran = pay / payda if payda else 0
        ilan_sonuclari.append((ilan["ilan_id"], ilan["seviye"], round(oran, 3)))
        toplam_oran += a_ilan * oran
        toplam_agirlik += a_ilan
    genel = toplam_oran / toplam_agirlik if toplam_agirlik else 0
    eksikler = sorted(kayip.items(), key=lambda x: -x[1])
    return {
        "karsilama": round(genel, 3),
        "puan": puan(genel),
        "cekirdek_karsilama": round(katman_pay["cekirdek"] / katman_payda["cekirdek"], 3) if katman_payda["cekirdek"] else None,
        "stack_karsilama": round(katman_pay["stack"] / katman_payda["stack"], 3) if katman_payda["stack"] else None,
        "ilan_sayisi": len(ilan_sonuclari),
        "en_uygun_ilanlar": sorted(ilan_sonuclari, key=lambda x: -x[2])[:3],
        "kritik_eksikler": [{"beceri": b, "kayip": round(v, 2), "mevcut_seviye": round(sev.get(b, 0), 2)}
                            for b, v in eksikler[:8]],
    }


def main(ogrenci_yolu):
    ilanlar = yukle("ilanlar.json")["ilanlar"]
    eslesme = {d["kod"]: d["eslesmeler"] for d in yukle("mufredat/ders_beceri_eslesme.json")["dersler"]}
    ogrenciler = json.load(open(ogrenci_yolu, encoding="utf-8"))["ogrenciler"]
    sonuc = []
    for o in ogrenciler:
        kanitlar = ders_kanitlari(o, eslesme) + o.get("altin_kanitlar", [])
        sev, dayanak = beceri_seviyeleri(kanitlar)
        sonuc.append({
            "ogrenci_id": o["ogrenci_id"],
            "kanit_sayisi": {"otomatik_ders": sum(1 for k in kanitlar if k.get("otomatik")),
                             "diger": sum(1 for k in kanitlar if not k.get("otomatik"))},
            "beceri_seviyeleri": {b: {"seviye": round(v, 2), "dayanak": dayanak[b]}
                                  for b, v in sorted(sev.items(), key=lambda x: -x[1])},
            "roller": {rol: rol_degerlendir(rol, ilanlar, sev) for rol in ANA_ROLLER},
        })
    (KOK / "cikti").mkdir(exist_ok=True)
    yol = KOK / "cikti" / "motor_v0_sonuc.json"
    yol.write_text(json.dumps({"motor": "v0", "ayarlar_varsayimdir": True, "ogrenciler": sonuc},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'öğrenci':8s} {'rol':10s} karşılama çekirdek stack puan  ilk 3 eksik")
    for s in sonuc:
        for rol, r in s["roller"].items():
            eks = ", ".join(e["beceri"] for e in r["kritik_eksikler"][:3])
            print(f"{s['ogrenci_id']:8s} {rol:10s} {r['karsilama']:8.2f} {r['cekirdek_karsilama'] or 0:8.2f} "
                  f"{r['stack_karsilama'] or 0:5.2f} {r['puan']:4d}  {eks}")
    print("yazıldı:", yol)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(KOK / "ogrenci" / "altin_tohum.json"))
