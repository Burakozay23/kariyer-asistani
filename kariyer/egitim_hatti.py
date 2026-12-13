"""Eğitim hattı (Faz 9.5): bütün veriyi aynı okuyucudan geçirip modeli yeniden eğitir; ilerlemeyi YÜZDE olarak gösterir.

Adımlar:
  1. Gerçekçi sentetik defterleri "oku" (kurgusal şablonlardan geldiği için anında)
  2. Sentetik kanıt çıkarma: eski sentetik + aktif turlar + gerçekçi sentetik + altın tohum (yerel qwen3, numaralı eşleştirme)
  3. Gerçek öğrencilerin kanıt çıkarma (yerel qwen3; çıktı git dışı gercek/sonuc/)
  4. Eğitim: çapraz doğrulama + insan etiketi testi + son model (ağırlıklı: eski sentetik 0,5 · gerçekçi 1 · insan 10)
  5. Gerçek öğrencileri yeni modelle puanlama + PDF raporlar

İlerleme: ekranda tek satır + cikti/egitim_durumu.json (Claude ve arayüz buradan okuyabilir). Sadece sayılar basılır.
Kullanım:  python -m kariyer.egitim_hatti
"""
import contextlib
import io
import json
import time

from kariyer import CIKTI, OGRENCI_DIZIN, oku, yaz_json
from kariyer import cikarici

DURUM = CIKTI / "egitim_durumu.json"
SENTETIK_DOSYALAR = ["sentetik.json", "aktif_tur1.json", "aktif_tur2.json", "gercekci_tur1.json", "altin_tohum.json"]


class Ilerleme:
    def __init__(self, adimlar):
        self.adimlar = adimlar          # [(ad, ağırlık)]
        self.toplam = sum(a for _, a in adimlar)
        self.bitti = 0.0
        self.t0 = time.time()
        self.adim, self.ic, self.ic_toplam = "", 0, 1

    def basla(self, i, ic_toplam=1):
        self.i, self.adim, self.ic, self.ic_toplam = i, self.adimlar[i][0], 0, max(1, ic_toplam)
        self.goster()

    def ilerle(self, n=1):
        self.ic += n
        if self.ic % 3 == 0 or self.ic >= self.ic_toplam:
            self.goster()

    def bit(self):
        self.bitti += self.adimlar[self.i][1]
        self.ic = self.ic_toplam
        self.goster()

    def yuzde(self):
        return min(100.0, 100 * (self.bitti + self.adimlar[self.i][1] * min(1, self.ic / self.ic_toplam)) / self.toplam)

    def goster(self):
        y = self.yuzde()
        gecen = time.time() - self.t0
        kalan = gecen / y * (100 - y) if y > 1 else None
        cubuk = "█" * int(y / 4) + "░" * (25 - int(y / 4))
        satir = (f"\r[{cubuk}] %{y:5.1f} | Adım {self.i + 1}/{len(self.adimlar)}: {self.adim} {self.ic}/{self.ic_toplam}"
                 f" | geçen {gecen / 60:4.0f} dk" + (f" | kalan ~{kalan / 60:4.0f} dk" if kalan else "") + "   ")
        print(satir, end="", flush=True)
        yaz_json(DURUM, {"yuzde": round(y, 1), "adim_no": self.i + 1, "adim_sayisi": len(self.adimlar), "adim": self.adim,
                         "ic": self.ic, "ic_toplam": self.ic_toplam, "gecen_dk": round(gecen / 60, 1),
                         "kalan_dk": round(kalan / 60, 1) if kalan else None, "zaman": time.strftime("%H:%M:%S")})


def sessiz(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a, **k)


def son_adimlar():
    """Kanıt çıkarma bittiyse (dosyalar diskte) sadece eğitim + raporlar: python -m kariyer.egitim_hatti --son"""
    from kariyer import model as M, rapor
    ilr = Ilerleme([("Eğitim ve ölçüm", 3), ("Raporlar", 2)])
    ilr.basla(0, 3)
    M.OKUYUCU = "qwen3_8b"
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        M.degerlendir()
    ilr.ilerle()
    with contextlib.redirect_stdout(cikti):
        mae = M.insan_testi()
        M.egit()
    ilr.ilerle(2)
    (CIKTI / "egitim_sonucu.txt").write_text(cikti.getvalue(), encoding="utf-8")
    ilr.bit()
    ilr.basla(1, 2)
    sessiz(rapor.hazirla)
    ilr.ilerle()
    sessiz(rapor.yaz)
    ilr.bit()
    print("\nBitti. Eğitim özeti: cikti/egitim_sonucu.txt")


def main():
    from kariyer import model as M, rapor, uretec_gercekci as UG
    from kariyer import gercek as G

    # metin sayılarını önceden bilmek için önce defterleri oku (anında)
    gercekci = OGRENCI_DIZIN / "gercekci_tur1.json"
    v = oku(gercekci)
    desen = UG._desenler()
    for o in v["ogrenciler"]:
        UG.defterleri_oku(o, desen)
    yaz_json(gercekci, v)

    sentetik_metin = sum(len(cikarici.serbest_metinler(o)) for d in SENTETIK_DOSYALAR for o in oku(OGRENCI_DIZIN / d)["ogrenciler"])
    sessiz(G.birlestir)
    gercek_metin = sum(len(cikarici.serbest_metinler(o)) for o in oku(G.GERCEK_DOSYA)["ogrenciler"])
    ilr = Ilerleme([("Gerçekçi defterler", 1), ("Sentetik kanıt çıkarma (qwen3)", sentetik_metin),
                    ("Gerçek öğrenci kanıt çıkarma (qwen3)", gercek_metin), ("Eğitim ve ölçüm", 40), ("Raporlar", 20)])
    ilr.basla(0)
    ilr.bit()

    cikarici.ILERLEME_CB = ilr.ilerle
    ilr.basla(1, sentetik_metin)
    for d in SENTETIK_DOSYALAR:
        sessiz(cikarici.calistir, str(OGRENCI_DIZIN / d), "qwen3:8b")
    ilr.bit()

    ilr.basla(2, gercek_metin)
    rapor.yollari_yonlendir()
    sessiz(cikarici.calistir, str(G.GERCEK_DOSYA), "qwen3:8b")
    cikarici.CIKTI = CIKTI                              # sonraki adımlar için eski yerine döndür
    ilr.bit()

    ilr.basla(3, 3)
    M.OKUYUCU = "qwen3_8b"
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        M.degerlendir()
    ilr.ilerle()
    with contextlib.redirect_stdout(cikti):
        mae = M.insan_testi()
        M.egit()
    ilr.ilerle(2)
    (CIKTI / "egitim_sonucu.txt").write_text(cikti.getvalue(), encoding="utf-8")
    ilr.bit()

    ilr.basla(4, 2)
    sessiz(rapor.hazirla)
    ilr.ilerle()
    sessiz(rapor.yaz)
    ilr.bit()
    print(f"\n\nBitti. Eğitim özeti: cikti/egitim_sonucu.txt" + (f" | insan etiketi testi ortalama fark {mae:.2f}" if mae is not None else ""))


if __name__ == "__main__":
    import sys
    son_adimlar() if "--son" in sys.argv else main()
