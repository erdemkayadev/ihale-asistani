"""Kural motoru ücretsiz testleri (model çağırmaz; Docker ihale-pg açık olmalı).
Kullanım: python kural_testi_yerel.py [tablo|hesap|cevap]  (bölüm verilmezse hepsi)"""
import sys                                                          # bölüm seçimi
from datetime import date                                           # sabit tarihler

BOLUM = sys.argv[1] if len(sys.argv) > 1 else None


def kos(ad):
    """Bu bölüm çalışsın mı?"""
    return BOLUM in (None, ad)


# ---------- Task 1: kural tablosu ve kendini doğrulama ----------
if kos("tablo"):
    import kurallar                                                 # test edilen modül
    import mevzuat_db                                               # gerçek veritabanı
    db = mevzuat_db.baglan()
    durum = kurallar.etkin_kurallar(db, yenile=True)
    assert durum and all(durum.values()), [k for k, v in durum.items() if not v]   # her kanıt güncel metinde geçer
    assert {k["is_turu"] for k in kurallar.KURALLAR} >= {"mal", "hizmet", "yapim", "danismanlik"}
    bozuk = {**kurallar.KURALLAR[0], "kanit": "son yedi yıl içinde kesin kabul işlemleri tamamlanan"}
    assert kurallar.kural_durumu(bozuk, db) is False                # metin değişirse kural devre dışı
    yok = {**kurallar.KURALLAR[0], "madde": "999"}
    assert kurallar.kural_durumu(yok, db) is False                  # madde yoksa devre dışı
    sayfa = kurallar.uzman_sayfasi()
    assert "Mal Alımı İhaleleri Uygulama Yönetmeliği" in sayfa and "son beş yıl" in sayfa and "|" in sayfa
    print("tablo: hepsi geçti")
