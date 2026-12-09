"""AKÜ Bilgisayar Mühendisliği ders bilgilerini herkese açık Bologna Bilgi Paketi'nden çeker.

Kaynak: https://obs.aku.edu.tr/oibs/bologna/ (giriş/şifre GEREKMEZ, OBS öğrenci paneli değildir).
Çıktı: veri/mufredat/aku_bilmuh_dersler.json

Kişisel veri tutmamak için dersi veren / koordinatör / yardımcı adları KAYDEDİLMEZ.
Sunucuyu yormamak için istekler arasında bekler.

Kullanım (proje kökünden): python araclar/mufredat_cek.py
"""
import json
import re
import sys
import time
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

TABAN = "https://obs.aku.edu.tr/oibs/bologna/"
PROGRAM_ID = "422330"  # Mühendislik Fakültesi / Bilgisayar Mühendisliği
BEKLEME_SN = 0.7
CIKTI = Path(__file__).resolve().parent.parent / "veri" / "mufredat" / "aku_bilmuh_dersler.json"


def getir(yol):
    istek = urllib.request.Request(TABAN + yol, headers={"User-Agent": "Mozilla/5.0 (mufredat-okuyucu)"})
    with urllib.request.urlopen(istek, timeout=30) as yanit:
        return yanit.read().decode("utf-8", errors="replace")


class TabloAyristirici(HTMLParser):
    """HTML'deki tabloları [tablo][satır][hücre] metni olarak toplar; ayrıca düz metin satırları tutar."""

    BLOK = {"div", "p", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "table", "span"}

    def __init__(self):
        super().__init__()
        self.tablolar, self._yigin = [], []
        self.satirlar, self._metin = [], []
        self._atla = 0
        self.onclick_satirlari = []  # (satir_indeksi, ders_id)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self._atla += 1
        if tag == "table":
            self._yigin.append([])
        elif tag == "tr" and self._yigin:
            self._yigin[-1].append([])
        elif tag in ("td", "th") and self._yigin and self._yigin[-1]:
            self._yigin[-1][-1].append("")
        m = re.search(r"prolizOpenCourseDetails\((\d+)\)", a.get("onclick") or "")
        if m and self._yigin and self._yigin[-1]:
            self._yigin[-1][-1].append(("ID", m.group(1)))
        if tag in self.BLOK:
            self._satir_bitir()

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._atla -= 1
        if tag == "table" and self._yigin:
            self.tablolar.append(self._yigin.pop())
        if tag in self.BLOK or tag in ("td", "th"):
            self._satir_bitir()

    def handle_data(self, data):
        if self._atla:
            return
        self._metin.append(data)
        if self._yigin and self._yigin[-1] and self._yigin[-1][-1]:
            hucre = self._yigin[-1][-1]
            # ID kayıtlarını atlayıp son metin hücresine ekle
            for i in range(len(hucre) - 1, -1, -1):
                if isinstance(hucre[i], str):
                    hucre[i] += data
                    break

    def _satir_bitir(self):
        s = " ".join("".join(self._metin).split())
        if s:
            self.satirlar.append(s)
        self._metin = []


def ayristir(html):
    p = TabloAyristirici()
    p.feed(html)
    p._satir_bitir()
    return p


def temizle(hucre):
    return [" ".join(c.split()) if isinstance(c, str) else c for c in hucre]


def ders_listesi():
    p = ayristir(getir(f"progCourses.aspx?lang=tr&curSunit={PROGRAM_ID}"))
    dersler, yariyil = [], None
    for tablo in p.tablolar:
        for satir in tablo:
            hucreler = temizle(satir)
            metin = " ".join(c for c in hucreler if isinstance(c, str))
            m = re.search(r"(\d+)\.\s*Yarıyıl Ders Planı", metin)
            if m:
                yariyil = int(m.group(1))
                continue
            idler = [c[1] for c in hucreler if isinstance(c, tuple)]
            if not idler:
                continue
            yazilar = [c for c in hucreler if isinstance(c, str) and c]
            # beklenen sıra: Kod, Ad, T+U+L, Zorunlu/Seçmeli, AKTS, [grup], Öğretim şekli
            tul = next((x for x in yazilar if re.fullmatch(r"\d+\+\d+\+\d+", x)), None)
            i = yazilar.index(tul) if tul else 2
            dersler.append({
                "ders_id": idler[0], "yariyil": yariyil, "kod": yazilar[0], "ad": yazilar[1],
                "t_u_l": tul, "tur": yazilar[i + 1] if len(yazilar) > i + 1 else None,
                "akts": yazilar[i + 2] if len(yazilar) > i + 2 else None,
            })
    # aynı ders birden çok kez listelenebilir; ders_id ile tekilleştir
    tek = {}
    for d in dersler:
        tek.setdefault(d["ders_id"], d)
    return list(tek.values())


def arasi(satirlar, bas, bitisler):
    """'bas' başlığından sonraki satırları ilk bitiş başlığına kadar birleştirir."""
    try:
        i = satirlar.index(bas)
    except ValueError:
        return None
    parca = []
    for s in satirlar[i + 1:]:
        if s in bitisler:
            break
        parca.append(s)
    return " ".join(parca).strip() or None


def tablo_bul(tablolar, *anahtarlar):
    for t in tablolar:
        bas = " ".join(" ".join(c for c in temizle(r) if isinstance(c, str)) for r in t[:2])
        if all(k in bas for k in anahtarlar):
            return [[c for c in temizle(r) if isinstance(c, str)] for r in t]
    return None


def ciktilari_metinden(satirlar):
    """Bazı derslerde kazanımlar 'Bilgi / Beceri / Yetkinlik' başlıklı gruplar hâlinde, 'Sıra No' tablosu olmadan
    yazılmış. Bu durumda 'Dersin Öğrenme Çıktıları' ile 'Ders Konuları' arasındaki (sayı, metin) çiftlerini alır."""
    bas = next((i for i, x in enumerate(satirlar) if x.startswith("Dersin Öğrenme Çıktıları")), None)
    if bas is None:
        return []
    sonuc, i = [], bas + 1
    while i < len(satirlar) and not satirlar[i].startswith("Ders Konuları"):
        if satirlar[i].isdigit() and i + 1 < len(satirlar) and not satirlar[i + 1].isdigit():
            sonuc.append(satirlar[i + 1])
            i += 2
        else:
            i += 1
    return sonuc


ALANLAR = ["Dersin Dili", "Dersin Düzeyi", "Bölümü / Programı", "Öğrenim Türü", "Dersin Türü",
           "Dersin Öğretim Şekli", "Dersin Amacı", "Dersin İçeriği", "Dersin Yöntem ve Teknikleri",
           "Ön Koşulları", "Dersin Koordinatörü", "Dersi Verenler", "Dersin Yardımcıları",
           "Dersin Staj Durumu", "Ders Kaynakları", "Kaynaklar", "Ders Yapısı"]


def ders_ayrinti(ders_id):
    p = ayristir(getir(f"progCourseDetails.aspx?curCourse={ders_id}&lang=tr"))
    s = p.satirlar
    bit = set(ALANLAR) | {"Planlanan Öğrenme Aktiviteleri ve Metodları"}
    sonuc = {
        "dil": arasi(s, "Dersin Dili", bit),
        "amac": arasi(s, "Dersin Amacı", bit),
        "icerik": arasi(s, "Dersin İçeriği", bit),
        "yontem": arasi(s, "Dersin Yöntem ve Teknikleri", bit),
        "on_kosul": arasi(s, "Ön Koşulları", bit),
        "staj_durumu": arasi(s, "Dersin Staj Durumu", bit),
    }
    cikti = tablo_bul(p.tablolar, "Sıra No", "Açıklama")
    sonuc["ogrenme_ciktilari"] = [r[1] for r in (cikti or [])[1:] if len(r) >= 2 and r[0].isdigit() and r[1]]
    if not sonuc["ogrenme_ciktilari"]:
        sonuc["ogrenme_ciktilari"] = ciktilari_metinden(s)
    konular = tablo_bul(p.tablolar, "Hafta", "Konu")
    sonuc["haftalik_konular"] = [{"hafta": int(r[0]), "konu": r[1]} for r in (konular or [])[1:]
                                 if len(r) >= 2 and r[0].isdigit() and r[1]]
    deg = tablo_bul(p.tablolar, "Yarıyıl Çalışmaları")
    sonuc["degerlendirme"] = []
    for r in (deg or [])[1:]:
        r = [x for x in r if x]
        if len(r) >= 3 and not r[0].startswith("Toplam") and r[1].isdigit():
            sonuc["degerlendirme"].append({"tur": r[0], "sayi": int(r[1]), "katki_yuzde": r[-1]})
    return sonuc


def main():
    dersler = ders_listesi()
    print(f"{len(dersler)} ders bulundu, ayrıntılar çekiliyor...", flush=True)
    for n, d in enumerate(dersler, 1):
        try:
            d.update(ders_ayrinti(d["ders_id"]))
        except Exception as e:  # tek ders hatası tüm işi durdurmasın
            d["hata"] = str(e)
        d["kaynak_url"] = f"{TABAN}progCourseDetails.aspx?curCourse={d['ders_id']}&lang=tr"
        print(f"  {n:3d}/{len(dersler)} {d['kod']:8s} {d['ad'][:40]:40s} "
              f"cikti={len(d.get('ogrenme_ciktilari', []))} konu={len(d.get('haftalik_konular', []))}", flush=True)
        time.sleep(BEKLEME_SN)
    CIKTI.parent.mkdir(exist_ok=True)
    veri = {"kaynak": TABAN + f"index.aspx?lang=tr&curOp=showPac&curUnit=29&curSunit={PROGRAM_ID}",
            "aciklama": "AKÜ Mühendislik Fakültesi Bilgisayar Mühendisliği, herkese açık Bologna Bilgi Paketi. "
                        "Sayfanın varsayılan müfredat yılı çekildi. Öğretim elemanı adları kişisel veri olduğu için alınmadı.",
            "cekilme_tarihi": date.today().isoformat(), "dersler": dersler}
    CIKTI.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    print("yazıldı:", CIKTI)


if __name__ == "__main__":
    sys.exit(main())
