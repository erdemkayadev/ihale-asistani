"""Süre kuralları: şikayet, itirazen şikayet, sözleşmeye davet, bekleme, açıklama talebi (isteklinin kendi süreleri).
Tarihler SADECE kullanıcının mesajından; hesabı kod yapar. Dayanaklar kurallar.py tablosunda (sure_* satırları).
Tatil: hafta sonu + resmi tatiller (holidays paketi; dini bayramlar her yıl değişir). Arife yarım gündür, iş günü sayılır."""
import re                                                           # tarih etiketleri
from datetime import date, timedelta                                # gün hesabı

import holidays                                                     # Türkiye resmi tatilleri (dini bayramlar dahil)

import kurallar                                                     # sade, TARIH_TAM, CUMLE_AYIRICI

GUN_ADI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
_tatil = {}                                                         # yıl -> {tarih: ad} (önbellek)


def tatiller(yil):
    """O yılın resmi tatilleri {tarih: ad}."""
    if yil not in _tatil:
        _tatil[yil] = dict(holidays.Turkey(years=yil, language="tr"))
    return _tatil[yil]


def tatil_mi(g):
    """Cumartesi, pazar ya da resmi tatil mi? (İdari izin günleri iş günüdür: Tebliğ 4(6).)"""
    return g.weekday() >= 5 or g in tatiller(g.year)


def dini_bayram_mi(g):
    """Ramazan ya da Kurban Bayramı günü mü?"""
    ad = tatiller(g.year).get(g, "")
    return "Ramazan" in ad or "Kurban" in ad


def arife_mi(g):
    """Yarım gün (öğleden sonra tatil): dini bayram arifesi ya da 28 Ekim."""
    ertesi = g + timedelta(days=1)
    return (g.month, g.day) == (10, 28) or (dini_bayram_mi(ertesi) and not dini_bayram_mi(g))


def yaz(g):
    """date -> '14.12.2026 Pazartesi'."""
    return f"{g:%d.%m.%Y} {GUN_ADI[g.weekday()]}"


def ileri(bas, gun):
    """'Bas tarihini izleyen günden itibaren gun gün' -> (son gün, tatil yüzünden uzamadan önceki son gün)."""
    ham = bas + timedelta(days=gun)
    son = ham
    while tatil_mi(son):
        son += timedelta(days=1)                                    # Tebliğ 4(5): ilk iş gününün bitimine kadar uzar
    return son, ham


def tatil_aciklama(bas, son):
    """bas..son-1 arasındaki tatil günlerinin adları: '26.02 Ramazan Bayramı, 27.02 Ramazan Bayramı, 28.02 hafta sonu'."""
    parca, g = [], bas
    while g < son:
        ad = tatiller(g.year).get(g) or ("hafta sonu" if g.weekday() >= 5 else None)
        if ad:
            parca.append(f"{g:%d.%m} {ad}")
        g += timedelta(days=1)
    return ", ".join(parca)


def onceki_is_gunu(g):
    """g tatilse ondan önceki ilk iş günü, değilse kendisi (güvenli taraf)."""
    while tatil_mi(g):
        g -= timedelta(days=1)
    return g


def uc_is_gunu_once(ihale):
    """Dokümana şikayette son gün: ihale tarihinden 3 iş günü öncesi (Tebliğ 4(7): Pazartesi ihalesi -> önceki Salı).
    Arada tam 3 iş günü kalır: geriye doğru 4. iş günü."""
    g, sayilan = ihale, 0
    while sayilan < 4:
        g -= timedelta(days=1)
        if not tatil_mi(g):
            sayilan += 1
    return g


def bayram_notu(bas, son):
    """Hesap aralığında dini bayram ya da son gün arife ise uyarı; aralıkta bayram tarihi doğrulanmamış (tahmini) yıl
    varsa ayrıca uyarı. Döner: metin ya da None."""
    notlar = []
    g = bas
    while g <= son + timedelta(days=3):
        if dini_bayram_mi(g) or (g == son and arife_mi(g)):
            notlar.append("Hesap aralığında bayram ya da arife (yarım gün) var: bayram tarihlerini ve idari izinleri "
                          "resmi takvimden kontrol edin (idari izin günleri iş günü sayılır).")
            break
        g += timedelta(days=1)
    yillar = [y for y in range(bas.year, (son + timedelta(days=3)).year + 1) if not bayram_dogrulanmis(y)]
    if yillar:
        notlar.append(f"{', '.join(map(str, yillar))} yılının dini bayram tarihleri Diyanet takvimiyle doğrulanmadı "
                      "(tahmini); bayram bu aralığa denk gelirse son gün değişebilir, resmi takvimden kontrol edin.")
    return " ".join(notlar) or None


# Diyanet "Dini Günler" listelerinden okunan bayram 1. günleri (2026-12-01, vakithesaplama.diyanet.gov.tr
# icerik.php?icerik=154 (2027), 185 (2028), 186 (2029), 187 (2030), 188 (2031), 189 (2032), 190 (2033)).
# Paket bu tarihlerle aynı değilse o yıl "doğrulanmadı" sayılır. Yeni yıl yayımlanınca buraya eklenir.
DIYANET_BAYRAM = {
    2026: ([date(2026, 3, 20)], [date(2026, 5, 27)]),                   # dinigunler.php?yil=2026
    2027: ([date(2027, 3, 9)], [date(2027, 5, 16)]),
    2028: ([date(2028, 2, 26)], [date(2028, 5, 5)]),
    2029: ([date(2029, 2, 14)], [date(2029, 4, 24)]),
    2030: ([date(2030, 2, 4)], [date(2030, 4, 13)]),
    2031: ([date(2031, 1, 24)], [date(2031, 4, 2)]),
    2032: ([date(2032, 1, 14)], [date(2032, 3, 22)]),
    2033: ([date(2033, 1, 2), date(2033, 12, 23)], [date(2033, 3, 11)]),   # 2033'te iki Ramazan Bayramı
}


def paket_bayram_ilk_gunleri(yil):
    """Paketteki Ramazan ve Kurban bayramlarının 1. günleri: ([ramazan...], [kurban...])."""
    t = tatiller(yil)
    ilk = lambda ad: sorted(g for g, a in t.items() if ad in a and ad not in t.get(g - timedelta(days=1), ""))
    return ilk("Ramazan"), ilk("Kurban")


def bayram_dogrulanmis(yil):
    """O yılın dini bayram tarihleri Diyanet listesiyle doğrulanmış ve paketle aynı mı?"""
    return yil in DIYANET_BAYRAM and paket_bayram_ilk_gunleri(yil) == DIYANET_BAYRAM[yil]


# ---------- soru türü ve tarih ayıklama (sade yazımla: Türkçe harfsiz yazan da eşleşsin) ----------

NIYET = re.compile(r"son gun|kac gun|ne zamana kadar|\bsure(?!c)|en gec|hangi tarih|ne zaman|kacina kadar|gecti mi|kacir|"
                   r"yetis|kac is gunu|ne kadar zaman")
KAPSAM_DISI = re.compile(r"dava|mahkeme|yargi|bedel|ucret|teminat|posta|iadeli|taahhutlu|belge|dilekce|is deneyim|"
                         r"kabul|sozlesme suresi|is bitim|teslim|gecikme|ceza|fesih")
GECMIS_YIL = re.compile(r"\b((?:19|20)\d{2})\s*(?:yili|'?\s*(?:de|da|te|ta|nde|nda)\b)")
BC = re.compile(r"21\s*/?\s*\(?\s*[bc]\b|21 inci maddenin \(?[bc]")   # 21/b, 21/c: 5 gün
DOKUMAN_KONU = re.compile(r"sartname|dokuman|ilan|zeyilname")
KARAR_YOK = re.compile(r"karar (?:vermedi|almadi|alinmadi|cikmadi|verilmedi)|cevap (?:vermedi|gelmedi|verilmedi)|"
                       r"yanit (?:vermedi|gelmedi)|sonuclandirmadi")
ETIKET = {"bildirim": re.compile(r"bildiri|teblig|gonderildi|ulasti|geldi"),
          "karar": re.compile(r"karar"),
          "farkina": re.compile(r"fark|ogren"),
          "dokuman": re.compile(r"indir|dokuman|sartname"),
          "ilan": re.compile(r"ilan"),
          "ihale": re.compile(r"ihale(?:si|nin)?\s+(?:tarihi|gunu)|ihale(?:si)?(?=\s+\d)|son teklif|teklif verme"),
          "sikayet": re.compile(r"sikayet (?:ettik|ettim|etti|tarihi)|sikayet\w* (?:basvuru|dilekce)\w* (?:yaptik|verdik|yaptim)|"
                                r"basvurduk")}
BASLANGIC = {"sikayet": ["bildirim", "farkina", "karar", "dokuman", "ilan", "tarih"],    # öncelik sırası
             "itirazen": ["karar", "bildirim", "tarih"], "iptal": ["karar", "bildirim", "tarih"],
             "davet": ["bildirim", "karar", "tarih"], "bekleme": ["bildirim", "karar", "tarih"]}
ETIKET_YAZI = {"bildirim": "bildirim", "farkina": "farkına varma", "karar": "karar bildirim", "dokuman": "doküman indirme",
               "ilan": "ilan", "tarih": "yazdığınız"}


def sure_turu(metin):
    """Süre hesabı sorusu mu? Döner sikayet / itirazen / iptal / davet / bekleme / aciklama ya da None (model yolu)."""
    k = kurallar.sade(metin)
    if not NIYET.search(k) or KAPSAM_DISI.search(k):
        return None
    if re.search(r"itirazen|kuruma (?:sikayet|basvur)|kik.?e (?:sikayet|basvur)", k):
        return "iptal" if "iptal" in k else "itirazen"
    if "sikayet" in k:
        return "sikayet"
    if re.search(r"sozlesmeye davet|davet yazi|sozlesme imzala\w* (?:icin|davet)|imzalamam", k):
        return "davet"
    if re.search(r"sozlesme\w* (?:ne zaman|en erken|hangi tarih)\w* imzalan|imzalanabilir", k):
        return "bekleme"
    if re.search(r"aciklama (?:talep|iste)|idareye soru|soru sor", k):
        return "aciklama"
    return None


def gecmis_yil_mi(metin, bugun):
    """'2023 yılında şikayet süresi kaç gündü' gibi geçmiş yıl sorusu (o yılın metni yüklü değil -> model yolu)."""
    k = kurallar.sade(metin)
    m = GECMIS_YIL.search(k)
    return bool(m and int(m.group(1)) < bugun.year and not kurallar.TARIH_TAM.search(k))


def tarihleri_bul(metin):
    """Mesajdaki tam tarihler ve en yakın anahtar kelimeye göre etiketleri: {etiket: date}. Etiketsiz tarih -> 'tarih'."""
    sonuc = {}
    for cumle in kurallar.CUMLE_AYIRICI.split(kurallar.sade(metin)):
        for m in kurallar.TARIH_TAM.finditer(cumle):
            try:
                g = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            except ValueError:
                continue                                            # 31.02 gibi geçersiz tarih
            en_iyi, mesafe = "tarih", 41
            for ad, kalip in ETIKET.items():
                for e in kalip.finditer(cumle):
                    d = m.start() - e.end() if e.end() <= m.start() else (e.start() - m.end() if e.start() >= m.end() else 0)
                    if d < mesafe:
                        en_iyi, mesafe = ad, d
            sonuc.setdefault(en_iyi, g)
    return sonuc


# ---------- hesap: döner {metin, soru, kurallar, varsayimlar} ----------

def _gecmis_notu(son, bugun):
    return f"Bu tarih ({yaz(son)}) geçmiş görünüyor: süre dolmuş olabilir." if son < bugun else None


def sure_hesapla(tur, metin_k, t, bugun):
    """tur: sure_turu çıktısı; metin_k: kullanıcı metinleri (sade, birleşik); t: tarihleri_bul çıktısı."""
    metin, soru, idler, varsayim = [], None, [], []
    bc = bool(BC.search(metin_k))
    gun = 5 if bc else 10
    bas_ad = next((a for a in BASLANGIC.get(tur, []) if a in t), None)
    bas = t.get(bas_ad) if bas_ad else None

    def ekle_son(son, ham, etiket_):
        """Son gün cümlesi + tatil uzaması + geçmiş ve bayram notları."""
        cumle = f"{etiket_} son gün **{yaz(son)}**."
        if son != ham:
            idler.append("sure_tatil")
            cumle += f" ({yaz(ham)} tatile denk geldiği için süre ilk iş gününün bitimine uzadı; tatil: " \
                     f"{tatil_aciklama(ham, son)}.)"
        metin.append(cumle)
        for n in (_gecmis_notu(son, bugun), bayram_notu(bas, son)):
            if n:
                metin.append(n)

    if tur == "sikayet":
        idler.append("sure_sikayet")
        if bas and "pazarlik" in metin_k and not bc:
            varsayim.append("Pazarlık usulü 21/b veya 21/c bendine göre yapılıyorsa süre 5 gündür; burada 10 gün alındı.")
        elif bas and not bc:
            varsayim.append("İhalenin 21/b veya 21/c pazarlık usulüyle yapılmadığı varsayıldı (o ihalelerde süre 5 gün).")
        dokuman = bool(DOKUMAN_KONU.search(metin_k)) or bas_ad in ("dokuman", "ilan")
        if bas:
            idler.append("sure_baslangic")
            son, ham = ileri(bas, gun)
            metin.append(f"Şikayet süresi, {ETIKET_YAZI[bas_ad]} tarihini ({yaz(bas)}) izleyen günden itibaren {gun} gün.")
            if dokuman and "ihale" in t:
                idler.append("sure_sikayet_dokuman")
                son3 = uc_is_gunu_once(t["ihale"])
                metin[-1] += f" Bu {gun} günlük süre {yaz(son)} günü biter."   # iki sınır karşılaştırılabilsin
                metin.append(f"İlan ve dokümana yönelik şikayet ayrıca en geç ihale tarihinden ({yaz(t['ihale'])}) 3 iş günü "
                             f"önce yapılmalı: {yaz(son3)}. İki sınırdan önce gelen geçerlidir.")
                if son3 < son:
                    son = ham = son3                                # 3 iş günü sınırı daha erken
            ekle_son(son, ham, "Şikayet için")
            if dokuman and "ihale" not in t:
                idler.append("sure_sikayet_dokuman")
                soru = ("İlan ve dokümana yönelik şikayet ayrıca en geç ihale tarihinden 3 iş günü önce yapılmalı; ihale "
                        "tarihini yazarsanız bu sınırı da hesaplarım.")
        else:
            metin.append(kurallar.KURAL["sure_sikayet"]["aciklama"])
            soru = "Bildirim (ya da durumun farkına vardığınız) tarihini yazarsanız son günü hesaplarım."
    elif tur == "itirazen":
        idler.append("sure_itirazen")
        if bas:
            idler.append("sure_baslangic")
            son, ham = ileri(bas, 10)
            metin.append(f"İtirazen şikayet, idare kararının bildirimini ({yaz(bas)}) izleyen günden itibaren 10 gün içinde "
                         "Kuruma yapılır.")
            ekle_son(son, ham, "İtirazen şikayet için")
        elif "sikayet" in t and KARAR_YOK.search(metin_k):
            idler += ["sure_idare_karar", "sure_baslangic"]
            bas = t["sikayet"]
            idare_son = bas + timedelta(days=10)                    # güvenli taraf: idarenin süresi uzatılmadan
            son, ham = ileri(idare_son, 10)
            metin.append(f"İdarenin karar süresi, şikayet tarihinizi ({yaz(bas)}) izleyen 10 gün: {yaz(idare_son)}. Karar "
                         "alınmazsa itirazen şikayet bu sürenin bitimini izleyen günden itibaren 10 gün içinde yapılır.")
            ekle_son(son, ham, "İtirazen şikayet için")
            if tatil_mi(idare_son):
                varsayim.append("İdarenin karar süresinin son günü tatile denk geliyor; güvenli taraf olarak uzatılmadan "
                                "hesaplandı (gerçek son gün birkaç gün sonra olabilir).")
        else:
            metin.append(kurallar.KURAL["sure_itirazen"]["aciklama"])
            soru = ("İdarenin şikayet kararının size bildirildiği tarihi (karar alınmadıysa şikayet tarihinizi) yazarsanız "
                    "son günü hesaplarım.")
    elif tur == "iptal":
        idler.append("sure_iptal_itirazen")
        if bas:
            idler.append("sure_baslangic")
            son, ham = ileri(bas, 5)
            metin.append(f"Şikayet üzerine alınan iptal kararına karşı, kararın bildirimini ({yaz(bas)}) izleyen günden "
                         "itibaren 5 gün içinde doğrudan Kuruma başvurulur.")
            ekle_son(son, ham, "Başvuru için")
        else:
            metin.append(kurallar.KURAL["sure_iptal_itirazen"]["aciklama"])
            soru = "İptal kararının bildirildiği tarihi yazarsanız son günü hesaplarım."
    elif tur == "davet":
        idler.append("sure_davet")
        ek = 12 if "yabanci" in metin_k else 0
        if ek:
            idler.append("sure_davet_yabanci")
        if bas:
            son = bas + timedelta(days=10 + ek)
            metin.append(f"Sözleşmeye davetin tebliğini ({yaz(bas)}) izleyen {10 + ek} gün içinde kesin teminat verilip "
                         f"sözleşme imzalanmalı: son gün **{yaz(son)}**.")
            if tatil_mi(son):
                metin.append(f"Son gün tatile denk geliyor. Bu süre için tatil uzaması yüklü mevzuatta açıkça yazmıyor "
                             f"(Kanun 64 Borçlar Kanunu'na yollar); güvenli olması için en geç **{yaz(onceki_is_gunu(son))}** "
                             "günü imzalayın ya da idareyle teyit edin.")
            for n in (_gecmis_notu(son, bugun), bayram_notu(bas, son)):
                if n:
                    metin.append(n)
        else:
            metin.append(kurallar.KURAL["sure_davet"]["aciklama"])
            soru = "Sözleşmeye davet yazısının size tebliğ edildiği tarihi yazarsanız son günü hesaplarım."
    elif tur == "bekleme":
        idler.append("sure_bekleme")
        if bas:
            son = bas + timedelta(days=gun)
            metin.append(f"İhale sonucunun bildiriminden ({yaz(bas)}) itibaren {gun} günlük bekleme süresi {yaz(son)} günü "
                         "sona erer; sözleşme bu tarihten sonra imzalanabilir.")
        else:
            metin.append(kurallar.KURAL["sure_bekleme"]["aciklama"])
            soru = "İhale sonucunun bildirildiği tarihi yazarsanız hesaplarım."
    elif tur == "aciklama":
        idler.append("sure_aciklama")
        ihale = t.get("ihale") or t.get("tarih")
        if ihale:
            son = ihale - timedelta(days=20)
            metin.append(f"Açıklama talebi, son teklif verme gününden ({yaz(ihale)}) 20 gün öncesine kadar yazılı yapılır: "
                         f"son gün **{yaz(son)}**.")
            if tatil_mi(son):
                metin.append(f"Bu gün tatile denk geliyor; güvenli olması için en geç {yaz(onceki_is_gunu(son))} günü "
                             "başvurun.")
            n = _gecmis_notu(son, bugun)
            if n:
                metin.append(n)
        else:
            metin.append(kurallar.KURAL["sure_aciklama"]["aciklama"])
            soru = "Son teklif verme (ihale) tarihini yazarsanız son günü hesaplarım."
    return {"metin": "\n\n".join(metin), "soru": soru, "kurallar": list(dict.fromkeys(idler)), "varsayimlar": varsayim}
