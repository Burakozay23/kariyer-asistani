"""Değerlendirme: LLM yargıç etiketlerini kontrol eder ve motoru bu etiketlerle karşılaştırır.

Kullanım (proje kökünden):
  python -m kariyer.degerlendirme yargic <yargic.json> [öğrenci.json] [--paket paket.json]
        bir yargıç dosyasının biçimi + altın kanıtlarla kıyas. --paket verilirse sadece o paketteki öğrenciler beklenir.
        Örnek: yargic veri/ogrenci/yargic_etiketleri/gemini_paket01.json veri/ogrenci/sentetik.json --paket veri/ogrenci/etiketleme_paketleri/paket_01.json
  python -m kariyer.degerlendirme motor [motor_sonuc.json]    motor vs bütün yargıçlar (varsayılan: cikti/motor_sonuc.json)

Referans: veri/ogrenci/yargic_etiketleri/*.json (2026-12-09 kullanıcı kararı: referans = yargıç ortalaması).
Örnek çok küçük (5 öğrenci x 3 rol = 15 karar); sayılar sadece yön gösterir.
"""
import sys
from collections import Counter, defaultdict

from kariyer import ALTIN_TOHUM, ANA_ROLLER, CIKTI, ILANLAR, YARGIC_DIZIN, oku

GUVEN = {"dusuk", "orta", "yuksek"}


# ---------------------------------------------------------------- istatistik yardımcıları
def siralar(x):
    sirali = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[sirali[j + 1]] == x[sirali[i]]:
            j += 1
        for k in range(i, j + 1):
            r[sirali[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    """Sıralama uyumu: 1 = iki taraf öğrencileri aynı sıraya diziyor."""
    ra, rb = siralar(a), siralar(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    pay = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    payda = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return pay / payda if payda else float("nan")


def kappa(a, b, k=5):
    """Karesel ağırlıklı Cohen kappa: şans eseri uyum çıkarıldıktan sonraki uyum (1 = tam, 0 = şans düzeyi)."""
    n = len(a)
    o = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        o[x][y] += 1
    sa = [sum(o[i]) for i in range(k)]
    sb = [sum(o[i][j] for i in range(k)) for j in range(k)]
    w = lambda i, j: (i - j) ** 2 / (k - 1) ** 2
    po = sum(w(i, j) * o[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * sa[i] * sb[j] for i in range(k) for j in range(k)) / n / n
    return 1 - po / pe if pe else float("nan")


# ---------------------------------------------------------------- yargıç dosyası kontrolü
def yargic(yargic_yol, altin_yol=ALTIN_TOHUM, paket_yol=None):
    """Biçim: tüm öğrenciler ve 3 rol var mı, puan 0-4, güven geçerli mi, beceri adları ilanlarda mı.
    Kıyas (bilgi amaçlı): 'güçlü yan' denen becerinin altın kanıt seviyesi <2 mi, 'kritik eksik' denende >=2 mi."""
    y = oku(yargic_yol)
    altin = {o["ogrenci_id"]: o for o in oku(altin_yol)["ogrenciler"]}
    beceriler = {r["beceri"] for i in oku(ILANLAR)["ilanlar"] for r in i["gereksinimler"]}
    hatalar = []
    etiketler = {e["ogrenci_id"]: e for e in y.get("etiketler", [])}
    beklenen = [o["ogrenci_id"] for o in oku(paket_yol)["ogrenciler"]] if paket_yol else list(altin)
    for oid in beklenen:
        if oid not in etiketler:
            hatalar.append(f"{oid}: etiket yok")
    for oid, e in etiketler.items():
        if oid not in altin:
            hatalar.append(f"{oid}: bilinmeyen öğrenci")
            continue
        for rol in ANA_ROLLER:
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
        p = [e["roller"][r]["puan"] for r in ANA_ROLLER]
        puanlar.update(p)
        guvenler.update(e["roller"][r]["guven"] for r in ANA_ROLLER)
        print(f"  {oid:8s}                       {p[0]:3d} {p[1]:7d} {p[2]:9d}")
    print("  puan dağılımı:", dict(sorted(puanlar.items())), " güven dağılımı:", dict(guvenler))

    print("\nKANITLA KIYAS")
    for oid, e in etiketler.items():
        enust = defaultdict(int)
        for k in altin[oid].get("altin_kanitlar", []):
            enust[k["beceri"]] = max(enust[k["beceri"]], k["seviye"])
        for rol in ANA_ROLLER:
            r = e["roller"][rol]
            zayif_guclu = [f"{b}(kanıt:{enust.get(b, 0)})" for b in r.get("guclu_yanlar", []) if enust.get(b, 0) < 2]
            celiskili_eksik = [f"{b}(kanıt:{enust[b]})" for b in r.get("kritik_eksikler", []) if enust.get(b, 0) >= 2]
            if zayif_guclu:
                print(f"  {oid}/{rol}: 'güçlü' dendi ama altın kanıt seviyesi <2 -> {', '.join(zayif_guclu)}")
            if celiskili_eksik:
                print(f"  {oid}/{rol}: 'kritik eksik' dendi ama altın kanıt seviyesi >=2 -> {', '.join(celiskili_eksik)}")
    return len(hatalar)


# ---------------------------------------------------------------- motor vs yargıçlar
def motor(motor_yolu=CIKTI / "motor_sonuc.json"):
    sonuc = {s["ogrenci_id"]: s for s in oku(motor_yolu)["ogrenciler"]}
    yargiclar = {}
    for f in sorted(YARGIC_DIZIN.glob("*.json")):
        y = oku(f)
        yargiclar[y.get("degerlendiren_model") or f.stem] = {e["ogrenci_id"]: e["roller"] for e in y["etiketler"]}
    adlar = list(yargiclar)
    print("Yargıçlar:", ", ".join(adlar))
    print(f"\n{'öğrenci':8s} {'rol':10s} motor(oran) " + " ".join(f"{a[:8]:>8s}" for a in adlar) + "  ort  fark")
    m_puan, fark = [], []
    for oid in sonuc:
        for rol in ANA_ROLLER:
            mp = sonuc[oid]["roller"][rol]["puan"]
            yp = [yargiclar[a][oid][rol]["puan"] for a in adlar]
            ort = sum(yp) / len(yp)
            m_puan.append(mp)
            fark.append(mp - ort)
            print(f"{oid:8s} {rol:10s} {mp:2d} ({sonuc[oid]['roller'][rol]['karsilama']:.2f})  "
                  + " ".join(f"{p:8d}" for p in yp) + f"  {ort:3.1f}  {mp - ort:+.1f}")
    n = len(fark)
    print(f"\nOrtalama fark (motor - yargıç): {sum(fark) / n:+.2f}   ortalama mutlak fark: {sum(abs(x) for x in fark) / n:.2f}")
    print(f"Tam isabet (yargıç ortalamasına 0.5'ten yakın): {sum(abs(x) <= 0.5 for x in fark)}/{n}")
    for a in adlar:
        yp = [yargiclar[a][oid][rol]["puan"] for oid in sonuc for rol in ANA_ROLLER]
        print(f"Kappa motor vs {a}: {kappa(m_puan, yp):.2f}")
    print("\nSıralama uyumu (rol içinde 5 öğrenci, motorun karşılama ORANI vs yargıç ortalaması):")
    for rol in ANA_ROLLER:
        oran = [sonuc[o]["roller"][rol]["karsilama"] for o in sonuc]
        ort = [sum(yargiclar[a][o][rol]["puan"] for a in adlar) / len(adlar) for o in sonuc]
        print(f"  {rol:10s} Spearman = {spearman(oran, ort):.2f}")

    print("\nEksik örtüşmesi (sadece yargıç ortalaması >= 2 olan, yani eksik listesinin anlamlı olduğu durumlar):")
    for oid in sonuc:
        for rol in ANA_ROLLER:
            ort = sum(yargiclar[a][oid][rol]["puan"] for a in adlar) / len(adlar)
            if ort < 2:
                continue
            m5 = [e["beceri"] for e in sonuc[oid]["roller"][rol]["kritik_eksikler"][:5]]
            ybir = set().union(*(yargiclar[a][oid][rol].get("kritik_eksikler", []) for a in adlar))
            ortak = [b for b in m5 if b in ybir]
            print(f"  {oid}/{rol}: ortak={ortak}  sadece motor={[b for b in m5 if b not in ybir]}  "
                  f"sadece yargıç={sorted(ybir - set(m5))}")
    return 0


def main(argv):
    if len(argv) >= 3 and argv[1] == "yargic":
        paket = argv[argv.index("--paket") + 1] if "--paket" in argv else None
        konum = [a for a in argv[3:] if a != "--paket" and a != paket]
        return 1 if yargic(argv[2], konum[0] if konum else ALTIN_TOHUM, paket) else 0
    if len(argv) >= 2 and argv[1] == "motor":
        return motor(argv[2] if len(argv) > 2 else CIKTI / "motor_sonuc.json")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
