import json
import sys
from collections import defaultdict

KATMAN = {"cekirdek", "stack"}
KATEGORI = {"dil", "framework", "kutuphane", "arac", "kavram", "mimari", "alan_bilgisi", "yumusak", "platform"}
ONCELIK = {"must", "nice"}
SEVIYE = {"temel", "orta", "ileri", "belirtilmemis"}
ZORUNLU_ILAN = {"ilan_id", "rol", "alt_dal", "seviye", "deneyim_yili", "dil", "gereksinimler"}
ZORUNLU_REQ = {"beceri", "katman", "kategori", "oncelik", "beklenen_seviye", "ham_metin"}

veri = json.load(open(sys.argv[1], encoding="utf-8"))
hatalar = []
sayac = defaultdict(set)      # beceri -> ilan_id'ler (sadece bilgi_yogunlugu yuksek)
katmanlar = defaultdict(set)  # beceri -> katman kumesi
roller = defaultdict(list)

ids = [i["ilan_id"] for i in veri["ilanlar"]]
if len(ids) != len(set(ids)):
    hatalar.append("tekrar eden ilan_id")

for ilan in veri["ilanlar"]:
    eksik = ZORUNLU_ILAN - ilan.keys()
    if eksik:
        hatalar.append(f"{ilan.get('ilan_id')}: eksik alan {eksik}")
    seen = set()
    for r in ilan["gereksinimler"]:
        e = ZORUNLU_REQ - r.keys()
        if e:
            hatalar.append(f"{ilan['ilan_id']}/{r.get('beceri')}: eksik {e}")
            continue
        if r["katman"] not in KATMAN: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: katman {r['katman']}")
        if r["kategori"] not in KATEGORI: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: kategori {r['kategori']}")
        if r["oncelik"] not in ONCELIK: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: oncelik {r['oncelik']}")
        if r["beklenen_seviye"] not in SEVIYE: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: seviye {r['beklenen_seviye']}")
        if r["beceri"] in seen:
            hatalar.append(f"{ilan['ilan_id']}: beceri iki kez {r['beceri']}")
        seen.add(r["beceri"])
        katmanlar[(ilan["rol"], r["beceri"])].add(r["katman"])
        if ilan.get("bilgi_yogunlugu") in ("yuksek", "orta"):
            sayac[r["beceri"]].add(ilan["ilan_id"])
    roller[ilan["rol"]].append(ilan["ilan_id"])

print("HATA SAYISI:", len(hatalar))
for h in hatalar:
    print("  -", h)
print("\nILAN SAYISI:", len(veri["ilanlar"]))
for ilan in veri["ilanlar"]:
    m = sum(1 for r in ilan["gereksinimler"] if r["oncelik"] == "must")
    n = len(ilan["gereksinimler"]) - m
    print(f"  {ilan['ilan_id']:10s} {ilan['rol']:15s} {str(ilan['alt_dal']):26s} {ilan['seviye']:7s} must={m:2d} nice={n:2d}")

print("\nBIRDEN FAZLA ILANDA GECEN BECERILER (yuksek bilgi yogunluklu ilanlar):")
for b, s in sorted(sayac.items(), key=lambda x: -len(x[1])):
    if len(s) > 1:
        print(f"  {len(s)}x {b:32s} {sorted(s)}")

print("\nAYNI ROL ICINDE KATMANI TUTARSIZ BECERILER:", [b for b, k in katmanlar.items() if len(k) > 1] or "yok")
print("TOPLAM BENZERSIZ BECERI:", len({b for (_, b) in katmanlar}))

print("\nROL / ALT DAL DAGILIMI:")
dagilim = defaultdict(list)
for ilan in veri["ilanlar"]:
    dagilim[(ilan["rol"], ilan["alt_dal"], ilan["seviye"])].append(ilan["ilan_id"])
for k, v in sorted(dagilim.items(), key=lambda x: str(x[0])):
    print(f"  {k[0]:15s} {str(k[1]):26s} {k[2]:7s} {v}")
