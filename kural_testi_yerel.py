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


# ---------- Task 2: tarih ayıklama ve iş deneyimi zaman hesabı (saf, veritabanı yok) ----------
if kos("hesap"):
    import kurallar
    B = date(2026, 12, 1)
    ay = kurallar.tarihleri_ayikla
    # tarih ayıklama: kullanıcının kendi metninden, etiketiyle
    t = ay(["İş deneyim belgem 2010 tarihli, geçerli mi?"], B)
    assert t["belge"] == (date(2010, 12, 31), True) and "ilan" not in t and "kabul" not in t, t
    t = ay(["mal", "İş deneyim belgem 2010 tarihli, geçerli mi?"], B)   # iki turlu: tarih önceki mesajda
    assert t["belge"] == (date(2010, 12, 31), True), t
    t = ay(["İşin kesin kabulü 15.03.2022 tarihinde yapıldı, ihalenin ilan tarihi 10.11.2026"], B)
    assert t["kabul"] == (date(2022, 3, 15), False) and t["ilan"] == (date(2026, 11, 10), False), t
    t = ay(["4734 sayılı kanuna göre belgem geçerli mi"], B)
    assert t == {}, t                                               # kanun numarası yıl değildir
    t = ay(["2019 yılında kabulü yapılan işin belgesi"], B)
    assert t["kabul"] == (date(2019, 12, 31), True), t

    h = kurallar.is_deneyimi_zaman
    # Erdem'in örneği: mal, belge 2010 -> kabul en geç 2010 -> son 5 yıl dışında -> GEÇERSİZ (ilan tarihi bilinmese de)
    r = h("mal", belge=(date(2010, 12, 31), True), bugun=B)
    assert r["sonuc"] == "gecersiz" and "isd_mal_sure" in r["kurallar"] and r["varsayimlar"], r
    # belge tarihi pencere içinde: kabul daha önce olabilir -> BELİRSİZ, kabul tarihi sorulur
    r = h("mal", belge=(date(2024, 5, 1), False), ilan=(date(2026, 11, 10), False), bugun=B)
    assert r["sonuc"] == "belirsiz" and "kabul" in r["soru"], r
    # kabul tarihi pencere içinde -> GEÇERLİ
    r = h("hizmet", kabul=(date(2023, 6, 1), False), ilan=(date(2026, 11, 10), False), bugun=B)
    assert r["sonuc"] == "gecerli" and "isd_hizmet_sure" in r["kurallar"], r
    # yapım 15 yıl
    assert h("yapim", kabul=(date(2015, 1, 1), False), ilan=(date(2026, 11, 10), False), bugun=B)["sonuc"] == "gecerli"
    assert h("yapim", kabul=(date(2010, 1, 1), False), ilan=(date(2026, 11, 10), False), bugun=B)["sonuc"] == "gecersiz"
    # danışmanlık: genel 5 yıl, yapımla ilgili 15 yıl
    assert h("danismanlik", kabul=(date(2015, 1, 1), False), ilan=(date(2026, 11, 10), False), bugun=B)["sonuc"] == "gecersiz"
    r = h("danismanlik", kabul=(date(2015, 1, 1), False), ilan=(date(2026, 11, 10), False), bugun=B, yapimla_ilgili=True)
    assert r["sonuc"] == "gecerli" and "isd_danismanlik_yapim_sure" in r["kurallar"], r
    # sınır payı: pencere başına 7 günden yakın -> BELİRSİZ
    r = h("mal", kabul=(date(2021, 11, 13), False), ilan=(date(2026, 11, 10), False), bugun=B)
    assert r["sonuc"] == "belirsiz" and "sınır" in r["gerekce"], r
    # ilan ile ihale tarihi arasında kabul -> GEÇERLİ (ara dönem kuralı)
    r = h("mal", kabul=(date(2026, 11, 20), False), ilan=(date(2026, 11, 10), False), ihale=(date(2026, 12, 15), False), bugun=B)
    assert r["sonuc"] == "gecerli" and "isd_mal_ara" in r["kurallar"], r
    # ilan tarihi yok: bugün ve bir yıl önce iki sonuç aynı -> sonuç + varsayım; farklı -> ilan tarihi sorulur
    r = h("mal", kabul=(date(2024, 1, 1), False), bugun=B)
    assert r["sonuc"] == "gecerli" and any("ilan" in v for v in r["varsayimlar"]), r
    r = h("mal", kabul=(date(2021, 6, 1), False), bugun=B)
    assert r["sonuc"] == "belirsiz" and "ilan" in r["soru"], r
    # sadece yıl verilen kabul: yıl içinde gün belirsiz ve sonuç değişiyorsa sorulur
    r = h("mal", kabul=(date(2021, 12, 31), True), ilan=(date(2026, 6, 15), False), bugun=B)
    assert r["sonuc"] == "belirsiz" and "kabul" in r["soru"], r
    print("hesap: hepsi geçti")


# ---------- Task 3: entegrasyon (sahte model: çağrı sayısı ölçülür, ücretsiz) ----------
if kos("cevap"):
    import kurallar
    import mevzuat
    import ajan
    B = date(2026, 12, 1)
    cagri = []

    def sahte(*a, **k):
        cagri.append(1)
        return {"bulundu": False, "cevap": "", "sonuc": None, "dayanaklar": [], "eksik_bilgi": None}
    mevzuat._json_iste = sahte
    # Erdem'in iki turlu örneği: ilk turda iş türü sorulur (model yok), ikinci turda kural cevap verir (model yok)
    r = mevzuat.mevzuat_cevapla("İş deneyim belgem 2010 tarihli, geçerli mi?", bugun=B,
                                kullanici_metni="İş deneyim belgem 2010 tarihli, geçerli mi?",
                                kullanici_metinleri=["İş deneyim belgem 2010 tarihli, geçerli mi?"])
    assert r["soru_sor"] and "hizmet" in r["soru_sor"] and not cagri, r
    r = mevzuat.mevzuat_cevapla("Mal alımı için 2010 tarihli iş deneyim belgem geçerli mi?", bugun=B, kullanici_metni="mal",
                                kullanici_metinleri=["mal", "İş deneyim belgem 2010 tarihli, geçerli mi?"])
    assert not cagri and r.get("kural") and "sağlamıyor" in r["cevap"] and "son 5 yıl" in r["cevap"], r["cevap"]
    assert any("Madde 37" in k["etiket"] for k in r["kaynaklar"]), [k["etiket"] for k in r["kaynaklar"]]
    assert all(k["alinti"].strip() for k in r["kaynaklar"]) and "Kurul kararlarına bakılmadı" in r["cevap"]
    # alıntılar veritabanındaki metinde birebir geçer
    db = mevzuat.mevzuat_db.baglan()
    for k in r["kaynaklar"]:
        assert db.execute("SELECT count(*) FROM mevzuat_parca WHERE position(%s in metin) > 0", (k["alinti"],)).fetchone()[0], k
    # belge tarihi pencere içinde: belirsiz + kabul tarihi sorusu, model yok
    r = mevzuat.mevzuat_cevapla("hizmet alımı ihalesinde 2024 tarihli iş deneyim belgem geçerli mi", bugun=B,
                                kullanici_metinleri=["hizmet alımı ihalesinde 2024 tarihli iş deneyim belgem geçerli mi"])
    assert not cagri and r["soru_sor"] and "kabul" in r["soru_sor"], r
    # tarihi olmayan genel kural sorusu kural yoluna girmez (bugünkü alıntılı cevap)
    r = mevzuat.mevzuat_cevapla("Hizmet alımında iş deneyim belgeleri son kaç yıl içinde olmalı?", bugun=B,
                                kullanici_metinleri=["Hizmet alımında iş deneyim belgeleri son kaç yıl içinde olmalı?"])
    assert cagri and not r.get("kural"), r
    cagri.clear()
    # hedef dışı: teknolojik ürün deneyim belgesi -> kural yok
    r = mevzuat.mevzuat_cevapla("2019 tarihli teknolojik ürün deneyim belgem mal ihalesinde geçerli mi", bugun=B,
                                kullanici_metinleri=["2019 tarihli teknolojik ürün deneyim belgem mal ihalesinde geçerli mi"])
    assert cagri and not r.get("kural"), r
    cagri.clear()
    # kural devre dışı (metin değişmiş gibi): eski yola düşer + uyarı notu
    kurallar._etkin = {k: True for k in kurallar.KURAL}
    kurallar._etkin["isd_mal_sure"] = False
    r = mevzuat.mevzuat_cevapla("Mal alımı için 2010 tarihli iş deneyim belgem geçerli mi?", bugun=B, kullanici_metni="mal",
                                kullanici_metinleri=["mal", "İş deneyim belgem 2010 tarihli, geçerli mi?"])
    assert cagri and not r.get("kural") and "yeniden kontrol ediliyor" in r["cevap"], r["cevap"]
    kurallar._etkin = None
    cagri.clear()
    # ajan: ham kullanıcı mesajları araca geçer
    r = ajan._araci_calistir("mevzuat_sor", {"soru": "Mal alımı için 2010 tarihli iş deneyim belgem geçerli mi?", "is_turu": "mal"},
                             None, "mal", ["mal", "İş deneyim belgem 2010 tarihli, geçerli mi?"])
    assert r.get("kural") and "sağlamıyor" in r["cevap"] and not cagri, r
    print("cevap: hepsi geçti")
