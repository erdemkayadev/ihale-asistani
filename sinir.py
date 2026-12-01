"""Sınır değer (aşırı düşük teklif): saf hesap (formül), R katsayısı okuma (KİK kararı) ve kullanıcı mesajından girdi tespiti.
Yapım: Kamu İhale Genel Tebliği 45.1.1 (Tort1, σ, Tort2, C, K, SD = K×Tort2/(C×N); 45.1.1.4 özel durumları).
  İki hesap yapılır: `sd` tebliğin 45.2 örneğindeki ara yuvarlamalarla (Tort1/σ/Tort2 2, C/K 3, SD 2 ondalık, yarım
  yukarı) = cevapta gösterilen değer; `sd_tam` ara ve son yuvarlaması OLMAYAN kesin değer (taban da yuvarlanmamış
  YM×0,40). `konum` ikisine de bakar: ayrışırsa ya da 1 kuruştan yakınsa "sinirda" der.
Hizmet: Genel Tebliğ 79.1.2, SD = ((YM + T1 + … + Tn) / (n + 1)) × R; YM×0,60 ≤ T ≤ YM sayılır (sınırlar dahil).
  Tebliğde ara yuvarlama yazmıyor: `sd` kuruşa yarım yukarı (gösterim; cevap varsayım olarak yazar), `sd_tam` kesin."""
import re                                                           # metin okuma (R kararı, kullanıcı mesajı)
from datetime import date, timedelta                                # R kararı dönemi
from decimal import InvalidOperation                                 # bozuk sayı metni
from decimal import Decimal, ROUND_HALF_UP, localcontext            # kesin ondalık hesap

import kurallar                                                     # sade, tutarlari_bul, R_ZINCIR
import sureler                                                      # tarihleri_bul (ilan tarihi), AYLAR

KURUS = Decimal("0.01")                                             # 2 ondalık (TL kuruş)
BIN = Decimal("0.001")                                              # 3 ondalık (C ve K)
ALT_ORAN = Decimal("0.40")                                          # yapım: YM'nin %40'ı (kural sd_yapim_aralik, sd_yapim_tek)
UST_ORAN = Decimal("1.20")                                          # yapım: YM'nin %120'si (kural sd_yapim_aralik)
HIZMET_ALT = Decimal("0.60")                                        # hizmet: YM'nin %60'ı (kural sd_hizmet_formul)
YAPIM_UST_K = Decimal("0.855")                                      # C ≤ 1,20 → K ≤ 0,8545… (3 ondalıkta 0,855)
HASSASIYET = 60                                                     # ara hesap basamak sayısı (yuvarlama hatası yok)


def _d(x, ad):
    """Girdiyi Decimal yapar; float kabul edilmez (ikili kesir hatası taşır)."""
    if isinstance(x, float):                                        # 0.1 gibi float kesin değil
        raise ValueError(f"{ad} float olamaz, Decimal verin")
    try:
        d = Decimal(x)                                              # int / str / Decimal
    except (InvalidOperation, TypeError) as e:                      # "abc", None: tek hata türü
        raise ValueError(f"{ad} sayı değil: {x!r}") from e
    if not d.is_finite():                                           # Infinity / NaN hesaba girmez
        raise ValueError(f"{ad} sonlu bir sayı olmalı: {x!r}")
    return d


def _yuvarla(x, adim):
    """Yarım yukarı yuvarlama (ROUND_HALF_UP): tebliğ örneğinin usulü."""
    return x.quantize(adim, rounding=ROUND_HALF_UP)


def _pozitif(deger, ad):
    """YM, N, R sıfırdan büyük olmalı (çağıran ayrıştırmadan sonra hiç vermez)."""
    if deger <= 0:                                                  # sıfır/eksi: formül anlamsız
        raise ValueError(f"{ad} sıfırdan büyük olmalı: {deger}")


def _k(c):
    """45.1.1 K katsayısı: C < 0,60 → C; 0,60 ≤ C ≤ 1,00 → (3,2C−C²−0,6)/(C+1); C > 1,00 → (C²−0,8C+1,4)/(C+1)."""
    if c < Decimal("0.60"):                                         # düşük C: K = C
        return c
    if c <= Decimal("1.00"):                                        # orta bant (iki uç dahil)
        return (Decimal("3.2") * c - c * c - Decimal("0.6")) / (c + 1)
    return (c * c - Decimal("0.8") * c + Decimal("1.4")) / (c + 1)  # C > 1,00


def _yapim_hesap(ym, aralik, n, yuvarla):
    """Aralıktaki (%40–%120) tekliflerle Tort1, σ, Tort2, C, K, SD. yuvarla=True: 45.2 örneğinin ara yuvarlamaları."""
    r2 = (lambda x: _yuvarla(x, KURUS)) if yuvarla else (lambda x: x)   # 2 ondalık ya da tam
    r3 = (lambda x: _yuvarla(x, BIN)) if yuvarla else (lambda x: x)     # 3 ondalık ya da tam
    adet = len(aralik)                                              # aralıktaki geçerli teklif sayısı
    if adet == 1:                                                   # 45.1.1.4: tek teklif → Tort2 = o teklif
        tort1, sigma, tort2, sapma_disi = aralik[0], None, aralik[0], []
    else:
        tort1 = r2(sum(aralik) / adet)                              # aritmetik ortalama
        sigma = r2((sum((t - tort1) ** 2 for t in aralik) / (adet - 1)).sqrt())   # örneklem sapması (n−1)
        icinde = [t for t in aralik if tort1 - sigma <= t <= tort1 + sigma]   # Tort1 ± σ içindekiler (dahil)
        if not icinde:                                              # matematiksel olarak olmaz; olursa sessiz geçme
            raise ValueError("Tort2 için standart sapma bandında teklif kalmadı")
        sapma_disi = [t for t in aralik if not (tort1 - sigma <= t <= tort1 + sigma)]   # bant dışı (girdi sırası)
        tort2 = r2(sum(icinde) / len(icinde))                       # bant içi ortalama
    tort2 = r2(tort2)                                               # tek teklifte de 2 ondalık biçim
    c = r3(tort2 / ym)                                              # C = Tort2 / YM
    k = r3(_k(c))                                                   # K katsayısı
    sd = k * tort2 / (c * n)                                        # SD = K×Tort2/(C×N)
    if yuvarla:                                                     # gösterim yolu: kuruşa
        sd = _yuvarla(sd, KURUS)
    return {"tort1": r2(tort1), "sigma": sigma, "tort2": tort2, "c": c, "k": k, "sd": sd, "sapma_disi": sapma_disi}


def yapim_sd(ym, teklifler, n):
    """Yapım sınır değeri (Genel Tebliğ 45.1.1). teklifler: geçerli tekliflerin listesi (tekrarlar ayrı teklif sayılır).
    Döner: sd (gösterim, kuruşlu), sd_tam (kesin, yuvarlanmamış), tort1, sigma, tort2, c, k, aralik_disi, sapma_disi,
    tek (aralıkta tam bir teklif vardı), durum ∈ {normal, tek, aralik_bos, taban}."""
    ym, n = _d(ym, "YM"), _d(n, "N")                                # Decimal'e çevir
    teklifler = [_d(t, "teklif") for t in teklifler]                # her teklif Decimal
    _pozitif(ym, "Yaklaşık maliyet"); _pozitif(n, "N katsayısı")    # sıfır/eksi reddedilir
    for t in teklifler:                                             # sıfır/eksi teklif anlamsız
        _pozitif(t, "Teklif")
    alt, ust = ym * ALT_ORAN, ym * UST_ORAN                         # %40 ve %120 sınırları
    taban = _yuvarla(alt, KURUS)                                    # 45.1.1.4: en düşük SD = YM × %40
    aralik = [t for t in teklifler if alt <= t <= ust]              # "üzerindeki/altındaki dikkate alınmaz": uçlar dahil
    aralik_disi = [t for t in teklifler if not (alt <= t <= ust)]   # hesaba alınmayanlar (girdi sırası)
    if not aralik:                                                  # 45.1.1.4: aralıkta hiç teklif yok
        return {"sd": taban, "sd_tam": alt, "tek": False, "tort1": None, "sigma": None, "tort2": None, "c": None, "k": None,
                "aralik_disi": aralik_disi, "sapma_disi": [], "durum": "aralik_bos"}
    with localcontext() as ctx:                                     # ara hesaplarda yüksek hassasiyet
        ctx.prec = HASSASIYET
        y = _yapim_hesap(ym, aralik, n, yuvarla=True)               # 45.2 usulü (cevaptaki SD)
        tam = _yapim_hesap(ym, aralik, n, yuvarla=False)            # ara yuvarlamasız (karşılaştırma)
    durum = "tek" if len(aralik) == 1 else "normal"                 # tek teklif özel durumu
    if y["sd"] < taban:                                             # hesap %40 altına düştü
        y["sd"], durum = taban, "taban"                             # 45.1.1.4: SD = YM × %40
    sd_tam = max(tam["sd"], alt)                                    # kesin hesaba yuvarlanmamış taban (YM×0,40)
    return {**y, "sd_tam": sd_tam, "tek": len(aralik) == 1, "aralik_disi": aralik_disi, "durum": durum}


def hizmet_sd(ym, teklifler, r):
    """Personele dayalı olmayan hizmet sınır değeri (Genel Tebliğ 79.1.2): ((YM + ΣT) / (n + 1)) × R.
    Sayılan: YM×0,60 ≤ T ≤ YM. Döner: sd, sd_tam, sayilan, disarida, ortalama, durum ∈ {normal, sayilan_yok}."""
    ym, r = _d(ym, "YM"), _d(r, "R")                                # Decimal'e çevir
    teklifler = [_d(t, "teklif") for t in teklifler]                # her teklif Decimal
    _pozitif(ym, "Yaklaşık maliyet"); _pozitif(r, "R katsayısı")    # sıfır/eksi reddedilir
    for t in teklifler:                                             # sıfır/eksi teklif anlamsız
        _pozitif(t, "Teklif")
    alt = ym * HIZMET_ALT                                           # YM'nin %60'ı
    sayilan = [t for t in teklifler if alt <= t <= ym]              # %60'tan düşük ve YM'den yüksek OLMAYANLAR
    disarida = [t for t in teklifler if not (alt <= t <= ym)]       # hesaba alınmayanlar (girdi sırası)
    with localcontext() as ctx:                                     # tam hassasiyet
        ctx.prec = HASSASIYET
        ortalama = (ym + sum(sayilan)) / (len(sayilan) + 1)         # YM dahil ortalama
        sd_tam = ortalama * r                                       # kesin değer (yuvarlamasız)
    sd = _yuvarla(sd_tam, KURUS)                                    # gösterim: kuruşa yarım yukarı
    return {"sd": sd, "sd_tam": sd_tam, "sayilan": sayilan, "disarida": disarida, "ortalama": ortalama,
            "durum": "normal" if sayilan else "sayilan_yok"}        # sayılan yoksa SD = YM × R (varsayım yazılır)


def sinirlar_teklifsiz(tur, ym, r=None, n=None):
    """Teklifler bilinmeden SD'nin kesin aralığı (spec §5.4; tebliğ değil formülden kod çıkarımı).
    hizmet: alt = YM×0,60×R (HARİÇ: SD bundan büyük), ust = YM×R (dahil).
    yapim: alt = YM×0,40 (dahil, 45.1.1.4), ust = YM×0,855/N (C ≤ 1,20 → K ≤ 0,855; rastgele özellik testiyle doğrulandı).
    Değerler SD gibi kuruşa yarım yukarı yuvarlanır (SD de kuruşlu olduğundan karşılaştırma tutarlı kalır)."""
    ym = _d(ym, "YM")                                               # Decimal'e çevir
    _pozitif(ym, "Yaklaşık maliyet")                                # sıfır/eksi reddedilir
    if tur == "hizmet":                                             # personele dayalı olmayan hizmet
        r = _d(r, "R"); _pozitif(r, "R katsayısı")                  # R zorunlu
        return {"alt": _yuvarla(ym * HIZMET_ALT * r, KURUS), "ust": _yuvarla(ym * r, KURUS)}
    if tur == "yapim":                                              # yapım işi
        n = _d(n, "N"); _pozitif(n, "N katsayısı")                  # N zorunlu
        with localcontext() as ctx:                                 # bölmede yüksek hassasiyet
            ctx.prec = HASSASIYET
            return {"alt": _yuvarla(ym * ALT_ORAN, KURUS), "ust": _yuvarla(ym * YAPIM_UST_K / n, KURUS)}
    raise ValueError(f"Bilinmeyen iş türü: {tur}")                  # mal/danışmanlıkta sınır değer formülü yok


def konum(teklif, s):
    """Teklifin sınır değere göre yeri. s: yapim_sd / hizmet_sd çıktısı (sd ve sd_tam).
    "alti": iki hesapta da altında ve ikisine de en az 1 kuruş uzak; "ustu" simetrik; "esit": sd == sd_tam == teklif
    (eşit teklif altında sayılmaz); diğer her şey "sinirda" (komisyonun hesabına bakılmalı)."""
    teklif = _d(teklif, "teklif")                                   # Decimal'e çevir
    sd, tam = s["sd"], s["sd_tam"]                                  # yuvarlamalı ve tam hesap
    if teklif == sd == tam:                                         # tam eşit
        return "esit"
    if teklif < sd and teklif < tam and sd - teklif >= KURUS and tam - teklif >= KURUS:   # açıkça altında
        return "alti"
    if teklif > sd and teklif > tam and teklif - sd >= KURUS and teklif - tam >= KURUS:   # açıkça üstünde
        return "ustu"
    return "sinirda"                                                # 1 kuruştan yakın ya da iki hesap ayrı tarafta


# =====================================================================================================================
# R katsayısı okuma (KİK kararı mevzuat DB'sinde ayrı belge; esik.py'deki tebliğ okuması gibi: tutmazsa RAKAM YOK)
# =====================================================================================================================
GRUPLAR = ["Araç Kiralama Hizmetleri", "Bilgisayar Sistemlerine Yönelik Hizmetler", "Malzemeli Yemek Hizmetleri",
           "Mühendislik Hizmetleri", "Sigorta Hizmetleri", "Personel/Öğrenci Taşıma Hizmetleri", "Diğer Hizmetler"]
R_SATIR = re.compile(r"^[ \t]*([^|\n]+?)[ \t]*\|[ \t]*(\d+,\d+)[ \t]*$", re.M)   # "Diğer Hizmetler | 0,78"
R_BASLANGIC = re.compile(r"İlanı veya duyurusu (\d{1,2})/(\d{1,2})/(\d{4}) ve sonrasında")   # karar maddesi 1
R_YIL = re.compile(r"R KATSAYILARI \((\d{4}) YILI\)")              # ek tablo başlığı (varsa tarihle aynı yıl olmalı)
R_KARAR = re.compile(r"Kurul Kararı (\d{4}/DK\.?D?-?\s*\d+)")      # karar numarası (bilgi için)
R_ALT, R_UST = Decimal("0.5"), Decimal("1")                         # makul aralık: 0,5 < R < 1
_r_onbellek = None                                                  # süreç önbelleği (mevzuat yenilenince yenile=True)


def r_oku(metin):
    """Saf okuma (test edilebilir). Döner {grup: Decimal R, "_bas": date, "_son": date, "_karar": str|None} ya da
    {"_hata": neden}. Tablo 7 satır, GRUPLAR sırasıyla, her R 0,5–1 arası; "İlanı veya duyurusu G/A/YYYY ve sonrasında"
    cümlesi 1 Şubat olmalı (Genel Tebliğ 79.1.3); ek başlığındaki yıl tarihle aynı olmalı."""
    satirlar = [(ad.strip(), deger) for ad, deger in R_SATIR.findall(metin or "")]   # "ad | 0,78" satırları
    if [ad for ad, _ in satirlar] != GRUPLAR:                       # eksik/fazla/yer değiştirmiş/adı değişmiş satır
        return {"_hata": f"R tablosunda {len(satirlar)} satır okundu; beklenen 7 grup sırasıyla bulunamadı"}
    d = {}
    for ad, deger in satirlar:
        r = Decimal(deger.replace(",", "."))                        # "0,78" -> 0.78
        if not R_ALT < r < R_UST:                                   # makul aralık dışı: okuma hatası say
            return {"_hata": f"R değeri beklenen aralıkta değil: {ad} {deger}"}
        d[ad] = r
    m = R_BASLANGIC.search(metin)
    if not m:
        return {"_hata": "R kararının başlangıç tarihi cümlesi okunamadı"}
    try:
        bas = date(int(m[3]), int(m[2]), int(m[1]))                 # G/A/YYYY
    except ValueError:
        return {"_hata": "R kararının başlangıç tarihi geçersiz"}
    if (bas.day, bas.month) != (1, 2):                              # 79.1.3: her yıl 1 Şubat'tan geçerli
        return {"_hata": f"R kararının başlangıcı 1 Şubat değil ({bas:%d.%m.%Y}); elle kontrol gerekir"}
    yillar = set(R_YIL.findall(metin))                              # ek başlığındaki yıl(lar)
    if yillar and yillar != {str(bas.year)}:
        return {"_hata": "R tablosu başlığındaki yıl karar tarihiyle uyuşmuyor"}
    k = R_KARAR.search(metin)
    son = date(bas.year + 1, bas.month, bas.day) - timedelta(days=1)   # _bas + 1 yıl − 1 gün (31 Ocak)
    d.update({"_bas": bas, "_son": son, "_karar": k[1] if k else None})
    return d


def r_metni(db):
    """R_ZINCIR'deki GÜNCEL kararın bütün parçaları (sırayla) tek metin."""
    satirlar = db.execute("""SELECT p.metin FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
                             WHERE b.baslik = %s AND b.guncel ORDER BY p.sira""", (kurallar.R_ZINCIR,)).fetchall()
    return "\n".join(x[0] for x in satirlar)


def r_degerleri(db, bugun, yenile=False):
    """bugun (ya da ilan tarihi) için geçerli R değerleri ya da {"_hata"}. Okuma süreç başına bir kez."""
    global _r_onbellek
    if _r_onbellek is None or yenile:
        _r_onbellek = r_oku(r_metni(db))
        if "_hata" in _r_onbellek:
            print(f"[kural] DEVRE DIŞI: R katsayısı — {_r_onbellek['_hata']}")   # terminale kayıt (ileride panel)
    d = _r_onbellek
    if "_hata" in d:
        return d
    if bugun > d["_son"]:                                           # 1 Şubat geçti, yeni karar yüklenmedi
        return {"_hata": "yeni dönem R katsayısı kararı yüklenmedi"}
    if bugun < d["_bas"]:                                           # o tarihin kararı yüklü değil
        return {"_hata": f"yüklü R kararı {d['_bas']:%d.%m.%Y} ve sonrasındaki ilanlar için; önceki dönemin kararı yüklü değil"}
    return d


# =====================================================================================================================
# Girdi tespiti: hepsi kurallar.sade (Türkçe harfsiz küçük) metin üzerinde; tutarlar SADECE kullanıcının mesajlarından
# =====================================================================================================================
# --- soru türü ---
SD_KONU = re.compile(r"sinir deger|asiri dusuk|\bsd\b(?!\s*kart)")   # sınır değer konusu ("sd kart" değil)
SD_KONUM = re.compile(r"sinir\w*\s+(?:alt|ust|uzer)\w*|aciklama ist\w*")   # "sınırın altında", "açıklama istenir mi"
SD_BAGLAM = re.compile(r"teklif|\bym\b|yaklasik maliyet")           # SD_KONUM tek başına yetmez: teklif/YM bağlamı
SD_HESAP = re.compile(r"sinir deger\w*\s+(?:ne\b(?! demek| anlama)|kac|hesapla(?!n)|bul|olur|cikar)|hesapla(?!n)|"
                      r"asiri dusuk\s+(?:mu|mi|sayil|olur|kal)\w*|(?:alt|ust|uzer)\w*\s+(?:mi|mu)\w*|teklifler")   # açık hesap isteği
TANIM_R = re.compile(r"\br\s*(?:katsayi\w*|deger\w*)?\s*(?:kac|nedir|ne\b|ne kadar)|\br katsayi\w*|"
                     r"sinir deger tespit katsayi\w*")              # "R katsayısı kaç / nedir"
TANIM_DIGER = re.compile(r"(?:\bn\b|sinir deger katsayi\w*|\bk\b|\bc\b)\s*(?:katsayi\w*|deger\w*)?\s*(?:kac|nedir|ne\b)|"
                         r"nasil hesaplan\w*|formul\w*|\bnedir\b|ne demek|ne anlama")   # tanım/açıklama: model yolu
KURAL_SORUSU = re.compile(r"reddedil\w*|ne yapilir|ne olur\w*\s*$|aciklama ist\w*")   # "altında kalan teklif reddedilir mi"
SD_KAPSAM_DISI = re.compile(r"nasil (?:yaz|yap|hazirla|sun|ver)\w*|aciklama\w*\s+(?:nasil|hazirla|yaz|icerig)\w*|"
                            r"hangi belge|belge\w*\s+(?:gerek|iste|sun)\w*|tutana\w*|analiz|is kalem\w*|olusturan|"
                            r"kac (?:is )?gun|\bsure(?!c)\w*|ne zaman|son gun|ornek aciklama|"
                            r"ne yapmali\w*|ne yapabilir\w*|itiraz\w*|sikayet\w*|dava\w*|"   # hukuki yol: model / süre yolu
                            r"karar\w*\s+(?:dogru|hukuka|yerinde)\w*|dogru mu\b|hukuka uygun")
TEMINAT = re.compile(r"teminat")


def sinir_turu(metin):
    """"hesap" (SD hesabı / altında mı / aşırı düşük sayılır mı), "tanim_r" (R katsayısı kaç/nedir) ya da None
    (kapsam dışı: açıklamanın yazımı, belgeler, tutanak, analiz, %80 iş kalemleri, süreler, teminat tek başına)."""
    k = kurallar.sade(metin)
    tutar_var = bool(kurallar.tutarlari_bul(metin)[0])              # mesajda okunan para tutarı
    if SD_KAPSAM_DISI.search(k):                                    # açıklama yazımı, belge, süre…: kural yolu değil
        return None
    if TANIM_R.search(k) and not tutar_var:                         # R tablosu sorusu (rakam istemeden)
        return "tanim_r"
    if not (SD_KONU.search(k) or (SD_KONUM.search(k) and SD_BAGLAM.search(k))):
        return None
    if TEMINAT.search(k) and not SD_HESAP.search(k):                # "sınır değerin altındayız, kesin teminat ne": teminat yolu
        return None
    if TANIM_DIGER.search(k) and not tutar_var and not SD_HESAP.search(k):   # "sınır değer nasıl hesaplanır / nedir"
        return None
    if KURAL_SORUSU.search(k) and not tutar_var:                    # tutarsız kural sorusu ("reddedilir mi"): model yolu
        return None
    return "hesap"


# --- personel, R grubu, N ---
PERSONEL = re.compile(r"personel(?:e| calistiril\w*| calistirma\w*)\s+dayal\w*")   # "personel çalıştırılmasına dayalı"
PERSONEL_DEGIL = re.compile(r"\b(?:olmayan|olmadig\w*|degil\w*|sayilmaz\w*|sayilmi\w*|girmez\w*|girmiyor\w*)")   # olumsuzluk
PERSONEL_BELIRSIZ = re.compile(r"\?|\bm[iu](?:y?d[iu]\w*|s[iu]n\w*|y[iu]z|d[iu]r)?\b|bilmiyor|emin degil|olup olmadig")
PERSONEL_CUMLE = re.compile(r"[^.;!\n]{0,40}")                        # "dayalı"dan sonra cümlenin kalanı (en çok 40 harf)


def personel_mi(k):
    """Hizmet personel çalıştırılmasına dayalı mı? Sadece AÇIK ifadeden: True / False; yoksa ya da çelişkiliyse None
    (temizlik/güvenlik/yemek gibi ipuçlarından VARSAYILMAZ). Olumsuzluk ve soru eki cümlenin kalanında aranır:
    "dayalı bir ihale değil" -> False, "dayalı, değil mi?" / "dayalı mıydı" -> None."""
    k = kurallar.sade(k)
    sonuc = set()                                                   # her geçişin okuması
    for m in PERSONEL.finditer(k):
        kalan = PERSONEL_CUMLE.match(k, m.end()).group(0)           # aynı cümlenin devamı
        if PERSONEL_BELIRSIZ.search(kalan):                         # soru / bilmiyorum: varsayma
            return None
        sonuc.add(not PERSONEL_DEGIL.search(kalan))                 # olumsuzluk yoksa dayalı
    return sonuc.pop() if len(sonuc) == 1 else None


R_IPUCU = {                                                         # sade anahtar kelimeler -> GRUPLAR
    "Araç Kiralama Hizmetleri": re.compile(r"arac\w* kirala\w*|kiralik arac\w*|tasit\w* kirala\w*|arac kira\b"),
    "Bilgisayar Sistemlerine Yönelik Hizmetler": re.compile(r"bilgisayar|yazilim|bilisim"),
    "Malzemeli Yemek Hizmetleri": re.compile(r"malzemeli yemek|yemek\w* \(?malzemeli"),
    "Mühendislik Hizmetleri": re.compile(r"muhendislik"),
    "Sigorta Hizmetleri": re.compile(r"(?<!sosyal )sigorta(?!\s*prim|li\b|lilar)\w*|kasko"),
    "Personel/Öğrenci Taşıma Hizmetleri": re.compile(r"(?:personel|ogrenci|isci|yolcu)\w*\s+tasi\w*|servis (?:hizmet|arac)\w*|"
                                                     r"tasimali egitim|okul servis\w*"),
    "Diğer Hizmetler": re.compile(r"diger hizmet\w*|temizli[kg]\w*|guvenli[kg]\w*|ilaclama\w*|peyzaj\w*|egitim\w*|"
                                  r"malzemesiz yemek|yemek\w* \(?malzemesiz"),   # ekli hâller: "temizliği"
}
YEMEK = re.compile(r"yemek|catering")                               # malzemeli mi belli değilse iki grup


def r_grubu(k):
    """Metindeki R grubu adayları (GRUPLAR sırasıyla). "yemek" geçip malzemeli/malzemesiz yazmıyorsa iki grup
    (belirsiz: sorulur). Hiçbiri yoksa [] (bilinmiyor)."""
    k = kurallar.sade(k)
    k = re.sub(r"malzemeli\s+(?:degil\w*|olmayan)", "malzemesiz", k)   # "malzemeli değil" = malzemesiz
    k = re.sub(r"malzemeli\s+(?:mi|mu)\b", "", k)                   # "malzemeli mi": belli değil
    bulunan = {g for g, kalip in R_IPUCU.items() if kalip.search(k)}
    if YEMEK.search(k) and not re.search(r"malzemeli|malzemesiz", k):   # yemek: malzemeli mi?
        bulunan |= {"Malzemeli Yemek Hizmetleri", "Diğer Hizmetler"}
    return [g for g in GRUPLAR if g in bulunan]


N_ACIK = re.compile(r"(?:\bn\b|sinir deger katsayi\w*|katsayi\w*\s*\(n\))\s*(?:\(n\))?\s*(?:katsayi\w*|deger\w*)?\s*"
                    r"(?:=|:|olarak)?\s*(\d)(?:[.,](\d{1,2}))?(?!\d|[.,]\d)")   # "N 1,2" / "sınır değer katsayısı (N) 1,00" ("1,20." cümle sonu olur)
N_ALT, N_UST = Decimal("0.90"), Decimal("1.20")                     # 45.1.1.1/45.1.1.2: 0,90–1,20 dışı N yok


N_DEGIL = re.compile(r"\s*,?\s*degil\w*\s*,?\s*(?:(\d)(?:[.,](\d{1,2}))?(?!\d|[.,]\d))?")   # "N 1,20 değil 1,00"


def _n(m1, m2):
    """"1","2" -> Decimal 1.20 (eksik ondalık sıfırla tamamlanır)."""
    return Decimal(f"{m1}.{(m2 or '0').ljust(2, '0')}")


def _n_okuma(k):
    """(N değerleri, belirsiz mi). "X değil Y" -> Y; "X değil" (yerine değer yok) -> belirsiz; olumsuzlanan X sayılmaz."""
    k = kurallar.sade(k)
    sonuc, belirsiz = [], False
    for m in N_ACIK.finditer(k):
        n = _n(m[1], m[2])                                          # "1,2" -> 1.20, "1" -> 1.00
        d = N_DEGIL.match(k, m.end())
        if d:                                                       # olumsuzlanan değer kullanılmaz
            if d[1] is None:
                belirsiz = True
                continue
            n = _n(d[1], d[2])                                      # "değil" sonrası değer
        if N_ALT <= n <= N_UST and n not in sonuc:
            sonuc.append(n)
    return sonuc, belirsiz


def n_degerleri(k):
    """Metinde açıkça yazılan N değerleri (makul aralıktakiler, sırayla, tekrarsız; olumsuzlanan değer hariç)."""
    return _n_okuma(k)[0]


N_BELIRSIZ = re.compile(r"\s*(?:mi|mu)\b|\s*(?:ya da|veya|yoksa)\b|.{0,25}(?:bilmiyor|emin degil)")   # "N 1,00 mı 1,20 mi"


def n_bul(k):
    """Açıkça yazılmış tek N ("N 1,2", "sınır değer katsayısı 1,00") ya da None (yok / iki farklı değer / "mı"
    gibi belirsizlik: sorulur)."""
    k = kurallar.sade(k)
    if any(N_BELIRSIZ.match(k, m.end()) for m in N_ACIK.finditer(k)):   # yazan da emin değil
        return None
    d, belirsiz = _n_okuma(k)
    return d[0] if len(d) == 1 and not belirsiz else None


N_100 = re.compile(r"\bbina\w*|\bokul\w*|hastane\w*|lojman\w*|\bkonut\w*|\bcami\w*|ust ?yapi\w*|tesisat\w*|mekanik|"
                   r"sihhi|elektri\w*|elektronik|iletisim|asansor\w*|derslik\w*|spor salon\w*|\bkres\w*|hizmet binasi|"
                   r"havalandirma\w*|iklimlendirme\w*|klima\w*|isitma\w*|dogal ?gaz\w*|kalorifer\w*|yangin tesisat\w*")   # C grubu: tesisat
N_120 = re.compile(r"\byol (?:yapim|insa|isi|calisma|bakim|onarim|genislet)\w*|\byollar\w*|\byolu (?:yapim|insa)\w*|"
                   r"kara ?yol\w*|koy yol\w*|bolunmus yol|duble yol|asfalt\w*|kopru\w*|baraj\w*|altyapi\w*|\bkanal\w*|"
                   r"icme ?suyu|kanalizasyon|atik ?su\w*|yagmur suyu|tunel\w*|demir ?yol\w*|liman\w*|iskele\w*|"
                   r"sulama\w*|golet\w*|viyaduk\w*|hidroelektrik|\bhes\b|\bdere\w* (?:islah|yatak)\w*")
N_100_D, N_120_D = Decimal("1.00"), Decimal("1.20")


def n_tahmin(k):
    """İş kelimesinden N tahmini (VARSAYIM olarak yazılır): bina/tesisat/elektrik… -> [1,00]; yol/köprü/baraj/altyapı…
    -> [1,20]; ikisi birden ya da hiçbiri -> [1,00, 1,20] (iki sonuç + soru)."""
    k = kurallar.sade(k)
    bina, diger = bool(N_100.search(k)), bool(N_120.search(k))
    if bina and not diger:
        return [N_100_D]
    if diger and not bina:
        return [N_120_D]
    return [N_100_D, N_120_D]


# --- tutarlar ve roller ---
YM_ET = re.compile(r"yaklasik maliyet\w*|\bym\b|\byk\b|muhammen bedel\w*|kesif bedel\w*|tahmini bedel\w*")
KAR_HARIC = re.compile(r"kar ?haric\s+(?:yaklasik maliyet\w*|ym\b)|(?:yaklasik maliyet\w*|\bym\b)\s*\(?\s*kar ?haric\)?")
BENIM_ET = re.compile(r"(?:benim|bizim|kendi|firmamiz\w*|sirketimiz\w*)\s+(?:\w+\s+)?teklif\w*|"
                      r"\bteklif(?:imiz|im)\w*|verdigimiz teklif\w*|\bbiz\b")   # önündeki tutar kullanıcının teklifi
BENIM_SON = re.compile(r"\s*(?:'?\w*\s+)?(?:teklif\w*\s+)?(?:verdik|verdim|verecegiz|verecegim|veriyoruz|teklif ettik)\b")
LISTE_ET = re.compile(r"teklifler\w*|gelen teklif\w*|diger teklif\w*|digerleri\w*|rakip\w*|istekli\w*|firmalar\w*|"
                      r"gecerli teklif\w*|teklif\w*\s*:|teklif verdi\w*|teklif listesi\w*|"
                      r"(?<!bizim )(?<!benim )\bfirma\b(?=\s+\d)|tek teklif\w*|teklif geldi\w*")   # çok değerli: ardından gelenler teklif
REF_ET = re.compile(r"en (?:dusuk|yuksek|iyi|avantajli) teklif\w*|ikinci teklif\w*")   # tek tutara atıf (önek)
GECERLI_SUPHE = re.compile(r"\s*(?:ise\s+)?gecerli\w*(?:\s*\?|\s+(?:\w+\s+){0,2}?(?:mi|mu)\w*\b|"
                           r"\s+(?:olmayabil|olabil|sayilmayabil|sayilabil)\w*|.{0,30}?(?:bilmiyor|emin degil))")   # "geçerli mi", "geçerli olmayabilir"
REF_GECERLI = re.compile(r"\s*(?:ise\s+)?gecerli\w*(?!\s+(?:degil|sayilma))|\s*ise\b")   # "48 bin ise geçerli": listedekinin durumu
REF_VEREN = re.compile(r"\s*(?:'?\w*\s+)?(?:teklif\w*\s+)?(?:sahib\w*|veren\w*)")   # "44 bin teklif sahibi", "44 bin veren"
GERI_ATIF = re.compile(r"(?:\bbu|\bo|listedeki|yukaridaki|ayni|soz konusu)\s+$")   # "bu 44 bin": listedekine kesin atıf
YENI_ISTEKLI = re.compile(r"(?:ayrica|baska|diger bir|bir de)\W*(?:\w+\W+)?$")   # "ayrıca 44 bin veren": yeni istekli
GECERSIZ_ON = re.compile(r"(?:gecersiz|elenen|reddedilen)\s+(?:teklif\w*)?\s*:?")   # "geçersiz teklifler: 45 bin, 55 bin"
ELEME = (r"elendi\w*|elenmis\w*|elenecek\w*|gecersiz\w*|reddedil\w*|degerlendirme\w*\s+(?:disi|alinma\w*)\w*|"
         r"disarida birakil\w*|disarida kal\w*|teminat\w*\s+(?:eksik|uygun degil|hatali|yok|sunulmad|sunmad|gecersiz)\w*|"
         r"yeterlik\w*\s+(?:alama\w*|yok|sagla\w*mad\w*|eksik)\w*|yetersiz\w*|uygun bulunma\w*|uygun degil\w*|"
         r"kabul edilme\w*|gecerli\w*\s+(?:degil\w*|sayilma\w*)")   # teklif geçersiz / elendi anlatımları
ELEME_KALIP = re.compile(ELEME)
ELEME_YOK = re.compile(r"\s*(?:degil\w*|yok\w*|olmadi\w*|olmamis\w*)\b")   # "geçersiz değil", "elenen yok"
OLASI = re.compile(r"\s*(?:olabilir|olabil\w*|sayilabilir|olmayabilir|bilmiyor\w*|emin degil\w*)")   # "elenmiş olabilir"
SORU_EKI = re.compile(r"\s*(?:\w+\s+)?(?:mi|mu)\w*\b")             # "reddedilir mi", "dışı kalır mıyız"
SORU_CUMLE = re.compile(r"\bkac\b|\bhangi\w*|ne olur|\w+[rz](?:sa|se)\b")   # kaç/hangi/ne olur ya da koşul ("olursa", "yapamazsa")
YARDIMCI = re.compile(r"\s+((?:kal|ol|birakil|sayil|bulun|edil|goru)\w*)")   # "dışı kaldı", "geçersiz sayılır"
BILDIRIM_KIP = re.compile(r"(?:mis|mus)(?:tir|tur|dir|dur)?$|[dt][iu]r$|[dt][iu](?:k|m|n|niz|lar)?$")   # -mış(tır), -dır, -dı
GELECEK_KIP = re.compile(r"(?:ecek|acak)\w*$")
GENEL_KIP = re.compile(r"(?:ir|ur|ar|er|maz|mez)$")                # geniş zaman: kural cümlesi
DOLGU = re.compile(r"tl|try|₺|lira\w*|(?:tl|lira|bin|milyon|milyar)?l[iu][kg]\w*|"   # para birimi, "-lık" eki ("tl'lik", "liralık"; "ortaklığı" DEĞİL)
                   r"teklif(?:i|in|inin|ler|leri)?|veren|firma(?:nin|si|sinin)?|istekli(?:nin|si)?|"   # teklif / istekli
                   r"teminat\w*|mektub\w*|gecici|kesin|yeterlik\w*|yeterlig\w*|sahib\w*|"   # teminat, yeterlik, sahibi
                   r"da|de|ta|te|icin|ise|\w+[dt][iu]g[iu]\w*")    # bağlaç, "için", gerekçe ortacı ("alamadığı", "olduğu")
SOZCUK = re.compile(r"[^\s'’`,.;:!?()]+")                            # kesme işaretiyle bölünen sözcükler ("tl'lik" -> tl, lik)
TEKIL = re.compile(r"\b(?:veren|sahib\w*|firma(?:nin|si|sinin)?|istekli(?:nin|si)?)\b")   # tek istekli öznesi: "70 bin teklif veren firma"
TEKIL_TEKLIF = re.compile(r"\bteklif(?:i|in|inin)?\b")               # tekil "teklif(in)": yalnız cümle sonundan sonra yeterli
BAGLAC = re.compile(r"\b(?:ve|ile|veya|ya da)\b")                    # "44 bin ve 48 bin teklif elendi": iki tutarlı özne olabilir
BIRLESIK = re.compile(r"(?:[^\w₺]|_|\bve\b|\bile\b|\bveya\b|\bya da\b)*")   # iki tutar arası yalnız ayraç (, ; - / | satır, ve): liste
CUMLE_SONU = re.compile(r"[.;!?\n]")                                 # ayraçta cümle sonu: yeni cümlede yeniden anma açık
ETIKETLI = {"ym", "kar_haric", "benim", "diger", "belirsiz"}         # bu rollerdeki tutar liste komşusu sayılmaz


def _dolgu_mu(ara):
    """Tutar ile eleme sözcüğü arasındaki metin yalnız tanınan dolgu sözcüklerinden mi oluşuyor (BEYAZ LİSTE)?
    Seçici ya da başka sözcük ("biri", "en düşük", "olan", "geldi", "ama", "2 firma", "ortağı") varsa bağlanmaz."""
    return all(DOLGU.fullmatch(w) for w in SOZCUK.findall(ara))


def _cumlecik(k, bas, son):
    """[bas, son) aralığının içinde geçtiği cümlecik (. ? ! ; , arası) sınırları."""
    cb = max((k.rfind(c, 0, bas) for c in ".?!;,"), default=-1) + 1
    cs = min([i for i in (k.find(c, son) for c in ".?!;,") if i >= 0] or [len(k)])
    return cb, cs


def eleme_kipi(k, e):
    """Eleme ifadesinin (ELEME_KALIP eşleşmesi) anlamı: "yok" (olumsuz: geçersiz değil / elenen yok), "olasi"
    (olabilir / bilmiyoruz), "soru" (mı?, kaç/hangi/ne olur, koşul), "genel" (geniş zaman: "reddedilir" kural cümlesi),
    "gelecek" ("elenecek") ya da "bildirim" (elendi, elenmiştir, yetersizdir, eksikti, alınmadı…)."""
    if not e.group(0).startswith("gecerli") and ELEME_YOK.match(k, e.end()):
        return "yok"
    if OLASI.match(k, e.end()) or OLASI.match(k, (YARDIMCI.match(k, e.end()) or e).end()):
        return "olasi"
    cb, cs = _cumlecik(k, e.start(), e.end())
    if SORU_EKI.match(k, e.end()) or SORU_CUMLE.search(k[cb:cs]):
        return "soru"
    y = YARDIMCI.match(k, e.end())                                  # "değerlendirme dışı kaldı / bırakılmıştır"
    fiil = (y.group(1) if y else e.group(0).split()[-1])            # kipi taşıyan sözcük
    if BILDIRIM_KIP.search(fiil):
        return "bildirim"
    if GELECEK_KIP.search(fiil):
        return "gelecek"
    if GENEL_KIP.search(fiil):
        return "genel"
    return "bildirim"                                               # "yetersiz", "eksik", "uygun değil": durum bildirimi


DIGER_ET = re.compile(r"sinir deger\w*|esik\w*|teminat\w*|basvuru bedel\w*|kik pay\w*|kdv|ciro\w*|is deneyim\w*|"
                      r"hakedis\w*|fiyat fark\w*|ihale bedel\w*|sozlesme bedel\w*")   # tutarı teklif listesine girmez
BELIRSIZ_ET = re.compile(r"ihale bedel\w*|sozlesme bedel\w*")       # kazananın bedeli mi teklif mi: sorulur
DIGER_SON = re.compile(r"\s*(?:kesin|gecici|ek|toplam)?\s*(?:" + DIGER_ET.pattern + r")")   # "300 bin kesin teminat"
SD_SORU_SON = re.compile(r"\s*sinir deger\w*+(?!\s*(?:\d|cikt\w*|olarak|hesaplan\w*|belirlen\w*|bulun\w*|idi\b|"
                         r"oldu\w*|tutar\w*|olan\b))|"              # "…4,5 milyon sınır değer(i) [ne/kaç/.]": soru başı;
                         #                                            tutarın etiketi ancak "çıktı/olarak/hesaplandı" ile
                         r"\s*(?:kesin|gecici|ek|toplam)?\s*(?:" + DIGER_ET.pattern + r")\s*(?:ne kadar|ne\b|nedir|kac\b|"
                         r"hesapla\w*|mi\b|mu\b|\?)")               # "…55 bin kesin teminat ne kadar": yeni soru başı
LIK = re.compile(r"(?:l[iu]k|l[iu]g)\w*\s*$")                     # "5 milyonluk iş": tanımlayıcı tutar, teklif değil
NUMARA_ONCE = re.compile(r"(?:\bno|numara\w*|\bikn|\btel\w*|telefon\w*|vergi\w*|dosya\w*|sicil\w*|kayit\w*|\btc\b|"
                         r"kimlik\w*|iban|hesap|\bref\w*|ihale kayit)\W*$")   # numara: tutar değil
AYIRICI = re.compile(r"\s*(?:[,;/]|\bve\b)?\s*")                   # paylaşılan birim için sayılar arası ayıraç
OLCU = (r"adet\b|tane\b|ogun\w*|porsiyon\w*|kisi\w*|m2\b|m²|m3\b|m³|metrekare\w*|metrekup\w*|metre\w*|ton\b|tonluk|"
        r"kg\b|kilogram\w*|km\b|kilometre\w*|lt\b|litre\w*")      # gerçek ölçü birimi: önündeki BİRİMSİZ sayı para değil
OLCU_SONRA = re.compile(r"\s*(?:" + OLCU + r")")
SAYAC = (r"teklif|firma|istekli|" + OLCU + r"|saat|gun|ay\b|yil|hafta|kisim|kalem|tur|sira|kez|defa")   # küçük sayılar için
SAYAC_SONRA = re.compile(r"\s*(?:" + SAYAC + r")|"
                         r"[.)](?!\d)")                             # sayaç ya da "1)" / "1." numarası ("4.1" ondalık DEĞİL)
BOSLUKLU = re.compile(r"\d{1,3}(?: \d{3}){2,}")                    # "2 500 000": listede "700 800 900 bin" ile karışır
SAYAC_ONCE = re.compile(r"(?:%|yuzde|madde|md|\bn|\br|\bk|\bc|katsayi\w*|\(n\))\s*[:=]?\s*$")
AY_ADI = re.compile(r"\s+(?:" + "|".join(sureler.AYLAR) + r")")
ETIKET_UZAK = 30                                                    # önek etiket ile tutar arası en çok (karakter)


TARIH_IKN = re.compile(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b|\b\d{4}[./-]\d{1,2}[./-]\d{1,2}\b|\b\d{4}/\d+|"   # tarih, İKN
                       r"(?:madde|md)\W*\d+(?:[./]\d+)*")           # madde numarası ("madde 59.2")
BIRIM_EGIK = re.compile(r"(bin|milyon|milyar|tl|lira|₺)/(?=\d)", re.I)   # "44 bin/48 bin": eğik çizgi liste ayracı
MASKE = re.compile(r"(?:(?<=\s)|^)\d{1,2}[.)](?=\s)|"                  # sıra numarası: "1. firma", "2) 48 bin"
                   r"\bsaat\s*\d{1,2}(?:[.:]\d{2})?|\b\d{1,2}:\d{2}\b|"   # saat: "saat 10.30", "14:00"
                   r"\b\d{1,3}(?:\.\d{1,2}){2,}\b", re.I)               # madde numarası: "45.1.1" (tutar binliği 3 hanedir)


def _maskele(metin):
    """Tutar sayılmayacak sayıları (sıra no, saat, madde no) aynı uzunlukta boşlukla örter: konumlar korunur, okuyucu
    bunları önceki tutara zincirlemez ("5 milyon 1. firma" -> 5.000.001 olmaz)."""
    return MASKE.sub(lambda m: " " * len(m.group(0)), metin)


def _okunmayan_rakamlar(k, hesapli):
    """Güvenlik ağı: hiçbir okuyucunun (tutar, sayaç/numara/okunamayan sayı jetonu, tarih, İKN, madde) tüketmediği rakam
    grupları. Biri kalırsa mesaj tam okunmamıştır ("44 bin/48 bin" gibi): tutar sessizce kaybolmasın, sorulsun."""
    kapsam = list(hesapli) + [(m.start(), m.end()) for m in TARIH_IKN.finditer(k)]
    return [m.group(0) for m in re.finditer(r"\d+", k)
            if not any(b <= m.start() and m.end() <= s for b, s in kapsam)]


def _dec(x):
    """tutarlari_bul'un (2 ondalığa yuvarlanmış) float değeri -> Decimal (kuruşlu)."""
    return Decimal(repr(x)).quantize(KURUS)


def _tutarlar(metin):
    """Geriye uyumlu: (tutarlar, k, okunamayan, bosluklu); ayrıntı için _tutarlar_ayrintili."""
    return _tutarlar_ayrintili(metin)[:4]


def _tutarlar_ayrintili(metin):
    """Mesajdaki tutarlar [(bas, son, Decimal)] + okunamayan sayı var mı. kurallar.tutarlari_bul'a ek: paylaşılan birim
    ("4,2 4,4 5,1 milyon", "4,1 / 4,3 / 4,5 milyon", "48 55 62 bin"), birimsiz 5+ haneli sayılar ("4100000").
    Döner (tutarlar, k, okunamayan: [sayı metni], bosluklu: birimsiz boşluklu binlikler — listede belirsiz,
    hesapli: okuyucunun gördüğü sayı aralıkları — güvenlik ağı için)."""
    metin = BIRIM_EGIK.sub(r"\1 ", metin)                          # "bin/48" -> "bin 48" (aynı uzunluk, konumlar korunur)
    metin = _maskele(metin)                                         # sıra no / saat / madde no: tutar değil
    bulunan, k = kurallar.tutarlari_bul(metin)
    tutarlar = [(b, s, _dec(t)) for b, s, t in bulunan]
    kapsanan = lambda i: any(b <= i < s for b, s, _ in tutarlar)  # noqa: E731  # konum bir tutarın içinde mi
    jetonlar = [m for m in kurallar.PARCA.finditer(k) if not kapsanan(m.start())]   # tutar sayılmayan sayılar
    bos = [m for m in jetonlar if not kurallar._birim(m) and not m.group(2)]   # birimsiz, "buçuk"suz çıplak sayılar
    ekler, kullanilan = [], set()
    for b, s, t in sorted(tutarlar):                                # birimli tek parçalı tutardan geriye doğru
        p = kurallar.PARCA.match(k, b)
        if not p or not kurallar._birim(p) or any(b < q.start() < s for q in kurallar.PARCA.finditer(k, b + 1, s)):
            continue                                                # zincirli ("4 milyon 300 bin") birim paylaşmaz
        carpan = kurallar.CARPAN[kurallar._birim(p)]
        sol = b
        for m in reversed([x for x in bos if x.end() <= b]):        # hemen soldaki çıplak sayılar
            if m.start() in kullanilan or not AYIRICI.fullmatch(k, m.end(), sol):
                break
            if SAYAC_ONCE.search(k, max(0, m.start() - 15), m.start()):   # "madde 59 55 bin": madde no birim paylaşmaz
                break
            deger = Decimal(m.group(1).replace(".", "").replace(",", ".")) * carpan
            if not (t / 5 <= deger <= t * 5):                       # birimi paylaşmak için oran makul değil
                break
            ekler.append((m.start(), m.end(), deger.quantize(KURUS)))
            kullanilan.add(m.start())
            sol = m.start()
    numara = set()                                                  # "tel 0532…", "vergi no 123…", "36500 öğün": yok sayılır
    uzunlar = [m for m in bos if m.start() not in kullanilan and re.fullmatch(r"\d{5,}", m.group(1))]
    for m in uzunlar:
        if NUMARA_ONCE.search(k, max(0, m.start() - 25), m.start()) or re.match(r"0\d", m.group(1)) or \
                OLCU_SONRA.match(k, m.end()):
            numara.add(m.start())                                   # numara ya da 0 ile başlayan (telefon)
    degisti = True
    while degisti:                                                  # birimsiz 5+ haneli: "teklifler 4100000 4250000"
        degisti = False
        yerler = sorted([(b, s) for b, s, _ in tutarlar] + [(b, s) for b, s, _ in ekler])
        for m in uzunlar:
            if m.start() in kullanilan or m.start() in numara:
                continue
            etiketli = re.search(r"(?:teklifler\w*|teklif\w*\s*:|teklif listesi\w*|gelen teklif\w*|firmalar\w*|rakip\w*)\W*$",
                                 k[max(0, m.start() - 25):m.start()])
            bitisik = any(AYIRICI.fullmatch(k, s, m.start()) for b, s in yerler if s <= m.start()) or \
                any(AYIRICI.fullmatch(k, m.end(), b) for b, s in yerler if b >= m.end())
            if etiketli or bitisik:
                ekler.append((m.start(), m.end(), Decimal(m.group(1)).quantize(KURUS)))
                kullanilan.add(m.start()); degisti = True
    okunamayan = []
    for m in bos:                                                   # kalan çıplak sayılar: tutar mı değil mi?
        if m.start() in kullanilan or m.start() in numara:
            continue
        sayi = m.group(1)
        if SAYAC_SONRA.match(k, m.end()) or SAYAC_ONCE.search(k, max(0, m.start() - 15), m.start()) or \
                AY_ADI.match(k, m.end()) or re.fullmatch(r"(?:19|20)\d\d", sayi):
            continue                                                # sayaç, yüzde, madde, N/R, tarih, yıl
        okunamayan.append(sayi)
    bosluklu = []                                                   # boşluklu binlik: "700 800 900 bin" üç teklif mi?
    for b, s, t in tutarlar:
        if OLCU_SONRA.match(k, s) and not re.search(r"(?:tl|lira|try|₺)\s*$", k[b:s]):
            okunamayan.append(k[b:s].strip() + k[s:OLCU_SONRA.match(k, s).end()])   # "12 bin kişilik": para mı? atılmaz, sorulur
        zincir = list(kurallar.PARCA.finditer(k, b, s))             # "5 milyon 4,2" birimsiz sonla bitiyorsa şüpheli
        if len(zincir) > 1 and (not kurallar._birim(zincir[-1]) or re.search(r"[,.]\d{1,2}$", zincir[0].group(1))):
            okunamayan.append(k[b:s].strip())                       # "5 milyon 4,2" / "4,3 milyon 450 bin": iki tutar mı?
        p = kurallar.PARCA.match(k, b)
        if p and BOSLUKLU.fullmatch(p.group(1)):
            (okunamayan if kurallar._birim(p) else bosluklu).append(p.group(1))   # birimliyse her zaman belirsiz
    hesapli = [(b, s) for b, s, _ in tutarlar + ekler] + \
        [(m.start(), m.end()) for m in kurallar.PARCA.finditer(k)]   # okuyucunun gördüğü her sayı (kullanılsın ya da sorulsun)
    return sorted(tutarlar + ekler), k, okunamayan, bosluklu, hesapli


def _etiketler_sinir(k):
    """Rol etiketleri [(bas, son, rol)]: ym, kar_haric, benim (tek değerli önek), liste / gecersiz (çok değerli önek),
    diger / belirsiz (tek değerli, teklif değil). Kâr hariç YM etiketini kapsayan YM etiketi düşer."""
    et = [(m.start(), m.end(), "kar_haric") for m in KAR_HARIC.finditer(k)]
    icinde = lambda i: any(b <= i < s for b, s, _ in et)  # noqa: E731  # zaten etiketli konum
    et += [(m.start(), m.end(), "ym") for m in YM_ET.finditer(k)
           if not icinde(m.start()) and not kurallar.ETIKET_DEGIL.match(k, m.end())]
    et += [(m.start(), m.end(), "gecersiz") for m in GECERSIZ_ON.finditer(k) if not icinde(m.start())]
    et += [(m.start(), m.end(), "benim") for m in BENIM_ET.finditer(k) if not icinde(m.start())]
    et += [(m.start(), m.end(), "ref") for m in REF_ET.finditer(k) if not icinde(m.start())]
    et += [(m.start(), m.end(), "liste") for m in LISTE_ET.finditer(k) if not icinde(m.start())]
    et += [(m.start(), m.end(), "belirsiz" if BELIRSIZ_ET.fullmatch(m.group(0)) else "diger")
           for m in DIGER_ET.finditer(k) if not icinde(m.start()) and not kurallar.ETIKET_DEGIL.match(k, m.end())]
    sonuc = []                                                      # çakışan etiketlerden önce bulunan kalır
    for e in sorted(et, key=lambda x: (x[0], -x[1])):
        if not any(b <= e[0] < s for b, s, _ in sonuc):
            sonuc.append(e)
    return sorted(sonuc)


def _mesaj_oku(metin):
    """Tek mesajın tutar rolleri. Döner {"ym": [], "kar_haric": [], "benim": [], "liste": [], "gecersiz": [],
    "supheli": [], "etiketsiz": [], "liste_etiketi": bool, "_soru": str|None}."""
    tutarlar, k, okunamayan, bosluklu, hesapli = _tutarlar_ayrintili(metin)
    etiketler = _etiketler_sinir(k)
    r = {"ym": [], "kar_haric": [], "benim": [], "liste": [], "gecersiz": [], "supheli": [], "etiketsiz": [],
         "liste_etiketi": any(ad == "liste" for _, _, ad in etiketler), "_soru": None,
         "_konum": []}                                              # liste + etiketsiz tutarlar metindeki sırayla
    tek = {"ym", "kar_haric", "benim", "diger", "belirsiz", "ref"}  # bir tutara bağlanan etiketler
    son_cok, kullanilan_on = None, set()                            # geçerli çok değerli rol; tüketilen önek etiketler
    sonek_kullanilan = set()                                        # sonek (tutardan sonra) olarak kullanılan etiketler
    bagli = [(eb, es) for eb, es, ad in etiketler if ad == "gecersiz"]   # bir tutara bağlanan eleme ifadeleri
    elemeler = list(ELEME_KALIP.finditer(k))                        # metindeki bütün eleme ifadeleri
    ilk_liste = min((eb for eb, _, ad in etiketler if ad == "liste"), default=None)   # ilk liste etiketi
    on_roller = {}                                                  # tutar sırası -> etiketten gelen roller
    for i, (b, s, t) in enumerate(tutarlar):
        roller = set()
        # önek: tutardan önceki en yakın etiket (arada başka tutar yoksa)
        once = [e for e in etiketler if e[1] <= b and not any(e[1] <= tb < b for tb, _, _ in tutarlar)]
        for eb, es, ad in reversed(once):
            if ad in tek and (eb, es) not in kullanilan_on and b - es <= ETIKET_UZAK:
                roller.add(ad); kullanilan_on.add((eb, es))
                break
            if ad in ("liste", "gecersiz"):
                son_cok = ad
                break
            if ad in tek:                                           # tüketilmiş / uzak tek etiket: önceki çok değerli rol sürer
                break
        # sonek: "5 milyon ym", "50 bin teklif verdik", "44 bin TL'lik teklif elendi"
        sonraki = tutarlar[i + 1][0] if i + 1 < len(tutarlar) else len(k)
        for eb, es, ad in etiketler:
            if s <= eb < sonraki and ad in ("ym", "kar_haric") and re.fullmatch(r"\s*", k[s:eb]):
                roller.add(ad); sonek_kullanilan.add((eb, es))
        if BENIM_SON.match(k, s) and BENIM_SON.match(k, s).end() <= sonraki:
            roller.add("benim")
        on_roller[i] = set(roller)                                  # etiketten gelen rol (komşu kontrolü için)
        sinir_ = min(sonraki, _cumlecik(k, s, s)[1])                # tutarın cümleciği (sonraki tutara kadar)
        aday = [e for e in elemeler if s <= e.start() < sinir_]  # tutarın cümleciğindeki eleme sözcükleri
        if aday and not _dolgu_mu(k[s:aday[0].start()]):
            aday = []                                               # arada seçici/başka sözcük: bağlanmaz ("55 bin en düşüğü elendi")
        kip = eleme_kipi(k, aday[0]) if aday else None
        if aday:
            zincir = [aday[0]]                                      # gerekçe zinciri: "yeterlik alamadığı için elendi"
            for e in aday[1:]:
                if not _dolgu_mu(k[zincir[-1].end():e.start()]):
                    break                                           # arada başka sözcük: ayrı (bağlanmamış) eleme
                zincir.append(e)
            bagli += [(e.start(), e.end()) for e in zincir]
            ayrac = lambda j: (k[tutarlar[j - 1][1]:tutarlar[j][0]]   # noqa: E731  # j. tutar listede öncekine yalnız ayraçla bağlı mı
                               if j and not on_roller[j - 1] & ETIKETLI and BIRLESIK.fullmatch(k[tutarlar[j - 1][1]:tutarlar[j][0]])
                               else None)
            ara = ayrac(i)                                          # listenin SON tutarı mı? (ayraç ne olursa olsun)
            if kip in ("bildirim", "gelecek", "olasi") and ara is not None:
                onceki = tutarlar[i - 1]
                tekrar = lambda x, son: any(v == x for _, ts, v in tutarlar if ts <= son)  # noqa: E731  # daha önce yazılmış mı
                liste_ayraci = ayrac(i - 1)                         # listenin kendi ayracı ("44; 48; 55; 44 elendi")
                ayni_ayrac = liste_ayraci is not None and liste_ayraci.strip() == ara.strip()
                if tekrar(t, b):                                    # yeniden anma ("…55 bin; 44 bin TL'lik teklif elendi")
                    tamam = not ayni_ayrac and not tekrar(onceki[2], onceki[0]) and not BAGLAC.search(ara) and \
                        (t != onceki[2] or bool(CUMLE_SONU.search(ara)))   # "55 bin, 55 bin elendi": çift teklif olabilir
                else:                                               # yeni tutar: tek istekli öznesi şart ("70 bin teklif veren firma")
                    ozne = k[s:aday[0].start()]                     # tutar ile eleme sözcüğü arası (dolgu)
                    tamam = not ayni_ayrac and not BAGLAC.search(ara) and (
                        bool(TEKIL.search(ozne)) or (bool(TEKIL_TEKLIF.search(ozne)) and bool(CUMLE_SONU.search(ara))))
                if not tamam:
                    r["_soru"] = r["_soru"] or "Hangi tekliflerin elendiğini / geçersiz olduğunu tek tek tutarıyla yazar mısınız?"
                    continue                                        # "44 bin ve 48 bin elendi", "… 55 bin 60 bin elendi"
            if "benim" in roller and kip in ("soru", "genel"):
                kip = None                                          # "teklifimiz 50 bin … kalır mıyız": soru, teklif şüpheli değil
        if kip in ("bildirim", "gelecek"):
            roller.add("gecersiz"); roller.discard("diger")         # "44 bin teklif elenmiştir / teminatı eksikti / elenecek"
        elif kip in ("olasi", "soru", "genel"):
            if REF_VEREN.match(k, s) and not GERI_ATIF.search(k[max(0, b - 20):b]):   # "450 bin teklif sahibi … yapamazsa"
                r["_soru"] = r["_soru"] or (f"{kurallar.tl(t)} veren istekli listede saydığınız istekli mi, yoksa ayrı bir "
                                            "istekli mi?")
                continue
            roller.add("supheli"); roller.discard("diger")          # "reddedildi mi bilmiyoruz", "geçersiz sayılır": iki sonuç
        elif GECERLI_SUPHE.match(k, s):                             # "800 bin geçerli mi bilmiyoruz": geçerliliği belirsiz
            roller.add("supheli"); roller.discard("diger")          # iki sonuç (dahil / hariç); benim ise sorulur
        elif kip == "yok" or REF_GECERLI.match(k, s):
            if not roller:
                roller.add("ref")                                   # "44 bin geçersiz değil", "48 bin ise geçerli": durum
        elif DIGER_SON.match(k, s) and DIGER_SON.match(k, s).end() <= sonraki and not roller \
                and not SD_SORU_SON.match(k, s):                    # ardından sınır değer SORUSU geliyorsa tutar listede kalır
            roller.add("diger")                                     # "2 milyonluk teminat", "300 bin kesin teminat"
        elif REF_VEREN.match(k, s) and not roller:
            if YENI_ISTEKLI.search(k[max(0, b - 25):b]) or re.match(r"[^,.;]*\bbir\b[^,.;]*\bdaha\b", k[s:]):
                pass                                                # "ayrıca 44 bin veren bir firma daha": yeni teklif
            elif GERI_ATIF.search(k[max(0, b - 20):b]):
                roller.add("ref")                                   # "bu 44 bin teklif sahibi": listedekine atıf
            else:
                r["_soru"] = r["_soru"] or (f"{kurallar.tl(t)} veren istekli listede saydığınız istekli mi, yoksa ayrı bir "
                                            "istekli mi?")
                continue
        if "ref" in roller and roller & {"gecersiz", "supheli"}:   # "en düşük teklif 44 bin elendi": eleme geçerli
            roller.discard("ref")
        tek_roller = roller - {"gecersiz", "supheli"}
        if len(tek_roller) > 1 or (roller & {"gecersiz", "supheli"} and tek_roller):
            r["_soru"] = f"{kurallar.tl(t)} tutarının ne olduğunu (yaklaşık maliyet mi, sizin teklifiniz mi, rakip teklifi mi) netleştirir misiniz?"
            continue
        if roller & {"gecersiz", "supheli"}:                        # elenen / belki elenen
            rol = "gecersiz" if "gecersiz" in roller else "supheli"
            r[rol].append(t)
            continue
        if tek_roller:
            rol = tek_roller.pop()
            if rol == "belirsiz":
                r["_soru"] = f"{kurallar.tl(t)} ihale/sözleşme bedeli mi (kazanan teklif), yoksa başka bir teklif mi?"
            elif rol == "ref":                                      # "en düşük teklif 44 bin": listedekine atıf olabilir
                r["liste"].append(t); r["_konum"].append((b, t, True))
            elif rol != "diger":
                r[rol].append(t)
            continue
        if son_cok == "gecersiz":
            r["gecersiz"].append(t)
        elif son_cok == "liste":
            r["liste"].append(t); r["_konum"].append((b, t, False))
        else:
            if LIK.search(k[b:s]) or (ilk_liste is not None and b < ilk_liste):   # "5 milyonluk işte teklifler …"
                r["_soru"] = r["_soru"] or f"{kurallar.tl(t)} yaklaşık maliyet mi, teklif mi?"
                continue
            r["etiketsiz"].append(t); r["_konum"].append((b, t, False))
    if any((eb, es) in kullanilan_on for eb, es in sonek_kullanilan):   # aynı etiket hem önündeki hem ardındaki tutara
        r["_soru"] = "Hangi tutarın yaklaşık maliyet olduğunu netleştirir misiniz?"
    liste_var = bool(r["liste"] or r["etiketsiz"] or r["liste_etiketi"])
    if r["liste_etiketi"] and not (r["liste"] or r["etiketsiz"]) and re.search(r"(?:%|yuzde)\s*\d", k):
        r["_soru"] = r["_soru"] or "Teklifleri oran (%) değil tutar (TL) olarak yazar mısınız?"   # "teklifler %48 %55"
    serbest = [e for e in elemeler if not any(b <= e.start() < s for b, s in bagli)
               and eleme_kipi(k, e) in ("bildirim", "gelecek", "olasi")]   # soru, genel kural, olumsuz: bildirim değil
    if liste_var and serbest:                                       # "bir teklif elendi": hangisi olduğu belli değil
        r["_soru"] = r["_soru"] or "Hangi teklifin elendiğini / geçersiz olduğunu tutarıyla yazar mısınız?"
    okunamayan += bosluklu if liste_var else []                     # "teklifler 700 800 900": tek tutar mı üç teklif mi?
    if okunamayan and (liste_var or r["ym"] or r["benim"]):
        r["_soru"] = r["_soru"] or (f"Şu sayıları tutar olarak okuyamadım: {', '.join(okunamayan)}. Lütfen tutarları "
                                    "birimiyle yazın (ör. 4,2 milyon TL ya da 4.200.000 TL).")
    kalan = _okunmayan_rakamlar(k, hesapli)                         # güvenlik ağı: hiçbir okuyucunun görmediği rakamlar
    if kalan and (liste_var or r["ym"] or r["benim"] or r["gecersiz"] or r["supheli"]):
        r["_soru"] = r["_soru"] or (f"Mesajdaki şu rakamları okuyamadım: {', '.join(kalan)}; tutarları ayrı ayrı (ör. "
                                    "44.000 TL, 48.000 TL) yazar mısınız?")
    return r


def girdiler(metinler, bugun):
    """Kullanıcının kendi mesajlarından (metinler: yeniden eskiye) sınır değer girdileri. Her alan en yeni mesajdan.
    Döner {"ym", "kar_haric_ym", "benim", "teklifler", "gecersiz", "supheli", "benim_eklendi", "ilan", "_soru"};
    _soru doluysa hesap yapılmaz (soru sorulur). Teklifler girdi sırasıyla; elenenler listeden çıkar; kullanıcının
    teklifi listede yoksa eklenir (benim_eklendi=True: cevap varsayım olarak yazar)."""
    okunan = [_mesaj_oku(m) for m in metinler]
    sonuc = {"ym": None, "kar_haric_ym": None, "benim": None, "teklifler": [], "gecersiz": [], "supheli": [],
             "benim_eklendi": False, "ilan": None, "_soru": None}
    soru = next((o["_soru"] for o in okunan if o["_soru"]), None)   # en yeni mesajdaki okuma sorusu
    for alan, anahtar in (("ym", "ym"), ("kar_haric_ym", "kar_haric"), ("benim", "benim")):
        for o in okunan:                                            # en yeni mesajdaki değer
            degerler = list(dict.fromkeys(o[anahtar]))              # tekrarsız, sırayla
            if degerler:
                if len(degerler) > 1:
                    soru = soru or f"Birden çok {'yaklaşık maliyet' if alan != 'benim' else 'teklifiniz'} yazılmış " \
                                   f"({', '.join(kurallar.tl(x) for x in degerler)}); hangisi geçerli?"
                sonuc[alan] = degerler[0]
                break
    for o in okunan:                                                # teklif listesi: en yeni listeli mesaj
        asil = [(b, t) for b, t, ref in o["_konum"] if not ref]     # atıf olmayan liste tutarları
        liste = []
        if o["liste_etiketi"] or len(o["etiketsiz"]) > 1 or o["liste"]:
            for b, t, ref in sorted(o["_konum"]):
                if not ref:
                    liste.append(t)
                elif t in {x for _, x in asil}:
                    continue                                        # listedekine atıf: tekrar sayılmaz
                elif asil and b < min(x for x, _ in asil):
                    liste.append(t)                                 # "en düşük teklif 3,9 milyon, diğerleri …": listeyi açar
                else:                                               # listede olmayan atıf: çelişki ya da eksik liste
                    soru = soru or (f"{kurallar.tl(t)} listede yok; teklif listesinin tamamını yazar mısınız?" if asil else
                                    "Diğer tekliflerin tutarlarını da yazar mısınız?")   # "en düşük teklif" tek başına liste değil
        if not liste and len(o["etiketsiz"]) == 1:                 # tek etiketsiz tutar: kimin?
            soru = soru or (f"{kurallar.tl(o['etiketsiz'][0])} sizin teklifiniz mi, rakip teklifi mi, yaklaşık maliyet mi?")
            break
        if liste:
            if len(liste) != len(set(liste)):                       # aynı tutar iki kez: iki istekli mi tekrar mı?
                cift = next(x for x in liste if liste.count(x) > 1)
                soru = soru or f"{kurallar.tl(cift)} listede iki kez geçiyor: aynı tutarı veren iki ayrı istekli mi?"
            sonuc["teklifler"] = liste
            break
    gecersiz = [x for o in okunan for x in o["gecersiz"]]           # bütün mesajlardaki elenenler
    for x in dict.fromkeys(gecersiz):
        if x in sonuc["teklifler"]:
            sonuc["teklifler"].remove(x)                            # listedeki teklif elendi: bir kez çıkar
        sonuc["gecersiz"].append(x)
    for x in dict.fromkeys(x for o in okunan for x in o["supheli"]):   # "elenmiş olabilir": iki sonuç için işaretlenir
        if x not in sonuc["teklifler"] and sonuc["teklifler"]:
            sonuc["teklifler"].append(x)                            # listede yoktu: teklif olarak eklenir (geçerli olabilir)
        sonuc["supheli"].append(x)
    if sonuc["benim"] is not None and sonuc["teklifler"] and sonuc["benim"] not in sonuc["teklifler"] \
            and sonuc["benim"] not in sonuc["gecersiz"]:
        sonuc["teklifler"].append(sonuc["benim"]); sonuc["benim_eklendi"] = True   # varsayım: sizin teklifiniz de geçerli
    for m in metinler:                                              # ilan tarihi: en yeni mesajdan
        t = sureler.tarihleri_bul(m, bugun)
        if "ilan" in t:
            sonuc["ilan"] = t["ilan"]
            break
    sonuc["ilan_ipucu"] = ilan_ipuclari(metinler)                    # yılsız ay / yıl / "geçen yıl": dönem belirsiz olabilir
    sonuc["_soru"] = soru
    return sonuc


ILAN_AY = re.compile(r"(?:\b\d{1,2}\s+(?:" + "|".join(sureler.AYLAR) + r")|"   # "20 ocak": gün + ay
                     r"\b(?:" + "|".join(a for a in sureler.AYLAR if a != "aralik") + r")(?:\s+ay\w*|['’]?(?:n?[dt][ae])\b)|"   # "ocak ayında", "ocakta"
                     r"\baralik\s+ay\w*)"                            # "aralık" tek başına değer aralığı da olabilir
                     r"(?!['’]?\w*\s+\d{4})")                       # yılı yazılmışsa ipucu değil (tam tarih)
ILAN_GECMIS = re.compile(r"gecen (?:yil|sene|donem)\w*|onceki (?:yil|sene|donem)\w*|gecen ?senek\w*")   # "geçen yıl ilan edilen"
ILAN_YIL = re.compile(r"(?<![\d/.,])(20\d\d)(?![\d/.,]\d)")          # "2025 ihalesi" (İKN "2025/123", tarih "1.2.2025" değil)
ILAN_AY_YIL = re.compile(r"\b(" + "|".join(sureler.AYLAR) + r")\w*['’]?\w*\s+(20\d\d)\b|"   # "ocak 2026"
                         r"\b(20\d\d)\s+(" + "|".join(sureler.AYLAR) + r")")   # "2026 ocak"


def ilan_ipuclari(metinler):
    """Kullanıcının mesajlarında ilan döneminin bu R döneminden farklı olabileceğini gösteren ipuçları: yılı yazılmamış
    ay adı ("20 Ocak'ta", "ocak ayında"), "geçen yıl", ya da yazılmış yıllar. Döner {"ay": bool, "gecmis": bool,
    "yillar": {int}}. Karar mevzuat.sinir_cevabi'da R dönemiyle karşılaştırılarak verilir (hizmet: R ilan dönemine bağlı)."""
    ay, gecmis, yillar, ay_yil = False, False, set(), set()
    for m in metinler:
        k = kurallar.sade(m)                                        # Türkçe harfsiz
        k = TARIH_IKN.sub(" ", k)                                   # tam tarih ve İKN: yıl ipucu sayılmaz (ayrı okunur)
        ay = ay or bool(ILAN_AY.search(k))
        gecmis = gecmis or bool(ILAN_GECMIS.search(k))
        yillar |= {int(y) for y in ILAN_YIL.findall(k)}
        for a1, y1, y2, a2 in ILAN_AY_YIL.findall(k):               # yazılmış ay + yıl: dönemle karşılaştırılır
            ay_yil.add((int(y1 or y2), sureler.AYLAR.index(a1 or a2) + 1))
    return {"ay": ay, "gecmis": gecmis, "yillar": yillar, "ay_yil": ay_yil}

