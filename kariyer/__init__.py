"""Kariyer Analiz Asistanı: ortak dosya yolları ve küçük yardımcılar.

Modüller (proje kökünden çalıştırılır):
  python -m kariyer.dogrulama hepsi          ilan, ders->beceri eşlemesi ve öğrenci doğrulaması
  python -m kariyer.motor                    karşılaştırma motoru -> cikti/
  python -m kariyer.etiketleme               kör etiketleme paketi
  python -m kariyer.degerlendirme motor      motoru LLM yargıç puanlarıyla karşılaştır
  python -m kariyer.degerlendirme yargic X   bir yargıç dosyasını kontrol et
"""
import json
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "veri"
ILANLAR = VERI / "ilanlar.json"
DERSLER = VERI / "mufredat" / "aku_bilmuh_dersler.json"
ESLEME = VERI / "mufredat" / "ders_beceri_eslesme.json"
OGRENCI_DIZIN = VERI / "ogrenci"
ALTIN_TOHUM = OGRENCI_DIZIN / "altin_tohum.json"
ETIKET_PAKETI = OGRENCI_DIZIN / "etiketleme_paketi.json"
YARGIC_DIZIN = OGRENCI_DIZIN / "yargic_etiketleri"
BELGELER = KOK / "belgeler"
CIKTI = KOK / "cikti"

ANA_ROLLER = ("ai", "backend", "it_destek")


def oku(yol):
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def yaz_json(yol, veri):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
