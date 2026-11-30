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

LIMIT_NIYET = re.compile(r"limit|sinir|ne kadar|kac (?:tl|lira|para)|yapilabilir mi|yapabilir mi|olur mu|asar|asiyor|"
                         r"asmayan|alinabilir mi|altinda mi|ustunde mi|tutar")
KAPSAM_DISI = re.compile(r"yerli|fiyat avantaj|kdv|parcala|yillik toplam|odenek|kac teklif|piyasa arastir|nasil yapilir|"
                         r"damga")


def esik_turu(metin):
    """bedel / pay / dt / 21f / esik / muhendis ya da None."""
    k = kurallar.sade(metin)
    if KAPSAM_DISI.search(k):
        return None
    tutar_var = bool(kurallar.tutarlari_bul(metin)[0])
    if re.search(r"muhendis|mimar", k) and "mezun" in k:
        return "muhendis"
    if re.search(r"(?:itirazen|basvuru)\w*\s+(?:sikayet\w*\s+)?(?:basvuru\w*\s+)?bedel", k):
        return "bedel"
    if re.search(r"kik pay|kurum pay|ihale kurumu pay|onbinde bes|kik.?[ae] (?:ne kadar )?(?:para )?yatir|kik bedel", k):
        return "pay"
    if re.search(r"dogrudan temin|22\s*[/.\-]?\s*\(?d\b", k) and (LIMIT_NIYET.search(k) or tutar_var):
        return "dt"
    if re.search(r"21\s*[/.\-]?\s*\(?f\b", k) or ("pazarlik" in k and (LIMIT_NIYET.search(k) or tutar_var)
                                                  and not re.search(r"21\s*[/.\-]?\s*\(?[a-eg-z]\b", k)):
        return "21f"
    if "esik deger" in k:
        return "esik"
    return None


# ---------- hesap: döner {metin, soru, kurallar (kanun satırları), anahtarlar (tebliğden alıntılanacak tutarlar)} ----------

def _tutar(b, *sira):
    """b içinden ilk bulunan tutar ve etiketi."""
    for ad in sira:
        if b.get(ad) is not None:
            return b[ad], ad
    return None, None


def esik_hesapla(tur, metin_k, b, is_turu, d):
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
                         f"{tl(x)} × 0,0005 = **{tl(x * 0.0005)}** (sözleşme imzalanırken yatırıldığı aranır).")
        else:
            metin.append(f"Sözleşme bedeli {tl(x)}, {tl(s)} sınırını aşmıyor: KİK payı alınmaz.")
    elif tur == "dt":
        idler.append("esik_22d")
        anahtar += ["dt_buyuksehir", "dt_diger"]
        x, _ = _tutar(b, "tutar", "ym", "teklif")
        bs = None if "buyuksehir" not in metin_k else not re.search(r"buyuksehir\w*\s+(?:degil|disi)", metin_k)
        satirlar = {True: ("Büyükşehir belediyesi sınırları içindeki idareler", d["dt_buyuksehir"]),
                    False: ("Diğer idareler", d["dt_diger"])}
        if x is None:
            metin.append("22/d doğrudan temin tutar sınırları:\n" +
                         "\n".join(f"- {a}: {tl(v)}'yi aşmayan alımlar" for a, v in satirlar.values()))
        else:
            sec = [bs] if bs is not None else [True, False]
            for k_ in sec:
                a, v = satirlar[k_]
                durum = "içinde kalıyor" if x <= v else "aşıyor"
                metin.append(f"{a} için 22/d sınırı {tl(v)}: {tl(x)} bu sınırın {durum}.")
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
            durum = "içinde kalıyor" if x <= v else "aşıyor"
            metin.append(f"21/f sınırı {tl(v)} (mal ve hizmet alımları): yaklaşık maliyet {tl(x)} bu sınırın **{durum}**.")
            if is_turu is None:
                varsayim.append("İşin mal veya hizmet alımı olduğu varsayıldı (21/f yapım işlerini saymıyor).")
    elif tur == "esik":
        idler += ["esik_8", "esik_13"]
        x, _ = _tutar(b, "ym", "tutar")
        if is_turu == "yapim":
            sec = [("Yapım işleri", "esik_yapim")]
        else:
            genel = re.search(r"bakanlik|bakanlig|genel butce|katma butce", metin_k)
            diger = re.search(r"belediye", metin_k)
            if genel and not diger:
                sec = [("Genel bütçeli / katma bütçeli idarelerin mal ve hizmet alımları", "esik_genel")]
            elif diger and not genel:
                sec = [("Diğer idarelerin (belediye vb.) mal ve hizmet alımları", "esik_diger")]
            else:
                sec = [("Genel bütçeli / katma bütçeli idarelerin mal ve hizmet alımları", "esik_genel"),
                       ("Diğer idarelerin mal ve hizmet alımları", "esik_diger")]
                if is_turu is None:
                    sec.append(("Yapım işleri", "esik_yapim"))
                if x is not None:
                    idler.append("esik_butce")
                    soru = ("İhaleyi yapan idare hangisi? Eşik değer idarenin 5018 sayılı Kanundan önceki bütçe "
                            "statüsüne göre belirlenir (genel / katma bütçe ya da diğer).")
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
        if re.search(r"deneyim\w*\s+(?:var|bulunuyor|mevcut)", metin_k):
            idler.append("esik_62h_deneyimli")
            metin.append("Bu hüküm iş deneyimi bulunan mimar ve mühendisler için uygulanmaz.")
        else:
            if not re.search(r"deneyim\w*\s+(?:yok|bulunmuyor|bulunmayan)|deneyimsiz", metin_k):
                varsayim.append("İş deneyiminizin bulunmadığı varsayıldı (bu hüküm deneyimi olanlara uygulanmaz).")
            m = re.search(r"(\d{1,2})\s*(?:yil|sene)", metin_k)
            if m:
                n = int(m.group(1))
                s = min(n, 15)
                metin.append(f"İş deneyimi bulunmayan mühendis veya mimarın, lisans eğitimine uygun yapım işi ihalelerinde "
                             f"mezuniyetten sonra geçen her yılı {tl(v)} benzer iş deneyimi sayılır (en çok 15 yıl): "
                             f"{s} yıl × {tl(v)} = **{tl(s * v)}**." + (" (15 yıl sınırı uygulandı.)" if n > 15 else "")
                             + " Girebileceğiniz ihalenin büyüklüğü, o ihalede istenen iş deneyimi oranına göre bu "
                             "tutarla karşılaştırılarak belirlenir.")
            else:
                metin.append(f"Mezuniyetten sonra geçen her yıl {tl(v)} benzer iş deneyimi sayılır (en çok 15 yıl, lisans "
                             "eğitimine uygun yapım işlerinde).")
                soru = "Mezuniyetinizden bu yana kaç tam yıl geçtiğini yazarsanız tutarı hesaplarım."
    return {"metin": "\n".join(metin) if tur == "esik" else "\n\n".join(metin), "soru": soru,
            "kurallar": list(dict.fromkeys(idler)), "anahtarlar": anahtar, "varsayimlar": varsayim}
