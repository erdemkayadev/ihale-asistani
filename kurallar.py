"""Kural motoru: kritik mevzuat sorularında sonucu KOD hesaplar (tasarım: docs/superpowers/specs/2026-12-01-kural-motoru-design.md).
Değerler aşağıdaki tabloda, her satır dayandığı maddeyi ve o maddede birebir geçmesi gereken ifadeyi (kanit) taşır.
Kanıt güncel metinde bulunamazsa kural kendiliğinden devre dışı kalır (eski kural asla sessizce cevap vermez)."""
import re                                                           # tarih ayıklama
from datetime import date, timedelta                                # pencere hesabı

import rag                                                          # _duz / alinti_belgede_mi (alıntı doğrulamasıyla aynı)

MAL = "Mal Alımı İhaleleri Uygulama Yönetmeliği"                    # sürüm zinciri adları (mevzuat_belge.baslik)
HIZMET = "Hizmet Alımı İhaleleri Uygulama Yönetmeliği"
YAPIM = "Yapım İşleri İhaleleri Uygulama Yönetmeliği"
DANISMANLIK = "Danışmanlık Hizmet Alımı İhaleleri Uygulama Yönetmeliği"

# konu, iş türü, değer, kabul türü, dayanak (zincir + madde + fıkra), kanıt ifadesi, kullanıcıya açıklama
KURALLAR = [
    {"id": "isd_mal_sure", "konu": "is_deneyimi_sure", "is_turu": "mal", "deger": 5, "birim": "yıl",
     "kabul_turu": "kesin kabul", "zincir": MAL, "madde": "37", "fikra": "(1)",
     "kanit": "son beş yıl içinde kesin kabul işlemleri tamamlanan mal alımlarıyla",
     "aciklama": "Mal alımında iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kesin kabulü yapılmış işe ait olmalı."},
    {"id": "isd_mal_ara", "konu": "is_deneyimi_ara", "is_turu": "mal", "deger": None, "birim": "",
     "kabul_turu": "kesin kabul", "zincir": MAL, "madde": "37", "fikra": "(2)",
     "kanit": "kesin kabul tarihi, ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında olan",
     "aciklama": "Kesin kabulü ilk ilan tarihi ile ihale tarihi arasında yapılan iş de sayılır."},
    {"id": "isd_mal_gecici", "konu": "is_deneyimi_eski_belge", "is_turu": "mal", "deger": None, "birim": "",
     "kabul_turu": "", "zincir": MAL, "madde": "Geçici 2", "fikra": "",
     "kanit": "bu Yönetmelikte öngörülen diğer şartları sağlaması halinde",
     "aciklama": "Eski tarihte düzenlenmiş belge diğer şartları sağlarsa kullanılabilir; bu hüküm süre şartını kaldırmaz."},
    {"id": "isd_hizmet_sure", "konu": "is_deneyimi_sure", "is_turu": "hizmet", "deger": 5, "birim": "yıl",
     "kabul_turu": "kabul", "zincir": HIZMET, "madde": "39", "fikra": "(1)",
     "kanit": "son beş yıl içinde kabul işlemleri tamamlanan hizmet alımlarıyla",
     "aciklama": "Hizmet alımında iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kabulü tamamlanmış işe ait olmalı."},
    {"id": "isd_hizmet_ara", "konu": "is_deneyimi_ara", "is_turu": "hizmet", "deger": None, "birim": "",
     "kabul_turu": "kabul", "zincir": HIZMET, "madde": "39", "fikra": "(2)",
     "kanit": "İlk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında kabul işlemleri tamamlanan hizmet işleri",
     "aciklama": "Kabulü ilk ilan tarihi ile ihale tarihi arasında tamamlanan iş de sayılır."},
    {"id": "isd_yapim_sure", "konu": "is_deneyimi_sure", "is_turu": "yapim", "deger": 15, "birim": "yıl",
     "kabul_turu": "geçici kabul", "zincir": YAPIM, "madde": "39", "fikra": "(2)",
     "kanit": "son onbeş yıl içinde geçici kabulü yapılan",
     "aciklama": "Yapım işinde iş deneyimi, ilk ilan tarihinden geriye son 15 yıl içinde geçici kabulü yapılmış işe ait olmalı."},
    {"id": "isd_yapim_ara", "konu": "is_deneyimi_ara", "is_turu": "yapim", "deger": None, "birim": "",
     "kabul_turu": "geçici kabul", "zincir": YAPIM, "madde": "39", "fikra": "(3)",
     "kanit": "Geçici kabul tarihi veya gerçekleşme oranının toplam sözleşme bedelinin en az % 80’ine ulaştığı tarihin, "
              "ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında",
     "aciklama": "Geçici kabulü ilk ilan tarihi ile ihale tarihi arasında yapılan iş de sayılır."},
    {"id": "isd_danismanlik_sure", "konu": "is_deneyimi_sure", "is_turu": "danismanlik", "deger": 5, "birim": "yıl",
     "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(1)",
     "kanit": "son beş yıl içinde kabul işlemleri tamamlanan danışmanlık hizmet alımlarıyla",
     "aciklama": "Danışmanlıkta iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kabulü tamamlanmış işe ait olmalı."},
    {"id": "isd_danismanlik_yapim_sure", "konu": "is_deneyimi_sure_yapimla_ilgili", "is_turu": "danismanlik", "deger": 15,
     "birim": "yıl", "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(1)",
     "kanit": "son onbeş yıl içinde kabul işlemleri tamamlanan yapımla ilgili danışmanlık hizmet işlerindeki",
     "aciklama": "Yapımla ilgili danışmanlık işlerinde süre son 15 yıldır."},
    {"id": "isd_danismanlik_ara", "konu": "is_deneyimi_ara", "is_turu": "danismanlik", "deger": None, "birim": "",
     "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(2)",
     "kanit": "ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında olan işler de birinci fıkra kapsamında",
     "aciklama": "Kabulü ilk ilan tarihi ile ihale tarihi arasında olan iş de sayılır."},
]
KURAL = {k["id"]: k for k in KURALLAR}                              # id -> kural

_etkin = None                                                       # süreç başına önbellek: id -> bool


def madde_parcalari(kural, db):
    """Kuralın zincirindeki GÜNCEL belgede ilgili maddenin parçaları (sıra ile): [(etiket bilgisi, metin)]."""
    return db.execute("""SELECT b.ad, p.madde, p.fikra, p.metin, b.yururluk_bas, b.tur, b.guncel
                         FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
                         WHERE b.baslik = %s AND b.guncel AND p.madde = %s ORDER BY p.sira""",
                      (kural["zincir"], kural["madde"])).fetchall()


def kural_durumu(kural, db):
    """Kanıt ifadesi güncel madde metninde birebir geçiyor mu? Geçmiyorsa (metin değişti / madde yok) False."""
    return any(rag.alinti_belgede_mi(kural["kanit"], {"duz": rag._duz(r[3])}) for r in madde_parcalari(kural, db))


def etkin_kurallar(db, yenile=False):
    """id -> etkin mi. Süreç başına bir kez hesaplanır; mevzuat yeniden yüklenince yenile=True."""
    global _etkin
    if _etkin is None or yenile:
        _etkin = {k["id"]: kural_durumu(k, db) for k in KURALLAR}
        for kid, ok in _etkin.items():
            if not ok:                                              # terminale kayıt (ileride yönetim paneli)
                print(f"[kural] DEVRE DIŞI: {kid} — kanıt ifadesi güncel metinde bulunamadı")
    return _etkin


def uzman_sayfasi():
    """İhale uzmanının okuyup onaylayacağı tablo (Markdown)."""
    satir = ["# Kural motoru — kural tablosu", "", "Her kural, dayandığı maddenin güncel metninde 'kanıt' ifadesi "
             "birebir geçtiği sürece çalışır; geçmezse kendiliğinden devre dışı kalır.", "",
             "| Kural | İş türü | Değer | Dayanak | Kanıt ifadesi (metinde birebir) | Açıklama |", "|---|---|---|---|---|---|"]
    for k in KURALLAR:
        deger = f"{k['deger']} {k['birim']}".strip() if k["deger"] is not None else "-"
        satir.append(f"| {k['id']} | {k['is_turu']} | {deger} | {k['zincir']}, Madde {k['madde']} {k['fikra']} | "
                     f"{k['kanit']} | {k['aciklama']} |")
    return "\n".join(satir) + "\n"


# ---------- tarih ayıklama: sadece KULLANICININ kendi metninden (model tarih uyduramaz) ----------

TARIH_TAM = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")    # 15.03.2022
YIL = re.compile(r"(?<![\d./])((?:19|20)\d{2})(?![\d])(?![./]\d)")   # 2010 (tam tarihin parçası değil; 4734 değil)
CUMLE_AYIRICI = re.compile(r",\s|;|\?|!|\.\s|\n")                   # tarih noktaları bölünmesin diye ". " ile
ETIKET = {"ilan": re.compile(r"ilan|davet"),
          "ihale": re.compile(r"ihale(?:nin)? (?:tarihi|günü|saati)|ihale(?=\s*(?:tarihi\s*)?\d)"),   # "ihalesi için 2012" değil
          "kabul": re.compile(r"kabul"),
          "bitis": re.compile(r"bitirdi|bitti|tamamladı|tamamlanan|tamamlanmış|bitirilen"),   # bitiş: kabul ondan SONRA olabilir
          "belge": re.compile(r"belge|tarihli|aldı|düzenlen")}      # en yakın anahtar kelime tarihin türünü belirler


def _yakin_etiket(cumle, bas, son):
    """Tarihe en yakın anahtar kelimenin etiketi (aynı cümle parçası içinde); yoksa None."""
    en_iyi, mesafe = None, 10 ** 6
    for etiket, kalip in ETIKET.items():
        for m in kalip.finditer(cumle):
            d = bas - m.end() if m.end() <= bas else (m.start() - son if m.start() >= son else 0)
            if d < mesafe:
                en_iyi, mesafe = etiket, d
    return en_iyi if mesafe <= 40 else None


VAKA = {"belge", "kabul", "bitis"}                                  # bir "vaka"yı tanımlayan tarihler


def tarihleri_ayikla(metinler, bugun):
    """Kullanıcı metinlerinden (önce şimdiki mesaj, sonra öncekiler) belge / kabul / ilan / ihale tarihleri.
    Şimdiki mesaj kendi belge/kabul/bitiş tarihini veriyorsa YENİ bir sorudur: geçmiş kullanılmaz (önceki sorunun
    tarihleriyle karışmasın). Vermiyorsa ("mal", "ilan tarihi 10.11.2026") takip cevabıdır: geçmişle birleşir.
    Döner: {etiket: (date, sadece_yil)}; sadece yıl verilmişse tarih o yılın 31 Aralık'ıdır (çağıran varsayımı yazar)."""
    if not metinler:
        return {}
    simdiki = _ayikla(metinler[0], bugun)
    if VAKA & set(simdiki):
        return simdiki
    sonuc = dict(simdiki)
    for metin in metinler[1:]:
        for etiket, deger in _ayikla(metin, bugun).items():
            sonuc.setdefault(etiket, deger)                         # şimdiki mesaj önceliklidir
        if VAKA & set(sonuc):
            break                                                   # en yakın önceki soru bulundu; daha eskiye gitme
    return sonuc


def _ayikla(metin, bugun):
    """Tek bir mesajdan tarihler."""
    sonuc = {}
    for metin in [metin]:
        for cumle in CUMLE_AYIRICI.split(rag._kucuk(metin or "")):
            bulunan = []                                            # (başlangıç, bitiş, tarih, sadece_yil)
            for m in TARIH_TAM.finditer(cumle):
                try:
                    bulunan.append((m.start(), m.end(), date(int(m.group(3)), int(m.group(2)), int(m.group(1))), False))
                except ValueError:
                    pass                                            # 31.02 gibi geçersiz tarih
            for m in YIL.finditer(cumle):
                yil = int(m.group(1))
                if yil <= bugun.year + 1:
                    bulunan.append((m.start(), m.end(), date(yil, 12, 31), True))
            for bas, son, tarih, sadece_yil in bulunan:
                etiket = _yakin_etiket(cumle, bas, son)
                if etiket and etiket not in sonuc:                  # şimdiki mesaj önceliklidir
                    sonuc[etiket] = (tarih, sadece_yil)
    return sonuc


# ---------- iş deneyimi zaman hesabı (üç değerli: gecerli / gecersiz / belirsiz) ----------

SINIR_PAYI = 7                                                      # gün: sınıra bu kadar yakınsa kesin hüküm yok
TUR_ADI = {"mal": "Mal alımı", "hizmet": "Hizmet alımı", "yapim": "Yapım işi", "danismanlik": "Danışmanlık hizmet alımı"}
EN_ESKI = date(1900, 1, 1)                                          # "kabul belge tarihinden önce" senaryosunun alt ucu


def _yaz(t):
    """date -> '15.03.2022'."""
    return t.strftime("%d.%m.%Y")


def _yil_once(t, n):
    """t tarihinden n yıl önce (29 Şubat -> 28 Şubat)."""
    try:
        return t.replace(year=t.year - n)
    except ValueError:
        return t.replace(year=t.year - n, day=28)


def _tek(kabul, ilan, ihale, n, bugun):
    """Tek senaryo: (durum, pencere başı). durum: gecerli / gecerli_ara / gecersiz / gecersiz_sonra / sinir."""
    basi = _yil_once(ilan, n)
    ust = ihale or max(ilan, bugun)                                 # ilan ile ihale arası kabul de sayılır
    if kabul > ust:
        return "gecersiz_sonra", basi
    if abs((kabul - basi).days) < SINIR_PAYI:
        return "sinir", basi
    if kabul < basi:
        return "gecersiz", basi
    return ("gecerli_ara" if kabul > ilan else "gecerli"), basi


def is_deneyimi_zaman(is_turu, belge=None, kabul=None, ilan=None, ihale=None, bugun=None, yapimla_ilgili=False,
                      bitis=None):
    """İş deneyim belgesinin zaman şartı. Tarih girdileri (date, sadece_yil) ya da None.
    Döner: {"sonuc", "gerekce", "soru", "varsayimlar", "kurallar", "pencere"}."""
    bugun = bugun or date.today()
    sure_id = "isd_danismanlik_yapim_sure" if is_turu == "danismanlik" and yapimla_ilgili else f"isd_{is_turu}_sure"
    kural = KURAL[sure_id]
    n, kabul_turu = kural["deger"], kural["kabul_turu"]
    varsayimlar, kurallar_ = [], [sure_id]
    # kabul tarihinin olası uçları
    if kabul:
        d, yil = kabul
        kabul_adaylari = [date(d.year, 1, 1), date(d.year, 12, 31)] if yil else [d]
        if yil:
            varsayimlar.append(f"Kabul tarihi olarak sadece yıl ({d.year}) verildi.")
    elif belge:
        d, yil = belge
        kabul_adaylari = [d, EN_ESKI]                               # belge kabulden SONRA düzenlenir: kabul <= belge tarihi
        if yil:
            varsayimlar.append(f"Belge tarihi olarak sadece yıl verildi; en lehte olan {_yaz(d)} alındı.")
        varsayimlar.append(f"İş deneyim belgesi işin {kabul_turu}ünden sonra düzenlenir; bu yüzden {kabul_turu} en geç "
                           f"belge tarihindedir ({_yaz(d)}).")
    elif bitis:
        d, yil = bitis
        ilk = date(d.year, 1, 1) if yil else d
        kabul_adaylari = [ilk, bugun]                               # kabul işin bitişinden SONRA yapılır: bitiş <= kabul
        varsayimlar.append(f"İşin bitiş tarihi verildi ({d.year if yil else _yaz(d)}); {kabul_turu} bitişten sonra yapılır, "
                           "karar kabul tarihine göre verilir.")
    else:
        return {"sonuc": "belirsiz", "gerekce": "Belgenin ya da işin kabul tarihi bilinmeden süre şartı değerlendirilemez.",
                "soru": f"İş deneyim belgenizin tarihi ya da işin {kabul_turu} tarihi nedir?", "varsayimlar": [],
                "kurallar": kurallar_, "pencere": None}
    # ilk ilan tarihinin olası uçları
    if ilan:
        ilan_adaylari = [ilan[0]]
    else:
        ilan_adaylari = [bugun, _yil_once(bugun, 1)]
    ilan_varsayimi = (f"İlk ilan tarihi belirtilmediği için ilanın {_yaz(_yil_once(bugun, 1))} ile {_yaz(bugun)} arasında "
                      "yapıldığı varsayıldı; sonuç bu aralıktaki her tarih için aynı.") if not ilan else None
    ihale_t = ihale[0] if ihale else None
    sonuclar = {(k, i): _tek(k, i, ihale_t, n, bugun) for k in kabul_adaylari for i in ilan_adaylari}
    durumlar = {d for d, _ in sonuclar.values()}
    basi = min(b for _, b in sonuclar.values())
    pencere = f"{_yaz(basi)} ve sonrası"                         # en erken pencere başı
    tur = TUR_ADI.get(is_turu, is_turu)
    temel = f"{tur} ihalelerinde iş deneyimi, ilk ilan tarihinden geriye son {n} yıl içinde {kabul_turu}ü yapılmış işe ait olmalı."
    if ilan:                                                        # kullanıcının işine yarayan eşik cümlesi
        esik = (f" Yani işin {kabul_turu} tarihi {_yaz(_yil_once(ilan[0], n))} veya sonrasındaysa şartı sağlar, daha "
                "önceyse sağlamaz.")
    else:
        esik = (f" Yani işin {kabul_turu} tarihi, ilk ilan tarihinden geriye {n} yıllık süre içindeyse şartı sağlar, daha "
                f"önceyse sağlamaz (ilan bugün yapılmış olsaydı sınır {_yaz(_yil_once(bugun, n))} olurdu).")
    if ilan_varsayimi and len({d.startswith("gecerli") for d in durumlar}) == 1 and "sinir" not in durumlar:
        varsayimlar.append(ilan_varsayimi)                          # sadece sonuç ilan tarihinden bağımsızsa yazılır
    if "sinir" in durumlar:
        return {"sonuc": "belirsiz", "gerekce": temel + f" İşin {kabul_turu} tarihi bu {n} yıllık sınıra çok yakın; gün "
                "sayımı kararı değiştirebilir, ilan tarihini ve maddenin aslını kontrol edin.", "soru": None,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    if len(durumlar) > 1 and len({d.startswith("gecerli") for d in durumlar}) > 1:
        kabul_degisti = any(len({sonuclar[(k, i)][0].startswith("gecerli") for k in kabul_adaylari}) > 1
                            for i in ilan_adaylari)
        soru = (f"Belgedeki işin {kabul_turu} tarihi nedir (gün.ay.yıl)? Karar belge tarihine değil {kabul_turu} tarihine göre verilir."
                if kabul_degisti else "İhalenin ilk ilan (ya da davet) tarihi nedir?")
        return {"sonuc": "belirsiz", "gerekce": temel + " Verilen bilgilerle sonuç kesinleşmiyor." + esik, "soru": soru,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    durum = sorted(durumlar)[0]
    if durum.startswith("gecerli"):
        ara = ""
        if "gecerli_ara" in durumlar:
            kurallar_.append(f"isd_{is_turu}_ara")
            ara = f" {kabul_turu.capitalize()} ilk ilan tarihi ile ihale tarihi arasında yapılmış; bu da sayılır."
        return {"sonuc": "gecerli", "gerekce": temel + f" İşin {kabul_turu} tarihi bu süre içinde kalıyor." + ara, "soru": None,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    if durum == "gecersiz_sonra":
        gerekce = temel + f" Belirtilen {kabul_turu} tarihi ihale tarihinden sonra; bu iş deneyimi o ihalede kullanılamaz."
    else:
        en_gec = max(kabul_adaylari)
        gerekce = temel + f" İşin {kabul_turu} tarihi (en geç {_yaz(en_gec)}) bu sürenin dışında kalıyor (sınır: {_yaz(basi)})."
        if belge and is_turu == "mal":
            kurallar_.append("isd_mal_gecici")
            gerekce += (" Belgenin eski tarihte düzenlenmiş olması tek başına geçersiz kılmaz, ama geçici madde süre "
                        "şartını da kaldırmaz.")
    return {"sonuc": "gecersiz", "gerekce": gerekce, "soru": None, "varsayimlar": varsayimlar, "kurallar": kurallar_,
            "pencere": pencere}
