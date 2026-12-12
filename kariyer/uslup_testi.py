"""Üslup değişmezlik testi (Faz 9.0.9): sistem defterin İÇERİĞİNE mi, YAZIM ÜSLUBUNA mı bakıyor?

Benzetme: aynı sınav kâğıdını hem el yazısıyla hem bilgisayarda yazıp öğretmene vermek; not değişiyorsa öğretmen
içeriğe değil yazıya bakıyordur. Burada edilgen yazılmış bir defter ("kurulmuştur") yerel qwen3 ile içeriğine
dokunmadan 1. ağızdan ("kurdum") yeniden yazılır; iki sürüm aynı hattan (okuyucu → çıkarıcı → motor → model) geçer.
"Yaptı" sayısı ve puanlar neredeyse aynı çıkmalı.

GİZLİLİK: yeniden yazım yerel qwen3 ile yapılır; çıktılar git dışı `veri/ogrenci/gercek/sonuc/uslup/` klasöründe.

Kullanım (proje kökünden):
  python -m kariyer.uslup_testi <öğrenci klasör adı> [defter sırası, varsayılan 0]
  ör. python -m kariyer.uslup_testi ogrenci_X 0
"""
import json
import re
import sys
from collections import Counter

from kariyer import oku
from kariyer import gercek as G
from kariyer import rapor

UYARI_FARK = 0.3      # model değeri bundan fazla oynarsa "üsluba duyarlı" sayılır

DONUSUM_SEMA = {"type": "object", "properties": {"metin": {"type": "string"}}, "required": ["metin"]}


def birinci_agiz(llm, metin):
    istem = ("Aşağıdaki staj defteri gününü BİRİNCİ TEKİL ŞAHIS ağzından yeniden yaz. KURALLAR: içerik, sıra, teknik terimler ve "
             "ayrıntılar AYNEN kalsın; hiçbir bilgi ekleme ya da çıkarma. Sadece fiil çatısını değiştir: öğrencinin yaptığı işler "
             "('kurulmuştur', 'yapılandırıldı') -> 'kurdum', 'yapılandırdım'. Başkasının yaptığı ya da gösterilen şeyler "
             "('gösterilmiştir', 'anlatıldı', 'ekip tarafından geliştirildi') olduğu gibi kalsın ya da 'bana gösterildi' gibi yazılsın.\n\n"
             "METİN:\n" + metin)
    return llm.sor(istem, DONUSUM_SEMA, num_predict=3000).get("metin", "")


def ogrenci_kaydi(klasor_adi, staj):
    """birlestir() ile aynı kayıt, staj listesi verilen sürümle değiştirilmiş."""
    tum = {o["klasor"]: o for o in oku(G.GERCEK_DOSYA)["ogrenciler"]}
    o = json.loads(json.dumps(tum[klasor_adi]))
    o["belgeler"]["staj"] = staj
    return o


def puanla(ogrenciler, ad):
    from kariyer import cikarici, model as M
    rapor.yollari_yonlendir()
    yol = rapor.SONUC / "uslup" / f"{ad}.json"
    yol.parent.mkdir(exist_ok=True)
    yol.write_text(json.dumps({"ogrenciler": ogrenciler}, ensure_ascii=False), encoding="utf-8")
    cikarici.CIKTI = yol.parent
    cikarilan = cikarici.calistir(str(yol), "qwen3:8b")
    satir = M.ozellik_tablosu(cikarilan)
    p = rapor.model_yukle().predict(M.matris(satir))
    kanit = {o["ogrenci_id"]: o["altin_kanitlar"] for o in oku(cikarilan)["ogrenciler"]}
    return {(s["ogrenci_id"], s["rol"]): float(h) for s, h in zip(satir, p)}, kanit


def main(klasor_adi, sira=0):
    klasor = G.GERCEK_DIZIN / klasor_adi
    llm = G.YerelLLM(klasor / "okunan" / "llm_onbellek.json")
    ad, gunler, tahmini = G.defterler(klasor)[sira]
    print(f"Defter: {ad} ({len(gunler)} gün). Günler 1. ağızdan yeniden yazılıyor...")
    yeni = []
    for gun_no, metin, tarih in gunler:
        m = birinci_agiz(llm, metin)
        oran = len(m) / max(1, len(metin))
        yeni.append((gun_no, m if 0.6 <= oran <= 1.6 else metin, tarih))   # bozuk/özetlenmiş dönüşüm: asıl metin kalır
    bozuk = sum(1 for (_, a, _), (_, b, _) in zip(gunler, yeni) if a == b)

    diger = [d for i, d in enumerate(G.defterler(klasor)) if i != sira]
    surum = {}
    for etiket, defter in (("asil", (ad, gunler, tahmini)), ("birinci_agiz", (ad, yeni, tahmini))):
        s = G.staj_oku(klasor, [defter] + diger)
        surum[etiket] = s
    sayim = {e: Counter({k: sum(len(g[k]) for st in s["staj"] for g in st.get("gunluk", [])) for k in ("uyguladi", "gozlemledi", "egitim")})
             for e, s in surum.items()}
    kayit = [dict(ogrenci_kaydi(klasor_adi, s["staj"]), ogrenci_id=f"{klasor_adi}__{e}") for e, s in surum.items()]
    puan, kanit = puanla(kayit, f"{klasor_adi}_{sira}")

    s = [f"ÜSLUP DEĞİŞMEZLİK TESTİ: {klasor_adi}, defter '{ad}' ({len(gunler)} gün; dönüştürülemeyen gün {bozuk})", "=" * 80,
         "", f"{'':14s}{'yaptı':>8s}{'izledi':>8s}{'eğitim':>8s}{'staj kanıtı':>13s}"]
    for e in surum:
        sk = sum(1 for k in kanit[f"{klasor_adi}__{e}"] if k["kaynak_turu"] == "staj")
        s.append(f"{e:14s}{sayim[e]['uyguladi']:8d}{sayim[e]['gozlemledi']:8d}{sayim[e]['egitim']:8d}{sk:13d}")
    s += ["", f"{'rol':12s}{'asıl':>8s}{'1. ağız':>9s}{'fark':>8s}"]
    en_fark = 0.0
    for rol in rapor.ANA_ROLLER:
        a, b = puan[(f"{klasor_adi}__asil", rol)], puan[(f"{klasor_adi}__birinci_agiz", rol)]
        en_fark = max(en_fark, abs(a - b))
        s.append(f"{rol:12s}{a:8.2f}{b:9.2f}{b - a:+8.2f}")
    s += ["", f"SONUÇ: en büyük fark {en_fark:.2f} -> " + ("GEÇTİ (sistem üsluba duyarlı değil)" if en_fark <= UYARI_FARK
                                                         else "KALDI (sistem hâlâ yazım üslubundan etkileniyor)")]
    metin = "\n".join(s)
    (rapor.SONUC / "uslup" / f"sonuc_{klasor_adi}_{sira}.txt").write_text(metin, encoding="utf-8-sig")
    print(metin)
    return en_fark


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
