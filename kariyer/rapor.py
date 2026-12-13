"""Gerçek öğrenci raporu (Faz 9.0.5 + 9.1 + 9.2): birleştirilmiş öğrenci dosyası -> puan + gerekçe + eksik + öneri -> HTML/PDF.

Akış (sentetikte eğitilen düzenin AYNISI):
  1. Kanıt çıkarıcı (kural + yerel qwen3)       kariyer/cikarici.py
  2. Motor (ölçüm, ilan karşılaştırması)        kariyer/motor.py
  3. LightGBM karar modeli (puan)               cikti/model/karar_modeli.txt
  4. Gerekçe: puana hangi ölçüm ne kadar ekledi (modelin kendi katkı dökümü)
  5. "Şunu yaparsan": eksik bir beceri için GitHub kanıtı eklenmiş gibi modele yeniden sorulur
  6. HTML rapor -> PDF (Edge/Chrome'un "yazdır" motoru, ek kütüphane gerekmez)

GİZLİLİK: bütün ara ve son çıktılar git dışı `veri/ogrenci/gercek/sonuc/` klasörüne yazılır (cikti/ değil).
Rapor ad/öğrenci no içermez; öğrenci klasör adıyla anılır.

Kullanım (proje kökünden):
  python -m kariyer.rapor hazirla      1-5 (qwen3 gerekir) -> sonuc/rapor_verisi.json
  python -m kariyer.rapor yaz          6 -> sonuc/rapor_<öğrenci>.pdf (HTML ara dosya olarak üretilip silinir)
  İkisine de --ogrenci <klasör adı> eklenirse sadece o öğrenci işlenir (arayüz bunu kullanır).
"""
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from kariyer import ANA_ROLLER, ILANLAR, oku
from kariyer import cikarici, model as M, motor
from kariyer.gercek import GERCEK_DIZIN, GERCEK_DOSYA

SONUC = GERCEK_DIZIN / "sonuc"
VERI = SONUC / "rapor_verisi.json"
ROL_ADI = {"ai": "Yapay Zekâ (AI)", "backend": "Backend", "it_destek": "IT Destek"}
PUAN_ANLAMI = {  # yargıçlara verilen ölçeğin aynısı (belgeler/etiketleme_promptu.txt)
    0: ("Henüz iz yok", "Bu rolle ilgili neredeyse hiç kanıt yok."),
    1: ("Ders düzeyinde", "Sadece ders düzeyinde bilgi var, uygulama yok. Başvursa büyük ihtimalle elenir."),
    2: ("Gelişiyor", "Bir şeyler yapılmış ama ilanların temel istekleri belirgin şekilde eksik. 6-12 ay çalışma gerekir."),
    3: ("Başvurabilir", "Temel zorunlu isteklerin çoğu kanıtlı. Staj/junior ilanlarına başvurabilir, mülakata çağrılır."),
    4: ("Güçlü aday", "Gerçek iş/proje deneyimi var; diğer staj/junior adaylarından öne çıkar."),
}
OZELLIK_ADI = {
    "karsilama": "İlanların isteklerini genel karşılama", "cekirdek": "Ortak (çekirdek) beceriler",
    "stack": "Teknolojiye özgü beceriler", "kapi": "Rolün temel becerileri var mı",
    "ilan1": "En uygun ilana uyum", "ilan2": "2. en uygun ilana uyum", "ilan3": "3. en uygun ilana uyum",
    "ham1": "En uygun ilan (ham karşılama)", "ayirt_en_yuksek": "Rolü ayıran becerilerde en yüksek seviye",
    "ayirt_toplam": "Rolü ayıran becerilerin toplamı", "rol_seviye2_sayisi": "Seviye 2+ rol becerisi sayısı",
    "rol_seviye3_sayisi": "Seviye 3+ rol becerisi sayısı", "kanit_github": "GitHub kanıtları",
    "kanit_staj": "Staj kanıtları", "kanit_proje": "Proje kanıtları", "kanit_sertifika": "Sertifika kanıtları",
    "kanit_deneyim": "İş deneyimi kanıtları", "kanit_hoca": "Hoca yorumu kanıtları",
    "cv_beyan_sayisi": "Kanıtsız CV beyanları", "agno": "Not ortalaması", "tamamlanan_yariyil": "Tamamlanan yarıyıl",
    "ayirt_dil": "Rolün dil becerileri", "ayirt_alan": "Rolün alan bilgisi becerileri",
    "ayirt_alan_en_yuksek": "Rolün alan bilgisinde en yüksek seviye", "ayirt_arac": "Rolün araç/framework becerileri",
    "rol_ai": "Rol farkı", "rol_backend": "Rol farkı", "rol_it_destek": "Rol farkı",
}
KAYNAK_ADI = {"github": "GitHub", "staj": "Staj", "proje": "Proje", "sertifika": "Sertifika", "deneyim": "İş deneyimi",
              "hoca": "Hoca yorumu", "ders": "Ders", "cv_beyani": "CV beyanı"}
ONERI_SAYISI = 3
ALARM_FARK = 1.0    # model (ondalık) ile formül (tam sayı) bu kadar ayrışırsa raporun başında insan kontrolü uyarısı (kullanıcı kararı 2026-12-12)


def yollari_yonlendir():
    """Gerçek öğrencinin ara çıktıları cikti/ yerine git dışı gercek/sonuc/ klasörüne gitsin."""
    SONUC.mkdir(exist_ok=True)
    cikarici.CIKTI = SONUC
    cikarici.ONBELLEK = SONUC / "cikarici_onbellek.json"
    motor.CIKTI = SONUC


def model_yukle():
    import lightgbm as lgb
    return lgb.Booster(model_file=str(M.model_dosyasi()))


def beceri_adi(b):
    return b.replace("_", " ")


def hazirla(secili=None):
    """secili: öğrenci klasör adı (ör. 'ogrenci_3'). Verilirse SADECE o öğrenci puanlanır, diğerlerinin sonucu korunur."""
    yollari_yonlendir()
    kaynak = GERCEK_DOSYA
    if secili:
        tum = [o for o in oku(GERCEK_DOSYA)["ogrenciler"] if o.get("klasor") == secili]
        if not tum:
            raise SystemExit(f"{secili}: birleştirilmiş dosyada yok (önce belgeleri oku + birleştir)")
        kaynak = SONUC / f"tek_{secili}.json"
        kaynak.write_text(json.dumps({"sema_versiyonu": "ogrenci-0.2", "tur": "gercek", "ogrenciler": tum}, ensure_ascii=False),
                          encoding="utf-8")
    cikarilan = cikarici.calistir(str(kaynak), "qwen3:8b")
    ogrenciler = {o["ogrenci_id"]: o for o in oku(cikarilan)["ogrenciler"]}
    motor_sonuc = {s["ogrenci_id"]: s for s in motor.main(str(cikarilan), "gercek_motor", sessiz=True)}
    satirlar = M.ozellik_tablosu(cikarilan)
    booster = model_yukle()
    X = M.matris(satirlar)
    ham = booster.predict(X)
    katki = booster.predict(X, pred_contrib=True)

    # "Şunu yaparsan": her rolün en çok puan kaybettiren 3 eksiği için, o beceride GitHub'da seviye 2 bir proje varmış gibi
    varyant, etiket = [], []
    for s in satirlar:
        o = ogrenciler[s["ogrenci_id"]]
        for e in motor_sonuc[s["ogrenci_id"]]["roller"][s["rol"]]["kritik_eksikler"][:ONERI_SAYISI]:
            v = json.loads(json.dumps(o))
            v["ogrenci_id"] = f"{o['ogrenci_id']}__{s['rol']}__{e['beceri']}"
            v["altin_kanitlar"].append({"beceri": e["beceri"], "seviye": 2, "kaynak_turu": "github",
                                        "kaynak_ref": "github:varsayimsal", "alinti": "varsayımsal proje",
                                        "guven": 0.85, "tarih": "2026-12-01", "yontem": "senaryo"})
            varyant.append(v)
            etiket.append((s["ogrenci_id"], s["rol"], e["beceri"]))
    oneriler = {}
    if varyant:
        vy = SONUC / "senaryolar.json"
        vy.write_text(json.dumps({"ogrenciler": varyant}, ensure_ascii=False), encoding="utf-8")
        vs = {(r["ogrenci_id"], r["rol"]): r for r in M.ozellik_tablosu(vy)}
        for (oid, rol, b) in etiket:
            r = vs[(f"{oid}__{rol}__{b}", rol)]
            oneriler.setdefault((oid, rol), []).append((b, float(booster.predict(M.matris([r]))[0])))
        vy.unlink()

    veri = {}
    for i, s in enumerate(satirlar):
        oid, rol = s["ogrenci_id"], s["rol"]
        o, ms = ogrenciler[oid], motor_sonuc[oid]
        r = ms["roller"][rol]
        k = katki[i]
        gerekce = sorted(((a, float(k[j]), s["ozellik"][a]) for j, a in enumerate(M.ADLAR) if not a.startswith("rol_")),
                         key=lambda x: -abs(x[1]))
        veri.setdefault(oid, {"ogrenci": oid, "klasor": o.get("klasor"), "roller": {}, "ozet": belge_ozeti(o),
                              "kanitlar": kanit_ozeti(o, ms), "uyarilar": uyarilar(o)})
        veri[oid]["roller"][rol] = {
            "puan": int(M.yuvarla(np.array([ham[i]]))[0]), "ham": round(float(ham[i]), 2), "motor_puan": r["puan"],
            "baslangic": round(float(k[-1]), 2),
            "gerekce": [{"ozellik": a, "ad": OZELLIK_ADI.get(a, a), "katki": round(c, 2),
                         "deger": round(v, 2) if isinstance(v, float) else v} for a, c, v in gerekce[:8]],
            "en_uygun_ilanlar": r["en_uygun_ilanlar"], "karsilama": r["karsilama"],
            "cekirdek": r["cekirdek_karsilama"], "stack": r["stack_karsilama"],
            "eksikler": r["kritik_eksikler"][:6],
            "oneriler": [{"beceri": b, "yeni_ham": round(p, 2), "yeni_puan": int(M.yuvarla(np.array([p]))[0]),
                          "artis": round(p - float(ham[i]), 2)} for b, p in oneriler.get((oid, rol), [])],
        }
    for v in veri.values():
        v["uyarilar"] = alarm(v) + v["uyarilar"]
    if secili and VERI.exists():                      # tek öğrenci: diğer öğrencilerin kayıtlı sonuçları korunur
        eski = json.loads(VERI.read_text(encoding="utf-8"))
        eski.update(veri)
        veri = eski
    VERI.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return veri


def belge_ozeti(o):
    b = o["belgeler"]
    gh = b["github"]["repolar"]
    return {
        "sinif": o["sinif"], "yariyil": o["tamamlanan_yariyil"], "gno": o.get("gno_belge"),
        "ders": len(b["transkript"]), "kalinan": sum(1 for d in b["transkript"] if d["not"] in ("FF", "FD", "DZ")),
        "repo": len(gh), "kendi_commit": sum(r["kendi_commit_sayisi"] for r in gh),
        "en_uzun_hafta": max((r["aktif_hafta"] for r in gh), default=0),
        "test_repo": sum(r["test"] for r in gh), "docker_repo": sum(r["dockerfile"] for r in gh),
        "toplu_yukleme": sum(1 for r in gh if r.get("toplu_yukleme")),
        "stajlar": [{"kod": s["ders_kodu"], "kaynak": s.get("kaynak"), "gun": s.get("gun"), "baslangic": s.get("baslangic"),
                     "gorev": len(s["gorevler"])} for s in b["staj"]],
        "proje": len(b["projeler"]), "sertifika": [s["ad"] for s in b["sertifikalar"]],
        "cv_beyan": len(b["cv"]["beyan_edilen_beceriler"]),
    }


def kanit_ozeti(o, ms):
    """En güçlü 12 beceri ve dayanağı (motorun birleştirilmiş beceri seviyeleri)."""
    sev = ms["beceri_seviyeleri"]
    en = sorted(sev.items(), key=lambda x: -x[1]["seviye"])[:12]
    return [{"beceri": beceri_adi(b), "seviye": round(v["seviye"], 1), "dayanak": v["ana_dayanak"],
             "destek": [KAYNAK_ADI.get(x, x) for x in v.get("destek_kaynaklari", [])]} for b, v in en]


# Raporun üç rolü dışındaki alanlar (ilan setimizde kapsam dışı: gömülü/donanım). Puan vermez, sadece okura not düşer.
KAPSAM_DISI = {"gömülü sistemler / donanım": ["verilog", "systemverilog", "vhdl", "fpga", "arduino", "esp32", "stm32",
                                              "ardupilot", "px4", "aviyonik", "mikrodenetleyici", "pcb", "rtos"]}


def kapsam_disi(o):
    b = o["belgeler"]
    metin = " ".join([*b["cv"]["beyan_edilen_beceriler"], *(r["ana_dil"] for r in b["github"]["repolar"]),
                      *(r.get("aciklama") or "" for r in b["github"]["repolar"]),
                      *(p.get("aciklama") or "" for p in b["projeler"]), *(" ".join(s.get("teknolojiler", [])) for s in b["staj"])]).lower()
    return {alan: sorted({k for k in kel if k in metin}) for alan, kel in KAPSAM_DISI.items() if sum(k in metin for k in kel) >= 2}


def alarm(veri_ogrenci):
    """Model ile formül ALARM_FARK ve üstü ayrışıyorsa: bu karar bir insan tarafından gözden geçirilmeli (güvenlik kilidi)."""
    return [f"{ROL_ADI[r]}: model {y['ham']:.2f}, formül {y['motor_puan']} diyor ({abs(y['ham'] - y['motor_puan']):.2f} puan fark). "
            "Bu rol için puanı bir insan gözden geçirmeli."
            for r, y in veri_ogrenci["roller"].items() if abs(y["ham"] - y["motor_puan"]) >= ALARM_FARK]


def uyarilar(o):
    u = ["Model, kurgusal (sentetik) öğrenciler ve LLM yargıç (Gemini) puanlarıyla, ayrıca az sayıda gönüllü öğrencinin kendi "
         "puanlarıyla eğitildi. Gerçek öğrencilerdeki doğruluğu hâlâ küçük bir örnekle ölçülüyor; puanları kesin yargı değil, yol gösterici olarak okuyun."]
    b = o["belgeler"]
    if any(s.get("kaynak") == "cv" for s in b["staj"]):
        u.append("Staj bilgisi sadece CV'den geldi (staj defteri yok); bu stajın kanıtları yarım güvenle sayıldı.")
    if any(s.get("gunluk") for s in b["staj"]):
        u.append("Staj defterin gün gün okundu ve çok sayıda staj kanıtı çıktı. Modelin eğitildiği sentetik öğrencilerde staj "
                 "2-3 satırlık bir görev listesiydi; model bu kadar ayrıntılı staj kanıtını ilk kez görüyor, staj etkisi sınırlı kalabilir.")
    if any((s.get("yil") or 9999) < (o.get("giris_yili") or 0) for s in b["staj"]):
        u.append("CV'deki stajlardan biri üniversiteye girişten ÖNCE (muhtemelen lise/meslek stajı); yine de CV stajı olarak yarım güvenle sayıldı.")
    if o.get("staj_gun_belge") == 0 and b["staj"]:
        u.append("Transkriptte '0 gün staj tamamlamıştır' yazıyor; CV'deki stajlar henüz resmî olarak işlenmemiş olabilir.")
    if any(s.get("tarih_tahmini") for s in b["staj"]):
        u.append("Bir stajın tarihi belgede tam yazmadığı için tahmin edildi (dosya tarihinden ya da sadece yıldan).")
    if any(r.get("toplu_yukleme") for r in b["github"]["repolar"]):
        u.append("Bazı repolar çok az commit'le toplu yüklenmiş görünüyor; model bu deseni henüz tanımıyor (dikkate almadı).")
    if b["github"]["repolar"]:
        u.append("GitHub'da kodun yapay zekâyla üretilip üretilmediği bilinemez; GitHub kanıtları biraz düşük güvenle sayıldı.")
    for alan, kel in kapsam_disi(o).items():
        u.append(f"Belgelerinde güçlü bir {alan} izi var ({', '.join(kel)}). Bu alan raporun üç rolünün (AI, backend, IT destek) dışında; "
                 "ilan setimizde henüz yok. Buradaki düşük puanlar o alandaki yetkinliğini ölçmüyor.")
    if not b["hoca_yorumlari"]:
        u.append("Hoca değerlendirmesi/referans mektubu yok.")
    return u


# ------------------------------------------------------------------ HTML / PDF
CSS = """
:root{--ink:#1d2433;--muted:#5b6475;--line:#e3e7ee;--bg:#ffffff;--soft:#f5f7fb;--acc:#2f5bea;
--p0:#c9ced8;--p1:#f2a65a;--p2:#f2d15a;--p3:#5bc489;--p4:#2e9d64;}
*{box-sizing:border-box}
body{font-family:"Segoe UI",system-ui,-apple-system,sans-serif;color:var(--ink);background:var(--bg);margin:0;font-size:13px;line-height:1.5}
.sayfa{max-width:900px;margin:0 auto;padding:28px 32px}
h1{font-size:24px;margin:0 0 2px} h2{font-size:17px;margin:26px 0 10px;padding-bottom:6px;border-bottom:2px solid var(--line)}
h3{font-size:14px;margin:14px 0 6px}
.alt{color:var(--muted);font-size:12px}
.kartlar{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:14px}
.kart{border:1px solid var(--line);border-radius:10px;padding:14px;background:var(--soft)}
.kart .rol{font-weight:600;font-size:13px;color:var(--muted)}
.kart .puan{font-size:34px;font-weight:700;line-height:1.1;margin:6px 0 2px}
.kart .puan small{font-size:14px;color:var(--muted);font-weight:500}
.kart .anlam{font-weight:600}
.cubuk{display:flex;gap:3px;margin:8px 0}
.olcek{position:relative;height:9px;border-radius:5px;background:var(--line);margin:8px 0;overflow:hidden}
.olcek .dolu{position:absolute;left:0;top:0;bottom:0;border-radius:5px}
.olcek .ciz{position:absolute;top:0;bottom:0;width:2px;background:#fff;opacity:.9}
.cubuk span{flex:1;height:8px;border-radius:3px;background:var(--line)}
.p0{background:var(--p0)!important}.p1{background:var(--p1)!important}.p2{background:var(--p2)!important}.p3{background:var(--p3)!important}.p4{background:var(--p4)!important}
table{width:100%;border-collapse:collapse;margin:6px 0 4px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:11px;text-transform:uppercase;letter-spacing:.03em;color:var(--muted);font-weight:600}
td.sayi,th.sayi{text-align:right;white-space:nowrap}
.arti{color:#1f8a4c;font-weight:600}.eksi{color:#c2410c;font-weight:600}
.bar{display:inline-block;height:8px;border-radius:2px;vertical-align:middle}
.rolblok{border:1px solid var(--line);border-radius:10px;padding:4px 16px 12px;margin:14px 0;page-break-inside:avoid}
.etiket{display:inline-block;padding:1px 8px;border-radius:10px;background:var(--soft);border:1px solid var(--line);font-size:11px;margin:2px 4px 2px 0}
.anlatim{background:#f0f5ff;border-left:4px solid var(--acc);border-radius:6px;padding:10px 14px;margin:8px 0 10px;font-size:13.5px;line-height:1.6}
.not{background:#fff8e6;border:1px solid #f3dfa6;border-radius:8px;padding:10px 14px;font-size:12px}
.not li{margin:3px 0}
.ozet{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.ozet div{background:var(--soft);border-radius:8px;padding:8px 10px}
.ozet b{display:block;font-size:18px}
.ayrac{page-break-before:always}
@media print{.sayfa{padding:0 6px} h2{break-after:avoid} .rolblok{break-inside:avoid}}
"""


def e(x):
    return html.escape(str(x))


def cubuk(deger):
    """Ondalık puan çubuğu: 0-4 arası sürekli dolum (renk kademesi en yakın tam puandan)."""
    d = max(0.0, min(4.0, deger))
    renk = {0: "#c9ced8", 1: "#f2a65a", 2: "#f2d15a", 3: "#5bc489", 4: "#2e9d64"}[int(round(d))]
    return (f'<div class="olcek"><div class="dolu" style="width:{d / 4 * 100:.1f}%;background:{renk}"></div>'
            + "".join(f'<span class="ciz" style="left:{i * 25}%"></span>' for i in range(1, 4)) + "</div>")


def puan_metni(deger):
    """3,50 -> 'Başvurabilir → Güçlü aday arası' gibi ara kademeyi de söyler."""
    d = max(0.0, min(4.0, deger))
    alt, ust = int(d), min(4, int(d) + 1)
    if d - alt < 0.15 or alt == 4:
        return PUAN_ANLAMI[alt][0]
    if ust - d < 0.15:
        return PUAN_ANLAMI[ust][0]
    return f"{PUAN_ANLAMI[alt][0]} → {PUAN_ANLAMI[ust][0]} arası"


def ilan_adlari():
    return {i["ilan_id"]: i for i in oku(ILANLAR)["ilanlar"]}


def ogrenci_html(v, ilanlar, tarih):
    oz = v["ozet"]
    s = [f'<div class="sayfa"><h1>Kariyer Hazırlık Raporu</h1>',
         f'<div class="alt">Öğrenci: <b>{e(v["klasor"])}</b> · {oz["sinif"]}. sınıf ({oz["yariyil"]} yarıyıl) · '
         f'Rapor tarihi {tarih} · Kariyer Analiz Asistanı</div>']
    # kartlar
    s.append('<div class="kartlar">')
    for rol in ANA_ROLLER:
        r = v["roller"][rol]
        ad, _ = PUAN_ANLAMI[r["puan"]]
        h = max(0.0, min(4.0, r["ham"]))
        s.append(f'<div class="kart"><div class="rol">{e(ROL_ADI[rol])}</div><div class="puan">{h:.2f}<small> / 4</small></div>'
                 f'{cubuk(h)}<div class="anlam">{e(puan_metni(h))}</div>'
                 f'<div class="alt">ilan karşılama %{r["karsilama"] * 100:.0f} · formül {r["motor_puan"]}</div></div>')
    s.append("</div>")
    s.append('<p class="alt">Puan ölçeği (0-4, ondalık): 0 iz yok · 1 ders düzeyinde · 2 gelişiyor · 3 başvurabilir · 4 güçlü aday. '
             'Örneğin 2,60 "gelişiyor ile başvurabilir arası, başvurabilire daha yakın" demektir. '
             '<b>Ölçek staj/junior seviyesine göredir:</b> karşılaştırma staj, junior ve mid ilanlarla yapılır, senior ilanlar katılmaz. '
             '4 "senior" demek değildir; "junior ilanlarının isteklerini yüksek oranda karşılıyor ve aynı seviyedeki adaylardan öne çıkıyor" demektir. '
             'Puanı eğitilmiş ML modeli (LightGBM) verir; "formül" yalnızca kıyaslama içindir. '
             '"İlan karşılama" sana en uygun 3 ilanın isteklerinin ne kadarını kanıtladığındır.</p>')

    if v.get("anlatim"):
        s.append(f'<h2>Özet</h2><div class="anlatim">{e(v["anlatim"]["genel"])}</div>')
    # belge özeti
    s.append("<h2>Elimizdeki belgeler</h2><div class=\"ozet\">")
    staj = " + ".join(f'{x["gun"]} gün' if x["kaynak"] != "cv" else "CV" for x in oz["stajlar"]) or "yok"
    for b, a in [(f'{oz["gno"]:.2f}' if oz["gno"] else "-", "Genel not ortalaması"), (oz["ders"], f'ders ({oz["kalinan"]} kalınan)'),
                 (oz["repo"], f'GitHub reposu · {oz["kendi_commit"]} commit'), (len(oz["stajlar"]), f"staj ({staj})"),
                 (oz["proje"], "proje (CV)"), (len(oz["sertifika"]), "sertifika"), (oz["test_repo"], "test içeren repo"),
                 (oz["cv_beyan"], "CV'de beyan edilen beceri")]:
        s.append(f"<div><b>{e(b)}</b>{e(a)}</div>")
    s.append("</div>")

    # güçlü kanıtlar
    s.append("<h2>En güçlü kanıtlanmış becerilerin</h2><table><tr><th>Beceri</th><th class=sayi>Seviye (0-4)</th><th>Ana dayanak</th><th>Destekleyen</th></tr>")
    for k in v["kanitlar"]:
        s.append(f'<tr><td>{e(k["beceri"])}</td><td class=sayi>{k["seviye"]:.1f}</td><td>{e(k["dayanak"])}</td>'
                 f'<td>{"".join(f"<span class=etiket>{e(x)}</span>" for x in k["destek"]) or "-"}</td></tr>')
    s.append("</table>")

    # roller
    for rol in ANA_ROLLER:
        r = v["roller"][rol]
        ad, aciklama = PUAN_ANLAMI[r["puan"]]
        h = max(0.0, min(4.0, r["ham"]))
        s.append(f'<div class="rolblok"><h2>{e(ROL_ADI[rol])}: {h:.2f} / 4 · {e(puan_metni(h))}</h2>')
        if v.get("anlatim"):
            s.append(f'<div class="anlatim">{e(v["anlatim"][rol])}</div>')
        s.append(f'<p class="alt">Ölçekteki anlamı: {e(aciklama)}</p>')
        s.append(f'<p class="alt">İlan karşılama %{r["karsilama"] * 100:.0f} · ortak beceriler %{(r["cekirdek"] or 0) * 100:.0f} · '
                 f'teknolojiye özgü %{(r["stack"] or 0) * 100:.0f}</p>')
        # gerekçe
        mx = max((abs(g["katki"]) for g in r["gerekce"]), default=1) or 1
        s.append(f'<h3>Model bu puanı neden verdi?</h3><p class="alt">Herkes için başlangıç değeri {r["baslangic"]:.2f}; '
                 f'aşağıdaki ölçümler bunu {r["ham"]:.2f} değerine taşıdı.</p><table><tr><th>Ölçüm</th><th class=sayi>Senin değerin</th><th>Puana etkisi</th></tr>')
        for g in r["gerekce"][:6]:
            renk = "#3aa46b" if g["katki"] >= 0 else "#e07b39"
            s.append(f'<tr><td>{e(g["ad"])}</td><td class=sayi>{e(g["deger"])}</td><td><span class="bar" style="width:{90 * abs(g["katki"]) / mx:.0f}px;background:{renk}"></span> '
                     f'<span class="{"arti" if g["katki"] >= 0 else "eksi"}">{g["katki"]:+.2f}</span></td></tr>')
        s.append("</table>")
        # ilanlar
        s.append("<h3>Sana en yakın ilanlar</h3><table><tr><th>İlan</th><th>Alan</th><th>Seviye</th><th class=sayi>Uyum</th></tr>")
        for il in r["en_uygun_ilanlar"]:
            i = ilanlar.get(il["ilan_id"], {})
            s.append(f'<tr><td>{e(il["ilan_id"])} · {e(i.get("sirket_tipi") or i.get("sektor") or "")}</td><td>{e(il["alt_dal"].replace("_", " "))}</td>'
                     f'<td>{e(il["seviye"])}</td><td class=sayi>%{il["skor"] * 100:.0f}</td></tr>')
        s.append("</table>")
        # eksikler
        s.append("<h3>En çok puan kaybettiren eksikler</h3><table><tr><th>Beceri</th><th>Öncelik</th><th class=sayi>Sende</th><th class=sayi>Beklenen</th><th>Hangi ilanlarda</th></tr>")
        for x in r["eksikler"]:
            s.append(f'<tr><td>{e(beceri_adi(x["beceri"]))}</td><td>{"zorunlu" if x["oncelik"] == "must" else "tercihen"}</td>'
                     f'<td class=sayi>{x["mevcut"]:.1f}</td><td class=sayi>{x["beklenen"]}</td><td>{e(", ".join(x["ilanlar"]))}</td></tr>')
        s.append("</table>")
        # öneriler
        if r["oneriler"]:
            s.append('<h3>Şunu yaparsan ne olur?</h3><p class="alt">Eksik becerilerden biri için GitHub\'da küçük ama gerçek bir proje '
                     '(seviye 2) yapmışsın gibi modele yeniden soruldu.</p><table><tr><th>Bu beceride bir proje yaparsan</th><th class=sayi>Puan (0-4)</th><th class=sayi>Kademe</th></tr>')
            for o in sorted(r["oneriler"], key=lambda x: -x["artis"]):
                s.append(f'<tr><td>{e(beceri_adi(o["beceri"]))}</td><td class=sayi>{r["ham"]:.2f} → {o["yeni_ham"]:.2f} '
                         f'<span class="{"arti" if o["artis"] > 0.005 else "alt"}">({o["artis"]:+.2f})</span></td><td class=sayi>{e(puan_metni(o["yeni_ham"]))}</td></tr>')
            s.append("</table>")
        s.append("</div>")
    # uyarılar
    s.append('<h2>Bu raporu okurken bil</h2><div class="not"><ul>' + "".join(f"<li>{e(u)}</li>" for u in v["uyarilar"]) + "</ul></div>")
    s.append('<p class="alt" style="margin-top:18px">Bu rapor yalnızca bu bilgisayarda üretildi; belgeler hiçbir dış servise gönderilmedi.</p></div>')
    return "\n".join(s)


def tarayici():
    for y in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(y).exists():
            return y
    return shutil.which("msedge") or shutil.which("chrome")


def yaz(secili=None):
    from datetime import date
    veri = json.loads(VERI.read_text(encoding="utf-8"))
    if secili:
        veri = {k: v for k, v in veri.items() if v.get("klasor") == secili}
    ilanlar = ilan_adlari()
    tarih = date.today().strftime("%d.%m.%Y")
    exe = tarayici()
    from kariyer import anlatici
    from kariyer.gercek import YerelLLM
    import urllib.request
    try:                                              # yerel model çalışıyorsa anlatıcı qwen3, değilse kural cümleleri
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3)
        llm = YerelLLM(SONUC / "anlatici_onbellek.json")
    except OSError:
        llm = None
    for oid, v in veri.items():
        v["anlatim"], v["anlatim_kaynagi"] = anlatici.anlat(v, puan_metni, llm)
        govde = ogrenci_html(v, ilanlar, tarih)
        hy = SONUC / f"rapor_{v['klasor']}.html"
        hy.write_text(f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Kariyer Hazırlık Raporu · {e(v["klasor"])}</title>'
                      f'<style>{CSS}</style></head><body>{govde}</body></html>', encoding="utf-8")
        py = hy.with_suffix(".pdf")
        if exe:
            subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={py}", hy.as_uri()],
                           check=False, capture_output=True, timeout=120)
        if py.exists() and py.stat().st_mtime >= hy.stat().st_mtime - 5:
            hy.unlink()                                  # kullanıcı kararı (2026-12-13): sadece PDF kalır; HTML ara dosyadır
            print(f"{oid}: {py.name} (anlatım: {v['anlatim_kaynagi']})")
        else:
            print(f"{oid}: PDF üretilemedi (Edge/Chrome bulunamadı), HTML bırakıldı: {hy.name}")


if __name__ == "__main__":
    secili = None
    if "--ogrenci" in sys.argv:                      # python -m kariyer.rapor hazirla --ogrenci ogrenci_3
        i = sys.argv.index("--ogrenci")
        secili = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    if komut == "hazirla":
        v = hazirla(secili)
        for oid, x in v.items():
            if not secili or x.get("klasor") == secili:
                print(oid, {r: (round(y["ham"], 2), y["motor_puan"]) for r, y in x["roller"].items()})
    elif komut == "yaz":
        yaz(secili)
    else:
        print(__doc__)
