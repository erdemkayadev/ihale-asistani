"""EMEKLİ (Erdem kararı, 2026-12-04): PostgreSQL donmuş SQLite arşiviyle karşılaştırılıyordu; bülten okuyucu düzeltmesiyle 351 dosya yeniden yazıldı, iki kaynak bilerek farklı. Dosya iz için duruyor.

Rastgele fark avı (sinsi fark avcısı K4): Hypothesis bütün araçlar için girdi üretir (tuhaf Türkçe yazım, büyük/küçük
harf, karaktersiz, yazım hatası, uç tarih, olmayan il, tek harf...), her girdiyi SQLite ve PostgreSQL'de çalıştırır.
Fark bulursa Hypothesis girdiyi otomatik EN KÜÇÜK hâline indirger; rapor fark_avi_raporu.md'ye yazılır.
"Çözücü" yok (bilinçli): en küçük örnek + sınıf + iki ham çıktı verilir, düzeltme önce testle yapılır. Model yok, $0.
Kullanım: FARK_AVI_ORNEK=20000 python -m pytest testler/test_fark_avi.py -q"""
import json                                                           # çıktı metni
import os                                                             # ayarlar
from datetime import datetime as _dt                                  # sabit "şimdi"
from pathlib import Path                                              # rapor

from hypothesis import strategies as st                               # girdi üreteçleri

import araclar
import firma
import veri

ORNEK = int(os.getenv("FARK_AVI_ORNEK", "300"))                       # araç başına örnek sayısı (gece koşusu 200.000)
RAPOR = Path("fark_avi_raporu.md")
TR_HARF = "abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ"
KARAKTERSIZ = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


class SabitZaman(_dt):
    @classmethod
    def now(cls, tz=None):
        return _dt(2026, 11, 20, 12, 0)


# ---------- iki kaynak: havuz açık kalır, sadece kaynak değişkeni değişir; firma tabloları kaynak başına bir kez ----------
_tablolar = {}                                                        # (kaynak, ad) -> önceden hesaplanmış firma tablosu


def hazirla():
    """Her iki kaynakta firma tablolarını bir kez hesaplar; firma modülünü kaynağa göre doğru tabloyu verecek hâle getirir."""
    if _tablolar:
        return
    asil_ad, asil_tek = firma.ad_tablosu, firma._tek_il_idareler
    for kaynak in ("sqlite", "postgres"):
        veri.KAYNAK = kaynak
        asil_ad.cache_clear()
        asil_tek.cache_clear()
        _tablolar[(kaynak, "tek")] = asil_tek()
        _tablolar[(kaynak, "ad")] = asil_ad()
    asil_ad.cache_clear()
    asil_tek.cache_clear()
    veri.KAYNAK = "sqlite"

    def ad_tablosu():
        return _tablolar[(veri.KAYNAK, "ad")]

    def tek_il():
        return _tablolar[(veri.KAYNAK, "tek")]
    ad_tablosu.cache_clear = tek_il.cache_clear = lambda: None
    firma.ad_tablosu, firma._tek_il_idareler = ad_tablosu, tek_il
    araclar.datetime = SabitZaman


def iki_kaynakta(fonk, **k):
    """Fonksiyonu iki kaynakta çalıştırır. Döner: (sqlite çıktısı, postgres çıktısı) metin olarak."""
    cikti = []
    for kaynak in ("sqlite", "postgres"):
        veri.KAYNAK = kaynak
        try:
            sonuc = fonk(**k)
        except Exception as e:                                        # hata da çıktıdır (iki tarafta aynı olmalı)
            sonuc = {"__hata__": f"{type(e).__name__}: {e}"}
        cikti.append(json.dumps(sonuc, sort_keys=True, ensure_ascii=False, default=repr))
    veri.KAYNAK = "sqlite"
    return cikti


def sinifla(a, b):
    """Farkın bilinen sinsi kurallardan hangisine benzediği (spec §5.3)."""
    try:
        ja, jb = json.loads(a), json.loads(b)
    except ValueError:
        return "bilinmiyor"
    if "__hata__" in str(ja) or "__hata__" in str(jb):
        return "bir kaynakta hata (SQL söz dizimi / tip)"
    if sorted(a) == sorted(b):
        return "sıralama (eşitlik / NULL sırası)"
    if "Decimal" in a + b:
        return "tip (numeric/Decimal)"
    import re                                                        # sayı ayıklama
    sayilar = lambda m: [float(x) for x in re.findall(r"-?\d+\.\d+", m)]
    sa, sb = sayilar(a), sayilar(b)
    kalan_a, kalan_b = re.sub(r"-?\d+\.\d+", "#", a), re.sub(r"-?\d+\.\d+", "#", b)   # sayılar dışı aynı mı
    if (kalan_a == kalan_b and len(sa) == len(sb) and sa != sb
            and all(abs(x - y) < 1e-6 * max(1, abs(x)) for x, y in zip(sa, sb))):
        return "kayan nokta (toplama sırası)"
    if len(a) != len(b):
        return "satır kümesi (LIKE büyük/küçük harf, Türkçe harf, süzgeç)"
    return "bilinmiyor"


def raporla(ad, girdi, a, b):
    """Farkı rapora ekler (en küçük örnek Hypothesis'in son denemesidir)."""
    with RAPOR.open("a", encoding="utf-8") as f:
        f.write(f"\n## {ad} — {sinifla(a, b)}\nGirdi: `{girdi!r}`\n\nSQLite: `{a[:1500]}`\n\nPostgreSQL: `{b[:1500]}`\n")


# ---------- üreteçler ----------
def _bozuk(metin):
    """Yazım varyantları: büyük/küçük, Türkçe karaktersiz, boşluk, tek harf hatası."""
    return st.sampled_from([metin, metin.upper(), metin.lower(), metin.translate(KARAKTERSIZ), f" {metin} ",
                            metin[:-1] + "z" if len(metin) > 4 else metin, metin.capitalize()])


def il_st():
    iller = sorted(araclar.ILLER)
    return st.one_of(st.none(), st.sampled_from(iller).flatmap(_bozuk), st.text(TR_HARF + " ", min_size=1, max_size=10))


def konu_st(kelimeler):
    return st.one_of(st.none(), st.sampled_from(kelimeler).flatmap(_bozuk),
                     st.text(TR_HARF + " -/()", min_size=1, max_size=12), st.text(TR_HARF, min_size=1, max_size=2))


tur_st = st.sampled_from([None, "Mal", "Hizmet", "Yapım", "Danışmanlık", "mal", "YAPIM", "yapim", "Hizmet Alımı", "x"])
usul_st = st.sampled_from([None, "açık", "pazarlık", "belli istekliler", "AÇIK", "acik", "x"])
_tarih = st.one_of(st.none(), st.dates(min_value=_dt(2023, 1, 1).date(), max_value=_dt(2027, 3, 1).date()).map(str),
                   st.sampled_from(["2026-01-31", "2026-02-01", "2024-06-01", "2026-11-30", "2026-12-01", "2026-02-29"]))
donem_st = st.tuples(_tarih, _tarih)


def veri_kelimeleri(n=150):
    """Veriden sık konu kelimeleri (bir kez, SQLite'tan)."""
    from collections import Counter
    veri.KAYNAK = "sqlite"
    sayac = Counter(k for (konu,) in veri.sorgu("SELECT konu FROM sonuclar WHERE konu IS NOT NULL /* sira: kume */")
                    for k in (veri.arama_metni(konu) or "").split() if len(k) >= 3)
    return [k for k, _ in sayac.most_common(n)]


def firma_kelimeleri():
    """Firma adlarından kelimeler (ad tablosundan)."""
    hazirla()
    return sorted({k for a in list(_tablolar[("sqlite", "ad")])[:3000] for k in a.split()[:2] if len(k) >= 3})
