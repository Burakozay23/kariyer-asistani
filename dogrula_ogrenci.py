"""Öğrenci dosyalarını (altın tohum veya sentetik) şemaya göre doğrular.

Kullanım: python dogrula_ogrenci.py ogrenci/altin_tohum.json
Hata sayısı 0 olmalı. Uyarılar engellemez ama bakılmalı.

Kontroller:
- kimlik, arketip karışımı (toplam 1), özel tipler, gizli değişkenler (6 adet, -3..3)
- transkript: ders müfredatta var mı, harf notu geçerli mi, dönem (güz/bahar) uyuyor mu,
  ön koşullar (Fizik II, Matematik II, Programlama II, Tasarım), tamamlanan yarıyılların zorunlu dersleri eksik mi
- GitHub repo alanları, tarih tutarlılığı
- altın kanıtlar: beceri ilanlar.json'da var mı, seviye 0-4, güven 0-1, kaynak_ref gerçekten var olan bir belgeye mi işaret ediyor
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).parent
BUGUN = "2026-12-08"

ARKETIPLER = {"teorik_akademisyen", "alayli_pratikci", "tutorial_avcisi", "gec_uyanan", "dengeli_yildiz",
              "yanlis_yone_odaklanan"}
OZEL_TIPLER = {"github_yok", "ozel_repo", "vibe_coder", "takim_projesi", "arastirmaci", "calisan_ogrenci"}
GIZLI = {"matematik_temeli", "python_pratik", "kod_hijyeni", "ingilizce", "erteleme_egilimi", "sistem_ag_yatkinligi"}
ROLLER = {"ai", "backend", "it_destek", "frontend", "mobil", "fullstack"}
# Varsayım: AKÜ 4'lük harf notu katsayıları (standart tablo). DZ = devamsız (0). G = staj geçti.
KATSAYI = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0, "DZ": 0.0}
GECER = {"AA", "BA", "BB", "CB", "CC", "DC", "DD", "G"}
NOTLAR = set(KATSAYI) | {"G"}
KAYNAK_TURU = {"ders", "github", "proje", "staj", "cv_beyani", "deneyim", "hoca", "sertifika"}
ON_KOSUL = {"BM106": ["BM105"], "BM108": ["BM107"], "BM114": ["BM111"]}
TUM_ILK4 = {"BM312", "BM405"}  # ilk 4 yarıyılın tüm dersleri başarılı olmalı
REPO_ALAN = {"ad", "ana_dil", "commit_sayisi", "kendi_commit_sayisi", "aktif_hafta", "ilk_commit", "son_commit",
             "readme", "test", "ci", "dockerfile", "fork_mu", "takim_mi", "ai_uretim_izi", "commit_mesaj_kalitesi"}
TARIH = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def main(yol):
    mufredat = {d["kod"]: d for d in json.load(open(KOK / "mufredat" / "aku_bilmuh_dersler.json", encoding="utf-8"))["dersler"]}
    ilanlar = json.load(open(KOK / "ilanlar.json", encoding="utf-8"))["ilanlar"]
    beceriler = {r["beceri"] for i in ilanlar for r in i["gereksinimler"]}
    veri = json.load(open(yol, encoding="utf-8"))
    hatalar, uyarilar = [], []

    def H(o, m):
        hatalar.append(f"{o}: {m}")

    def U(o, m):
        uyarilar.append(f"{o}: {m}")

    idler = [o["ogrenci_id"] for o in veri["ogrenciler"]]
    if len(idler) != len(set(idler)):
        hatalar.append("tekrar eden ogrenci_id")

    ozet = []
    for o in veri["ogrenciler"]:
        oid = o["ogrenci_id"]
        tam = o["tamamlanan_yariyil"]
        if not 0 <= tam <= 8:
            H(oid, f"tamamlanan_yariyil {tam}")
        if tam < 8 and o["sinif"] != tam // 2 + 1:
            H(oid, f"sinif {o['sinif']} tamamlanan_yariyil {tam} ile uyuşmuyor")
        if not set(o["hedef_roller"]) <= ROLLER:
            H(oid, f"bilinmeyen hedef rol {set(o['hedef_roller']) - ROLLER}")
        ak = o["arketip_karisimi"]
        if not set(ak) <= ARKETIPLER:
            H(oid, f"bilinmeyen arketip {set(ak) - ARKETIPLER}")
        if abs(sum(ak.values()) - 1) > 1e-6:
            H(oid, f"arketip ağırlıkları toplamı {sum(ak.values())}")
        if not set(o["ozel_tipler"]) <= OZEL_TIPLER:
            H(oid, f"bilinmeyen özel tip {set(o['ozel_tipler']) - OZEL_TIPLER}")
        gd = o["gizli_degiskenler"]
        if set(gd) != GIZLI:
            H(oid, f"gizli değişkenler eksik/fazla: {set(gd) ^ GIZLI}")
        for k, v in gd.items():
            if not -3 <= v <= 3:
                H(oid, f"gizli değişken {k}={v} -3..3 dışında")
        if "uzman_etiketi" not in o:
            H(oid, "uzman_etiketi alanı yok (boş da olsa bulunmalı)")

        b = o["belgeler"]
        # ---- transkript ----
        gecmis = defaultdict(list)  # kod -> [(yy, not)]
        for s in sorted(b["transkript"], key=lambda x: x["alindigi_yariyil"]):
            kod, yy, harf = s["ders_kodu"], s["alindigi_yariyil"], s["not"]
            if kod not in mufredat:
                H(oid, f"müfredatta olmayan ders {kod}")
                continue
            if harf not in NOTLAR:
                H(oid, f"{kod}: geçersiz not {harf}")
            if yy > tam:
                H(oid, f"{kod}: {yy}. yarıyılda alınmış ama tamamlanan {tam}")
            m_yy = mufredat[kod]["yariyil"]
            if kod not in ("200", "300") and m_yy % 2 != yy % 2:
                H(oid, f"{kod}: müfredatta {m_yy}. yarıyıl ({'güz' if m_yy % 2 else 'bahar'}) ama {yy}. yarıyılda alınmış")
            if yy < m_yy and kod not in ("200", "300"):
                U(oid, f"{kod}: müfredat yarıyılından ({m_yy}) önce alınmış ({yy})")
            onceki = gecmis[kod]
            if onceki and onceki[-1][1] in GECER:
                H(oid, f"{kod}: geçtiği dersi tekrar almış")
            for ok in ON_KOSUL.get(kod, []):
                if not any(n in GECER and y < yy for y, n in gecmis.get(ok, [])):
                    H(oid, f"{kod}: ön koşul {ok} daha önce geçilmemiş")
            if kod in TUM_ILK4:
                for k2, d2 in mufredat.items():
                    if d2["yariyil"] <= 4 and d2["tur"] == "Zorunlu" and k2 not in ("200",):
                        if not any(n in GECER and y < yy for y, n in gecmis.get(k2, [])):
                            H(oid, f"{kod}: ilk 4 yarıyıl dersi {k2} daha önce geçilmemiş")
            gecmis[kod].append((yy, harf))
        for kod, d in mufredat.items():
            if d["tur"] == "Zorunlu" and d["yariyil"] <= tam and kod not in gecmis:
                H(oid, f"tamamlanan yarıyıldaki zorunlu ders transkriptte yok: {kod} {d['ad']}")
        kalan = [k for k, g in gecmis.items() if g[-1][1] not in GECER]
        if kalan:
            U(oid, f"henüz geçilmemiş dersler: {', '.join(kalan)}")
        top = sum(KATSAYI[g[-1][1]] * float(mufredat[k]["akts"]) for k, g in gecmis.items() if g[-1][1] in KATSAYI)
        akts = sum(float(mufredat[k]["akts"]) for k, g in gecmis.items() if g[-1][1] in KATSAYI)
        agno = top / akts if akts else None

        # ---- github ----
        gh = b["github"]
        repo_adlari = set()
        if gh["durum"] == "yok" and gh["repolar"]:
            H(oid, "github durumu 'yok' ama repo listesi dolu")
        for r in gh["repolar"]:
            eksik = REPO_ALAN - r.keys()
            if eksik:
                H(oid, f"repo {r.get('ad')}: eksik alan {eksik}")
                continue
            repo_adlari.add(r["ad"])
            if r["kendi_commit_sayisi"] > r["commit_sayisi"]:
                H(oid, f"repo {r['ad']}: kendi commit'i toplamdan fazla")
            if not (r["ilk_commit"] <= r["son_commit"] <= BUGUN):
                H(oid, f"repo {r['ad']}: tarih sırası bozuk")
            if r["takim_mi"] and "kendi_katkisi" not in r:
                U(oid, f"repo {r['ad']}: takım reposu ama kendi_katkisi yazılmamış")

        refler = {"cv"}
        refler |= {f"transkript:{k}" for k in gecmis}
        refler |= {f"github:{a}" for a in repo_adlari}
        refler |= {f"proje:{p['id']}" for p in b["projeler"]}
        refler |= {f"staj:{s['ders_kodu']}" for s in b["staj"]}
        refler |= {f"sertifika:{s['id']}" for s in b["sertifikalar"]}
        refler |= {f"hoca:{h['ders_kodu']}" for h in b["hoca_yorumlari"]}
        for p in b["projeler"]:
            if p.get("github_ref") and p["github_ref"] not in repo_adlari:
                H(oid, f"proje {p['id']}: github_ref {p['github_ref']} repo listesinde yok")
            if p.get("ders_kodu") and p["ders_kodu"] not in gecmis:
                U(oid, f"proje {p['id']}: ders {p['ders_kodu']} transkriptte yok")
        for s in b["staj"]:
            if s["ders_kodu"] not in gecmis:
                H(oid, f"staj {s['ders_kodu']} transkriptte yok")

        # ---- altın kanıtlar ----
        for k in o.get("altin_kanitlar", []):
            etiket = f"kanıt {k['beceri']}@{k['kaynak_ref']}"
            if k["beceri"] not in beceriler:
                H(oid, f"{etiket}: ilanlar.json'da olmayan beceri")
            if k["seviye"] not in (0, 1, 2, 3, 4):
                H(oid, f"{etiket}: seviye {k['seviye']}")
            if not 0 <= k["guven"] <= 1:
                H(oid, f"{etiket}: güven {k['guven']}")
            if k["kaynak_turu"] not in KAYNAK_TURU:
                H(oid, f"{etiket}: kaynak_turu {k['kaynak_turu']}")
            if k["kaynak_ref"] not in refler:
                H(oid, f"{etiket}: kaynak_ref hiçbir belgeye karşılık gelmiyor")
            if not TARIH.match(k["tarih"]) or k["tarih"] > BUGUN:
                H(oid, f"{etiket}: tarih {k['tarih']}")
            if k["kaynak_turu"] == "cv_beyani" and k["guven"] > 0.4:
                U(oid, f"{etiket}: CV beyanına {k['guven']} güven yüksek görünüyor")

        en_iyi = defaultdict(int)
        for k in o.get("altin_kanitlar", []):
            en_iyi[k["beceri"]] = max(en_iyi[k["beceri"]], k["seviye"])
        ozet.append((oid, o["sinif"], ",".join(o["hedef_roller"]), agno, len(gh["repolar"]),
                     len(o.get("altin_kanitlar", [])), sum(1 for v in en_iyi.values() if v >= 3)))

    print("HATA SAYISI:", len(hatalar))
    for h in hatalar:
        print("  -", h)
    print("UYARI SAYISI:", len(uyarilar))
    for u in uyarilar:
        print("  ~", u)
    print("\nÖZET (AGNO varsayımsal 4'lük katsayılarla, AKTS ağırlıklı, son deneme):")
    print(f"  {'öğrenci':8s} sınıf hedef       AGNO  repo kanıt seviye>=3 beceri")
    for oid, s, h, a, r, k, u in ozet:
        print(f"  {oid:8s} {s:5d} {h:11s} {a:5.2f} {r:5d} {k:5d} {u:6d}")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "ogrenci/altin_tohum.json"))
