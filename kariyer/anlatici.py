"""Anlatıcı (Faz 9.3): raporun sayılarını öğrencinin anlayacağı sade cümlelere çevirir. Yerel qwen3 kullanır.

KİLİT: LLM sayıyı DEĞİŞTİREMEZ. Puanları, eksikleri ve önerileri kod verir; qwen3 sadece bunları cümleye döker.
Metinde geçen her sayı, verilen bilgilerde birebir bulunmalı. Bulunmuyorsa (uydurma/yanlış yuvarlama) o metin atılır
ve aynı bilgilerden kuralla kurulan sade cümleler kullanılır. Ollama kapalıysa da kural metni kullanılır.

GİZLİLİK: girdiler yalnızca bu bilgisayardaki yerel modele gider; önbellek git dışı gercek/sonuc/ klasöründedir.
"""
import json
import re

ROL_ADI = {"ai": "Yapay Zekâ", "backend": "Backend", "it_destek": "IT Destek"}
SEMA = {"type": "object", "properties": {"genel": {"type": "string"}, "ai": {"type": "string"},
                                         "backend": {"type": "string"}, "it_destek": {"type": "string"}},
        "required": ["genel", "ai", "backend", "it_destek"]}


def ad(b):
    return b.replace("_", " ")


def bilgiler(v, kademe):
    """Rapor kaydından anlatıcıya gidecek kısa bilgi listesi (sayılar 2 basamak, yüzdeler tam sayı)."""
    roller = {}
    for rol, r in v["roller"].items():
        h = max(0.0, min(4.0, r["ham"]))
        artan = [g["ad"] for g in r["gerekce"] if g["katki"] > 0][:2]
        azalan = [g["ad"] for g in r["gerekce"] if g["katki"] < 0][:2]
        oneri = sorted(r.get("oneriler", []), key=lambda o: -o["artis"])
        oneri = oneri[0] if oneri and oneri[0]["artis"] > 0.05 else None
        roller[rol] = {
            "rol": ROL_ADI[rol], "puan": f"{h:.2f}", "kademe": kademe(h), "ilan_karsilama_yuzde": round(r["karsilama"] * 100),
            "puani_artiranlar": artan, "puani_dusurenler": azalan,
            "eksik_beceriler": [ad(x["beceri"]) for x in r["eksikler"][:3]],
            "en_etkili_adim": ({"beceri": ad(oneri["beceri"]), "yeni_puan": f"{max(0, min(4, oneri['yeni_ham'])):.2f}"} if oneri else None),
        }
    en_guclu = max(roller, key=lambda k: float(roller[k]["puan"]))
    return {"en_guclu_rol": ROL_ADI[en_guclu], "guclu_beceriler": [k["beceri"] for k in v["kanitlar"][:5]],
            "staj_sayisi": len(v["ozet"]["stajlar"]), "defterli_staj": sum(1 for s in v["ozet"]["stajlar"] if s["kaynak"] != "cv"),
            "roller": roller}


def istem(b):
    return ("Aşağıda bir bilgisayar mühendisliği öğrencisinin kariyer hazırlık raporunun bilgileri var (JSON). "
            "Öğrenciye 'sen' diye hitap ederek, sade ve samimi bir Türkçeyle yaz:\n"
            "- 'genel': 2-3 cümle: güçlü yanları ve en önemli tavsiye.\n"
            "- 'ai', 'backend', 'it_destek': her rol için 2-3 cümle: puanı NEDEN böyle ve NE yaparsa ilerler.\n"
            "Puanı ve seviyeyi (kademe) TEKRAR YAZMA; onları paragrafın başına kod ekleyecek. Sen sadece nedeni ve tavsiyeyi yaz.\n"
            "KURALLAR:\n"
            "1. Sadece verilen bilgileri kullan. Yeni beceri, şirket, proje veya sayı UYDURMA. Sayıları AYNEN yaz (puan '2.85' ise '2.85').\n"
            "2. Hep İKİNCİ TEKİL şahıs: 'puanın', 'seviyedesin', 'yaparsan'. 'Biz/-iz' kullanma.\n"
            "3. Puan ve seviye cümlesi yazma (kod ekler).\n"
            "4. 'en_etkili_adim' bir SENARYODUR: 'X üzerine bir proje yaparsan puanın yaklaşık Y olabilir' gibi GELECEK/ŞART kipinde yaz; "
            "asla 'çıkardı', 'yükseltti' gibi olmuş gibi yazma.\n"
            "5. Puanlar 0-4 ölçeğinde ve staj/junior seviyesine göredir; 4 senior demek değildir. Abartma; cesaretlendirici ama dürüst ol.\n"
            "ÖRNEK ÜSLUP: 'Ortak becerilerin iyi ama REST API tasarımında kanıtın az. Bu alanda küçük bir proje yaparsan puanın "
            "yaklaşık 2.90 olabilir.'\n\n"
            "BİLGİLER:\n" + json.dumps(b, ensure_ascii=False))


def izinli_sayilar(b):
    s = set()
    def topla(x):
        if isinstance(x, dict):
            for v in x.values():
                topla(v)
        elif isinstance(x, list):
            for v in x:
                topla(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            s.add(str(x))
        elif isinstance(x, str):
            s.update(re.findall(r"\d+(?:[.,]\d+)?", x))
    topla(b)
    s |= {x.replace(".", ",") for x in s} | {"0", "1", "2", "3", "4"}      # ölçek uçları serbest
    return s


YASAK = re.compile(r"(?i)\b(çıkardı|yükseltti|artırdı|arttırdı|yükseldi)\b|\b\w+(yiz|yız|yuz|yüz|iz|ız)\b(?<=deyiz|dayız|teyiz|tayız)")


def sayi_kilidi(metin, izin):
    """Metindeki her sayı verilen bilgilerde olmalı; senaryo geçmiş zamanla ('çıkardı') ya da 'biz' ağzıyla yazılmamalı."""
    return all(n in izin for n in re.findall(r"\d+(?:[.,]\d+)?", metin)) and not YASAK.search(metin)


def sablon(b):
    """LLM yoksa ya da kilit tutmazsa: aynı bilgilerden kuralla kurulan sade cümleler."""
    r = b["roller"]
    en = max(r.values(), key=lambda x: float(x["puan"]))
    out = {"genel": (f"En güçlü olduğun alan {en['rol']} ({en['puan']} / 4, {en['kademe'].lower()}). "
                     + (f"Öne çıkan becerilerin: {', '.join(b['guclu_beceriler'][:3])}. " if b["guclu_beceriler"] else "")
                     + (f"{en['rol']} için en etkili adım {en['en_etkili_adim']['beceri']} alanında küçük ama gerçek bir proje yapmak."
                        if en["en_etkili_adim"] else "Eksik becerilerini somut projelerle kanıtlaman puanını yükseltir."))}
    for k, x in r.items():
        cumle = f"{x['rol']} rolünde puanın {x['puan']} / 4 ({x['kademe'].lower()}); bu alandaki ilanların isteklerini yaklaşık %{x['ilan_karsilama_yuzde']} oranında kanıtlıyorsun."
        if x["eksik_beceriler"]:
            cumle += f" En çok puan kaybettiren eksikler: {', '.join(x['eksik_beceriler'])}."
        if x["en_etkili_adim"]:
            cumle += f" {x['en_etkili_adim']['beceri']} üzerine bir proje yaparsan puanın yaklaşık {x['en_etkili_adim']['yeni_puan']} olabilir."
        out[k] = cumle
    return out


def anlat(v, kademe, llm=None):
    """-> ({'genel','ai','backend','it_destek'}, kaynak 'qwen3' | 'sablon')"""
    b = bilgiler(v, kademe)
    yedek = sablon(b)
    if llm is None:
        return yedek, "sablon"
    try:
        cevap = llm.sor(istem(b), SEMA, num_predict=900)
    except OSError:
        return yedek, "sablon"
    izin = izinli_sayilar(b)
    # Puan + kademe cümlesi her zaman KODDAN gelir (dil modeli bunu bozamaz); qwen3 sadece nedeni/tavsiyeyi ekler
    r = b["roller"]
    en = max(r.values(), key=lambda x: float(x["puan"]))
    bas = {"genel": f"En güçlü olduğun rol {en['rol']}: puanın {en['puan']} / 4 ({en['kademe'].lower()}).",
           **{k: f"Puanın {x['puan']} / 4 ({x['kademe'].lower()}); bu alandaki ilanların isteklerini yaklaşık %{x['ilan_karsilama_yuzde']} oranında kanıtlıyorsun."
              for k, x in r.items()}}
    def ayikla(m, k):
        """Puanı tekrar eden ya da anlamsız oran ifadesi içeren cümleleri at (puan cümlesini kod zaten yazdı)."""
        puanlar = [x["puan"] for x in r.values()] if k == "genel" else [r[k]["puan"]]
        cumle = re.split(r"(?<=[.!?])\s+", m)
        return " ".join(c for c in cumle if not any(p in c or p.replace(".", ",") in c for p in puanlar)
                        and not re.search(r"(?i)karşılaşma|yüzdesi", c)).strip()

    out, kaynak = {}, "qwen3"
    for k in ("genel", "ai", "backend", "it_destek"):
        m = ayikla((cevap.get(k) or "").strip(), k)
        if len(m) > 30 and sayi_kilidi(m, izin):
            out[k] = bas[k] + " " + m
        else:
            out[k], kaynak = yedek[k], "qwen3+sablon"
    return out, kaynak
