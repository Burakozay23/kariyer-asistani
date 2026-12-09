"""Motor sonuçlarını LLM yargıç puanlarıyla karşılaştırır.

Kullanım: python karsilastir.py [cikti/motor_v0_sonuc.json]
Referans: ogrenci/yargic_etiketleri/*.json dosyalarının hepsi (2026-12-09 kullanıcı kararı: referans = yargıç ortalaması).

Ölçüler (5 öğrenci x 3 rol = 15 karar; çok küçük örnek, sayılar sadece yön gösterir):
  - mutlak fark      motor puanı ile yargıç ortalaması arasındaki fark
  - sıralama uyumu   her rolde öğrencileri motor ve yargıç aynı sıraya diziyor mu (Spearman; 1 = aynı sıra)
  - kappa            motorun her yargıçla karesel ağırlıklı Cohen kappası
  - eksik örtüşmesi  motorun ilk 5 eksiği ile yargıçların 'kritik eksik' listelerinin birleşimi
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).parent
ROLLER = ("ai", "backend", "it_destek")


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
    ra, rb = siralar(a), siralar(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    pay = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    payda = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return pay / payda if payda else float("nan")


def kappa(a, b, k=5):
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


def main(motor_yolu):
    motor = {s["ogrenci_id"]: s for s in json.load(open(motor_yolu, encoding="utf-8"))["ogrenciler"]}
    yargiclar = {}
    for f in sorted((KOK / "ogrenci" / "yargic_etiketleri").glob("*.json")):
        y = json.load(open(f, encoding="utf-8"))
        yargiclar[y.get("degerlendiren_model") or f.stem] = {e["ogrenci_id"]: e["roller"] for e in y["etiketler"]}
    adlar = list(yargiclar)
    print("Yargıçlar:", ", ".join(adlar))
    print(f"\n{'öğrenci':8s} {'rol':10s} motor(oran) " + " ".join(f"{a[:8]:>8s}" for a in adlar) + "  ort  fark")
    m_puan, ort_puan, fark = [], [], []
    for oid in motor:
        for rol in ROLLER:
            mp = motor[oid]["roller"][rol]["puan"]
            yp = [yargiclar[a][oid][rol]["puan"] for a in adlar]
            ort = sum(yp) / len(yp)
            m_puan.append(mp)
            ort_puan.append(ort)
            fark.append(mp - ort)
            print(f"{oid:8s} {rol:10s} {mp:2d} ({motor[oid]['roller'][rol]['karsilama']:.2f})  "
                  + " ".join(f"{p:8d}" for p in yp) + f"  {ort:3.1f}  {mp - ort:+.1f}")
    n = len(fark)
    print(f"\nOrtalama fark (motor - yargıç): {sum(fark) / n:+.2f}   ortalama mutlak fark: {sum(abs(x) for x in fark) / n:.2f}")
    print(f"Tam isabet (yargıç ortalamasına 0.5'ten yakın): {sum(abs(x) <= 0.5 for x in fark)}/{n}")
    for a in adlar:
        yp = [yargiclar[a][oid][rol]["puan"] for oid in motor for rol in ROLLER]
        print(f"Kappa motor vs {a}: {kappa(m_puan, yp):.2f}")
    print("\nSıralama uyumu (rol içinde 5 öğrenci, motorun karşılama ORANI vs yargıç ortalaması):")
    for rol in ROLLER:
        oran = [motor[o]["roller"][rol]["karsilama"] for o in motor]
        ort = [sum(yargiclar[a][o][rol]["puan"] for a in adlar) / len(adlar) for o in motor]
        print(f"  {rol:10s} Spearman = {spearman(oran, ort):.2f}")

    print("\nEksik örtüşmesi (sadece yargıç ortalaması >= 2 olan, yani eksik listesinin anlamlı olduğu durumlar):")
    for oid in motor:
        for rol in ROLLER:
            ort = sum(yargiclar[a][oid][rol]["puan"] for a in adlar) / len(adlar)
            if ort < 2:
                continue
            m5 = [e["beceri"] for e in motor[oid]["roller"][rol]["kritik_eksikler"][:5]]
            ybir = set().union(*(yargiclar[a][oid][rol].get("kritik_eksikler", []) for a in adlar))
            ortak = [b for b in m5 if b in ybir]
            print(f"  {oid}/{rol}: ortak={ortak}  sadece motor={[b for b in m5 if b not in ybir]}  "
                  f"sadece yargıç={sorted(ybir - set(m5))}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(KOK / "cikti" / "motor_v0_sonuc.json"))
