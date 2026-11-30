"""Eşik değerler ve parasal limitler: tutarlar koda YAZILMAZ, her seferinde yüklü Eşik Değerler Tebliği'nden okunur.
Tebliğ Madde 3 "belirtilen ESKİ,-TL (yazı) YENİ,-TL (yazı)" çiftleri sırayla okunur ve aynı tebliğin Ek tablosuyla
karşılaştırılır. Kalem sayısı, iki kaynak ya da dönem tutmazsa okuma reddedilir ve kural cevap vermez (eski ya da yanlış
rakam asla söylenmez). Yeni yılın tebliği yüklenince rakamlar kod değişmeden güncellenir."""
import re                                                           # metin okuma
from datetime import date                                           # dönem

import kurallar                                                     # sade, tl, teminat_bilgileri, TUR_ADI

TEBLIG = "Eşik Değerler ve Parasal Limitler Tebliği"                # sürüm zinciri adı (mevzuat_belge.baslik)
CIFT = re.compile(r"(\d{1,3}(?:\.\d{3})+),-TL\s*\([^)]*\)\s*(\d{1,3}(?:\.\d{3})+),-TL")   # eski -> yeni
EK_CIFT = re.compile(r"(\d{1,3}(?:\.\d{3})+)\s*\|\s*(\d{1,3}(?:\.\d{3})+)")
DONEM = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})\s*[–-]\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*DÖNEMİNDE")
BASLANGIC = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4}) tarihinden itibaren geçerli")
# Madde 3'teki çiftlerin sırası (kanun maddesi / bent sırasıyla). Sayı değişirse okuma reddedilir.
ANAHTARLAR = ["k3g",                                                # 3/g (savunma istisnası, kullanılmıyor)
              "esik_genel", "esik_diger", "esik_yapim",             # 8/a, 8/b, 8/c
              "b13_1a", "b13_1b", "b13_2a", "b13_2b", "b13_2c", "b13_3a", "b13_3b",   # 13/b ilan dilimleri
              "pazarlik_f",                                         # 21/f
              "dt_buyuksehir", "dt_diger",                          # 22/d
              "kik_pay_sinir",                                      # 53/j-1
              "bedel_ym1", "bedel1", "bedel_ym2", "bedel2", "bedel_ym3", "bedel3", "bedel4",   # 53/j-2
              "muhendis_yillik"]                                    # 62/h
SIRALI = [("esik_genel", "esik_diger", "esik_yapim"), ("dt_diger", "dt_buyuksehir"),
          ("bedel_ym1", "bedel_ym2", "bedel_ym3"), ("bedel1", "bedel2", "bedel3", "bedel4")]   # küçükten büyüğe olmalı
_onbellek = None


def _sayi(s):
    return int(s.replace(".", ""))


def tebliğ_metinleri(db):
    """Güncel tebliğin Madde 3 metni ve Ek tablo metni."""
    satirlar = db.execute("""SELECT p.madde, p.metin FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
                             WHERE b.baslik = %s AND b.guncel ORDER BY p.sira""", (TEBLIG,)).fetchall()
    m3 = "\n".join(m for madde, m in satirlar if madde == "3")
    ek = "\n".join(m for madde, m in satirlar if "DÖNEMİNDE" in m)
    return m3, ek


EK_BOLUM = {"8": ["esik_genel", "esik_diger", "esik_yapim"], "3(g)": ["k3g"],
            "13(b)": ["b13_1a", "b13_1b", "b13_2a", "b13_2b", "b13_2c", "b13_3a", "b13_3b"], "21(f)": ["pazarlik_f"],
            "22(d)": ["dt_buyuksehir", "dt_diger"], "53(j)/1": ["kik_pay_sinir"],
            "53(j)/2": ["bedel_ym1", "bedel1", "bedel_ym2", "bedel2", "bedel_ym3", "bedel3", "bedel4"],
            "62(h)": ["muhendis_yillik"]}                             # Ek tablodaki "MADDE x" başlığı -> Madde 3 kalemleri


def _ek_bolum_kontrol(ciftler, ek):
    """Ek tablodaki her "MADDE …" bölümünün tutarları, Madde 3'te o bende ait kalemlerle aynı mı? Döner hata metni ya da None."""
    parca = re.split(r"MADDE\s+([0-9]+\s*(?:\([a-zğüşıöç]\))?\s*(?:/\s*\d)?)\s*\|", ek)
    if len(parca) < 3:
        return "Ek tabloda madde başlıkları okunamadı"
    m3 = dict(zip(ANAHTARLAR, ciftler))
    goruldu = set()
    for i in range(1, len(parca), 2):
        ad = re.sub(r"\s+", "", parca[i])
        if ad not in EK_BOLUM:
            return f"Ek tabloda beklenmeyen bölüm: {ad}"
        goruldu.add(ad)
        if set(EK_CIFT.findall(parca[i + 1])) != {m3[k] for k in EK_BOLUM[ad]}:
            return f"Ek tablodaki {ad} tutarları Madde 3'teki ilgili kalemlerle uyuşmuyor"
    if goruldu != set(EK_BOLUM):
        return "Ek tabloda bazı bölümler eksik"
    return None


def oku(m3, ek):
    """Saf okuma (test edilebilir). Döner {anahtar: yeni tutar, "_yazi": {anahtar: "1.021.827"}, "_bas", "_son"} ya da
    {"_hata": neden}."""
    ciftler = CIFT.findall(m3)
    if len(ciftler) != len(ANAHTARLAR):
        return {"_hata": f"tebliğ Madde 3'te {len(ciftler)} kalem okundu, {len(ANAHTARLAR)} bekleniyordu"}
    ek_ciftler = set(EK_CIFT.findall(ek))
    if not ek_ciftler or set(ciftler) != ek_ciftler:
        return {"_hata": "tebliğ Madde 3 ile Ek tablodaki tutarlar birebir uyuşmuyor"}
    if any(_sayi(yeni) <= _sayi(eski) for eski, yeni in ciftler):
        return {"_hata": "yeni tutarlardan biri eskisinden büyük değil"}
    d = {k: _sayi(yeni) for k, (eski, yeni) in zip(ANAHTARLAR, ciftler)}
    for grup in SIRALI:
        if any(d[a] >= d[b] for a, b in zip(grup, grup[1:])):
            return {"_hata": f"tutar sırası beklenenden farklı: {grup}"}
    hata = _ek_bolum_kontrol(ciftler, ek)                          # satırlar yer değiştirdiyse yakalanır
    if hata:
        return {"_hata": hata}
    m = DONEM.search(ek)
    b = BASLANGIC.search(m3)
    if not m or not b:
        return {"_hata": "tebliğin geçerlilik dönemi okunamadı"}
    bas, son = date(int(m[3]), int(m[2]), int(m[1])), date(int(m[6]), int(m[5]), int(m[4]))
    if date(int(b[3]), int(b[2]), int(b[1])) != bas:
        return {"_hata": "Madde 3 ve Ek tablodaki dönem başlangıcı farklı"}
    d.update({"_yazi": {k: yeni for k, (eski, yeni) in zip(ANAHTARLAR, ciftler)}, "_bas": bas, "_son": son})
    return d


def degerler(db, bugun, yenile=False):
    """Bugün geçerli tutarlar ya da {"_hata"}. Okuma süreç başına bir kez (mevzuat yeniden yüklenince yenile=True)."""
    global _onbellek
    if _onbellek is None or yenile:
        _onbellek = oku(*tebliğ_metinleri(db))
        if "_hata" in _onbellek:
            print(f"[kural] DEVRE DIŞI: eşik/limit — {_onbellek['_hata']}")   # terminale kayıt (ileride panel)
    d = _onbellek
    if "_hata" in d:
        return d
    if not d["_bas"] <= bugun <= d["_son"]:
        return {"_hata": f"yüklü tebliğ {d['_bas']:%d.%m.%Y}–{d['_son']:%d.%m.%Y} dönemi için; bugünün (yeni dönem) tebliği "
                         "henüz yüklenmedi"}
    return d


# ---------- soru türü (sade yazım) ----------

LIMIT_NIYET = re.compile(r"limit|sinir|ne kadar|kac (?:tl|lira|para)|asar|asiyor|asmayan|altinda mi|ustunde mi|"
                         r"ustu mu|alti mi|tutar")                  # "yapılabilir mi" tek başına limit sorusu değil
KAPSAM_DISI = re.compile(r"yerli|fiyat avantaj|kdv|parcala|\bbol(?:sek|ersek|mek|erek|unur|dur|duk)\b|fatura|"
                         r"yillik toplam|odenek|kac teklif|piyasa arastir|nasil yapilir|damga|iade|geri al|"
                         r"temsil|agirlama|konaklama|22\s*[/.\-]?\s*\(?[a-ce-z]\)?(?![a-z])|"
                         r"kac gun|\bsure(?!c)|surer|ne zaman|kac gunde|ilan suresi|katil|yabanci|teminat|belge iste")
ESIK_KONU = re.compile(r"esik\s*(?:de\w*|ust\w*|alt\w*)")           # "eşik değer", "esik degr", "eşik üstü"


def kapsam_disi(metin):
    """Eşik/limit yolunun cevaplamadığı konu (süre, iade, parçalama, temsil ağırlama, başka 22 bendi...)."""
    return bool(KAPSAM_DISI.search(kurallar.sade(metin)))


def esik_turu(metin):
    """bedel / pay / dt / 21f / esik / muhendis ya da None."""
    k = kurallar.sade(metin)
    if re.search(r"muhendis|mimar", k) and "mezun" in k and not re.search(r"iade|kdv", k):
        return "muhendis"                                           # "yıl" geçtiği için süre kelimeleri burada sorun değil
    if KAPSAM_DISI.search(k):
        return None
    tutar_var = bool(kurallar.tutarlari_bul(metin)[0])
    niyet = bool(LIMIT_NIYET.search(k)) or tutar_var
    if re.search(r"itiraz\w*", k) and re.search(r"bedel|ucret|yatir|ne kadar|kac (?:tl|lira|para)", k):
        return "bedel"                                              # itiraz(en şikayet) başvuru bedeli
    if re.search(r"kik pay|kurum pay|ihale kurumu pay|onbinde bes|kik.?[ae] (?:ne kadar )?(?:para )?yatir|kik bedel", k):
        return "pay"
    if re.search(r"dogrudan temin|\bdt\b|22\s*[/.\-]?\s*\(?d\)?(?![a-z])", k) and niyet:
        return "dt"
    if (re.search(r"21\s*[/.\-]?\s*\(?f\)?(?![a-z])", k) or "pazarlik" in k) and niyet \
            and not re.search(r"21\s*[/.\-]?\s*\(?[a-eg-z]\)?(?![a-z])", k):
        return "21f"
    if ESIK_KONU.search(k) and niyet:
        return "esik"
    return None


# ---------- hesap: döner {metin, soru, kurallar (kanun satırları), anahtarlar (tebliğden alıntılanacak tutarlar)} ----------

def idare_turu(k):
    """'genel' (bakanlık, genel/katma bütçe; olumsuz değilse), 'diger' (belediye, KİT, il özel idaresi) ya da None
    (belirsiz: döner sermaye, üniversite, hastane, birden çok ipucu...). Tebliğ Madde 4: 5018 öncesi bütçe statüsü."""
    if re.search(r"doner sermaye|universite|hastane|sgk|sosyal guvenlik|fon\b|ajans|birlig", k):
        return None                                                 # statüsü yorum ister: sorulur
    genel = re.search(r"(?:genel|katma) butce\w*(?!\w*\s+(?:\w+\s+){0,1}(?:degil|olmayan|disi))", k) \
        and not re.search(r"(?:genel|katma) butce\w*\s+(?:\w+\s+){0,1}(?:degil|olmayan|disi)", k)
    bakanlik = re.search(r"bakanlik|bakanlig", k)
    diger = re.search(r"belediye|\bkit\b|kamu iktisadi|il ozel idare|iktisadi devlet", k) \
        and not re.search(r"belediye\w*\s+(?:degil|olmayan)", k)
    if (genel or bakanlik) and not diger:
        return "genel"
    if diger and not (genel or bakanlik):
        return "diger"
    return None


def buyuksehir_mi(k):
    """True (açıkça büyükşehir içi) / False (dışı, değil, olmayan, yok) / None (belirsiz ya da hiç geçmiyor)."""
    if "buyuksehir" not in k:
        return None
    if re.search(r"buyuksehir\w*.{0,25}?\b(?:mi|mu)\b|bilmiyor|emin degil", k):
        return None
    if re.search(r"buyuksehir\w*(?:\s+\w+){0,3}?\s+(?:degil\w*|disi\w*|olmayan|yok)\b|buyuksehir\s+yok", k):
        return False
    return True


def _tutar(b, *sira):
    """b içinden ilk bulunan tutar ve etiketi."""
    for ad in sira:
        if b.get(ad) is not None:
            return b[ad], ad
    return None, None


def mezuniyet_yili(k, bugun):
    """Mezuniyetten bu yana tam yıl: (n, belirsiz). "mezun olalı 7 yıl" / "7 yıldır mezunum" / "2 yıl önce mezun" -> 7;
    "2011 yılında mezun" -> (bugun.yil - 2011, belirsiz: ay bilinmiyor). Ondalıklı yıl ("3,5 yıl") ya da bulunamazsa (None, _)."""
    if re.search(r"\d+[.,]\d+\s*(?:yil|sene)", k):
        return None, False                                          # "3,5 yıl": tam yıl sorulur
    m = re.search(r"((?:19|20)\d{2})\s*(?:yil\w*|'?\s*(?:de|da|te|ta)\b)?\s*(?:\w+\s+){0,2}?mezun", k)
    if m:
        return bugun.year - int(m.group(1)), True
    for kalip in (r"mezun\w*\s+(?:\w+\s+){0,2}?(\d{1,2})\s*(?:yil|sene)", r"(\d{1,2})\s*(?:yil|sene)\w*\s+(?:\w+\s+){0,2}?mezun"):
        m = re.search(kalip, k)
        if m:
            return int(m.group(1)), False
    tek = re.findall(r"(?<![\d.,])(\d{1,2})\s*(?:yil|sene)", k)
    if "mezun" in k and len(tek) == 1:
        return int(tek[0]), False                                   # takip cevabı: "8 yıl"
    return None, False


def esik_hesapla(tur, metin_k, b, is_turu, d, bugun=None):
    bugun = bugun or date.today()                                    # mezuniyet yılından tam yıl hesabı için
    tl = kurallar.tl
    metin, soru, idler, anahtar, varsayim = [], None, [], [], []
    if tur == "bedel":
        idler.append("esik_53j2")
        anahtar += ["bedel_ym1", "bedel1", "bedel_ym2", "bedel2", "bedel_ym3", "bedel3", "bedel4"]
        ym, ad = _tutar(b, "ym", "tutar")
        if ad == "tutar":
            varsayim.append(f"Yazdığınız {tl(ym)} tutarı ihalenin yaklaşık maliyeti olarak alındı.")
        dilim = [(f"{tl(d['bedel_ym1'])}'ye kadar", d["bedel1"]),
                 (f"{tl(d['bedel_ym1'])}'den {tl(d['bedel_ym2'])}'ye kadar", d["bedel2"]),
                 (f"{tl(d['bedel_ym2'])}'den {tl(d['bedel_ym3'])}'ye kadar", d["bedel3"]),
                 (f"{tl(d['bedel_ym3'])} ve üzeri", d["bedel4"])]
        if ym is None:
            metin.append("İtirazen şikayet başvuru bedeli ihalenin yaklaşık maliyetine göre:\n" +
                         "\n".join(f"- Yaklaşık maliyet {a}: {tl(v)}" for a, v in dilim))
            soru = "Yaklaşık maliyeti yazarsanız hangi dilime girdiğini hesaplarım."
        elif ym == d["bedel_ym3"]:
            metin.append(f"Yaklaşık maliyet tam {tl(ym)}: kanun metni bu tutarı hem '{tl(d['bedel_ym3'])}'ye kadar' "
                         f"dilimine ({tl(d['bedel3'])}) hem 've üzerinde' dilimine ({tl(d['bedel4'])}) koyuyor. Hangisinin "
                         "uygulanacağını KİK'ten teyit edin.")
        else:
            i = 0 if ym <= d["bedel_ym1"] else 1 if ym <= d["bedel_ym2"] else 2 if ym < d["bedel_ym3"] else 3
            metin.append(f"Yaklaşık maliyet {tl(ym)} → '{dilim[i][0]}' dilimi: itirazen şikayet başvuru bedeli "
                         f"**{tl(dilim[i][1])}**.")
    elif tur == "pay":
        idler.append("esik_53j1")
        anahtar.append("kik_pay_sinir")
        x, ad = _tutar(b, "teklif", "tutar", "ym")
        if ad in ("tutar", "ym"):
            varsayim.append(f"Yazdığınız {tl(x)} tutarı sözleşme bedeli olarak alındı.")
        s = d["kik_pay_sinir"]
        if x is None:
            metin.append(f"Sözleşme bedeli {tl(s)}'yi aşan sözleşmelerde yükleniciden sözleşme bedelinin onbinde beşi "
                         "KİK payı olarak alınır; sözleşme imzalanırken yatırıldığı aranır.")
            soru = "Sözleşme bedelini yazarsanız tutarı hesaplarım."
        elif x > s:
            metin.append(f"Sözleşme bedeli {tl(x)}, {tl(s)} sınırını aşıyor: KİK payı sözleşme bedelinin onbinde beşi: "
                         f"{tl(x)} × 0,0005 = **{tl(kurallar.yukari(x * 0.0005))}** (sözleşme imzalanırken yatırıldığı aranır).")
        else:
            metin.append(f"Sözleşme bedeli {tl(x)}, {tl(s)} sınırını aşmıyor: KİK payı alınmaz.")
    elif tur == "dt":
        idler.append("esik_22d")
        anahtar += ["dt_buyuksehir", "dt_diger"]
        x, _ = _tutar(b, "tutar", "ym", "teklif")
        bs = buyuksehir_mi(metin_k)
        satirlar = {True: ("Büyükşehir belediyesi sınırları içindeki idareler", d["dt_buyuksehir"]),
                    False: ("Diğer idareler", d["dt_diger"])}
        if x is None:
            metin.append("22/d doğrudan temin tutar sınırları:\n" +
                         "\n".join(f"- {a}: {tl(v)}'yi aşmayan alımlar" for a, v in satirlar.values()))
        else:
            sec = [bs] if bs is not None else [True, False]
            for k_ in sec:
                a, v = satirlar[k_]
                durum = "bu sınırın içinde kalıyor" if x <= v else "bu sınırı aşıyor"
                metin.append(f"{a} için 22/d sınırı {tl(v)}: {tl(x)} {durum}.")
            if bs is None:
                soru = "İdare büyükşehir belediyesi sınırları içinde mi? Sonuç buna göre değişiyor."
        metin.append("Bu yalnızca tutar sınırıdır; alımın 22/d kapsamına girip girmediği ayrıca değerlendirilir.")
    elif tur == "21f":
        idler.append("esik_21f")
        anahtar.append("pazarlik_f")
        x, _ = _tutar(b, "ym", "tutar")
        v = d["pazarlik_f"]
        if is_turu == "yapim":
            metin.append(f"21/f bendi yalnızca yaklaşık maliyeti {tl(v)}'ye kadar olan mamul mal, malzeme veya hizmet "
                         "alımlarını sayıyor; yapım işlerini saymıyor.")
        elif x is None:
            metin.append(f"21/f: yaklaşık maliyeti {tl(v)}'ye kadar olan mamul mal, malzeme veya hizmet alımları "
                         "pazarlık usulüyle yapılabilir.")
        else:
            durum = "bu sınırın içinde kalıyor" if x <= v else "bu sınırı aşıyor"
            metin.append(f"21/f sınırı {tl(v)} (mal ve hizmet alımları): yaklaşık maliyet {tl(x)} **{durum}**.")
            if is_turu is None:
                varsayim.append("İşin mal veya hizmet alımı olduğu varsayıldı (21/f yapım işlerini saymıyor).")
    elif tur == "esik":
        idler += ["esik_8", "esik_13"]
        x, _ = _tutar(b, "ym", "tutar")
        genel_a = ("Genel bütçeli / katma bütçeli idarelerin mal ve hizmet alımları", "esik_genel")
        diger_a = ("Diğer idarelerin (belediye, KİT, il özel idaresi vb.) mal ve hizmet alımları", "esik_diger")
        yapim_a = ("Yapım işleri", "esik_yapim")
        idare = idare_turu(metin_k)
        if is_turu == "yapim":
            sec = [yapim_a]
        else:
            sec = [genel_a] if idare == "genel" else [diger_a] if idare == "diger" else [genel_a, diger_a]
            if is_turu is None:
                sec.append(yapim_a)                                 # iş türü yazılmadı: yapım eşiği de gösterilir
            if x is not None and (idare is None or is_turu is None):
                sorular_ = []
                if idare is None:
                    idler.append("esik_butce")
                    sorular_.append("İhaleyi yapan idare hangisi? Eşik değer idarenin 5018 sayılı Kanundan önceki bütçe "
                                    "statüsüne göre belirlenir (genel / katma bütçe ya da diğer).")
                if is_turu is None:
                    sorular_.append("İş mal alımı, hizmet alımı mı yoksa yapım işi mi?")
                soru = " ".join(sorular_)
        for a, k_ in sec:
            anahtar.append(k_)
            v = d[k_]
            if x is None:
                metin.append(f"- {a}: eşik değer {tl(v)}")
            else:
                durum = "eşik değere eşit veya üstünde (eşik değer üstü ihale)" if x >= v else "eşik değerin altında"
                metin.append(f"- {a}: eşik değer {tl(v)}; yaklaşık maliyet {tl(x)} **{durum}**.")
        metin.insert(0, "Eşik değerler (yaklaşık maliyete göre; eşit veya aşan ihaleler eşik değer üstü sayılır):")
    elif tur == "muhendis":
        idler.append("esik_62h")
        anahtar.append("muhendis_yillik")
        v = d["muhendis_yillik"]
        if re.search(r"deneyim\w*\s+(?:belge\w*\s+)?(?:var|bulunuyor|mevcut|aldim|aldik)|belge\w*\s+(?:var|aldim|aldik)", metin_k):
            idler.append("esik_62h_deneyimli")
            metin.append("Bu hüküm iş deneyimi bulunan mimar ve mühendisler için uygulanmaz.")
        else:
            if not re.search(r"deneyim\w*\s+(?:yok|bulunmuyor|bulunmayan)|deneyimsiz", metin_k):
                varsayim.append("İş deneyiminizin bulunmadığı varsayıldı (bu hüküm deneyimi olanlara uygulanmaz).")
            n, belirsiz = mezuniyet_yili(metin_k, bugun)
            if n is not None:
                if is_turu in ("mal", "hizmet", "danismanlik"):
                    metin.append("Dikkat: 62/h hükmü yalnızca lisans eğitimine uygun YAPIM işi ihalelerinde uygulanır.")
                yillar_ = sorted({min(x, 15) for x in ([n] if not belirsiz else [n - 1, n])})
                hes = [f"{s} yıl × {tl(v)} = **{tl(s * v)}**" for s in yillar_]
                metin.append(f"İş deneyimi bulunmayan mühendis veya mimarın, lisans eğitimine uygun yapım işi ihalelerinde "
                             f"mezuniyetten sonra geçen her tam yılı {tl(v)} benzer iş deneyimi sayılır (en çok 15 yıl): "
                             + " ya da ".join(hes) + "." + (" (15 yıl sınırı uygulandı.)" if max(n, 0) > 15 else "")
                             + " Girebileceğiniz ihalenin büyüklüğü, o ihalede istenen iş deneyimi oranına göre bu "
                             "tutarla karşılaştırılarak belirlenir.")
                if belirsiz:
                    soru = "Mezuniyet tarihinizi (gün/ay/yıl) yazarsanız tam yıl sayısını kesinleştiririm."
            else:
                metin.append(f"Mezuniyetten sonra geçen her tam yıl {tl(v)} benzer iş deneyimi sayılır (en çok 15 yıl, "
                             "lisans eğitimine uygun yapım işlerinde).")
                soru = "Mezuniyetinizden bu yana kaç tam yıl geçtiğini (ya da mezuniyet tarihinizi) yazarsanız tutarı hesaplarım."
    return {"metin": "\n".join(metin) if tur == "esik" else "\n\n".join(metin), "soru": soru,
            "kurallar": list(dict.fromkeys(idler)), "anahtarlar": anahtar, "varsayimlar": varsayim}
