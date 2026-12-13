"""ML karar modeli (Faz 8): öğrencinin kanıtlarından rol başına 0-4 hazırlık puanını ÖĞRENİR.

Benzetme: motor (formül) kurallara göre karar veren stajyer; bu model ise yargıçların verdiği yüzlerce puandan
"hangi işaret puanı ne kadar etkiliyor" sorusunu kendisi öğrenen deneyimli göz. Motor silinmez; alarm olarak kalır.

Akış:
  1. Özellikler   her (öğrenci, rol) için sayılar: motorun karşılama oranları, rol becerilerinin seviyeleri,
                  kanıt kaynağı sayıları, AGNO, sınıf. (Kanıtlar kural çıkarıcıdan gelir; gerçek hayattaki gibi.)
  2. Etiket       yargıç (Gemini) puanı. Formül ya da üreteç DEĞİL (CLAUDE.md kararı).
  3. Model        LightGBM; "kanıt artınca puan düşemez" kuralı monotonluk kısıtıyla garanti edilir.
  4. Test         5 katlı çapraz doğrulama; bir öğrencinin 3 rolü hep aynı katta (sızıntıyı önler).

Kullanım (proje kökünden):
  python -m kariyer.model degerlendir     çapraz doğrulama + motor ve basit kalibrasyonla karşılaştırma
  python -m kariyer.model egit            bütün veriyle eğitip cikti/model/ altına kaydeder
  python -m kariyer.model altin           kaydedilen modeli 5 altın tohumda dener (yargıç ortalamasıyla)
  Hepsine --okuyucu qwen3_8b eklenebilir: serbest metni yerel LLM de okur (varsayılan: kural).
Gerekli kütüphaneler: requirements.txt (numpy, scikit-learn, lightgbm)
"""
import glob
import json
import sys
from collections import Counter, defaultdict

import numpy as np
from lightgbm import LGBMRegressor
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import GroupKFold

from kariyer import ANA_ROLLER, CIKTI, DERSLER, ILANLAR, OGRENCI_DIZIN, oku
from kariyer import motor
from kariyer.degerlendirme import kappa

# Okuyucu seçimi: "kural" (varsayılan) ya da "qwen3_8b" (serbest metni yerel LLM de okur). Komut satırında --okuyucu ile.
OKUYUCU = "qwen3_8b"   # varsayılan: kural + yerel qwen3 (2026-12-13; "kural" çıktıları kaldırıldı)


def kanit_dosyasi(okuyucu=None):
    return CIKTI / f"sentetik_cikarilan_{okuyucu or OKUYUCU}.json"
YARGIC_DIZIN = OGRENCI_DIZIN / "yargic_etiketleri"
MODEL_DIZIN = CIKTI / "model"                     # yerelde eğitilen model (git dışı)
DAGITIM_MODEL_DIZIN = CIKTI.parent / "model"      # depoyla gelen model: SADECE sentetik veriyle eğitildi (gerçek veri içermez)


def model_dosyasi():
    """Yerelde eğitilmiş model varsa onu, yoksa depoyla gelen dağıtım modelini kullan."""
    yerel = MODEL_DIZIN / "karar_modeli.txt"
    return yerel if yerel.exists() else DAGITIM_MODEL_DIZIN / "karar_modeli.txt"


EGITIM_TABLOSU = CIKTI.parent / "veri" / "egitim_verisi.csv"


def tablo_disa_aktar():
    """Modelin eğitildiği tabloyu (SADECE kurgusal öğrenciler, insan etiketi YOK) CSV olarak yazar -> veri/egitim_verisi.csv.
    Her satır: kurgusal öğrenci × rol, motorun ölçtüğü 31 sayı, LLM yargıç puanı ve eğitim ağırlığı."""
    import csv
    satirlar, X, y, w = veri_hazirla(insan=False)
    assert not any(s["ogrenci_id"].startswith("gercek_") for s in satirlar)
    with open(EGITIM_TABLOSU, "w", newline="", encoding="utf-8") as f:
        yaz = csv.writer(f)
        yaz.writerow(["ogrenci_id", "rol", *ADLAR, "yargic_puani", "agirlik"])
        for s, xi, yi, wi in zip(satirlar, X, y, w):
            yaz.writerow([s["ogrenci_id"], s["rol"], *[round(float(v), 4) for v in xi], round(float(yi), 2), wi])
    print(f"{len(y)} satır -> veri/egitim_verisi.csv")


def tablodan_egit():
    """Depodaki eğitim tablosundan modeli yeniden eğitir (belge okumadan, saniyeler sürer) -> model/"""
    import csv
    with open(EGITIM_TABLOSU, encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    X = np.array([[float(x[a]) for a in ADLAR] for x in r])
    y = np.array([float(x["yargic_puani"]) for x in r])
    w = np.array([float(x["agirlik"]) for x in r])
    gruplar = np.array([x["ogrenci_id"] for x in r])
    tahmin = np.zeros(len(y))
    for e, te in GroupKFold(n_splits=KAT_SAYISI).split(X, y, gruplar):
        tahmin[te] = yeni_model().fit(X[e], y[e], sample_weight=w[e]).predict(X[te])
    o = olcutler(yuvarla(tahmin), yuvarla(y))
    print(f"Tablo: {len(set(gruplar))} kurgusal öğrenci, {len(y)} satır. Çapraz doğrulama: birebir %{100 * o['birebir']:.0f}, "
          f"±1 %{100 * o['pm1']:.0f}, kappa {o['kappa']:.2f}, ort. hata {o['mae']:.2f}")
    m = yeni_model().fit(X, y, sample_weight=w)
    DAGITIM_MODEL_DIZIN.mkdir(exist_ok=True)
    m.booster_.save_model(str(DAGITIM_MODEL_DIZIN / "karar_modeli.txt"))
    print("Model kaydedildi -> model/karar_modeli.txt")


def dagitim_modeli():
    """Depoya konacak modeli üretir: insan etiketleri HARİÇ (gizlilik), aynı ağırlıklarla. -> model/"""
    satirlar, X, y, w = veri_hazirla(insan=False)
    m = yeni_model().fit(X, y, sample_weight=w)
    DAGITIM_MODEL_DIZIN.mkdir(exist_ok=True)
    m.booster_.save_model(str(DAGITIM_MODEL_DIZIN / "karar_modeli.txt"))
    (DAGITIM_MODEL_DIZIN / "ozellikler.json").write_text(json.dumps(
        {"ozellikler": ADLAR, "monotonluk": OZELLIKLER, "egitim_satiri": len(y), "egitim_ogrenci": len({s["ogrenci_id"] for s in satirlar}),
         "etiket": "LLM yargıç (Gemini) puanları; SADECE kurgusal (sentetik) öğrenciler", "agirlik": AGIRLIK}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"Dağıtım modeli {len(y)} satırla eğitildi -> model/karar_modeli.txt")
    return m
KAT_SAYISI = 5
TOHUM = 20261210
KATSAYI = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0, "DZ": 0.0}
KAYNAKLAR = ["github", "staj", "proje", "sertifika", "deneyim", "hoca"]

# Özellik adı -> monotonluk (+1: artınca tahmin düşemez, 0: serbest)
OZELLIKLER = {
    "karsilama": 1, "cekirdek": 1, "stack": 1, "kapi": 1,
    "ilan1": 1, "ilan2": 1, "ilan3": 1, "ham1": 1,
    "ayirt_en_yuksek": 1, "ayirt_toplam": 1, "rol_seviye2_sayisi": 1, "rol_seviye3_sayisi": 1,
    # 8.5: rolü ayıran becerilerin türe göre ayrımı (dil / alan bilgisi / araç-framework)
    "ayirt_dil": 1, "ayirt_alan": 1, "ayirt_alan_en_yuksek": 1, "ayirt_arac": 1,
    # Tutarlılık (kullanıcı fikri 2026-12-12): staj/CV/proje "bu beceriyi yaptım" diyorsa, ilgili derslerin notu bunu
    # destekliyor mu? Ağırlığını kural değil model öğrenir. Teyit artınca puan düşemez, çelişki artınca yükselemez.
    "iddia_ders_teyit_orani": 1, "iddia_ders_celiski": -1, "iddia_bagimsiz_teyit_orani": 1,
    **{f"kanit_{k}": 1 for k in KAYNAKLAR},
    "cv_beyan_sayisi": 0, "agno": 1, "tamamlanan_yariyil": 0,
    "rol_ai": 0, "rol_backend": 0, "rol_it_destek": 0,
}
ADLAR = list(OZELLIKLER)

# İlan kategorisi -> ayırt edici beceri türü
TUR = {"dil": "dil", "kavram": "alan", "mimari": "alan", "alan_bilgisi": "alan", "yumusak": "alan",
       "framework": "arac", "kutuphane": "arac", "arac": "arac", "platform": "arac"}


IDDIA_KAYNAKLARI = {"staj", "cv_beyani", "proje", "deneyim"}     # öğrencinin kendi anlattığı (doğrulanmamış) kaynaklar
BAGIMSIZ_KAYNAKLAR = {"github", "sertifika", "hoca"}             # dışarıdan görülebilen/doğrulanabilen kaynaklar


def beceri_dersleri():
    """beceri -> o beceriyi öğreten dersler (ders_beceri_eslesme.json)."""
    from kariyer import ESLEME
    out = defaultdict(set)
    for d in oku(ESLEME)["dersler"]:
        for e in d.get("eslesmeler", []):
            out[e["beceri"]].add(d["kod"])
    return out


def tutarlilik(ogrenci, rol_alan_becerileri, ders_haritasi):
    """Rolün alan becerilerinde iddia kaynaklı (staj/CV/proje) seviye 2+ kanıtlar için:
    - ders teyidi: ilgili derslerden en az biri alınmış ve notu BB (3,0) ve üstü
    - ders çelişkisi: ilgili dersler alınmış ama en iyi not CC (2,0) ve altı ("defterde abartma" ihtimali)
    - bağımsız teyit: aynı beceri GitHub/sertifika/hoca kaynağından da kanıtlı"""
    son = {}
    for s in sorted(ogrenci["belgeler"]["transkript"], key=lambda x: x["alindigi_yariyil"] or 0):
        son[s["ders_kodu"]] = s["not"]
    kaynak = defaultdict(set)
    for k in ogrenci["altin_kanitlar"]:
        if k["seviye"] >= 2:
            kaynak[k["beceri"]].add(k["kaynak_turu"])
    iddia = [b for b in rol_alan_becerileri if kaynak[b] & IDDIA_KAYNAKLARI]
    teyit = celiski = bagimsiz = 0
    for b in iddia:
        notlar = [KATSAYI[son[d]] for d in ders_haritasi.get(b, ()) if son.get(d) in KATSAYI]
        if notlar and max(notlar) >= 3.0:
            teyit += 1
        elif notlar and max(notlar) <= 2.0:
            celiski += 1
        bagimsiz += bool(kaynak[b] & BAGIMSIZ_KAYNAKLAR)
    n = len(iddia)
    return (teyit / n if n else 0.0), celiski, (bagimsiz / n if n else 0.0)


def beceri_turleri(ilanlar):
    """Her beceri için ilanlarda en sık kullanılan kategoriye göre tür (dil/alan/arac)."""
    say = defaultdict(Counter)
    for i in ilanlar:
        for g in i["gereksinimler"]:
            say[g["beceri"]][g["kategori"]] += 1
    return {b: TUR.get(c.most_common(1)[0][0], "alan") for b, c in say.items()}


# ------------------------------------------------------------------ veri
def agno(ogrenci, dersler):
    if ogrenci.get("gno_belge") is not None:      # gerçek öğrenci: belgedeki resmi GNO (AKÜ baremi bizimkinden farklı)
        return float(ogrenci["gno_belge"])
    son = {}
    for s in sorted(ogrenci["belgeler"]["transkript"], key=lambda x: x["alindigi_yariyil"]):
        son[s["ders_kodu"]] = s["not"]
    pay = sum(KATSAYI[h] * float(dersler[k]["akts"]) for k, h in son.items() if h in KATSAYI)
    payda = sum(float(dersler[k]["akts"]) for k, h in son.items() if h in KATSAYI)
    return pay / payda if payda else 0.0


def ozellik_tablosu(ogrenci_yolu):
    """Öğrenci dosyasını (kanıtları altin_kanitlar alanında) motordan geçirir, (öğrenci, rol) satırları üretir."""
    ilanlar = oku(ILANLAR)["ilanlar"]
    dersler = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    roller = motor.rol_ilanlari(ilanlar)
    ayirt = motor.ayirt_edici_beceriler(roller)
    rol_becerileri = {r: {x["beceri"] for _, s in roller[r] for x in s} for r in ANA_ROLLER}
    tur = beceri_turleri(ilanlar)
    ders_haritasi = beceri_dersleri()
    sonuc = {s["ogrenci_id"]: s for s in motor.main(str(ogrenci_yolu), "model_ozellik", sessiz=True)}
    satirlar = []
    for o in oku(ogrenci_yolu)["ogrenciler"]:
        oid = o["ogrenci_id"]
        sev = {b: v["seviye"] for b, v in sonuc[oid]["beceri_seviyeleri"].items()}
        a = agno(o, dersler)
        for rol in ANA_ROLLER:
            r = sonuc[oid]["roller"][rol]
            ilan = [x["skor"] for x in r["en_uygun_ilanlar"]] + [0, 0, 0]
            rb = rol_becerileri[rol]
            kaynak = Counter(k["kaynak_turu"] for k in o["altin_kanitlar"] if k["beceri"] in rb)
            ay = [min(3.0, sev.get(b, 0)) for b in ayirt[rol]]
            ayt = defaultdict(list)
            for b in ayirt[rol]:
                ayt[tur.get(b, "alan")].append(min(3.0, sev.get(b, 0)))
            f = {
                "karsilama": r["karsilama"], "cekirdek": r["cekirdek_karsilama"] or 0, "stack": r["stack_karsilama"] or 0,
                "kapi": r["kapi_ortalama"], "ilan1": ilan[0], "ilan2": ilan[1], "ilan3": ilan[2],
                "ham1": max((x["ham_karsilama"] for x in r["en_uygun_ilanlar"]), default=0),
                "ayirt_en_yuksek": max(ay, default=0), "ayirt_toplam": sum(ay),
                "rol_seviye2_sayisi": sum(1 for b in rb if sev.get(b, 0) >= 2),
                "rol_seviye3_sayisi": sum(1 for b in rb if sev.get(b, 0) >= 3),
                "ayirt_dil": sum(ayt["dil"]), "ayirt_alan": sum(ayt["alan"]),
                "ayirt_alan_en_yuksek": max(ayt["alan"], default=0), "ayirt_arac": sum(ayt["arac"]),
                **dict(zip(("iddia_ders_teyit_orani", "iddia_ders_celiski", "iddia_bagimsiz_teyit_orani"),
                           tutarlilik(o, [b for b in ayirt[rol] if tur.get(b, "alan") == "alan"], ders_haritasi))),
                **{f"kanit_{k}": kaynak.get(k, 0) for k in KAYNAKLAR},
                "cv_beyan_sayisi": kaynak.get("cv_beyani", 0), "agno": a, "tamamlanan_yariyil": o["tamamlanan_yariyil"],
                "rol_ai": int(rol == "ai"), "rol_backend": int(rol == "backend"), "rol_it_destek": int(rol == "it_destek"),
            }
            satirlar.append({"ogrenci_id": oid, "rol": rol, "motor_puan": r["puan"], "ozellik": f})
    return satirlar


def yargic_etiketleri(desenler, onek="sen_"):
    """Yargıç dosyalarındaki puanları birleştirir -> {(öğrenci, rol): puan}.
    Aynı öğrenci birden çok kez puanlandıysa (yeniden puanlatma) ortalaması alınır; eğitim bu ortalamayı öğrenir."""
    etiket = defaultdict(list)
    for desen in desenler:
        for f in glob.glob(str(YARGIC_DIZIN / desen)):
            for e in oku(f)["etiketler"]:
                if e["ogrenci_id"].startswith(onek):
                    for rol in ANA_ROLLER:
                        etiket[(e["ogrenci_id"], rol)].append(e["roller"][rol]["puan"])
    return {k: sum(v) / len(v) for k, v in etiket.items()}


GEMINI = ["gemini*"]   # yalnızca sen_ önekli öğrenciler alınır (altın tohum dosyası dışarıda kalır)


def matris(satirlar):
    return np.array([[s["ozellik"][a] for a in ADLAR] for s in satirlar], dtype=float)


def yeni_model():
    return LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=7, min_child_samples=12,
                         subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                         monotone_constraints=[OZELLIKLER[a] for a in ADLAR], random_state=TOHUM, verbose=-1)


def yuvarla(x):
    return np.clip(np.rint(x), 0, 4).astype(int)


def olcutler(tahmin, gercek):
    t, g = np.asarray(tahmin), np.asarray(gercek)
    return {"birebir": float(np.mean(t == g)), "pm1": float(np.mean(np.abs(t - g) <= 1)),
            "kappa": kappa(list(t), list(g)), "mae": float(np.mean(np.abs(t - g))), "sapma": float(np.mean(t - g))}


def kanit_dosyalari():
    """Sentetik ana set + aktif öğrenme turları + gerçekçi sentetik turlar (cikti/<ad>_cikarilan_<okuyucu>.json)."""
    return ([kanit_dosyasi()] + sorted(CIKTI.glob(f"aktif_tur*_cikarilan_{OKUYUCU}.json"))
            + sorted(CIKTI.glob(f"gercekci_tur*_cikarilan_{OKUYUCU}.json")))


# Eğitim ağırlıkları (Faz 9.5, kullanıcı kararı: eski sentetik silinmez, ağırlığı azaltılır; gerçek insan etiketi en değerlisi)
AGIRLIK = {"eski_sentetik": 0.5, "gercekci_sentetik": 1.0, "insan": 10.0}
INSAN_ETIKETLERI = OGRENCI_DIZIN / "gercek" / "insan_etiketleri.json"
GERCEK_KANIT = OGRENCI_DIZIN / "gercek" / "sonuc" / "gercek_ogrenciler_cikarilan_qwen3_8b.json"


def satir_agirligi(oid):
    if oid.startswith("gercek_"):
        return AGIRLIK["insan"]
    n = int(oid.split("_")[1]) if oid.startswith("sen_") and oid.split("_")[1].isdigit() else 0
    return AGIRLIK["gercekci_sentetik"] if n >= 3001 else AGIRLIK["eski_sentetik"]


def insan_satirlari():
    """Gerçek gönüllü öğrencilerin kendi puanları (git dışı). Sadece sayılar okunur; özellikler yerel kanıt dosyasından."""
    if not (INSAN_ETIKETLERI.exists() and GERCEK_KANIT.exists()):
        return [], {}
    et = {(oid, r): v for oid, x in oku(INSAN_ETIKETLERI)["etiketler"].items() for r, v in x["roller"].items()}
    satir = [s for s in ozellik_tablosu(GERCEK_KANIT) if (s["ogrenci_id"], s["rol"]) in et]
    return satir, et


def veri_hazirla(insan=True):
    satirlar, gorulen = [], set()
    for d in kanit_dosyalari():                     # aynı öğrenci iki dosyada varsa (yeniden puanlatma) bir kez alınır
        for s in ozellik_tablosu(d):
            if (s["ogrenci_id"], s["rol"]) not in gorulen:
                gorulen.add((s["ogrenci_id"], s["rol"]))
                satirlar.append(s)
    etiket = yargic_etiketleri(GEMINI)
    satirlar = [s for s in satirlar if (s["ogrenci_id"], s["rol"]) in etiket]
    if insan:
        h, het = insan_satirlari()
        etiket.update(het)
        satirlar += h
    y = np.array([etiket[(s["ogrenci_id"], s["rol"])] for s in satirlar], dtype=float)
    w = np.array([satir_agirligi(s["ogrenci_id"]) for s in satirlar])
    return satirlar, matris(satirlar), y, w


# ------------------------------------------------------------------ komutlar
def degerlendir():
    satirlar, X, y_egitim, w = veri_hazirla()
    y = yuvarla(y_egitim)                           # ölçüm tam sayı puanla; eğitim (çift etiket varsa) ortalamayla
    gruplar = np.array([s["ogrenci_id"] for s in satirlar])
    print(f"Veri: {len(set(gruplar))} öğrenci x 3 rol = {len(y)} satır, {X.shape[1]} özellik. Etiket: Gemini.")
    print(f"Etiket dağılımı: {dict(sorted(Counter(y.tolist()).items()))}")
    tahmin = {"motor (formül)": np.zeros(len(y), int), "kalibrasyon (karşılama -> puan)": np.zeros(len(y), int),
              "LightGBM": np.zeros(len(y), int)}
    surekli = np.zeros(len(y))
    onem = np.zeros(X.shape[1])
    kf = GroupKFold(n_splits=KAT_SAYISI)
    for egitim, test in kf.split(X, y, gruplar):
        tahmin["motor (formül)"][test] = [satirlar[i]["motor_puan"] for i in test]
        iso = IsotonicRegression(y_min=0, y_max=4, out_of_bounds="clip").fit(X[egitim, 0], y[egitim])
        tahmin["kalibrasyon (karşılama -> puan)"][test] = yuvarla(iso.predict(X[test, 0]))
        m = yeni_model().fit(X[egitim], y_egitim[egitim], sample_weight=w[egitim])
        surekli[test] = m.predict(X[test])
        tahmin["LightGBM"][test] = yuvarla(surekli[test])
        onem += m.booster_.feature_importance(importance_type="gain")
    print(f"\n{KAT_SAYISI} katlı çapraz doğrulama (her öğrenci, modelin GÖRMEDİĞİ katta tahmin edildi):")
    print(f"  {'yöntem':34s} {'birebir':>8s} {'±1':>6s} {'kappa':>6s} {'ort.hata':>9s} {'sapma':>6s}")
    for ad, t in tahmin.items():
        o = olcutler(t, y)
        print(f"  {ad:34s} {o['birebir']:8.0%} {o['pm1']:6.0%} {o['kappa']:6.2f} {o['mae']:9.2f} {o['sapma']:+6.2f}")
    print("\n  Rol bazında (birebir / kappa):")
    for rol in ANA_ROLLER:
        i = [k for k, s in enumerate(satirlar) if s["rol"] == rol]
        parca = " | ".join(f"{ad.split(' ')[0]} {olcutler(t[i], y[i])['birebir']:.0%} / {olcutler(t[i], y[i])['kappa']:.2f}"
                           for ad, t in tahmin.items())
        print(f"    {rol:10s} {parca}")
    toplam = onem.sum() or 1
    print("\n  LightGBM'in en çok kullandığı işaretler (kazanç payı):")
    for a, v in sorted(zip(ADLAR, onem), key=lambda x: -x[1])[:10]:
        print(f"    {a:22s} %{100 * v / toplam:4.1f}")
    sonuc_dosyasi_yaz(satirlar, y, tahmin, surekli)
    hatali = [(satirlar[i]["ogrenci_id"], satirlar[i]["rol"], int(y[i]), int(tahmin["LightGBM"][i]), round(float(surekli[i]), 2))
              for i in np.argsort(-np.abs(surekli - y))[:8]]
    print("\n  LightGBM'in en çok yanıldığı 8 karar (öğrenci, rol, Gemini, model, ham tahmin) -> aktif öğrenme adayları:")
    for h in hatali:
        print("   ", h)


def karisiklik(tahmin, gercek):
    m = np.zeros((5, 5), int)
    for t, g in zip(tahmin, gercek):
        m[g][t] += 1
    return m


def sonuc_dosyasi_yaz(satirlar, y, tahmin, surekli):
    # GİZLİLİK: gerçek öğrenci satırları (insan etiketi) bu cikti/ dosyalarına YAZILMAZ; sadece sentetik öğrenciler
    secim = [i for i, s in enumerate(satirlar) if not s["ogrenci_id"].startswith("gercek_")]
    satirlar = [satirlar[i] for i in secim]
    y, surekli = y[secim], surekli[secim]
    tahmin = {k: v[secim] for k, v in tahmin.items()}
    """İnsan için: karışıklık tabloları + her öğrencinin 3 rolde Gemini / motor / model puanı (görülmemiş katta)."""
    ogr = {o["ogrenci_id"]: o for d in kanit_dosyalari() for o in oku(d)["ogrenciler"]}
    s = ["ML KARAR MODELİ: ÇAPRAZ DOĞRULAMA SONUÇLARI (her tahmin, modelin o öğrenciyi GÖRMEDİĞİ turda yapıldı)",
         "=" * 100, "Etiket = Gemini puanı. motor = formül. model = LightGBM (ham = yuvarlanmadan önceki değer).", ""]
    for ad in ("motor (formül)", "LightGBM"):
        m = karisiklik(tahmin[ad], y)
        s += [f"KARIŞIKLIK TABLOSU: {ad}  (satır = Gemini'nin puanı, sütun = {ad.split(' ')[0]} tahmini)",
              "            tahmin:  0    1    2    3    4   | toplam"]
        for g in range(5):
            s.append(f"   Gemini {g}:      " + " ".join(f"{m[g][t]:4d}" for t in range(5)) + f"   | {m[g].sum():4d}")
        s.append("")
    s += ["ÖĞRENCİ BAZINDA (görünür bilgiler + puanlar). İşaret: * model Gemini'den 1, ** 2+ puan farklı",
          f"{'öğrenci':9s}{'sınıf':>5s} {'hedef':10s} {'GitHub':7s}{'repo':>5s} {'staj':>4s} | " +
          " | ".join(f"{r:^22s}" for r in ANA_ROLLER), f"{'':47s}| " + " | ".join(f"{'Gem motor model (ham)':22s}" for _ in ANA_ROLLER)]
    idx = defaultdict(dict)
    for i, sa in enumerate(satirlar):
        idx[sa["ogrenci_id"]][sa["rol"]] = i
    for oid in sorted(idx):
        o = ogr[oid]
        b = o["belgeler"]
        hucre = []
        for rol in ANA_ROLLER:
            i = idx[oid][rol]
            fark = abs(int(tahmin["LightGBM"][i]) - int(y[i]))
            hucre.append(f"{int(y[i]):3d} {int(tahmin['motor (formül)'][i]):5d} {int(tahmin['LightGBM'][i]):5d} ({surekli[i]:4.1f}){'**' if fark >= 2 else ('* ' if fark else '  ')}")
        s.append(f"{oid:9s}{o['sinif']:5d} {o['hedef_roller'][0]:10s} {b['github']['durum']:7s}{len(b['github']['repolar']):5d} {len(b['staj']):4d} | " + " | ".join(hucre))
    (CIKTI / "model_sonuclari.txt").write_text("\n".join(s), encoding="utf-8-sig")
    yaz = {sa["ogrenci_id"] + "|" + sa["rol"]: {"gemini": int(y[i]), "motor": int(tahmin["motor (formül)"][i]),
           "model": int(tahmin["LightGBM"][i]), "ham": round(float(surekli[i]), 3), "ozellik": sa["ozellik"]}
           for i, sa in enumerate(satirlar)}
    (CIKTI / "model_capraz_tahmin.json").write_text(json.dumps(yaz, ensure_ascii=False, indent=1), encoding="utf-8")


def insan_testi():
    """Birini-dışarıda-bırak: her gerçek gönüllü için model O ÖĞRENCİ HARİÇ her şeyle eğitilir, sonra o öğrenci puanlanır.
    Sadece sayısal özet basılır (gizlilik)."""
    satirlar, X, y, w = veri_hazirla()
    oidler = sorted({s["ogrenci_id"] for s in satirlar if s["ogrenci_id"].startswith("gercek_")})
    if not oidler:
        print("İnsan etiketi yok.")
        return None
    tahmin, gercek = [], []
    for oid in oidler:
        i = np.array([s["ogrenci_id"] == oid for s in satirlar])
        m = yeni_model().fit(X[~i], y[~i], sample_weight=w[~i])
        tahmin += list(np.clip(m.predict(X[i]), 0, 4))
        gercek += list(y[i])
    t, g = np.array(tahmin), np.array(gercek)
    d = t - g
    print(f"İnsan etiketi testi (birini dışarıda bırak, {len(oidler)} öğrenci, {len(g)} karar): ortalama mutlak fark {np.abs(d).mean():.2f}, "
          f"en büyük {np.abs(d).max():.2f}, sapma {d.mean():+.2f}, 0,5'ten yakın {int((np.abs(d) <= 0.5).sum())}/{len(g)}")
    return float(np.abs(d).mean())


def egit():
    satirlar, X, y, w = veri_hazirla()
    m = yeni_model().fit(X, y, sample_weight=w)
    MODEL_DIZIN.mkdir(parents=True, exist_ok=True)
    m.booster_.save_model(str(MODEL_DIZIN / "karar_modeli.txt"))
    (MODEL_DIZIN / "ozellikler.json").write_text(json.dumps({"ozellikler": ADLAR, "monotonluk": OZELLIKLER,
                                                             "egitim_satiri": len(y), "etiket": "Gemini + insan (ağırlıklı)", "agirlik": AGIRLIK}, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    print(f"Model {len(y)} satırla eğitildi -> cikti/model/karar_modeli.txt")


def altin():
    import lightgbm as lgb
    booster = lgb.Booster(model_file=str(model_dosyasi()))
    yol = CIKTI / f"altin_tohum_cikarilan_{OKUYUCU}.json"
    satirlar = ozellik_tablosu(yol)
    t = booster.predict(matris(satirlar))
    ref = defaultdict(list)
    for f in ("gemini_9.12.2026-16.00.json", "GPT-6.json"):
        for e in oku(YARGIC_DIZIN / f)["etiketler"]:
            for rol in ANA_ROLLER:
                ref[(e["ogrenci_id"], rol)].append(e["roller"][rol]["puan"])
    print("Altın tohumlar (model bu öğrencileri hiç görmedi). Referans = Gemini ve GPT ortalaması.")
    print(f"  {'öğrenci':8s} {'rol':10s} {'yargıç':>6s} {'motor':>6s} {'model':>6s} {'ham':>6s}")
    mp, md, yr = [], [], []
    for s, p in zip(satirlar, t):
        r = sum(ref[(s["ogrenci_id"], s["rol"])]) / 2
        mp.append(s["motor_puan"]); md.append(int(yuvarla(p))); yr.append(r)
        print(f"  {s['ogrenci_id']:8s} {s['rol']:10s} {r:6.1f} {s['motor_puan']:6d} {int(yuvarla(p)):6d} {p:6.2f}")
    for ad, v in (("motor", mp), ("model", md)):
        yakin = sum(abs(a - b) <= 0.5 for a, b in zip(v, yr))
        print(f"  {ad}: yargıç ortalamasına 0,5'ten yakın {yakin}/15, ortalama mutlak fark {np.mean(np.abs(np.array(v) - np.array(yr))):.2f}")


if __name__ == "__main__":
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    if "--okuyucu" in sys.argv:
        OKUYUCU = sys.argv[sys.argv.index("--okuyucu") + 1]
    print(f"Okuyucu: {OKUYUCU}")
    {"degerlendir": degerlendir, "egit": egit, "altin": altin, "insan": insan_testi, "dagitim": dagitim_modeli,
     "tablo": tablo_disa_aktar, "tablodan_egit": tablodan_egit}.get(komut, lambda: print(__doc__))()
