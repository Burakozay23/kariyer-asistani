"""Doğrulayıcılar: veri dosyalarının kurallara uyup uymadığını denetler. Hata sayısı 0 olmalı.

Kullanım (proje kökünden):
  python -m kariyer.dogrulama ilanlar             veri/ilanlar.json: şema, beceri sıklığı, rol/alt dal dağılımı
  python -m kariyer.dogrulama eslesme             ders->beceri eşlemesi + belgeler/ders_beceri_tablosu.txt üretir
  python -m kariyer.dogrulama ogrenci [dosya]     öğrenci dosyası (varsayılan: veri/ogrenci/altin_tohum.json)
  python -m kariyer.dogrulama hepsi               üçü birden
"""
import re
import sys
from collections import defaultdict

from kariyer import ALTIN_TOHUM, BELGELER, DERSLER, ESLEME, ILANLAR, oku

# =============================================================== İLANLAR
KATMAN = {"cekirdek", "stack"}
KATEGORI = {"dil", "framework", "kutuphane", "arac", "kavram", "mimari", "alan_bilgisi", "yumusak", "platform"}
ONCELIK = {"must", "nice"}
SEVIYE = {"temel", "orta", "ileri", "belirtilmemis"}
ZORUNLU_ILAN = {"ilan_id", "rol", "alt_dal", "seviye", "deneyim_yili", "dil", "gereksinimler"}
ZORUNLU_REQ = {"beceri", "katman", "kategori", "oncelik", "beklenen_seviye", "ham_metin"}


def ilanlar(yol=ILANLAR):
    veri = oku(yol)
    hatalar = []
    sayac = defaultdict(set)      # beceri -> ilan_id'ler (bilgi_yogunlugu yuksek/orta)
    katmanlar = defaultdict(set)  # (rol, beceri) -> katman kümesi
    roller = defaultdict(list)

    ids = [i["ilan_id"] for i in veri["ilanlar"]]
    if len(ids) != len(set(ids)):
        hatalar.append("tekrar eden ilan_id")

    for ilan in veri["ilanlar"]:
        eksik = ZORUNLU_ILAN - ilan.keys()
        if eksik:
            hatalar.append(f"{ilan.get('ilan_id')}: eksik alan {eksik}")
        seen = set()
        for r in ilan["gereksinimler"]:
            e = ZORUNLU_REQ - r.keys()
            if e:
                hatalar.append(f"{ilan['ilan_id']}/{r.get('beceri')}: eksik {e}")
                continue
            if r["katman"] not in KATMAN: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: katman {r['katman']}")
            if r["kategori"] not in KATEGORI: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: kategori {r['kategori']}")
            if r["oncelik"] not in ONCELIK: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: oncelik {r['oncelik']}")
            if r["beklenen_seviye"] not in SEVIYE: hatalar.append(f"{ilan['ilan_id']}/{r['beceri']}: seviye {r['beklenen_seviye']}")
            if r["beceri"] in seen:
                hatalar.append(f"{ilan['ilan_id']}: beceri iki kez {r['beceri']}")
            seen.add(r["beceri"])
            katmanlar[(ilan["rol"], r["beceri"])].add(r["katman"])
            if ilan.get("bilgi_yogunlugu") in ("yuksek", "orta"):
                sayac[r["beceri"]].add(ilan["ilan_id"])
        roller[ilan["rol"]].append(ilan["ilan_id"])

    print("HATA SAYISI:", len(hatalar))
    for h in hatalar:
        print("  -", h)
    print("\nILAN SAYISI:", len(veri["ilanlar"]))
    for ilan in veri["ilanlar"]:
        m = sum(1 for r in ilan["gereksinimler"] if r["oncelik"] == "must")
        n = len(ilan["gereksinimler"]) - m
        print(f"  {ilan['ilan_id']:10s} {ilan['rol']:15s} {str(ilan['alt_dal']):26s} {ilan['seviye']:7s} must={m:2d} nice={n:2d}")

    print("\nBIRDEN FAZLA ILANDA GECEN BECERILER (yuksek bilgi yogunluklu ilanlar):")
    for b, s in sorted(sayac.items(), key=lambda x: -len(x[1])):
        if len(s) > 1:
            print(f"  {len(s)}x {b:32s} {sorted(s)}")

    print("\nAYNI ROL ICINDE KATMANI TUTARSIZ BECERILER:", [b for b, k in katmanlar.items() if len(k) > 1] or "yok")
    print("TOPLAM BENZERSIZ BECERI:", len({b for (_, b) in katmanlar}))

    print("\nROL / ALT DAL DAGILIMI:")
    dagilim = defaultdict(list)
    for ilan in veri["ilanlar"]:
        dagilim[(ilan["rol"], ilan["alt_dal"], ilan["seviye"])].append(ilan["ilan_id"])
    for k, v in sorted(dagilim.items(), key=lambda x: str(x[0])):
        print(f"  {k[0]:15s} {str(k[1]):26s} {k[2]:7s} {v}")
    return len(hatalar)


# =============================================================== DERS -> BECERİ EŞLEMESİ
# Kaynak veri: veri/mufredat/ders_beceri_eslesme.json (elle düzenlenir). Her ders ya 'eslesmeler' listesi
# ya da 'eslesmesiz_neden' taşır. seviye = dersin kapsamı (temel/orta), öğrencinin seviyesi değil.
ESLEME_SEVIYE = {"temel", "orta"}
ESLEME_GUVEN = {"yuksek", "orta", "dusuk"}


def eslesme():
    dersler = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    kayitlar = oku(ESLEME)["dersler"]
    ilan_listesi = oku(ILANLAR)["ilanlar"]
    beceriler = {r["beceri"] for i in ilan_listesi for r in i["gereksinimler"]}
    hatalar = []
    gorulen_kod = set()
    for k in kayitlar:
        kod = k["kod"]
        gorulen_kod.add(kod)
        if kod not in dersler:
            hatalar.append(f"bilinmeyen ders kodu: {kod}")
            continue
        if not k["eslesmeler"] and not k.get("eslesmesiz_neden"):
            hatalar.append(f"{kod}: ne eşleme ne de eşleşmesiz nedeni var")
        if k["eslesmeler"] and k.get("eslesmesiz_neden"):
            hatalar.append(f"{kod}: hem eşleme hem eşleşmesiz nedeni var")
        n_kaz = len(dersler[kod]["ogrenme_ciktilari"])
        gorulen = set()
        for e in k["eslesmeler"]:
            b = e["beceri"]
            if b not in beceriler:
                hatalar.append(f"{kod}: ilanlarda olmayan beceri {b}")
            if e["seviye"] not in ESLEME_SEVIYE or e["guven"] not in ESLEME_GUVEN:
                hatalar.append(f"{kod}/{b}: geçersiz seviye/güven {e['seviye']}/{e['guven']}")
            if b in gorulen:
                hatalar.append(f"{kod}: {b} iki kez")
            gorulen.add(b)
            for parca in e["dayanak"].split(","):
                if parca.startswith("K"):
                    for x in parca.replace("K", "").split("-"):
                        if not (x.isdigit() and 1 <= int(x) <= n_kaz):
                            hatalar.append(f"{kod}/{b}: dayanak {parca} dersin {n_kaz} kazanımı dışında")
    for kod in sorted(set(dersler) - gorulen_kod):
        hatalar.append(f"karar verilmemiş ders: {kod} {dersler[kod]['ad']}")

    print("HATA SAYISI:", len(hatalar))
    for h in hatalar:
        print("  -", h)
    if hatalar:
        return len(hatalar)
    tablo_yaz(dersler, {k["kod"]: k for k in kayitlar}, ilan_listesi)
    n_eslesen = sum(1 for k in kayitlar if k["eslesmeler"])
    print(f"{n_eslesen} ders eşlendi ({sum(len(k['eslesmeler']) for k in kayitlar)} satır), "
          f"{len(kayitlar) - n_eslesen} ders eşleşmesiz, {sum(1 for k in kayitlar if k.get('uyari'))} veri uyarısı")
    print("yazıldı:", (BELGELER / "ders_beceri_tablosu.txt").relative_to(BELGELER.parent))
    return 0


def tablo_yaz(dersler, kayit, ilan_listesi):
    """İnsan için okunur eşleme tablosu + ana rollerin must becerilerinin müfredatta karşılanma durumu."""
    kapsam = defaultdict(lambda: {"zorunlu": [], "secmeli": []})
    for kod, k in kayit.items():
        tur = "zorunlu" if dersler[kod]["tur"] == "Zorunlu" else "secmeli"
        for e in k["eslesmeler"]:
            if e["guven"] != "dusuk":
                kapsam[e["beceri"]][tur].append(f"{kod}({e['seviye'][0]})")

    def durum(b):
        k = kapsam.get(b)
        if k and k["zorunlu"]:
            return "ZORUNLU DERS", ", ".join(k["zorunlu"] + k["secmeli"])
        if k and k["secmeli"]:
            return "sadece seçmeli", ", ".join(k["secmeli"])
        return "YOK", ""

    satir = ["DERS -> BECERİ EŞLEME TABLOSU (AKÜ Bilgisayar Mühendisliği, 2022-2023 müfredatı)", "=" * 78,
             "seviye: temel = tanıtır, orta = uygulatır. güven: yuksek/orta/dusuk. Bu dersin KAPSAMIDIR, öğrencinin seviyesi değil.",
             "Dayanak: K = öğrenme çıktısı no, H = hafta no.\n"]
    for kod, d in dersler.items():
        k = kayit[kod]
        bas = f"[{d['yariyil']}. yy] {kod} {d['ad']} ({d['tur']})"
        if k["eslesmeler"]:
            satir.append(bas)
            for e in k["eslesmeler"]:
                satir.append(f"     {e['beceri']:38s} {e['seviye']:6s} güven={e['guven']:6s} {e['dayanak']}"
                             + (f"  - {e['not']}" if e.get("not") else ""))
        else:
            satir.append(bas + f"  -> eşleşme yok: {k['eslesmesiz_neden']}")
        if k.get("uyari"):
            satir.append(f"     ! VERİ UYARISI: {k['uyari']}")
    satir += ["\n\nANA ROLLERİN 'MUST' BECERİLERİ MÜFREDATTA VAR MI?", "=" * 78,
              "Sayı = bu beceriyi 'must' isteyen ilan sayısı (düşük yoğunluklu ilanlar ve 'X veya Y' alternatif satırları hariç).",
              "Müfredat sütunu sadece güveni orta/yüksek eşlemeleri sayar. (t)=temel, (o)=orta.\n"]
    for rol, ad in [("ai", "AI"), ("backend", "BACKEND"), ("it_destek", "IT DESTEK")]:
        sayac = defaultdict(int)
        toplam = 0
        for i in ilan_listesi:
            if i["rol"] != rol or i.get("bilgi_yogunlugu") == "dusuk":
                continue
            toplam += 1
            for r in i["gereksinimler"]:
                if r["oncelik"] == "must" and not r.get("alternatif_grubu") and r["kategori"] != "yumusak":
                    sayac[r["beceri"]] += 1
        satir.append(f"--- {ad} ({toplam} ilan) ---")
        for b, n in sorted(sayac.items(), key=lambda x: (-x[1], x[0])):
            if n < 2:
                continue
            dur, kanit = durum(b)
            satir.append(f"  {n:2d}  {b:36s} {dur:15s} {kanit}")
        satir.append("")
    (BELGELER / "ders_beceri_tablosu.txt").write_text("\n".join(satir), encoding="utf-8-sig")


# =============================================================== ÖĞRENCİ
BUGUN = __import__("datetime").date.today().isoformat()
ARKETIPLER = {"teorik_akademisyen", "alayli_pratikci", "tutorial_avcisi", "gec_uyanan", "dengeli_yildiz",
              "yanlis_yone_odaklanan", "ortalama"}
YONELIMLER = {"ai", "backend", "it", "oyun", "web_on_yuz", "gomulu", "belirsiz"}
OZEL_TIPLER = {"github_yok", "ozel_repo", "vibe_coder", "takim_projesi", "arastirmaci", "calisan_ogrenci"}
GIZLI = {"matematik_temeli", "kodlama_pratigi", "kod_hijyeni", "ingilizce", "erteleme_egilimi", "sistem_ag_yatkinligi"}
ROLLER = {"ai", "backend", "it_destek", "frontend", "mobil", "fullstack"}
# Varsayım: AKÜ 4'lük harf notu katsayıları (standart tablo). DZ = devamsız (0). G = staj geçti.
KATSAYI = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0, "DZ": 0.0}
GECER = {"AA", "BA", "BB", "CB", "CC", "DC", "DD", "G"}
NOTLAR = set(KATSAYI) | {"G"}
KAYNAK_TURU = {"ders", "github", "proje", "staj", "cv_beyani", "deneyim", "hoca", "sertifika"}
ON_KOSUL = {"BM106": ["BM105"], "BM108": ["BM107"], "BM114": ["BM111"]}
TUM_ILK4 = {"BM312", "BM405"}  # ilk 4 yarıyılın tüm zorunlu dersleri başarılı olmalı
REPO_ALAN = {"ad", "ana_dil", "commit_sayisi", "kendi_commit_sayisi", "aktif_hafta", "ilk_commit", "son_commit",
             "readme", "test", "ci", "dockerfile", "fork_mu", "takim_mi", "ai_uretim_izi", "commit_mesaj_kalitesi"}
TARIH = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def ogrenci(yol=ALTIN_TOHUM):
    mufredat = {d["kod"]: d for d in oku(DERSLER)["dersler"]}
    beceriler = {r["beceri"] for i in oku(ILANLAR)["ilanlar"] for r in i["gereksinimler"]}
    veri = oku(yol)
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
        gercek = o.get("tur") == "gercek"     # Faz 9.0: gerçek öğrencide gizli değişken/arketip YOKTUR
        # Gerçekçi sentetik (Faz 9.5): gizli alanları var ama belgeleri gerçek AKÜ belgelerine benzer (transkriptte staj satırı yok)
        gercekci = o.get("tur") == "sentetik_gercekci"
        if not gercek:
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
            if o.get("yonelim") not in YONELIMLER:
                H(oid, f"yonelim {o.get('yonelim')} geçersiz")
            if o.get("uyanis_yariyili") is not None and not 2 <= o["uyanis_yariyili"] <= 8:
                H(oid, f"uyanis_yariyili {o['uyanis_yariyili']}")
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
                (U if gercek else H)(oid, f"{kod}: geçtiği dersi tekrar almış (gerçek öğrencide not yükseltme olabilir)")
            for ok in ON_KOSUL.get(kod, []):
                if not any(n in GECER and y < yy for y, n in gecmis.get(ok, [])):
                    H(oid, f"{kod}: ön koşul {ok} daha önce geçilmemiş")
            if kod in TUM_ILK4:
                for k2, d2 in mufredat.items():
                    if d2["yariyil"] <= 4 and d2["tur"] == "Zorunlu" and k2 not in ("200",):
                        if not any(n in GECER and y < yy for y, n in gecmis.get(k2, [])):
                            H(oid, f"{kod}: ilk 4 yarıyıl dersi {k2} daha önce geçilmemiş")
            gecmis[kod].append((yy, harf))
        def gecti(k, once=99):
            return any(n in GECER and y < once for y, n in gecmis.get(k, []))
        for kod, d in mufredat.items():
            if d["tur"] == "Zorunlu" and d["yariyil"] <= tam and kod not in gecmis:
                # ön koşulu sağlanmadığı için alınamamış ders hata değil, uyarıdır (gerçek hayatta olur)
                # dersin alınabileceği son yarıyıl: tamamlanan yarıyıllardan, dersle aynı dönem türündeki (güz/bahar) en sonuncusu
                son_firsat = max(y for y in range(1, tam + 1) if y % 2 == d["yariyil"] % 2)
                engel = [k for k in ON_KOSUL.get(kod, []) if not gecti(k, son_firsat)]
                if kod in TUM_ILK4:
                    engel += [k for k, d2 in mufredat.items() if d2["yariyil"] <= 4 and d2["tur"] == "Zorunlu" and k != "200" and not gecti(k, son_firsat)]
                if engel:
                    U(oid, f"{kod} alınamamış (ön koşul geçilmemiş: {', '.join(engel[:3])})")
                else:
                    if not ((gercek or gercekci) and kod in ("200", "300")):   # AKÜ transkriptinde staj satırı yok; staj ayrı belgeden gelir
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
        if gh["durum"] not in ("var", "yok", "ozel", "bos"):
            H(oid, f"github durumu {gh['durum']}")
        if gh["durum"] in ("yok", "ozel") and gh["repolar"]:
            H(oid, f"github durumu '{gh['durum']}' ama repo listesi dolu")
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
                # AKÜ transkriptinde staj satırı olmayabiliyor (gerçek öğrenci) -> uyarı
                (U if (gercek or gercekci) else H)(oid, f"staj {s['ders_kodu']} transkriptte yok")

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
    return len(hatalar)


def main(argv):
    komut = argv[1] if len(argv) > 1 else "hepsi"
    if komut == "ilanlar":
        return 1 if ilanlar() else 0
    if komut == "eslesme":
        return 1 if eslesme() else 0
    if komut == "ogrenci":
        return 1 if ogrenci(argv[2] if len(argv) > 2 else ALTIN_TOHUM) else 0
    if komut == "hepsi":
        toplam = 0
        for ad, f in (("İLANLAR", ilanlar), ("DERS->BECERİ EŞLEMESİ", eslesme)):
            print(f"\n==================== {ad} ====================")
            toplam += f()
        print("\n==================== ÖĞRENCİ ====================")
        if ALTIN_TOHUM.exists():
            toplam += ogrenci()
        else:
            print("(öğrenci dosyası yok, atlandı:", ALTIN_TOHUM.relative_to(ALTIN_TOHUM.parents[2]), ")")
        print(f"\nTOPLAM HATA: {toplam}")
        return 1 if toplam else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
