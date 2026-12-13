"""Kariyer Analiz Asistanı: yerel arayüz (Faz 9.4).

Ne yapar: veri/ogrenci/gercek/ içindeki öğrenci klasörlerini listeler; seçilen öğrenci için "Analiz et" düğmesi
belgeleri okur (transkript, GitHub, CV, staj), birleştirir, puanlar ve raporu (HTML + PDF) üretir. İlerleme ekranda görünür.
Dosya yükleme yok: belgeler klasöre elle konur, sonuçlar klasörden kontrol edilir.

GİZLİLİK: uygulama sadece bu bilgisayarda (localhost) çalışır; belgeleri yerel qwen3 okur, hiçbir şey dışarı gönderilmez.
Çalıştırma: Kariyer_Asistani.bat (çift tık) ya da proje kökünde:  streamlit run arayuz.py
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parent
# Test için başka bir klasör verilebilir (KARIYER_OGRENCI_DIZIN); varsayılan gerçek öğrenci klasörü
GERCEK = Path(os.environ.get("KARIYER_OGRENCI_DIZIN", KOK / "veri" / "ogrenci" / "gercek"))
SONUC = GERCEK / "sonuc"
VERI = SONUC / "rapor_verisi.json"
ROL_ADI = {"ai": "Yapay Zekâ (AI)", "backend": "Backend", "it_destek": "IT Destek"}
KADEME = {0: "Henüz iz yok", 1: "Ders düzeyinde", 2: "Gelişiyor", 3: "Başvurabilir", 4: "Güçlü aday"}

st.set_page_config(page_title="Kariyer Analiz Asistanı", page_icon="🎓", layout="wide")


# ------------------------------------------------------------------ yardımcılar
def ogrenciler():
    return sorted([p.name for p in GERCEK.iterdir() if p.is_dir() and p.name not in ("sonuc",) and not p.name.startswith((".", "_"))],
                  key=lambda a: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", a)])


def belge_durumu(klasor):
    k = GERCEK / klasor
    dosyalar = [p for p in k.iterdir() if p.is_file()]
    ad = [p.name.lower() for p in dosyalar]
    defter_klasoru = [p for p in k.iterdir() if p.is_dir() and p.name != "okunan" and any(
        f.suffix.lower() in (".docx", ".pdf") for f in p.iterdir())]
    tek_defter = [p for p in dosyalar if p.suffix.lower() in (".docx", ".pdf") and "staj" in p.name.lower()]
    return {
        "Transkript": any(a.startswith(("transkript", "transcript")) and a.endswith(".pdf") for a in ad),
        "CV": any(("cv" in a or "özgeçmiş" in a or "ozgecmis" in a) and a.endswith((".pdf", ".docx")) for a in ad),
        "GitHub": (k / "github.txt").exists(),
        "Staj defteri": bool(defter_klasoru or tek_defter),
    }


def rapor_kaydi(klasor):
    if not VERI.exists():
        return None
    for v in json.loads(VERI.read_text(encoding="utf-8")).values():
        if v.get("klasor") == klasor:
            return v
    return None


def ollama_calisiyor():
    try:
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3)
        return True
    except OSError:
        return False


def kademe(d):
    d = max(0.0, min(4.0, d))
    alt = int(d)
    if d - alt < 0.15 or alt == 4:
        return KADEME[alt]
    if alt + 1 - d < 0.15:
        return KADEME[alt + 1]
    return f"{KADEME[alt]} → {KADEME[alt + 1]}"


def calistir(komut, durum_yazisi, cubuk, bas, son):
    """Bir adımı ayrı süreçte çalıştırır; 'ILERLEME ... a/b' satırlarından ilerleme çubuğunu günceller."""
    ortam = dict(os.environ, PYTHONIOENCODING="utf-8", KARIYER_ILERLEME="1")
    p = subprocess.Popen([sys.executable, "-m", *komut], cwd=KOK, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", env=ortam)
    son_satir = ""
    for satir in p.stdout:
        satir = satir.rstrip()
        m = re.search(r"ILERLEME (.*?)(\d+)/(\d+)", satir)
        if m:
            oran = int(m.group(2)) / max(1, int(m.group(3)))
            cubuk.progress(min(1.0, bas + (son - bas) * oran), text=f"{durum_yazisi}: {m.group(1).strip()} {m.group(2)}/{m.group(3)}")
        elif satir:
            son_satir = satir
    p.wait()
    if p.returncode != 0:
        raise RuntimeError(f"{durum_yazisi} başarısız: {son_satir[:300]}")
    cubuk.progress(son, text=f"{durum_yazisi}: tamam")


def analiz(klasor, belgeleri_oku):
    k = str(GERCEK / klasor)
    durum = belge_durumu(klasor)
    adimlar = []
    if belgeleri_oku:
        if durum["Transkript"]:
            adimlar.append((["kariyer.gercek", "transkript", k], "Transkript okunuyor"))
        if durum["GitHub"]:
            adimlar.append((["kariyer.gercek", "github", k], "GitHub okunuyor"))
        if durum["CV"]:
            adimlar.append((["kariyer.gercek", "cv", k], "CV okunuyor (yerel qwen3)"))
        adimlar.append((["kariyer.gercek", "staj", k], "Staj defteri okunuyor (yerel qwen3)"))
    adimlar += [(["kariyer.gercek", "birlestir"], "Belgeler birleştiriliyor"),
                (["kariyer.rapor", "hazirla", "--ogrenci", klasor], "Kanıtlar çıkarılıyor ve puanlanıyor"),
                (["kariyer.rapor", "yaz", "--ogrenci", klasor], "Rapor yazılıyor (HTML + PDF)")]
    # ağır adımlara ilerleme çubuğunda daha geniş pay
    agirlik = [3 if "qwen3" in y or "Kanıtlar" in y else 1 for _, y in adimlar]
    toplam = sum(agirlik)
    cubuk = st.progress(0.0, text="Başlıyor...")
    t0, bas = time.time(), 0.0
    for (komut, yazi), w in zip(adimlar, agirlik):
        son = bas + w / toplam
        calistir(komut, yazi, cubuk, bas, son)
        bas = son
    cubuk.progress(1.0, text=f"Bitti ({time.time() - t0:.0f} sn)")


# ------------------------------------------------------------------ sayfa
st.title("🎓 Kariyer Analiz Asistanı")
st.caption("Yerel çalışır · belgeleri yerel qwen3 okur, puanı eğitilmiş ML modeli (LightGBM) verir · hiçbir veri dışarı gönderilmez")

GERCEK.mkdir(parents=True, exist_ok=True)           # ilk açılışta öğrenci klasörünü oluştur

liste = ogrenciler()
with st.sidebar:
    st.header("Öğrenciler")
    if not liste:
        st.info("Henüz öğrenci yok. 'veri/ogrenci/gercek/' içine her öğrenci için bir klasör açın (ör. ogrenci_1) ve "
                "belgelerini koyun: transkript PDF'i (adı 'transkript' ile başlasın), CV (PDF/Word), github.txt (GitHub kullanıcı adı), "
                "varsa staj defteri (tek dosya ya da gün gün dosyaların olduğu bir alt klasör). Sonra sayfayı yenileyin.")
        if st.button("📂 Öğrenci klasörünü aç"):
            os.startfile(GERCEK)
        st.stop()

    def etiket(a):
        return f"{a}  ✅" if (SONUC / f"rapor_{a}.pdf").exists() else f"{a}  ○"
    secili = st.radio("Öğrenci seç", liste, format_func=etiket, label_visibility="collapsed")
    st.caption("✅ raporu var · ○ henüz rapor yok")
    st.divider()
    if ollama_calisiyor():
        st.success("Yerel model (Ollama) çalışıyor")
    else:
        st.error("Yerel model (Ollama) çalışmıyor. Ollama'yı başlatın.")
    if st.button("📂 Öğrenci klasörünü aç", use_container_width=True):
        os.startfile(GERCEK)

st.subheader(secili)
durum = belge_durumu(secili)
st.write("  ·  ".join(f"{'✅' if v else '⚠️'} {k}" for k, v in durum.items()))
if not durum["Transkript"]:
    st.warning("Transkript PDF'i yok (dosya adı 'transkript' ya da 'transcript' ile başlamalı). Transkript olmadan analiz yapılamaz.")

sol, sag = st.columns([1, 1])
with sol:
    belgeleri_oku = st.checkbox("Belgeleri yeniden oku", value=True,
                                help="Kapalıysa sadece puanlama ve rapor yapılır (belgeler daha önce okunduysa). "
                                     "Daha önce okunan kısımlar önbellekten gelir, yine de hızlıdır.")
with sag:
    basla = st.button("▶ Analiz et", type="primary", use_container_width=True,
                      disabled=not durum["Transkript"] or not ollama_calisiyor())

if basla:
    try:
        analiz(secili, belgeleri_oku)
        st.success("Analiz tamamlandı.")
    except RuntimeError as hata:
        st.error(str(hata))

kayit = rapor_kaydi(secili)
pdf = SONUC / f"rapor_{secili}.pdf"
if kayit:
    st.divider()
    st.markdown("#### Puanlar (0-4)")
    kolon = st.columns(3)
    for kol, (rol, ad) in zip(kolon, ROL_ADI.items()):
        r = kayit["roller"][rol]
        h = max(0.0, min(4.0, r["ham"]))
        kol.metric(ad, f"{h:.2f}", help=f"İlan karşılama %{r['karsilama'] * 100:.0f} · formül (kıyas) {r['motor_puan']}")
        kol.progress(h / 4)
        kol.caption(f"{kademe(h)} · ilan karşılama %{r['karsilama'] * 100:.0f} · formül {r['motor_puan']}")
    alarmlar = [u for u in kayit.get("uyarilar", []) if "insan gözden" in u]
    for u in alarmlar:
        st.warning("⚠️ " + u)
    b1, b2 = st.columns(2)
    if pdf.exists():
        if b1.button("📄 Raporu aç (PDF)", use_container_width=True):
            os.startfile(pdf)
        b1.caption(f"Son rapor: {time.strftime('%d.%m.%Y %H:%M', time.localtime(pdf.stat().st_mtime))}")
    if b2.button("📂 Sonuç klasörünü aç", use_container_width=True):
        os.startfile(SONUC)
else:
    st.info("Bu öğrencinin henüz raporu yok. 'Analiz et' ile başlatın.")
