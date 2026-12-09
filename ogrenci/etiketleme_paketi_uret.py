"""Öğrenci dosyasından KÖR etiketleme paketi üretir (başka bir modele ya da insana verilecek).

Kör ne demek: değerlendiren, öğrenciyi üretirken kullanılan bilgileri GÖRMEZ.
Çıkarılanlar: gizli_degiskenler, arketip_karisimi, ozel_tipler, ozet (yazarın yorumu), hedef_roller,
              altin_kanitlar (bizim doğru cevabımız), uzman_etiketi.
Eklenenler: transkriptte ders adı ve AKTS (kod tek başına anlamsız), not ölçeği, ana rollerin ilan özeti.

Kullanım: python ogrenci/etiketleme_paketi_uret.py [girdi.json] [cikti.json]
Varsayılan: ogrenci/altin_tohum.json -> ogrenci/etiketleme_paketi.json
"""
import json
import sys
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GIZLENEN = {"gizli_degiskenler", "arketip_karisimi", "ozel_tipler", "ozet", "hedef_roller", "altin_kanitlar",
            "uzman_etiketi", "tur", "kurgusal"}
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


def main(girdi, cikti):
    dersler = {d["kod"]: d for d in json.load(open(KOK / "mufredat" / "aku_bilmuh_dersler.json", encoding="utf-8"))["dersler"]}
    ilanlar = json.load(open(KOK / "ilanlar.json", encoding="utf-8"))["ilanlar"]
    veri = json.load(open(girdi, encoding="utf-8"))

    ogrenciler = []
    for o in veri["ogrenciler"]:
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
                            "yanlis_yone", "matematik_temeli", "kod_hijyeni", "erteleme", "vibe_coder", "arketip",
                            "altin_kanit") if t in metin]
    print(f"{len(ogrenciler)} öğrenci -> {cikti}")
    print("SIZINTI KONTROLÜ:", "temiz" if not sizinti else f"DİKKAT, pakette geçiyor: {sizinti}")
    return 1 if sizinti else 0


if __name__ == "__main__":
    g = sys.argv[1] if len(sys.argv) > 1 else str(KOK / "ogrenci" / "altin_tohum.json")
    c = sys.argv[2] if len(sys.argv) > 2 else str(KOK / "ogrenci" / "etiketleme_paketi.json")
    sys.exit(main(g, c))
