"""Öğrenci dosyasından KÖR etiketleme paketi üretir (başka bir modele ya da insana verilecek).

Kör ne demek: değerlendiren, öğrenciyi üretirken kullanılan bilgileri GÖRMEZ.
Çıkarılanlar: gizli_degiskenler, arketip_karisimi, ozel_tipler, ozet (yazarın yorumu), hedef_roller,
              altin_kanitlar (bizim doğru cevabımız), uzman_etiketi.
Eklenenler: transkriptte ders adı ve AKTS (kod tek başına anlamsız), not ölçeği, ana rollerin ilan özeti.

Kullanım (proje kökünden): python -m kariyer.etiketleme [girdi.json] [cikti.json]
Varsayılan: veri/ogrenci/altin_tohum.json -> veri/ogrenci/etiketleme_paketi.json
Prompt: belgeler/etiketleme_promptu.txt (yerel dosya; depoda yok)
"""
import json
import sys
from collections import Counter
from pathlib import Path

from kariyer import ALTIN_TOHUM, DERSLER, ETIKET_PAKETI, ILANLAR, oku
GIZLENEN = {"gizli_degiskenler", "arketip_karisimi", "ozel_tipler", "ozet", "hedef_roller", "altin_kanitlar",
            "uzman_etiketi", "tur", "kurgusal", "yonelim", "uyanis_yariyili"}
ROL_ADI = {"ai": "Yapay zekâ (AI) mühendisi", "backend": "Backend geliştirici", "it_destek": "IT destek uzmanı"}


def pazar_ozeti(ilanlar):
    """Her ana rol için junior/intern düzeyine en yakın beklentiyi göstermek üzere en sık 'must' teknik beceriler."""
    ozet = {}
    for rol in ROL_ADI:
        secili = [i for i in ilanlar if i["rol"] == rol and i.get("bilgi_yogunlugu") != "dusuk"]
        must, nice = Counter(), Counter()
        for i in secili:
            for r in i["gereksinimler"]:
                if r["kategori"] == "yumusak" or r.get("alternatif_grubu"):
                    continue
                (must if r["oncelik"] == "must" else nice)[r["beceri"]] += 1
        seviye = Counter(i["seviye"] for i in secili)
        ozet[rol] = {
            "rol": ROL_ADI[rol],
            "ilan_sayisi": len(secili),
            "ilan_seviye_dagilimi": dict(seviye),
            "en_sik_zorunlu_beceriler": [f"{b} ({n}/{len(secili)} ilan)" for b, n in must.most_common(15) if n >= 2],
            "sik_tercih_sebepleri": [f"{b} ({n})" for b, n in nice.most_common(6) if n >= 2],
        }
    return ozet


def main(girdi, cikti, secili=None):
    dersler = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    ilanlar = oku(ILANLAR)["ilanlar"]
    veri = json.load(open(girdi, encoding="utf-8"))

    ogrenciler = []
    for o in (secili if secili is not None else veri["ogrenciler"]):
        k = {a: v for a, v in o.items() if a not in GIZLENEN}
        b = json.loads(json.dumps(k["belgeler"]))
        for s in b["transkript"]:
            d = dersler[s["ders_kodu"]]
            s["ders_adi"] = d["ad"]
            s["akts"] = d["akts"]
            s["zorunlu_mu"] = d["tur"] == "Zorunlu"
        k["belgeler"] = b
        ogrenciler.append(k)

    paket = {
        "aciklama": "Kör etiketleme paketi. Öğrenciler kurgusaldır. Sadece belgeler vardır.",
        "bolum": "Bilgisayar Mühendisliği (Türkiye, 4 yıllık lisans, 8 yarıyıl)",
        "degerlendirme_tarihi": "2026-12-09",
        "not_olcegi": {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0, "FD": 0.5,
                       "FF": "0 (kaldı)", "DZ": "devamsızlıktan kaldı", "G": "staj başarılı"},
        "ders_notu": "Kalınan ders tekrar alındıysa transkriptte iki satır görünür; son satır geçerlidir. "
                     "200 = Staj I, 300 = Staj II.",
        "github_alanlari": "commit_sayisi: depodaki toplam; kendi_commit_sayisi: öğrencinin kendisi; aktif_hafta: commit atılan hafta sayısı; "
                           "ai_uretim_izi: kodun yapay zekâ aracıyla toplu üretildiğine dair iz (yok/olasi/belirgin).",
        "pazar_ozeti": pazar_ozeti(ilanlar),
        "ogrenciler": ogrenciler,
    }
    Path(cikti).write_text(json.dumps(paket, ensure_ascii=False, indent=1), encoding="utf-8")

    metin = json.dumps(ogrenciler, ensure_ascii=False)
    sizinti = [f"alan:{a}" for o in ogrenciler for a in o if a in GIZLENEN]
    sizinti += [t for t in ("teorik_akademisyen", "dengeli_yildiz", "alayli_pratikci", "tutorial_avcisi", "gec_uyanan",
                            "yanlis_yone", "matematik_temeli", "kodlama_pratigi", "kod_hijyeni", "erteleme", "yonelim", "vibe_coder", "arketip",
                            "altin_kanit") if t in metin]
    print(f"{len(ogrenciler)} öğrenci -> {cikti}")
    print("SIZINTI KONTROLÜ:", "temiz" if not sizinti else f"DİKKAT, pakette geçiyor: {sizinti}")
    return 1 if sizinti else 0


def parcala(girdi, boyut):
    """Büyük öğrenci dosyasını yargıçlara verilecek boyutta kör paketlere böler -> veri/ogrenci/etiketleme_paketleri/."""
    hedef = ETIKET_PAKETI.parent / "etiketleme_paketleri"
    hedef.mkdir(exist_ok=True)
    ogr = json.load(open(girdi, encoding="utf-8"))["ogrenciler"]
    hata = 0
    for i in range(0, len(ogr), boyut):
        hata += main(girdi, hedef / f"paket_{i // boyut + 1:02d}.json", ogr[i:i + boyut])
    return 1 if hata else 0


if __name__ == "__main__":
    if "--parca" in sys.argv:          # python -m kariyer.etiketleme veri/ogrenci/sentetik.json --parca 25
        sys.exit(parcala(sys.argv[1], int(sys.argv[sys.argv.index("--parca") + 1])))
    g = sys.argv[1] if len(sys.argv) > 1 else str(ALTIN_TOHUM)
    c = sys.argv[2] if len(sys.argv) > 2 else str(ETIKET_PAKETI)
    sys.exit(main(g, c))
