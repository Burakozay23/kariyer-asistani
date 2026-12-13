"""Aktif öğrenme (Faz 8.6): modelin en çok şey öğreneceği yeni sentetik öğrencileri seçer.

Benzetme: öğretmen, öğrenciye zaten bildiği soruları değil, kararsız kaldığı ve yanıldığı türden soruları sorar.
Burada da önce geniş bir aday havuzu üretilir, model hepsine bakar; "öğretici" olanlar yargıca gönderilir.
Etiket (doğru cevap) yine yargıçtan gelir, seçim ölçütünden DEĞİL.

Seçim ölçütleri (her öğrenci × rol satırı için):
  kararsizlik  aynı veriyle farklı örneklemlerle eğitilen 10 modelin tahminleri ne kadar dağılıyor
  sinir        tahmin iki puanın tam ortasına (ör. 2,5) ne kadar yakın
  benzerlik    çapraz doğrulamada modelin yanıldığı satırlara ne kadar benziyor
  motor_fark   formül ile model farklı puan veriyor mu
  nadir        tahmin 3-4 mü (eğitimde az örnek var)

Kullanım (proje kökünden):
  python -m kariyer.aktif havuz [N]          N aday üretir (varsayılan 1500) + kural okuyucudan geçirir
  python -m kariyer.aktif sec [K] --tur N    en öğretici K öğrenciyi seçer (varsayılan 50; YENIDEN listesi dahil) -> veri/ogrenci/aktif_turN.json
  python -m kariyer.aktif paket --tur N      seçilenlerin qwen3 kanıtlarından sonra kör etiketleme paketleri
"""
import json
import random
import sys
from collections import Counter

import numpy as np
from sklearn.model_selection import GroupKFold

from kariyer import ANA_ROLLER, CIKTI, DERSLER, OGRENCI_DIZIN, oku, yaz_json
from kariyer import cikarici, etiketleme, model as M, uretec
from kariyer import uretec_ayarlari as A

TUR = 1                             # komut satırında --tur N
HAVUZ = OGRENCI_DIZIN / "aktif_havuz.json"
TOHUM = 20261211
ILK_NO = 1001                       # havuz: sen_1001-2500 (mevcut sen_0001-0150 ile çakışmaz)
# Yeniden puanlatma (kullanıcı isteği 2026-12-11): modelin turlar boyunca inatla "yanıldığı" öğrenciler.
# Yargıç kendisi mi tutarsız, görmek için yeni öğrencilerin arasına karışık sırada, kör olarak tekrar konur.
YENIDEN = {2: ["sen_0118", "sen_0132", "sen_0121", "sen_0100"]}


def secilen_yolu(tur=None):
    return OGRENCI_DIZIN / f"aktif_tur{tur or TUR}.json"


def onceki_secilenler():
    return {o["ogrenci_id"] for y in OGRENCI_DIZIN.glob("aktif_tur*.json") if y != secilen_yolu()
            for o in oku(y)["ogrenciler"]}
TOPLULUK = 10
ROL_TAVANI = 0.45                   # seçilenlerin en fazla %45'i aynı rolden gelsin (çeşitlilik)


def havuz(n):
    rng = random.Random(TOHUM)
    k = len(A.GIZLI)
    m = [[1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    for (a, b), r in A.KORELASYON.items():
        i, j = A.GIZLI.index(a), A.GIZLI.index(b)
        m[i][j] = m[j][i] = r
    L = uretec.cholesky(m)
    mufredat = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    ogr = [uretec.ogrenci_uret(rng, ILK_NO + i, L, mufredat) for i in range(n)]
    yaz_json(HAVUZ, {"sema_versiyonu": "ogrenci-0.2", "tur": "sentetik", "uretec_tohum": TOHUM,
                     "aciklama": f"KURGUSAL aktif öğrenme aday havuzu (tur {TUR}). Etiketlenmez; içinden seçilir.",
                     "ogrenciler": ogr})
    print(f"{n} aday -> {HAVUZ.name}")
    cikarici.calistir(str(HAVUZ), None, llmsiz=True)


def topluluk_tahmin(X, y, Xh, gruplar):
    """10 modelin (öğrenci bazında yeniden örneklenmiş) tahminleri -> ortalama ve dağılım."""
    rng = np.random.default_rng(TOHUM)
    ogr = np.unique(gruplar)
    t = []
    for _ in range(TOPLULUK):
        sec = set(rng.choice(ogr, size=len(ogr), replace=True))
        i = np.array([g in sec for g in gruplar])
        t.append(M.yeni_model().fit(X[i], y[i]).predict(Xh))
    t = np.array(t)
    return t.mean(0), t.std(0)


def hata_satirlari(X, y, gruplar):
    """Çapraz doğrulamada modelin 1+ puan yanıldığı satırlar."""
    s = np.zeros(len(y))
    for e, te in GroupKFold(n_splits=M.KAT_SAYISI).split(X, y, gruplar):
        s[te] = M.yeni_model().fit(X[e], y[e]).predict(X[te])
    return np.abs(M.yuvarla(s) - y) >= 1


def sec(k):
    M.OKUYUCU = "qwen3_8b"
    tekrar = YENIDEN.get(TUR, [])
    k -= len(tekrar)
    eski = onceki_secilenler()
    satirlar, X, y, _ = M.veri_hazirla(insan=False)
    gruplar = np.array([s["ogrenci_id"] for s in satirlar])
    rol = np.array([s["rol"] for s in satirlar])
    hs = M.ozellik_tablosu(CIKTI / "aktif_havuz_cikarilan_kural.json")
    Xh = M.matris(hs)
    rolh = np.array([s["rol"] for s in hs])
    ort, dag = topluluk_tahmin(X, y, Xh, gruplar)
    motor = np.array([s["motor_puan"] for s in hs])

    hata = hata_satirlari(X, y, gruplar)
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z, Zh = (X - mu) / sd, (Xh - mu) / sd
    benz = np.zeros(len(hs))
    for r in ANA_ROLLER:
        h = Z[(rol == r) & hata]
        i = np.where(rolh == r)[0]
        if len(h):
            d = np.sqrt(((Zh[i, None, :] - h[None, :, :]) ** 2).sum(-1)).min(1)
            benz[i] = np.exp(-d / np.sqrt(X.shape[1]))
    sinir = 0.5 - np.abs((ort - np.floor(ort)) - 0.5)
    motor_fark = (np.abs(M.yuvarla(ort) - motor) >= 1).astype(float)
    nadir = (ort >= 2.5).astype(float)

    def z(v):
        return (v - v.mean()) / (v.std() + 1e-9)
    puan = z(dag) + z(sinir) + z(benz) + 0.5 * motor_fark + 0.5 * nadir

    # öğrenci puanı = en öğretici rol satırı
    en = {}
    for i, s in enumerate(hs):
        o = s["ogrenci_id"]
        if o not in en or puan[i] > puan[en[o]]:
            en[o] = i
    sirali = sorted(en.items(), key=lambda x: -puan[x[1]])
    secilen, rol_say = [], Counter()
    for o, i in sirali:
        if o in eski:
            continue
        if rol_say[hs[i]["rol"]] >= ROL_TAVANI * k:
            continue
        secilen.append((o, i))
        rol_say[hs[i]["rol"]] += 1
        if len(secilen) == k:
            break

    havuz_ogr = {o["ogrenci_id"]: o for o in oku(HAVUZ)["ogrenciler"]}
    ogr = [havuz_ogr[o] for o, _ in secilen]
    if tekrar:
        ana = {o["ogrenci_id"]: o for o in oku(OGRENCI_DIZIN / "sentetik.json")["ogrenciler"]}
        ogr += [ana[o] for o in tekrar]
        random.Random(TOHUM + TUR).shuffle(ogr)     # kör: yargıç hangisinin tekrar olduğunu sıradan anlayamasın
    SECILEN = secilen_yolu()
    yaz_json(SECILEN, {"sema_versiyonu": "ogrenci-0.2", "tur": "sentetik", "uretec_tohum": TOHUM,
                       "aciklama": f"KURGUSAL. Aktif öğrenme turu {TUR}: havuzdan modelin en kararsız/yanılmaya yatkın olduğu öğrenciler." + (f" Ayrıca yeniden puanlatma: {', '.join(tekrar)}." if tekrar else ""),
                       "ogrenciler": ogr})

    s = [f"AKTİF ÖĞRENME TURU {TUR}: {len(hs) // 3} adaydan {len(secilen)} öğrenci seçildi"
         + (f" + {len(tekrar)} yeniden puanlatma ({', '.join(tekrar)})" if tekrar else ""), "=" * 90,
         f"Önceki turlarda seçilip dışarıda bırakılan: {len(eski)}",
         f"Eğitim verisi: {len(set(gruplar))} öğrenci, {len(y)} karar. Topluluk: {TOPLULUK} model.",
         f"En öğretici rol dağılımı: {dict(rol_say)}",
         f"Tahmini puan dağılımı (seçilen satır): {dict(sorted(Counter(M.yuvarla(ort[[i for _, i in secilen]]).tolist()).items()))}",
         f"Havuz geneli tahmini puan dağılımı: {dict(sorted(Counter(M.yuvarla(ort).tolist()).items()))}", "",
         f"{'öğrenci':9s} {'rol':10s} {'tahmin':>6s} {'dağılım':>8s} {'sınır':>6s} {'benzer':>7s} {'motor':>6s} {'arketip (baskın)':22s} sınıf"]
    for o, i in secilen:
        x = havuz_ogr[o]
        b = max(x["arketip_karisimi"], key=x["arketip_karisimi"].get)
        s.append(f"{o:9s} {hs[i]['rol']:10s} {ort[i]:6.2f} {dag[i]:8.2f} {sinir[i]:6.2f} {benz[i]:7.2f} {motor[i]:6d} {b:22s} {x['sinif']}")
    (CIKTI / f"aktif_tur{TUR}_secim.txt").write_text("\n".join(s), encoding="utf-8-sig")
    print("\n".join(s[:6]))
    print(f"yazıldı: {SECILEN.name}, cikti/aktif_tur{TUR}_secim.txt")


def paket():
    hedef = etiketleme.ETIKET_PAKETI.parent / "etiketleme_paketleri"
    hedef.mkdir(exist_ok=True)
    SECILEN = secilen_yolu()
    ogr = oku(SECILEN)["ogrenciler"]
    mevcut = len(list(hedef.glob("paket_*.json")))
    hata = 0
    for n, i in enumerate(range(0, len(ogr), 25), mevcut + 1):
        hata += etiketleme.main(str(SECILEN), hedef / f"paket_{n:02d}.json", ogr[i:i + 25])
    return 1 if hata else 0


if __name__ == "__main__":
    if "--tur" in sys.argv:
        i = sys.argv.index("--tur")
        TUR = int(sys.argv[i + 1])
        del sys.argv[i:i + 2]
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    sayi = int(sys.argv[2]) if len(sys.argv) > 2 else None
    if komut == "havuz":
        havuz(sayi or 1500)
    elif komut == "sec":
        sec(sayi or 50)
    elif komut == "paket":
        sys.exit(paket())
    else:
        print(__doc__)
