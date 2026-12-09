"""LLM yargıç etiket dosyasını kontrol eder ve altın kanıtlarla kıyaslar.

Kullanım: python yargic_kontrol.py ogrenci/yargic_etiketleri/<dosya>.json [ogrenci/altin_tohum.json]

1) Biçim: tüm öğrenciler ve 3 rol var mı, puan 0-4, güven geçerli mi, beceri adları ilanlar.json'da mı.
2) Kıyas (bilgi amaçlı, 'doğru/yanlış' hükmü DEĞİL): yargıcın 'güçlü yan' dediği beceriler için bizim altın
   kanıtlarımızdaki en yüksek seviye; 'kritik eksik' dediği beceride bizim seviye>=2 kanıtımız varsa işaretler.
   Uzman (kullanıcı) etiketi gelince asıl karşılaştırma onunla yapılacak.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).parent
ROLLER = ("ai", "backend", "it_destek")
GUVEN = {"dusuk", "orta", "yuksek"}


def main(yargic_yol, altin_yol):
    y = json.load(open(yargic_yol, encoding="utf-8"))
    altin = {o["ogrenci_id"]: o for o in json.load(open(altin_yol, encoding="utf-8"))["ogrenciler"]}
    beceriler = {r["beceri"] for i in json.load(open(KOK / "ilanlar.json", encoding="utf-8"))["ilanlar"] for r in i["gereksinimler"]}
    hatalar = []
    etiketler = {e["ogrenci_id"]: e for e in y.get("etiketler", [])}
    for oid in altin:
        if oid not in etiketler:
            hatalar.append(f"{oid}: etiket yok")
    for oid, e in etiketler.items():
        if oid not in altin:
            hatalar.append(f"{oid}: bilinmeyen öğrenci")
            continue
        for rol in ROLLER:
            r = e["roller"].get(rol)
            if r is None:
                hatalar.append(f"{oid}/{rol}: rol yok")
                continue
            if r.get("puan") not in (0, 1, 2, 3, 4):
                hatalar.append(f"{oid}/{rol}: puan {r.get('puan')}")
            if r.get("guven") not in GUVEN:
                hatalar.append(f"{oid}/{rol}: güven {r.get('guven')}")
            for alan in ("guclu_yanlar", "kritik_eksikler"):
                for b in r.get(alan, []):
                    if b not in beceriler:
                        hatalar.append(f"{oid}/{rol}/{alan}: bilinmeyen beceri {b}")
    print(f"Yargıç: {y.get('degerlendiren_model')}  tarih: {y.get('degerlendirme_tarihi')}")
    print("BİÇİM HATASI:", len(hatalar))
    for h in hatalar:
        print("  -", h)

    print("\nPUAN TABLOSU (yargıç)            ai backend it_destek")
    puanlar, guvenler = Counter(), Counter()
    for oid, e in etiketler.items():
        p = [e["roller"][r]["puan"] for r in ROLLER]
        puanlar.update(p)
        guvenler.update(e["roller"][r]["guven"] for r in ROLLER)
        print(f"  {oid:8s}                       {p[0]:3d} {p[1]:7d} {p[2]:9d}")
    print("  puan dağılımı:", dict(sorted(puanlar.items())), " güven dağılımı:", dict(guvenler))

    print("\nKANITLA KIYAS")
    for oid, e in etiketler.items():
        enust = defaultdict(int)
        for k in altin[oid].get("altin_kanitlar", []):
            enust[k["beceri"]] = max(enust[k["beceri"]], k["seviye"])
        for rol in ROLLER:
            r = e["roller"][rol]
            zayif_guclu = [f"{b}(kanıt:{enust.get(b, 0)})" for b in r.get("guclu_yanlar", []) if enust.get(b, 0) < 2]
            celiskili_eksik = [f"{b}(kanıt:{enust[b]})" for b in r.get("kritik_eksikler", []) if enust.get(b, 0) >= 2]
            if zayif_guclu:
                print(f"  {oid}/{rol}: 'güçlü' dendi ama altın kanıt seviyesi <2 -> {', '.join(zayif_guclu)}")
            if celiskili_eksik:
                print(f"  {oid}/{rol}: 'kritik eksik' dendi ama altın kanıt seviyesi >=2 -> {', '.join(celiskili_eksik)}")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else str(KOK / "ogrenci" / "altin_tohum.json")))
