"""Sınır değer (aşırı düşük teklif) saf hesabı: veritabanı ve metin okuma YOK, sadece formül.
Yapım: Kamu İhale Genel Tebliği 45.1.1 (Tort1, σ, Tort2, C, K, SD = K×Tort2/(C×N); 45.1.1.4 özel durumları).
  İki hesap yapılır: `sd` tebliğin 45.2 örneğindeki ara yuvarlamalarla (Tort1/σ/Tort2 2, C/K 3, SD 2 ondalık, yarım
  yukarı) = cevapta gösterilen değer; `sd_tam` ara ve son yuvarlaması OLMAYAN kesin değer (taban da yuvarlanmamış
  YM×0,40). `konum` ikisine de bakar: ayrışırsa ya da 1 kuruştan yakınsa "sinirda" der.
Hizmet: Genel Tebliğ 79.1.2, SD = ((YM + T1 + … + Tn) / (n + 1)) × R; YM×0,60 ≤ T ≤ YM sayılır (sınırlar dahil).
  Tebliğde ara yuvarlama yazmıyor: `sd` kuruşa yarım yukarı (gösterim; cevap varsayım olarak yazar), `sd_tam` kesin."""
from decimal import InvalidOperation                                 # bozuk sayı metni
from decimal import Decimal, ROUND_HALF_UP, localcontext            # kesin ondalık hesap

KURUS = Decimal("0.01")                                             # 2 ondalık (TL kuruş)
BIN = Decimal("0.001")                                              # 3 ondalık (C ve K)
ALT_ORAN = Decimal("0.40")                                          # yapım: YM'nin %40'ı (alt aralık ve taban)
UST_ORAN = Decimal("1.20")                                          # yapım: YM'nin %120'si (üst aralık)
HIZMET_ALT = Decimal("0.60")                                        # hizmet: YM'nin %60'ı (sayılan alt sınır)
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
