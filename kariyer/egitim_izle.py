"""Eğitim hattının ilerlemesini her 20 saniyede bir YENİ SATIR olarak gösterir (cikti/egitim_durumu.json'dan).
Kullanım: python -m kariyer.egitim_izle      (Ctrl-C ile çıkılır; hattı durdurmaz)"""
import json
import time

from kariyer import CIKTI

while True:
    try:
        d = json.loads((CIKTI / "egitim_durumu.json").read_text(encoding="utf-8"))
        cubuk = "#" * int(d["yuzde"] / 4) + "-" * (25 - int(d["yuzde"] / 4))
        kalan = f" | kalan ~{d['kalan_dk']:.0f} dk" if d.get("kalan_dk") else ""
        print(f"{d['zaman']}  [{cubuk}] %{d['yuzde']:5.1f} | Adım {d['adim_no']}/{d['adim_sayisi']}: {d['adim']} "
              f"{d['ic']}/{d['ic_toplam']} | geçen {d['gecen_dk']:.0f} dk{kalan}", flush=True)
        if d["yuzde"] >= 100:
            break
    except (OSError, ValueError, KeyError):
        print("durum dosyası okunamadı, bekleniyor...", flush=True)
    time.sleep(20)
