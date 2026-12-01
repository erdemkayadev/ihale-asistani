"""Kural motoru ücretsiz testleri (model çağırmaz; Docker ihale-pg açık olmalı).
Kullanım: python kural_testi_yerel.py [tablo|hesap|cevap|zor|genel|sohbet|teminat|sure|takvim|esik|ajan|esik_ajan|sinir]  (bölüm verilmezse hepsi)"""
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
    # tarihsiz genel SÜRE sorusu da kural tablosundan (2026-12-01 zorlayıcı test: model yanlış fıkra seçti)
    r = mevzuat.mevzuat_cevapla("Hizmet alımında iş deneyim belgeleri son kaç yıl içinde olmalı?", bugun=B,
                                kullanici_metinleri=["Hizmet alımında iş deneyim belgeleri son kaç yıl içinde olmalı?"])
    assert not cagri and r.get("kural") and "5 yıl" in r["cevap"], r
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


# ---------- Zorlayıcı testten (2026-12-01) çıkan düzeltmeler ----------
if kos("zor"):
    import kurallar
    import mevzuat
    import ajan
    B = date(2026, 11, 30)
    ay = kurallar.tarihleri_ayikla
    # "ihale" kelimesi yakın diye yıl ihale tarihi sayılmaz; sadece "ihale tarihi" / "ihale 05.12.2026" ihale tarihidir
    t = ay(["Yapım işi ihalesi için 2012 yılında geçici kabulü yapılan işin iş deneyim belgesi geçerli mi?"], B)
    assert t.get("kabul") == (date(2012, 12, 31), True) and "ihale" not in t, t
    t = ay(["Hizmet alımı ihalesi için 2025 yılında aldığım iş deneyim belgesi geçerli mi? İlan tarihi 15.11.2026."], B)
    assert t.get("belge") == (date(2025, 12, 31), True) and t.get("ilan") == (date(2026, 11, 15), False) and "ihale" not in t, t
    t = ay(["Yapım ihalesinin ilanı 01.11.2026'da yapıldı, ihale 05.12.2026'da. İşimizin geçici kabulü 20.11.2026'da yapıldı"], B)
    assert t == {"ilan": (date(2026, 11, 1), False), "ihale": (date(2026, 12, 5), False), "kabul": (date(2026, 11, 20), False)}, t
    # "bitirdik" bitiş tarihidir: kabul ondan SONRA olabilir -> kesin hüküm yok, eşik cümlesiyle kabul sorulur
    t = ay(["abi 2016da bitirdiğimiz temizlik işinin belgesi var"], B)
    assert t.get("bitis") == (date(2016, 12, 31), True) and "kabul" not in t and "belge" not in t, t
    r = kurallar.is_deneyimi_zaman("hizmet", bitis=t["bitis"], bugun=B)
    assert r["sonuc"] == "belirsiz" and "kabul" in r["soru"] and "önceyse sağlamaz" in r["gerekce"], r
    # belirsiz cevapta eşik cümlesi: "kabul X tarihi veya sonrasındaysa sağlar, öncesindeyse sağlamaz"
    r = kurallar.is_deneyimi_zaman("hizmet", belge=(date(2025, 12, 31), True), ilan=(date(2026, 11, 15), False), bugun=B)
    assert r["sonuc"] == "belirsiz" and "15.11.2021" in r["gerekce"] and "önceyse sağlamaz" in r["gerekce"], r
    # şartname yükleme mesajı süre sorusunu yutmaz
    assert not ajan.belge_gerekli_mi("Yapım ihalesinin ilanı 01.11.2026'da yapıldı, işimizin geçici kabulü 20.11.2026'da "
                                     "yapıldı, iş bitirme belgesini bu ihalede kullanabilir miyiz?", None)
    assert ajan.belge_gerekli_mi("Bu ihalede iş deneyimi isteniyor mu?", None)   # gerçekten şartname sorusu
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}
    # temizlik/güvenlik/yemek -> hizmet alımı (varsayım cevapta yazılır)
    m = ["abi 2016da bitirdiğimiz temizlik işinin belgesi var, şimdiki temizlik ihalesine koyabilir miyiz?"]
    r = mevzuat.mevzuat_cevapla("2016'da tamamlanmış temizlik işine ait iş deneyim belgesi kullanılabilir mi?", bugun=B,
                                kullanici_metni=m[0], kullanici_metinleri=m)
    assert r.get("kural") and not cagri and "hizmet alımı" in r["cevap"].lower() and "kabul" in (r["soru_sor"] or ""), r
    # iş ortaklığı: süre şartı yine hesaplanır, ortaklık kısmının değerlendirilmediği açıkça yazılır
    m = ["Mal alımı ihalesine iş ortaklığı olarak gireceğiz, pilot ortağın 2019 tarihli iş deneyim belgesi geçerli mi?"]
    r = mevzuat.mevzuat_cevapla(m[0], bugun=B, kullanici_metni=m[0], kullanici_metinleri=m)
    assert r.get("kural") and "sağlamıyor" in r["cevap"] and "iş ortaklığı" in r["cevap"] and not cagri, r["cevap"]
    # teknolojik ürün deneyim belgesi hâlâ kural dışı (kendi kuralı var)
    m = ["2019 tarihli teknolojik ürün deneyim belgem mal ihalesinde geçerli mi"]
    r = mevzuat.mevzuat_cevapla(m[0], bugun=B, kullanici_metni=m[0], kullanici_metinleri=m)
    assert not r.get("kural") and cagri, r
    cagri.clear()
    # eksik bilgi cevabında da son not var (kaynak gösteriliyorsa)
    mevzuat._json_iste = lambda t_, g, *a, **k: {"bulundu": True, "cevap": "Kural açıklaması.", "sonuc": None,
                                              "dayanaklar": [{"parca_no": 1, "alinti": " ".join(g.split("[1]", 1)[1].split("\n", 2)[2].split()[:12])}],
                                              "eksik_bilgi": "Teklif bedeliniz nedir?"}
    r = mevzuat.mevzuat_cevapla("hizmet alımında geçici teminat oranı benim teklifime uygun mu", bugun=B)
    assert r["kaynaklar"] and "Kurul kararlarına bakılmadı" in r["cevap"], r
    print("zor: hepsi geçti")


# ---------- Tarihsiz genel süre sorusu da kural tablosundan (model yanlış fıkra seçebiliyor) ----------
if kos("genel"):
    import mevzuat
    B = date(2026, 11, 30)
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}
    for soru, tur, beklenen, madde in [("Yapım işlerinde iş deneyim belgesi kaç yıl geriye kadar kabul ediliyor?", "yapim", "15 yıl", "39"),
                                       ("Hizmet alımında iş deneyim belgeleri son kaç yıl içinde olmalı?", "hizmet", "5 yıl", "39"),
                                       ("Mal alımında iş deneyiminin süresi ne kadar?", "mal", "5 yıl", "37")]:
        r = mevzuat.mevzuat_cevapla(soru, bugun=B, kullanici_metinleri=[soru])
        assert r.get("kural") and beklenen in r["cevap"] and not cagri, (soru, r["cevap"][:300])
        assert any(f"Madde {madde} " in k["etiket"] for k in r["kaynaklar"]), [k["etiket"] for k in r["kaynaklar"]]
    r = mevzuat.mevzuat_cevapla("Danışmanlık ihalelerinde iş deneyim belgesi kaç yıl geriye gider?", bugun=B,
                                kullanici_metinleri=["Danışmanlık ihalelerinde iş deneyim belgesi kaç yıl geriye gider?"])
    assert r.get("kural") and "5 yıl" in r["cevap"] and "15 yıl" in r["cevap"], r["cevap"][:300]   # genel + yapımla ilgili
    # tutar / oran / benzer iş soruları "ne kadar" içerse de süre cevabı ALMAZ
    for s in ["Yapım işinde iş deneyim tutarı ne kadar olmalı?", "Hizmet alımında iş deneyim oranı ne kadar istenebilir?",
              "Mal alımında benzer iş deneyimi ne kadar eskiye gidebilir? iş ortaklığında pilot ortak ne kadar sağlamalı"]:
        r = mevzuat.mevzuat_cevapla(s, bugun=B, kullanici_metinleri=[s])
        assert not (r.get("kural") and "yıl içinde" in r["cevap"] and "tutar" in s), (s, r["cevap"][:200])
        assert not (r.get("kural") and ("oran" in s or "pilot" in s)), (s, r["cevap"][:200])
    cagri.clear()
    # süre sorusu olmayan genel soru kural yoluna girmez
    r = mevzuat.mevzuat_cevapla("Mal alımında iş deneyimini gösteren belgeler nelerdir?", bugun=B,
                                kullanici_metinleri=["Mal alımında iş deneyimini gösteren belgeler nelerdir?"])
    assert not r.get("kural") and cagri, r
    print("genel: hepsi geçti")


# ---------- Erdem'in arayüz denemesi (2026-12-01): aynı sohbette ikinci soru, birincinin bilgileriyle karışmamalı ----------
if kos("sohbet"):
    import kurallar
    import mevzuat
    B = date(2026, 11, 30)
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}
    yeni = "Temizlik ihalesine 2016'da bitirdiğimiz işin belgesini koyabilir miyiz?"
    gecmis = [yeni, "mal", "2010 tarihli iş deneyim belgem geçerli mi?"]   # önce şimdiki mesaj
    for param in (None, "mal"):                                     # model geçmişten "mal" verse bile
        r = mevzuat.mevzuat_cevapla("Temizlik işine ait iş deneyim belgesi kullanılabilir mi?", is_turu=param, bugun=B,
                                    kullanici_metni=yeni, kullanici_metinleri=gecmis)
        assert r.get("kural") and not cagri, (param, r["cevap"][:200])
        assert "Hizmet alımı" in r["cevap"] and "2010" not in r["cevap"] and "Mal alımı" not in r["cevap"], r["cevap"]
        assert r["soru_sor"] and "kabul" in r["soru_sor"], r
    # yeni mesaj kendi tarihini veriyorsa geçmişteki tarih kullanılmaz
    t = kurallar.tarihleri_ayikla(["2019 tarihli belgem hizmet ihalesinde geçerli mi?", "2010 tarihli belgem geçerli mi?",
                                   "ilan tarihi 10.11.2026"], B)
    assert t == {"belge": (date(2019, 12, 31), True)}, t
    # kısa takip cevabında (tarih yok) geçmiş kullanılır
    t = kurallar.tarihleri_ayikla(["mal", "İş deneyim belgem 2010 tarihli, geçerli mi? ilan tarihi 10.11.2026"], B)
    assert t["belge"] == (date(2010, 12, 31), True) and t["ilan"] == (date(2026, 11, 10), False), t
    # takipte sadece ilan tarihi verilirse önceki sorunun belgesiyle birleşir
    t = kurallar.tarihleri_ayikla(["ilan tarihi 10.11.2026", "Hizmet alımı için 2025 tarihli iş deneyim belgem geçerli mi?"], B)
    assert t["belge"] == (date(2025, 12, 31), True) and t["ilan"] == (date(2026, 11, 10), False), t
    print("sohbet: hepsi geçti")


# ---------- Teminatlar (2026-12-01): tutar ayıklama + hesap + entegrasyon ----------
if kos("teminat"):
    import kurallar
    import mevzuat
    B = date(2026, 11, 30)
    tb = kurallar.teminat_bilgileri
    b = tb("Teklifim 2.450.000 TL, geçici teminat ne kadar?")
    assert b["teklif"] == 2450000 and "ym" not in b, b
    b = tb("teklif bedelimiz 2,45 milyon TL, yaklaşık maliyet 3 milyon 200 bin")
    assert b["teklif"] == 2450000 and b["ym"] == 3200000, b
    b = tb("yaklaşık maliyeti 1.250.000,50 TL olan işte % 3 geçici teminat, 2026 yılı")
    assert b["ym"] == 1250000.5 and "teklif" not in b, b                  # yüzde ve yıl tutar değildir
    b = tb("İhale tarihi 15.12.2026, teklif geçerlilik süresi 90 gün; geçici teminat mektubu ne zamana kadar olmalı?")
    assert b["ihale"] == date(2026, 12, 15) and b["gecerlilik_gun"] == 90, b
    assert tb("teklifimiz sınır değerin altında kaldı")["sinir_alti"] is True
    assert tb("teklifimiz sınır değerin üzerinde")["sinir_alti"] is False
    h = kurallar.teminat_hesapla
    r = h("gecici", "hizmet", {"teklif": 2450000})
    assert "73.500,00 TL" in r["metin"] and r["kurallar"] == ["tem_gecici"], r
    r = h("kesin", "mal", {"teklif": 2450000})
    assert "147.000,00 TL" in r["metin"] and not r["soru"], r
    r = h("kesin", "hizmet", {"teklif": 2450000, "ym": 3200000, "sinir_alti": True})
    assert "288.000,00 TL" in r["metin"] and "tem_kesin_hizmet_alt" in r["kurallar"], r
    r = h("kesin", "yapim", {"teklif": 2450000, "ym": 3200000})            # sınır değer bilinmiyor: iki durum + soru
    assert "147.000,00 TL" in r["metin"] and "288.000,00 TL" in r["metin"] and "sınır değer" in r["soru"], r
    r = h("kesin", "hizmet", {"teklif": 2450000, "sinir_alti": True})      # yaklaşık maliyet yok: sorulur
    assert "yaklaşık maliyet" in r["soru"].lower(), r
    r = h("mektup", None, {"ihale": date(2026, 12, 15), "gecerlilik_gun": 90})
    assert "15.03.2027" in r["metin"] and "14.04.2027" in r["metin"], r
    r = h("gecici", "danismanlik", {"teklif": 1000000})
    assert "30.000,00 TL" in r["metin"] and "zorunlu değil" in r["metin"], r
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}

    def sor(s):
        return mevzuat.mevzuat_cevapla(s, bugun=B, kullanici_metni=s, kullanici_metinleri=[s])
    r = sor("Hizmet alımı ihalesine 2.450.000 TL teklif vereceğim, geçici teminat ne kadar olmalı?")
    assert r.get("kural") and "73.500,00 TL" in r["cevap"] and not cagri, r["cevap"][:300]
    assert any("4734" in k["etiket"] and "Madde 33" in k["etiket"] for k in r["kaynaklar"]), r["kaynaklar"]
    r = sor("Kesin teminat oranı yüzde kaçtır?")
    assert r.get("kural") and "%6" in r["cevap"] and "%9" in r["cevap"] and not cagri, r["cevap"][:300]
    assert any("Madde 43" in k["etiket"] for k in r["kaynaklar"]), r["kaynaklar"]
    r = sor("İhale tarihi 15.12.2026, teklif geçerlilik süresi 90 gün; geçici teminat mektubunun süresi ne olmalı?")
    assert r.get("kural") and "14.04.2027" in r["cevap"] and not cagri, r["cevap"][:300]
    for s in ["Teminat olarak hangi değerler kabul edilir?", "2023 yılındaki hizmet alımı ihalemde kesin teminat oranı neydi?",
              "Kesin teminat ne zaman iade edilir?"]:
        r = sor(s)
        assert not r.get("kural"), s                                 # kapsam dışı / geçmiş tarih: kural yolu değil
        cagri.clear()
    # Türkçe karaktersiz yazım (simülasyon personaları böyle yazıyor)
    s = "yapim isi teklifim 12 milyon 400 bin tl yaklasik maliyet 15 milyon sinir degerin altindayim kesin teminat ne kadar"
    b = tb(s)
    assert b == {"teklif": 12400000, "ym": 15000000, "sinir_alti": True}, b
    r = sor(s)
    assert r.get("kural") and "1.350.000,00 TL" in r["cevap"] and not cagri, r["cevap"][:300]
    assert mevzuat.is_turu_bul("yapim isi") == "yapim" and mevzuat.is_turu_bul("danismanlik hizmet alimi") == "danismanlik"
    r = sor("gecici teminat mektubu suresi ne olmali ihale tarihi 15.12.2026 teklif gecerlilik suresi 90 gun")
    assert r.get("kural") and "14.04.2027" in r["cevap"], r["cevap"][:300]
    # iki turlu: önceki soru tutarları verdi, şimdiki mesaj sadece eksik bilgiyi veriyor
    ilk = "Hizmet alımı ihalesi, teklifimiz 2 milyon TL, yaklaşık maliyet 2,5 milyon. Kesin teminat ne kadar?"
    r = mevzuat.mevzuat_cevapla("sınır değerin altındayız", bugun=B, kullanici_metni="sınır değerin altındayız",
                                kullanici_metinleri=["sınır değerin altındayız", ilk])
    assert r.get("kural") and "225.000,00 TL" in r["cevap"] and not cagri, r["cevap"][:300]
    # yeni soru (kendi tutarı var) öncekinin bilgisiyle karışmaz
    r = mevzuat.mevzuat_cevapla("Mal alımı, teklifim 1 milyon TL, kesin teminat?", bugun=B,
                                kullanici_metni="x", kullanici_metinleri=["Mal alımı, teklifim 1 milyon TL, kesin teminat ne kadar?", ilk])
    assert r.get("kural") and "60.000,00 TL" in r["cevap"] and "2.500.000" not in r["cevap"], r["cevap"][:300]
    # canlı testte model yarım cevap verdi (sadece %9): "neyin üzerinden" sorusu da kural yolunda, iki durum birden
    r = sor("Yapım işinde kesin teminat teklif üzerinden mi, yaklaşık maliyet üzerinden mi alınır?")
    assert r.get("kural") and "%6" in r["cevap"] and "%9" in r["cevap"] and not cagri, r["cevap"][:300]
    # Erdem denemesi: tek kelimelik takip cevabı ("üstündeyiz") ve yanlış öncülün açıkça düzeltilmesi
    ilk3 = "Hizmet alımı, teklifimiz 1.600.000 TL, yaklaşık maliyet 1,9 milyon. Kesin teminat ne kadar?"
    for cvp, tutar in [("üstündeyiz", "96.000,00 TL"), ("altındayız", "171.000,00 TL"), ("ustundeyiz", "96.000,00 TL")]:
        r = mevzuat.mevzuat_cevapla(cvp, bugun=B, kullanici_metni=cvp, kullanici_metinleri=[cvp, ilk3])
        assert r.get("kural") and tutar in r["cevap"] and "Teklif sınır değerin altındaysa" not in r["cevap"], (cvp, r["cevap"][:300])
    r = sor("mal alımında kesin teminat sınır değerin altındaysa yaklaşık maliyetin %9'u oluyor, teklifim 2 milyon ym 2,4 milyon, ne kadar")
    assert "120.000,00 TL" in r["cevap"] and "%9 kuralı yok" in r["cevap"] and "216.000" not in r["cevap"], r["cevap"][:400]
    r = sor("Mal alımında teklifim 2 milyon TL, kesin teminat ne kadar?")
    assert "%9 kuralı yok" not in r["cevap"]                        # öncül yoksa not da yok
    import ajan                                                     # tutar verilmişse "bu ihalede" şartname istemez
    assert not ajan.belge_gerekli_mi("Bu ihaleye 2.450.000 TL teklif vereceğim, geçici teminat ne kadar?", None)
    assert not ajan.belge_gerekli_mi("bu ihalede ihale tarihi 15.12.2026 teklif geçerlilik 90 gün, geçici teminat "
                                     "mektubu ne zamana kadar olmalı", None)
    assert ajan.belge_gerekli_mi("Bu ihalede kesin teminat ne kadar?", None)   # tutar yok: şartnameye bakmak gerekir
    print("teminat: hepsi geçti")


# ---------- Süreler (2026-12-01): şikayet / itirazen / davet / açıklama, tatil uzaması ----------
if kos("sure"):
    from datetime import date as _d
    import mevzuat
    import sureler
    B = _d(2026, 11, 30)
    # tatil takvimi ve Tebliğ 4(7) tablosu: ihale günü -> şikayet için son gün (3 iş günü öncesi)
    assert sureler.tatil_mi(_d(2027, 1, 1)) and sureler.tatil_mi(_d(2026, 12, 12)) and not sureler.tatil_mi(_d(2026, 12, 14))
    assert sureler.tatil_mi(_d(2027, 5, 17)) and sureler.arife_mi(_d(2027, 5, 15)) and sureler.arife_mi(_d(2026, 10, 28))
    tablo = {_d(2026, 12, 14): _d(2026, 12, 8), _d(2026, 12, 15): _d(2026, 12, 9), _d(2026, 12, 16): _d(2026, 12, 10),
             _d(2026, 12, 17): _d(2026, 12, 11), _d(2026, 12, 18): _d(2026, 12, 14)}   # Pzt->Salı ... Cuma->Pzt
    for ihale, son in tablo.items():
        assert sureler.uc_is_gunu_once(ihale) == son, (ihale, sureler.uc_is_gunu_once(ihale))
    assert sureler.uc_is_gunu_once(_d(2027, 1, 4)) == _d(2026, 12, 28)   # araya yılbaşı girer: iş günüyle sayılır
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}

    def sor(s, gecmis=()):
        return mevzuat.mevzuat_cevapla(s, bugun=B, kullanici_metni=s, kullanici_metinleri=[s, *gecmis])

    def bekle(s, var, yok=(), kaynak=None, gecmis=()):
        r = sor(s, gecmis)
        assert r.get("kural") and not cagri, (s, r["cevap"][:300])
        for v in var:
            assert v in r["cevap"], (s, v, r["cevap"][:600])
        for y in yok:
            assert y not in r["cevap"], (s, y, r["cevap"][:600])
        if kaynak:
            assert any(kaynak in k["etiket"] for k in r["kaynaklar"]), (s, [k["etiket"] for k in r["kaynaklar"]])
        return r
    bekle("Kesinleşen ihale kararı bize 04.12.2026'da EKAP'tan bildirildi, şikayet için son gün ne?",
          ["14.12.2026"], kaynak="Madde 55")
    bekle("Kesinleşen ihale kararı 22.12.2026'da tebliğ edildi, şikayet süresi ne zaman biter?",
          ["04.01.2027", "01.01.2027"])                               # yılbaşı + hafta sonu: ilk iş gününe uzar
    bekle("21/b pazarlık ihalesinde karar 04.12.2026'da bildirildi, şikayet için son gün?", ["09.12.2026", "5 gün"],
          yok=["14.12.2026"])
    bekle("Şartnameyi 01.12.2026'da EKAP'tan indirdik, ihale tarihi 14.12.2026. Şartnameye şikayet için son gün ne?",
          ["08.12.2026", "3 iş günü"])                                # 11.12'den önce: ihaleden 3 iş günü önce
    bekle("Şartnameye şikayet etmek istiyoruz, dokümanı 01.12.2026'da indirdik, son gün ne?",
          ["11.12.2026", "ihale tarihi"])                             # ihale tarihi yok: 3 iş günü sınırı için sorulur
    bekle("İdarenin şikayet kararı 07.12.2026'da bildirildi, Kuruma itirazen şikayet için son gün?", ["17.12.2026"],
          kaynak="Madde 55")
    bekle("08.12.2026'da idareye şikayet ettik, idare karar vermedi. İtirazen şikayet için son gün ne?",
          ["18.12.2026", "28.12.2026"])
    bekle("Şikayet üzerine ihale iptal edildi, iptal kararı 07.12.2026'da bildirildi. Kuruma itirazen şikayet son gün?",
          ["14.12.2026", "5 gün"], kaynak="Madde 56")
    bekle("Sözleşmeye davet yazısı 03.12.2026'da tebliğ edildi, kaç gün içinde imzalamam gerekiyor?",
          ["13.12.2026", "11.12.2026"], kaynak="Madde 42")            # son gün pazar: güvenli taraf cuma
    bekle("Son teklif verme günü 28.12.2026, idareden açıklama talep edeceğim, en geç ne zaman?", ["08.12.2026"],
          kaynak="Madde 29")
    bekle("Şikayet başvurusu kaç gün içinde yapılır?", ["10 gün", "5 gün"], kaynak="Madde 55")
    bekle("itirazen sikayet suresi ne kadar", ["10 gün"])            # karaktersiz, tarihsiz
    r = bekle("Karar 07.05.2027'de bildirildi, şikayet son gün ne zaman?", ["20.05.2027", "bayram"])
    bekle("Karar 02.11.2026'da bildirildi, şikayet için son gün?", ["12.11.2026", "geçmiş"])   # süre dolmuş
    bekle("04.12.2026", ["14.12.2026"], gecmis=["Kesinleşen ihale kararına şikayet için son gün ne?"])   # iki turlu
    assert not mevzuat.sure_sorusu(["İtirazen şikayet başvuru bedeli ne kadar?"], B)[0]   # süre değil (eşik yolunda)
    for s in ["2023 yılında şikayet süresi kaç gündü?", "Şikayet dilekçesine hangi belgeler eklenir?",
              "Kurul kararına karşı dava açma süresi ne?"]:
        r = sor(s)
        assert not r.get("kural"), (s, r["cevap"][:200])              # kapsam dışı / geçmiş tarih: kural yolu değil
        cagri.clear()
    import ajan                                                       # tarih verilmişse "bu ihalede" şartname istemez
    assert not ajan.belge_gerekli_mi("Bu ihalede kesinleşen ihale kararı 04.12.2026'da bildirildi, şikayet son gün?", None)
    r = sor("İş deneyim belgesi kaç yıl geriye kadar geçerli?")      # süre koşulu iş türü sorusunu bozmamalı
    assert r["soru_sor"] == mevzuat.TUR_SORUSU, r["cevap"][:200]
    print("sure: hepsi geçti")


# ---------- Tatil takvimi (2026-12-01): ileriki yıllar, Diyanet doğrulaması, zor tarih örnekleri ----------
if kos("takvim"):
    from datetime import date as _d
    import sureler
    # paket Diyanet'in yayımladığı bayram 1. günleriyle birebir aynı olmalı (paket güncellenirse burada yakalanır)
    for yil in sureler.DIYANET_BAYRAM:
        assert sureler.bayram_dogrulanmis(yil), (yil, sureler.paket_bayram_ilk_gunleri(yil), sureler.DIYANET_BAYRAM[yil])
    assert not sureler.bayram_dogrulanmis(2034) and not sureler.bayram_dogrulanmis(2045)   # tahmini yıllar
    assert sureler.tatil_mi(_d(2033, 12, 25)) and sureler.tatil_mi(_d(2033, 1, 3))   # 2033: yılda iki Ramazan Bayramı
    assert sureler.tatil_mi(_d(2040, 10, 29)) and sureler.tatil_mi(_d(2040, 7, 15))   # sabit tatiller her yıl
    s = sureler.sure_hesapla
    t_ = lambda g: {"bildirim": g}

    def son_gun(tur, t, k=""):
        return s(tur, k, t, _d(2026, 11, 30))["metin"]
    ornekler = [   # (bildirim, beklenen son gün): şikayet, 10 gün, tatilse ilk iş günü
        (_d(2028, 2, 16), "29.02.2028"),   # 26.02 Ramazan 1. gün Cumartesi, 27-28 bayram -> artık yıl 29 Şubat Salı
        (_d(2028, 4, 25), "09.05.2028"),   # 05.05 Kurban (Cuma) -> 06-08 bayram + hafta sonu -> Salı
        (_d(2029, 4, 13), "30.04.2029"),   # 23.04 Ulusal Egemenlik + 24-27 Kurban + hafta sonu -> Pazartesi
        (_d(2032, 3, 12), "26.03.2032"),   # 22-25.03 Kurban -> Cuma
        (_d(2027, 10, 19), "01.11.2027"),  # 29.10 Cuma Cumhuriyet Bayramı + hafta sonu
        (_d(2027, 7, 5), "16.07.2027"),    # 15.07 Perşembe Demokrasi ve Millî Birlik Günü
        (_d(2027, 8, 20), "31.08.2027"),   # 30.08 Pazartesi Zafer Bayramı
        (_d(2033, 12, 15), "26.12.2033"),  # 25.12.2033 ikinci Ramazan Bayramı'nın 3. günü (Pazar) -> Pazartesi
        (_d(2031, 3, 22), "01.04.2031"),   # son gün Kurban arifesi: yarım gün = iş günü, uzamaz (uyarı olmalı)
    ]
    for bildirim, beklenen in ornekler:
        m = son_gun("sikayet", t_(bildirim))
        assert f"**{beklenen}" in m, (bildirim, beklenen, m[:400])
    assert "arife" in son_gun("sikayet", t_(_d(2031, 3, 22))).lower()
    assert "bayram" in son_gun("sikayet", t_(_d(2028, 2, 16))).lower()
    assert sureler.uc_is_gunu_once(_d(2030, 2, 11)) == _d(2030, 1, 31)   # araya 04-06.02.2030 Ramazan Bayramı girer
    m = son_gun("davet", t_(_d(2027, 4, 13)))                             # son gün 23.04 Cuma: güvenli taraf Perşembe
    assert "23.04.2027" in m and "22.04.2027" in m, m[:400]
    m = son_gun("aciklama", {"ihale": _d(2027, 5, 21)})                   # 01.05 Cumartesi: güvenli taraf 30.04 Cuma
    assert "01.05.2027" in m and "30.04.2027" in m, m[:400]
    r = s("sikayet", "", t_(_d(2034, 12, 5)), _d(2026, 11, 30))           # 2034: paket tahmini -> uyarı
    assert "doğrulanmadı" in r["metin"], r["metin"][:400]
    r = s("sikayet", "", t_(_d(2027, 12, 1)), _d(2026, 11, 30))           # doğrulanmış yıl, bayram yok: uyarı yok
    assert "doğrulanmadı" not in r["metin"] and "bayram" not in r["metin"].lower(), r["metin"][:400]
    print("takvim: hepsi geçti")


# ---------- Eşik değerler ve parasal limitler (2026-12-01): tutarlar tebliğ metninden okunur ----------
if kos("esik"):
    from datetime import date as _d
    import mevzuat
    import esik
    import mevzuat_db
    db_ = mevzuat_db.baglan()
    B = _d(2026, 11, 30)
    d = esik.degerler(db_, B)
    assert "_hata" not in d, d.get("_hata")
    bek = {"esik_genel": 18734124, "esik_diger": 31223628, "esik_yapim": 686924429, "pazarlik_f": 3406508,
           "dt_buyuksehir": 1021827, "dt_diger": 340391, "kik_pay_sinir": 6813294, "bedel_ym1": 10785492,
           "bedel1": 64652, "bedel_ym2": 43142132, "bedel2": 129385, "bedel_ym3": 323566103, "bedel3": 194085,
           "bedel4": 258810, "muhendis_yillik": 3781281}
    for k, v in bek.items():
        assert d[k] == v, (k, d[k], v)
    assert d["_bas"] == _d(2026, 2, 1) and d["_son"] == _d(2027, 1, 31), (d["_bas"], d["_son"])
    # metin bozulursa (iki kaynak tutmazsa / kalem eksikse) okuma reddedilir: eski ya da yanlış rakam söylenmez
    m3, ek = esik.tebliğ_metinleri(db_)
    assert "_hata" in esik.oku(m3, ek.replace("64.652", "64.653"))            # ek tablo ile madde 3 farklı
    assert "_hata" in esik.oku(m3.replace("3.781.281,-TL", "3.781.281 TL"), ek)   # kalem sayısı eksik
    assert "_hata" in esik.degerler(db_, _d(2027, 2, 5))                       # dönem bitti: yeni tebliğ yüklenmedi
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}

    def sor(s, gecmis=(), bugun=B):
        return mevzuat.mevzuat_cevapla(s, bugun=bugun, kullanici_metni=s, kullanici_metinleri=[s, *gecmis])

    def bekle(s, var, yok=(), kaynak=None, gecmis=()):
        r = sor(s, gecmis)
        assert r.get("kural") and not cagri, (s, r["cevap"][:300])
        for v in var:
            assert v in r["cevap"], (s, v, r["cevap"][:700])
        for y in yok:
            assert y not in r["cevap"], (s, y, r["cevap"][:700])
        if kaynak:
            assert any(kaynak in k["etiket"] for k in r["kaynaklar"]), (s, [k["etiket"] for k in r["kaynaklar"]])
        assert "01.02.2026" in r["cevap"] and "31.01.2027" in r["cevap"], r["cevap"][-400:]   # dönem her cevapta
        return r
    bekle("Yaklaşık maliyeti 25 milyon TL olan ihale için itirazen şikayet başvuru bedeli ne kadar?", ["129.385"],
          yok=["64.652", "194.085"], kaynak="Eşik Değerler")
    bekle("ym 10.785.492 tl itirazen sikayet bedeli ne kadar", ["64.652"], yok=["129.385"])   # "kadar" dahil
    bekle("yaklaşık maliyet 323.566.103 TL, itirazen başvuru bedeli?", ["194.085", "258.810", "teyit"])   # tam sınır
    bekle("İtirazen şikayet başvuru bedeli ne kadar?", ["64.652", "129.385", "194.085", "258.810"], kaynak="Madde 53")
    bekle("Sözleşme bedelimiz 10 milyon TL, KİK payı ne kadar yatıracağız?", ["5.000,00 TL"], kaynak="Madde 53")
    bekle("sözleşme bedeli 6.813.294 TL kik payı ne kadar", ["aşmıyor"], yok=["3.406,65"])
    bekle("Büyükşehir sınırları içindeki bir hastane 900 bin TL'lik alımı doğrudan temin ile yapabilir mi?",
          ["1.021.827", "içinde"], kaynak="Madde 22")
    bekle("doğrudan temin limiti ne kadar", ["1.021.827", "340.391"])
    bekle("500 bin TL'lik alım doğrudan temin olur mu", ["1.021.827", "340.391", "büyükşehir"])   # yer belli değil: sorulur
    bekle("21/f pazarlık sınırı ne kadar", ["3.406.508"], kaynak="Madde 21")
    bekle("yaklaşık maliyeti 3,5 milyon olan hizmet alımı 21/f pazarlıkla yapılabilir mi", ["3.406.508", "aşıyor"])
    bekle("yapım işi 2 milyon 21/f pazarlık olur mu", ["yapım"], yok=["içinde kalıyor"])   # 21/f yapımı kapsamaz
    bekle("Belediyenin 35 milyon TL yaklaşık maliyetli hizmet alımı eşik değerin üstünde mi?", ["31.223.628", "üstünde"],
          kaynak="Madde 8")
    bekle("yapım işi yaklaşık maliyet 500 milyon eşik değer üstünde mi", ["686.924.429", "altında"])
    bekle("mal alımı 20 milyon eşik değerin üstünde mi", ["18.734.124", "31.223.628"])   # idare türü belli değil
    bekle("İnşaat mühendisiyim, mezun olalı 7 yıl oldu, iş deneyimim yok; ne kadarlık işe girebilirim?",
          ["26.468.967"], kaynak="Madde 62")
    bekle("mimarım 20 yıldır mezunum iş deneyimim yok benzer iş tutarı ne olur", ["56.719.215", "15"])
    bekle("yaklaşık maliyet 25 milyon", ["129.385"], gecmis=["İtirazen şikayet başvuru bedeli ne kadar?"])   # iki turlu
    for s in ["2025 yılında doğrudan temin limiti neydi?", "Doğrudan temin ile alım yaparken kaç teklif alınır?",
              "Yerli istekliye fiyat avantajı yüzde kaç?"]:
        r = sor(s)
        assert not r.get("kural"), (s, r["cevap"][:200])
        cagri.clear()
    r = sor("doğrudan temin limiti ne kadar", bugun=_d(2027, 2, 5))           # yeni dönem tebliği yok: hesap yok, uyarı
    assert not r.get("kural") and "yeni dönem" in r["cevap"], r["cevap"][:300]
    cagri.clear()
    print("esik: hepsi geçti")


# ---------- Alt ajan bulguları (2026-12-01): kod inceleme + zorlayıcı test ajanlarının yakaladığı hatalar ----------
if kos("ajan"):
    from datetime import date as _d
    import mevzuat
    import ajan as _ajan
    B = _d(2026, 11, 30)
    cagri = []
    mevzuat._json_iste = lambda *a, **k: cagri.append(1) or {"bulundu": False, "cevap": "", "sonuc": None,
                                                              "dayanaklar": [], "eksik_bilgi": None}
    hatalar = []

    def sor(s, gecmis=()):
        return mevzuat.mevzuat_cevapla(s, bugun=B, kullanici_metni=s, kullanici_metinleri=[s, *gecmis])

    def bekle(s, var=(), yok=(), gecmis=(), kural=True):
        try:
            r = sor(s, gecmis)
        except Exception as e:                                        # çökme de hatadır
            hatalar.append((s, f"ÇÖKTÜ: {e!r}"))
            return
        cagri.clear()
        if bool(r.get("kural")) != kural:
            hatalar.append((s, f"kural={r.get('kural')} beklenen {kural}: {r['cevap'][:160]}"))
            return
        eksik = [v for v in var if v not in r["cevap"]]
        fazla = [y for y in yok if y in r["cevap"]]
        if eksik or fazla:
            hatalar.append((s, f"eksik={eksik} fazla={fazla}: {r['cevap'][:300]}"))
    # --- teminat ---
    bekle("Hizmet alımı, teklifimiz 2 milyon TL, yaklaşık maliyet 2,5 milyon, sınır değerin altında değiliz, kesin teminat ne kadar?",
          ["120.000,00 TL"], ["225.000"])
    bekle("hizmet alimi teklif 2 milyon ym 2,5 milyon sinir degerin ustunde degiliz kesin teminat ne kadar", ["225.000,00 TL"],
          ["120.000"])
    bekle("yapim isi teklif 2 milyon ym 2,5 milyon sinir degerin altinda mi kaliriz bilmiyoruz kesin teminat ne kadar olur",
          ["120.000,00 TL", "225.000,00 TL"])
    bekle("Hizmet alımı, teklifimiz yaklaşık maliyetin altında, 2 milyon TL, sınır değerin altındayız, kesin teminat?",
          ["aklaşık maliyet"], ["180.000"])
    bekle("Yapım işi, teklifim 1 milyar 200 milyon TL, yaklaşık maliyet 1,5 milyar, sınır değerin altındayız, kesin teminat?",
          ["135.000.000,00 TL"], ["18.000.000"])
    bekle("yaklaşık maliyet 1 milyar 200 milyon, teklifim 1 milyar, yapım işi, sınır değerin altındayız kesin teminat ne kadar",
          ["108.000.000,00 TL"], ["90.000.000"])
    bekle("muhammen bedel 5 milyon, teklifimiz 3,8 milyon gecici teminat ne kadar", ["114.000,00 TL"], ["150.000"])
    bekle("kesif bedeli 5 milyon, teklif 3,8 milyon, sinir degerin ustundeyiz, yapim isi kesin teminat", ["228.000,00 TL"],
          ["300.000"])
    bekle("gecen ihalede 1,5 milyon teklif vermistik simdi teklifimiz 3 milyon gecici teminat ne kadar", yok=["45.000"])
    bekle("geçici teminat %3 mü %6 mı, teklifim 1.250.000,50 TL", ["37.500,02 TL"])   # "en az": kuruş yukarı
    bekle("Hizmet alımı teklifim 2.5 milyon geçici teminat ne kadar", ["75.000,00 TL"])
    bekle("teklifimiz 2 buçuk milyon gecici teminat ne kadar", ["75.000,00 TL"])
    bekle("teklifimiz 3200000 gecici teminat ne kadar", ["96.000,00 TL"])
    bekle("teklifim 2 500 000 TL geçici teminat ne kadar", ["75.000,00 TL"])
    bekle("teklifimiz 1 milyon, ihale 25.11.2026 da yapildi kazandik, mal alimi kesin teminat ne kadar", ["60.000,00 TL"])
    bekle("ilan 20.11.2026, ihale 15.12.2026, teklif gecerlilik 90 gun, gecici teminat mektubu suresi ne olmali", ["14.04.2027"])
    bekle("sözleşme imzalamadan önce kesin teminat ne kadar yatırmalıyım, 1 milyon mal alımı", ["60.000,00 TL"])
    bekle("teminat mektubu ne zamana kadar geçerli olmalı, ihale 15.12.2026, teklif geçerlilik 90 gün", ["14.04.2027"])
    bekle("Kesin teminatı kaç gün içinde vermeliyim? Sözleşmeye davet 03.12.2026'da tebliğ edildi", ["13.12.2026"])
    bekle("Yapım işinde fiyat farkı nasıl hesaplanır?", gecmis=["Kesin teminat ne kadar, teklifim 2 milyon?"], kural=False)
    bekle("Doğrudan teminde 2 milyon TL limit aşılır mı?", ["1.021.827"], ["60.000"],
          gecmis=["Hizmet alımında geçici teminat ne kadar?"])
    bekle("ym 2,4 milyon", ["216.000,00 TL"], gecmis=["altındayız", "hizmet alımı kesin teminat ne kadar, teklif 2 milyon"])
    bekle("hizmet alımı teklifimiz 1 milyon sınır değerin altındayız ama sınır değer 900 bin, yaklaşık maliyet 1,2 milyon kesin teminat",
          ["çelişiyor"], ["108.000"])
    bekle("bildirim 03.12.2026, sikayet son gun ne zaman ve kesin teminat ne kadar olur teklif 1 milyon mal",
          ["14.12.2026", "60.000,00 TL"])
    bekle("gecici ve kesin teminat ne kadar, teklif 1 milyon mal alimi", ["30.000,00 TL", "60.000,00 TL"])
    # --- süreler ---
    bekle("Sözleşmeye davet yazısı 03.12.2026'da tebliğ edildi, yabancı değiliz, son gün?", ["13.12.2026"], ["25.12.2026"])
    bekle("Kesinleşen ihale kararı 04.12.2026'da bildirildi, ihale tarihi 25.11.2026 idi, idari şartnamede olmayan bir kriterle "
          "elendik, şikayet için son gün?", ["14.12.2026"], ["19.11.2026"])
    bekle("21.b ihalesinde karar 04.12.2026'da bildirildi şikayet son gün", ["09.12.2026"], ["14.12.2026"])
    bekle("21-b pazarlik ihalesi, sonuc 01.12.2026 bildirildi sikayet son gun", ["07.12.2026"], ["11.12.2026"])
    bekle("21'inci maddenin (b) bendine gore pazarlik, sonuc 01.12.2026 bildirildi sikayet son gun", ["07.12.2026"])
    bekle("pazarlik usulu ihalede sonuc 01.12.2026 bildirildi sikayet son gun ne zaman", ["**07.12.2026"])   # güvenli taraf
    bekle("dokuman 01.12.2026 indirildi ihale 10.12.2026 sartnameye sikayet son gun", ["**04.12.2026"])
    bekle("ihale 10.12.2026 dokumani 01.12.2026 indirdik sikayet son gun", ["**04.12.2026"])
    bekle("idarenin sikayet karari 18.12.2026 tarihli, bize 21.12.2026 da teblig edildi itirazen sikayet son gun", ["31.12.2026"])
    bekle("karar 18.12.2026 da alindi 21.12.2026 da bildirildi kuruma itirazen sikayet son gun ne", ["31.12.2026"])
    bekle("teklifimiz kabul edilmedi, sonuc 03.12.2026 bildirildi, sikayet son gun ne zaman", ["14.12.2026"])
    bekle("yeterlik belgemiz eksik denip elendik 03.12.2026 bildirildi sikayet son gun", ["14.12.2026"])
    bekle("gecici teminat mektubumuz uygun bulunmadi, bildirim tarihi 03.12.2026 sikayet son gun ne", ["14.12.2026"])
    bekle("ihale 28.12.2026, idareye aciklama talebi icin son gun ne zaman", ["08.12.2026"])
    bekle("11.12.2026 da idareye sikayet ettik idare karar vermedi kuruma ne zamana kadar basvurabiliriz", ["31.12.2026"])
    bekle("idare ihaleyi kendiliginden iptal etti karar 03.12.2026 bildirildi kuruma basvuru son gun", ["14.12.2026", "idareye"],
          ["08.12.2026"])
    bekle("sonuç 03.12.2026'da elden tebliğ edildi, itirazen şikayet için son gün ne zaman", ["14.12.2026", "önce idareye"])
    bekle("08.12.2026'da idareye şikayet etmiştik. İdare karar vermedi, itirazen şikayet için son gün?", ["28.12.2026"],
          ["bildirimini (08.12.2026"])
    for s in ["Sınır değerin altında kalan teklif için açıklama istenir, kaç gün süre verilir?",
              "Aşırı düşük teklif açıklama istendi, son gün ne? Yazı tarihi 05.12.2026",
              "İdare şikayete kaç günde karar verir?", "Kurum itirazen şikayeti kaç günde sonuçlandırır?"]:
        bekle(s, kural=False)
    bekle("Karar 31.12.9999'da bildirildi, şikayet son gün?", yok=["9999"])          # çökmez, saçma tarih kullanılmaz
    bekle("Sözleşme 15.01.2027'de imzalanacak, fiyat farkı ne zaman ödenir?", gecmis=["Şikayet için son gün ne?"], kural=False)
    bekle("İş deneyim belgem 05.03.2015 tarihli", yok=["16.03.2015"], gecmis=["Şikayet için son gün ne?"], kural=False)
    bekle("4 Aralık 2026'da karar bildirildi şikayet son gün", ["14.12.2026"])
    bekle("karar 4.12.26 bildirildi sikayet son gun", ["14.12.2026"])
    bekle("karar dün bildirildi şikayet son gün", ["09.12.2026"])
    bekle("ihaleye 3 gün kala şartnameye şikayet edebilir miyiz ihale 09.12.2026 çarşamba", ["03.12.2026"])
    if _ajan.belge_gerekli_mi("ihaleye 3 gün kala şartnameye şikayet edebilir miyiz ihale 09.12.2026 çarşamba", None):
        hatalar.append(("belge_gerekli_mi", "süre sorusu şartname istedi"))
    bekle("sonuc 02.11.2026 da bildirildi hala sikayet edebilir miyiz", ["12.11.2026", "geçmiş"])
    bekle("doküman 20.11.2026'da indirildi, şartnameye şikayet son gün", ["30.11.2026", "bugün"])
    bekle("21-c ihalesi sozlesme en erken ne zaman imzalanabilir sonuc 01.12.2026 bildirildi", ["06.12.2026"])
    # ajan betiklerinin ikinci koşusunda kalanlar (etiket tutardan SONRA yazılınca; aşırı düşük şikayeti; zeyilname)
    bekle("5 milyon ym, 3,8 milyon teklif, sinir degerin altindayiz yapim kesin teminat ne kadar", ["450.000,00 TL"],
          ["342.000"])
    bekle("2 milyon teklif, 2,5 milyon ym, hizmet alimi, sinir degerin ustundeyiz kesin teminat", ["120.000,00 TL"])
    bekle("750 bin teklif verdik hizmet alimi kesin teminat ne kadar, sinir degerin altindayiz, ym 900 bin", ["81.000,00 TL"])
    bekle("is deneyim belgemiz 2 milyon, teklifimiz 3 milyon gecici teminat ne kadar", yok=["60.000"])   # yakın tutar: sorar
    bekle("1,2 milyar TL lik yapım işi kesin teminat ne kadar sınır değerin üstündeyiz teklifimiz bu", ["72.000.000,00 TL"])
    bekle("750.000 TL'lik mal alımı ihalesine teklif verdik kesin teminat ne kadar", ["45.000,00 TL"])
    bekle("teklifimiz 1.200.000 TL, gecici teminati 30.000 TL verdik yeterli mi", ["36.000,00 TL"])
    bekle("sikayet ettik 01.12.2026 idare 08.12.2026 da reddetti bize 09.12.2026 da bildirdi itirazen sikayet son gun ne zaman",
          ["21.12.2026"], ["18.12.2026"])
    bekle("asiri dusuk aciklamamiz uygun bulunmadi 03.12.2026 teblig sikayet suresi ne zaman biter", ["14.12.2026"])
    bekle("zeyilname 02.12.2026 da bildirildi ihale 14.12.2026 zeyilnameye sikayet son gun", ["**08.12.2026"])
    for s, h in hatalar:
        print("HATA:", s[:90], "->", h[:400])
    assert not hatalar, f"{len(hatalar)} hata"
    print("ajan: hepsi geçti")


# ---------- Eşik test ajanı bulguları (2026-12-01) ----------
if kos("esik_ajan"):
    from datetime import date as _d
    import mevzuat
    import esik
    import mevzuat_db
    import ajan as _ajan
    B = _d(2026, 11, 30)
    mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "", "sonuc": None, "dayanaklar": [], "eksik_bilgi": None}
    hatalar = []

    def bekle(s, var=(), yok=(), gecmis=(), kural=True):
        try:
            r = mevzuat.mevzuat_cevapla(s, bugun=B, kullanici_metni=s, kullanici_metinleri=[s, *gecmis])
        except Exception as e:
            hatalar.append((s, f"ÇÖKTÜ: {e!r}"))
            return
        if bool(r.get("kural")) != kural:
            hatalar.append((s, f"kural={r.get('kural')} beklenen {kural}: {r['cevap'][:160]}"))
            return
        eksik = [v for v in var if v not in r["cevap"]]
        fazla = [y for y in yok if y in r["cevap"]]
        if eksik or fazla:
            hatalar.append((s, f"eksik={eksik} fazla={fazla}: {r['cevap'][:300]}"))
    for s in ["buyuksehir sinirlari disinda bir ilce belediyesiyiz 500 bin dogrudan temin yapabilir miyiz",
              "büyükşehir olmayan bir ilde 600 bin TL doğrudan temin olur mu",
              "bizde büyükşehir yok, 600 bin tl dogrudan temin limiti icinde mi"]:
        bekle(s, ["340.391", "aşıyor"], ["içinde kalıyor"])
    bekle("genel bütçeli değiliz, KİT'iz, mal alımı ym 20 milyon eşik değer üstü mü", ["31.223.628", "eşik değerin altında"],
          ["18.734.124"])
    bekle("katma bütçeli değil, hizmet ym 20 milyon eşik değer", ["İhaleyi yapan idare hangisi"])
    bekle("mezun olalı 3,5 yıl, mühendis deneyim yok, kaç lira sayılır", ["tam yıl"], ["18.906.405"])
    bekle("10 yıllık şirketimde çalışıyorum, 2 yıl önce mezun oldum, mühendisim deneyimim yok", ["7.562.562"], ["37.812.810"])
    bekle("30 yıllık mezun makine mühendisiyim, iş deneyim belgem var, 62/h ile kaç tl sayılır", ["uygulanmaz"], ["56.719.215"])
    bekle("mezun olalı 12 sene, mühendisim, 2 yıl önce iş deneyim belgesi aldım", ["uygulanmaz"], ["45.375.372"])
    bekle("itiraz başvurusu için kika ne kadar yatırıyoruz, ym 20 milyon", ["129.385"], ["10.000,00"])
    for s in ["itirazen şikayet bedeli iade edilir mi", "kik payı iade edilir mi sözleşme feshedildi",
              "idareye şikayet başvurusu bedeli var mı", "doğrudan temin ile alım kaç günde yapılır, ne kadar sürer",
              "pazarlık usulünde teklif süresi ne kadar", "eşik değer üstü ihalede ilan süresi kaç gün",
              "temsil ağırlama konaklama alımı doğrudan temin ile yapılabilir mi",
              "1,5 milyon tl hastaya özel protez alımı doğrudan temin 22/f ile olur mu",
              "dogrudan temin sinirini asmamak icin 3 faturaya bolsek 900 bin olur mu"]:
        bekle(s, kural=False)
    bekle("ilan suresi kac gun ihale 2 milyon", gecmis=["dogrudan temin limiti?"], kural=False)
    bekle("2027 yılında doğrudan temin limiti ne olacak", ["değişecek"])
    for s in ["bu ihalede itirazen şikayet bedeli ne kadar, ym 12 milyon", "bu ihale eşik değer üstü mü ym 20 milyon belediye",
              "bu işte doğrudan temin limiti aşılıyor mu 400 bin", "bu ihalenin kik payı ne kadar, sözleşme 9 milyon"]:
        if _ajan.belge_gerekli_mi(s, None):
            hatalar.append((s, "şartname istedi"))
    bekle("itirazen şikayet ücreti ne kadar ym 5 milyon", ["64.652"])
    bekle("dt limiti kac tl", ["1.021.827"])
    bekle("esik degr ustu mu ym 40 milyon belediye", ["31.223.628", "üstünde"])
    bekle("eşik üstü ihale mi, yaklaşık maliyet 35 milyon, belediye hizmet", ["üstünde"])
    bekle("peki 50 milyon olursa", ["194.085"], gecmis=["ym 25 milyon", "itirazen sikayet bedeli ne kadar?"])
    bekle("2011 yılında mezun oldum inşaat mühendisiyim deneyimim yok", ["52.937.934", "56.719.215"])
    bekle("hizmet alımı ihalesine girebilir miyim, mezun olalı 5 yıl, mühendisim deneyimim yok", ["yapım"])
    bekle("500 bin TL'lik alım doğrudan temin olur mu", ["bu sınırı aşıyor"])
    # --- kod inceleme ajanı (ikinci tur) ---
    bekle("Belediyenin 40 milyon TL'lik ihalesi eşik değer üstü mü?", ["686.924.429"])
    bekle("15.01.2026 tarihli ihalede yaklaşık maliyet 16 milyon, mal alımı, bakanlık, eşik değer üstü mü?", ["önceki dönem"],
          ["eşik değerin altında"])
    bekle("İKN 2026 / 1234567 ihalesi doğrudan temin 300 bin TL aşıyor mu?", ["300.000"], ["1.234.567"])
    bekle("Firma vergi no 1234567890, doğrudan temin ile 300 bin TL alım yapılabilir mi", ["300.000"], ["1.234.567.890"])
    bekle("Şartnameye şikayet edeceğiz, doküman indirme tarihi 20.11.2026 ihale tarihi 10.12.2026, son gün ne?",
          ["**30.11.2026"])
    bekle("Kararın tebliğ tarihi 20.11.2026 ihale tarihi 05.12.2026 şikayet için son gün", ["30.11.2026"])
    bekle("Dün değil 25.11.2026'da bildirim geldi, şikayet son gün?", ["07.12.2026"], ["09.12.2026"])
    bekle("İhale 15 ocak'ta, açıklama talebi için son gün ne?", ["26.12.2026"], ["2025"])
    bekle("4 milyon TL'lik ihaleye 3,5 milyon TL verdik geçici teminat ne kadar", yok=["120.000"])
    bekle("Teklif ve yaklaşık maliyet 3 milyon ve 4 milyon, hizmet alımı, sınır değerin üstündeyiz, kesin teminat ne kadar",
          yok=["240.000", "180.000"])
    for s in ["İş ortaklığı şikayet edebilir mi?", "Teklif vermeyen firma ihaleye şikayet edebilir mi?",
              "Eşik değerin üstündeki ihalelerde yabancı istekliler katılabilir mi?",
              "21/f pazarlık ihalesinde geçici teminat alınır mı?", "Doğrudan temin ile yazılım lisansı alınabilir mi?",
              "Geçici kabul yapıldı, hizmet alımı, teklifimiz 2 milyon, kesin teminat ne kadar kalır?",
              "Kesin teminat mektubunun süresi ne zamana kadar olmalı?"]:
        bekle(s, kural=False)
    bekle("Mezun olalı 7,5 yıl, inşaat mühendisiyim, iş deneyimim yok", ["tam yıl"], ["18.906.405"])
    bekle("Bakanlığa bağlı hastane döner sermayesinden 25 milyon mal alımı eşik değer üstü mü", ["İhaleyi yapan idare hangisi"])
    bekle("belediye değiliz bakanlığa bağlı genel müdürlük, hizmet ym 25 milyon esik deger ustu mu", ["18.734.124", "üstünde"],
          ["31.223.628"])
    bekle("8 yıl", ["30.250.248"], gecmis=["Mühendisim, mezunum, deneyimim yok, kaç TL iş deneyimi sayılır?"])
    bekle("Teklifimiz 3,5 milyon idi, sonra 3,4 milyona indirdik, geçici teminat ne kadar", yok=["105.000,00 TL"])
    m3, ek = esik.tebliğ_metinleri(mevzuat_db.baglan())                 # satır yer değiştirirse okuma reddedilir
    takas = m3.replace("3.406.508", "#1").replace("6.813.294", "3.406.508").replace("#1", "6.813.294") \
              .replace("2.668.214", "#2").replace("5.336.645", "2.668.214").replace("#2", "5.336.645")
    if "_hata" not in esik.oku(takas, ek):
        hatalar.append(("oku", "21/f ile 53/j-1 yer değiştirdi ama kabul edildi"))
    for s, h in hatalar:
        print("HATA:", s[:90], "->", h[:300])
    assert not hatalar, f"{len(hatalar)} hata"
    print("esik_ajan: hepsi geçti")


# ---------- Sınır değer (kural motoru konu 5) ----------
if kos("sinir"):
    import pathlib                                                  # docx dosya yolları
    import mevzuat_indir                                            # metin çıkarıcı
    # formül metni: Genel Tebliğ'deki OMML formülleri ve formül resmi düz metne girmeli
    gt = pathlib.Path("belgeler/mevzuat/acik/1571/kamu_ihale_genel_tebligiguncel_-_yururluk_tarihi_15-11-2026.docx").read_bytes()
    eski = mevzuat_indir._metin(gt, ".docx")                        # varsayılan: değişmemeli
    yeni = mevzuat_indir._metin(gt, ".docx", formul=True)           # formüller doğrusal metin
    assert "SD (Sınır değer) = \n" in eski or "SD (Sınır değer) = " in eski   # bugünkü davranış (formül boş)
    assert "(K×Tort2)/(C×N)" in yeni.replace(" ", ""), "SD formülü metinde yok"
    assert "(3,2C-C^2-0,6)/(C+1)" in yeni.replace(" ", "").replace("−", "-")
    assert "[formül görseli sha256:" in yeni                        # 79.1.2 resmi
    assert "(K×Tort2)" not in eski.replace(" ", "")                 # eski çıktıda formül yoktu (test gerçekten fark ölçüyor)
    # varsayılan çıktı ESKİ KODUN yazdığı metin/*.txt gövdesiyle bayt bayt aynı (metinleri_yenile'nin kaynak bulma yolu)
    karsilastirilan = []                                            # karşılaştırılan .txt adları
    for ad in ["1571__0.txt", "1571__1.txt", "948__0.txt", "942__0.txt", "870__d1.txt"]:   # Genel Tebliğ + ekleri, Eşik tebliği, Hizmet Yön., .doc'tan çevrilmiş ek
        txt = mevzuat_indir.METIN / ad                              # eski kodun ürettiği metin
        if not txt.exists():
            continue
        ust, ayirici, govde = txt.read_text(encoding="utf-8").partition("=" * 60 + "\n")   # başlık / gövde
        dosya = next((x[7:].strip() for x in ust.splitlines() if x.startswith("DOSYA: ")), "")   # kaynak dosya adı
        kaynak = mevzuat_indir.ACIK / ad.split("__")[0] / pathlib.Path(dosya).with_suffix(".docx").name   # diskteki Word
        if not ayirici or not kaynak.exists():
            continue
        baslik = next((x[8:].strip() for x in ust.splitlines() if x.startswith("BAŞLIK: ")), "")   # belge başlığı (formül kararı)
        beklenen = mevzuat_indir._metin(kaynak.read_bytes(), ".docx", formul=baslik in mevzuat_indir.FORMUL_BASLIK)   # Genel Tebliğ formüllü, diğerleri varsayılan
        assert beklenen == govde, f"metin dosyası güncel çıktıdan farklı: {ad}"   # .txt kaynak koddan üretilmiş olmalı
        karsilastirilan.append(ad)
    assert "1571__0.txt" in karsilastirilan and len(karsilastirilan) >= 3, karsilastirilan   # boş küme geçmesin
    g0 = (mevzuat_indir.METIN / "1571__0.txt").read_text(encoding="utf-8").partition("=" * 60 + "\n")[2]   # yenilenmiş Genel Tebliğ gövdesi
    assert g0.strip() and "(K×Tort2)/(C×N)" in g0.replace(" ", ""), "1571__0.txt formül metnini içermiyor"   # formüller dosyada
    # kapsayıcı içindeki resim / formül (bağlantı, AlternateContent, izlenen ekleme) bir kez görülmeli
    import base64, copy, hashlib, io                                # sentetik belge için
    from docx import Document                                       # sentetik belge
    from docx.oxml import OxmlElement                               # w: ögeleri
    from lxml import etree                                          # mc: / m: ögeleri
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")   # 1x1 PNG
    iz = f"[formül görseli sha256:{hashlib.sha256(png).hexdigest()[:12]}]"   # beklenen parmak izi
    MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"   # AlternateContent ad alanı
    MM = "http://schemas.openxmlformats.org/officeDocument/2006/math"    # formül ad alanı
    d = Document()
    p1 = d.add_paragraph("bağlantı: ")                              # resim w:hyperlink içinde
    r1 = p1.add_run(); r1.add_picture(io.BytesIO(png))
    hl = OxmlElement("w:hyperlink"); p1._p.append(hl); hl.append(r1._r)   # run'ı bağlantıya taşı
    p2 = d.add_paragraph("seçenekli: ")                             # resim mc:AlternateContent içinde (Choice + Fallback)
    r2 = p2.add_run(); r2.add_picture(io.BytesIO(png))
    cizim = r2._r.find(mevzuat_indir._W + "drawing")                # eklenen w:drawing
    ac = etree.Element(f"{{{MC}}}AlternateContent")
    secim = etree.SubElement(ac, f"{{{MC}}}Choice", Requires="wps"); geri = etree.SubElement(ac, f"{{{MC}}}Fallback")
    r2._r.replace(cizim, ac); secim.append(cizim); geri.append(copy.deepcopy(cizim))   # aynı resim iki dalda
    p3 = d.add_paragraph("ekleme: ")                                # formül w:ins içinde
    ins = OxmlElement("w:ins"); p3._p.append(ins)
    om = etree.SubElement(ins, f"{{{MM}}}oMath"); etree.SubElement(etree.SubElement(om, f"{{{MM}}}r"), f"{{{MM}}}t").text = "XQZ"
    tampon = io.BytesIO(); d.save(tampon)
    sen = mevzuat_indir._metin(tampon.getvalue(), ".docx", formul=True)
    assert sen.count(iz) == 2, sen                                  # bağlantıdaki 1 + AlternateContent'teki 1 (Fallback sayılmaz)
    assert sen.count("XQZ") == 1, sen                               # w:ins içindeki formül bir kez
    # R katsayısı kararı yerel mevzuat belgesi (Görev 2)
    import mevzuat_hazirla as mh                                    # yerel belge tanıtıcı
    d = mh.yerel_belgeler(date(2026, 12, 1))                        # bugün: karar geçerli
    assert len(d) == 1 and d[0]["zincir"] == mh.R_ZINCIR and d[0]["yururluk"] == date(2026, 2, 1)
    assert "Diğer Hizmetler | 0,78" in d[0]["metin"] and "1/2/2026 ve sonrasında" in d[0]["metin"]
    assert mh.yerel_belgeler(date(2026, 1, 15)) == []               # karar henüz geçerli değil
    pr = mh.parcala(d[0]["metin"], d[0]); assert pr and all(x["metin"] for x in pr)   # parçalanır, boş parça yok
    # seçim mantığı: geçici klasörde iki geçerli yıl, gelecek yıl, bozuk bilgi, karar.docx'siz klasör
    import shutil, tempfile, json as _json                          # geçici klasör ve dosya kopyalama
    gercek = pathlib.Path("belgeler/mevzuat/r_katsayisi/2026/karar.docx").read_bytes()   # gerçek karar baytları
    kok = pathlib.Path(tempfile.mkdtemp())                          # sahte R_KLASOR
    eski_klasor = mh.R_KLASOR
    def yil(ad, bas, docx=True, bilgi=None):                        # bir yıl klasörü kurar
        k = kok / ad; k.mkdir()
        (k / "bilgi.json").write_text(bilgi if bilgi is not None else _json.dumps(
            {"ad": f"Karar {ad}", "karar_tarihi": "01.01.2000", "gecerli_bas": bas, "kaynak_url": "http://x"}), encoding="utf-8")
        if docx: (k / "karar.docx").write_bytes(gercek)
    try:
        mh.R_KLASOR = kok
        yil("2025", "2025-02-01"); yil("2026", "2026-02-01")        # iki geçerli yıl
        yil("2027", "2027-02-01")                                   # gelecek: yok sayılır
        yil("2024", "2024-02-01", docx=False)                       # karar.docx yok: atlanır
        yil("2023", "2023-02-01", bilgi="{bozuk")                   # bozuk json: atlanır, çökmez
        yil("2022", "2022-02-01", bilgi='{"ad": "x"}')              # gecerli_bas yok: atlanır
        r = mh.yerel_belgeler(date(2026, 12, 1))
        assert len(r) == 1 and r[0]["id"] == "r_katsayisi_2026", r  # en yeni geçerli kazanır
        assert mh.yerel_belgeler(date(2026, 1, 15))[0]["id"] == "r_katsayisi_2025"   # 2026 henüz yok: eski yıl
        assert mh.yerel_belgeler(date(2027, 3, 1))[0]["id"] == "r_katsayisi_2027"    # yeni yıl gelince o
        yil("2026b", "2026-06-01", bilgi="{bozuk")                  # en yeni yıl bozuksa eski geçerli yıl kazanır
        assert mh.yerel_belgeler(date(2026, 12, 1))[0]["id"] == "r_katsayisi_2026"
    finally:
        mh.R_KLASOR = eski_klasor; shutil.rmtree(kok, ignore_errors=True)   # geri al ve temizle
    # eski yılı kapatma: gerçek veritabanında, geri alınan işlemde
    import mevzuat_yukle, mevzuat_db                                # yükleyici ve bağlantı
    db = mevzuat_db.baglan()
    db.autocommit = False                                           # işlem: sonda geri alınacak
    try:
        for i, bas in (("zz_r_2026", date(2026, 2, 1)), ("zz_r_2027", date(2027, 2, 1))):
            db.execute("""INSERT INTO mevzuat_belge (id, baslik, ad, tur, is_turu, yururluk_bas, guncel, kaynak_url, dosya)
                          VALUES (%s, 'zz_test_zincir', 'x', 'karar', 'hizmet', %s, TRUE, 'u', 'd')""", (i, bas))
        mevzuat_yukle.eski_surumleri_kapat(db, {"id": "zz_r_2027", "zincir": "zz_test_zincir", "yururluk": date(2027, 2, 1)})
        satirlar = dict((r[0], r[1:]) for r in db.execute(
            "SELECT id, guncel, yururluk_son FROM mevzuat_belge WHERE baslik = 'zz_test_zincir'").fetchall())
        assert satirlar["zz_r_2026"] == (False, date(2027, 1, 31)), satirlar   # eski yıl kapandı
        assert satirlar["zz_r_2027"] == (True, None), satirlar      # yeni yıl güncel
    finally:
        db.rollback(); db.close()                                   # test satırları DB'de kalmaz
    assert not mevzuat_db.baglan().execute("SELECT 1 FROM mevzuat_belge WHERE baslik = 'zz_test_zincir'").fetchall()
    # ---- Task 4: saf hesap (sinir.py) ----
    import random                                                   # özellik testi
    import sinir                                                    # test edilen modül
    from decimal import Decimal as D                                # kesin ondalık
    T = [D(x) for x in "38700 44000 48000 49500 55000 62000 68200 69000 72200 82000 112800 123300".split()]
    s = sinir.yapim_sd(D(100000), T, D("1.20"))                     # Tebliğ 45.2 örneği
    assert (s["tort1"], s["sigma"], s["tort2"], s["c"], s["k"], s["sd"]) == \
           (D("66270.00"), D("20317.05"), D("63237.50"), D("0.632"), D("0.627"), D("52281.00")), s
    assert s["durum"] == "normal", s                                # olağan hesap
    assert s["aralik_disi"] == [D(38700), D(123300)] and s["sapma_disi"] == [D(44000), D(112800)], s
    assert [t for t in T if sinir.konum(t, s) == "alti"] == [D(38700), D(44000), D(48000), D(49500)]
    assert [t for t in T if sinir.konum(t, s) == "ustu"] == T[4:]   # geri kalanların hepsi üstünde
    assert abs(s["sd_tam"] - s["sd"]) < D(100), s                   # ara yuvarlamasız hesap yakın
    assert sinir.yapim_sd(D(100000), [D(70000)], D(1))["durum"] == "tek"
    tek = sinir.yapim_sd(D(100000), [D(70000)], D(1))               # tek teklif: Tort2 = o teklif
    assert tek["tort2"] == D("70000.00") and tek["c"] == D("0.700"), tek
    bos = sinir.yapim_sd(D(100000), [D(30000), D(130000)], D(1))    # aralıkta teklif yok
    assert bos["sd"] == D("40000.00") and bos["sd_tam"] == D("40000.00") and bos["durum"] == "aralik_bos", bos
    assert sinir.yapim_sd(D(100000), [], D(1))["durum"] == "aralik_bos"   # boş liste
    sinirda = sinir.yapim_sd(D(100000), [D(40000), D(120000)], D(1))   # %40 ve %120 tam sınır: dahil
    assert sinirda["aralik_disi"] == [] and sinirda["durum"] == "normal", sinirda
    taban = sinir.yapim_sd(D(100000), [D(40000), D(41000), D(42000)], D("1.20"))   # hesap %40 altına düşer
    assert taban["durum"] == "taban" and taban["sd"] == D("40000.00"), taban
    assert sinir.konum(D(40000), taban) == "esit"                   # sınır değere eşit: altında sayılmaz
    ayni = sinir.yapim_sd(D(100000), [D(80000)] * 3, D(1))          # aynı tutarlı teklifler: σ = 0
    assert ayni["sigma"] == D("0.00") and ayni["tort2"] == D("80000.00"), ayni
    for kotu in ((D(0), [D(1)], D(1)), (D(100), [D(50)], D(0)), (D(-5), [], D(1))):
        try:
            sinir.yapim_sd(*kotu); assert False, kotu               # geçersiz girdi hata vermeli
        except ValueError:
            pass
    h = sinir.hizmet_sd(D(1000000), [D(x) for x in (700000, 800000, 900000, 550000, 1050000)], D("0.78"))
    assert h["sd"] == D("663000.00") and h["disarida"] == [D(550000), D(1050000)], h
    assert h["sayilan"] == [D(700000), D(800000), D(900000)] and h["ortalama"] == D(850000), h
    assert sinir.hizmet_sd(D(1000000), [D(600000), D(1000000)], D("0.78"))["sayilan"] == [D(600000), D(1000000)]   # sınırlar dahil
    hb = sinir.hizmet_sd(D(1000000), [D(500000)], D("0.78"))         # sayılan yok: SD = YM × R
    assert hb["sd"] == D("780000.00") and hb["durum"] == "sayilan_yok", hb
    hy = sinir.hizmet_sd(D("1000000.01"), [D("700000.03")], D("0.77"))   # kuruşa yarım yukarı
    assert hy["sd"] == D("654500.02"), hy                           # (1000000,01+700000,03)/2×0,77 = 654500,0154
    try:
        sinir.hizmet_sd(D(1000000), [], D(0)); assert False         # R sıfır olamaz
    except ValueError:
        pass
    # konum: 1 kuruştan yakın ya da iki hesap farklı taraftaysa "sinirda"
    assert sinir.konum(D("52281.00"), s) in ("esit", "sinirda") and sinir.konum(D("52280.995"), s) == "sinirda"
    assert sinir.konum(D("52280.99"), {"sd": D("52281.00"), "sd_tam": D("52281.00")}) == "alti"
    assert sinir.konum(D("52281.01"), {"sd": D("52281.00"), "sd_tam": D("52281.00")}) == "ustu"
    assert sinir.konum(D("52281.00"), {"sd": D("52281.00"), "sd_tam": D("52281.00")}) == "esit"
    assert sinir.konum(D("52281.00"), {"sd": D("52281.50"), "sd_tam": D("52280.50")}) == "sinirda"   # iki hesap ayrı taraf
    # teklifsiz sınırlar
    th = sinir.sinirlar_teklifsiz("hizmet", D(1000000), r=D("0.78"))
    assert th == {"alt": D("468000.00"), "ust": D("780000.00")}, th
    ty = sinir.sinirlar_teklifsiz("yapim", D(100000), n=D(1))
    assert ty == {"alt": D("40000.00"), "ust": D("85500.00")}, ty
    # düzeltme turu 1: sd_tam kesin (yuvarlanmamış); "esit" sadece gerçekten eşitse
    ft = sinir.yapim_sd(D("100.01"), [D("30")], D(1))                # taban: YM×0,40 = 40,004
    assert ft["sd"] == D("40.00") and ft["sd_tam"] == D("40.004"), ft
    assert sinir.konum(D("40.00"), ft) not in ("esit", "ustu"), sinir.konum(D("40.00"), ft)   # gerçekte tabanın altında
    ft2 = sinir.yapim_sd(D("100.01"), [D("40.01"), D("40.02"), D("40.03")], D("1.20"))   # hesap tabana düşer
    assert ft2["durum"] == "taban" and sinir.konum(D("40.00"), ft2) not in ("esit", "ustu"), ft2
    assert sinir.konum(D("654500.02"), hy) == "sinirda", hy          # kesin SD 654500,0154: eşit değil
    assert hy["sd_tam"] == D("654500.0154"), hy
    assert taban["tek"] is False and tek["tek"] is True and bos["tek"] is False
    tt = sinir.yapim_sd(D(100000), [D(40000), D(10000)], D("1.20"))  # tek teklif + taban: tek bilgisi korunur
    assert tt["durum"] == "taban" and tt["tek"] is True, tt
    for kotu in (D("Infinity"), D("NaN"), "abc", None):
        for f in (lambda x: sinir.yapim_sd(x, [D(1)], D(1)), lambda x: sinir.hizmet_sd(D(10), [x], D(1)),
                  lambda x: sinir.konum(x, s)):
            try:
                f(kotu); assert False, kotu                         # tek hata türü: ValueError
            except ValueError:
                pass
    # özellik testi: 2000 rastgele küme (kenarlar ağır). Yapımda alt<=sd<=ust+0,01; hizmette alt<sd<=ust.
    random.seed(1)
    en_buyuk = D(0)                                                 # gözlenen en büyük SD / (YM/N)
    for i in range(2000):
        ym = D(random.randint(10000, 900000000)) + D(random.randint(0, 99)) / 100   # kuruşlu YM
        n = random.choice([D("0.90"), D("1.00"), D("1.10"), D("1.20")])
        r = random.choice([D("0.72"), D("0.74"), D("0.77"), D("0.78"), D("0.87")])
        adet = random.randint(0, 15)
        tur = i % 4                                                 # 0 düzgün, 1 %40/%120 kenarı, 2 C≈1,2, 3 karışık
        oranlar = []
        for _ in range(adet):
            if tur == 0:
                o = random.uniform(0.30, 1.30)
            elif tur == 1:
                o = random.choice([0.40, 1.20, 0.60, 1.00]) + random.choice([-1, 0, 1]) * random.choice([0, 1e-7, 1e-5, 1e-3])
            elif tur == 2:
                o = random.uniform(1.19, 1.20)
            else:
                o = random.choice([random.uniform(0.39, 0.41), random.uniform(1.195, 1.2001), random.uniform(0.5, 1.1)])
            oranlar.append(o)
        tk = [(ym * D(repr(o))).quantize(D("0.01")) for o in oranlar]   # kuruşlu teklifler
        y = sinir.yapim_sd(ym, tk, n)
        sy = sinir.sinirlar_teklifsiz("yapim", ym, n=n)
        kesin = (ym * D("0.40"), ym * D("0.855") / n)                # yuvarlanmamış sınırlar (sd_tam için)
        for deger, (alt_s, ust_s) in ((y["sd"], (sy["alt"], sy["ust"])), (y["sd_tam"], kesin)):
            assert deger >= alt_s, (ym, tk, n, y)                   # alt sınır kesin
            assert deger <= ust_s + D("0.01"), (ym, tk, n, y, sy)   # üst sınır kesin
        en_buyuk = max(en_buyuk, y["sd"] / (ym / n))
        hz = sinir.hizmet_sd(ym, tk, r)
        sh = sinir.sinirlar_teklifsiz("hizmet", ym, r=r)
        assert sh["alt"] < hz["sd"] <= sh["ust"], (ym, tk, r, hz, sh)
        assert ym * D("0.60") * r < hz["sd_tam"] <= ym * r, (ym, tk, r, hz)   # kesin değer kesin sınırlarda
    print("sinir: rastgele en büyük SD/(YM/N) =", en_buyuk.quantize(D("0.000001")))
    # ---- Task 5: R okuma, kanıtlı kural satırları, girdi tespiti ----
    import kurallar, rag                                            # kural tablosu, sade, _duz
    db = mevzuat_db.baglan()
    B = date(2026, 12, 1)                                           # sabit "bugün"
    r = sinir.r_degerleri(db, B, yenile=True)                       # R kararından okuma
    assert r["Diğer Hizmetler"] == D("0.78") and r["Bilgisayar Sistemlerine Yönelik Hizmetler"] == D("0.87"), r
    assert r["_bas"] == date(2026, 2, 1) and r["_son"] == date(2027, 1, 31), r
    assert [r[g] for g in sinir.GRUPLAR] == [D(x) for x in "0.77 0.87 0.77 0.72 0.74 0.78 0.78".split()], r
    assert "_hata" in sinir.r_degerleri(db, date(2027, 2, 15), yenile=True)   # yeni dönem kararı yüklenmedi
    assert "_hata" in sinir.r_degerleri(db, date(2026, 1, 15))     # karar henüz yürürlükte değil
    assert "_hata" in sinir.r_oku("Diğer Hizmetler | 0,78")              # eksik tablo reddedilir
    karar = "\n".join(x[0] for x in db.execute("""SELECT p.metin FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
        WHERE b.baslik = %s AND b.guncel ORDER BY p.sira""", (mh.R_ZINCIR,)).fetchall())   # gerçek karar metni
    assert "_hata" not in sinir.r_oku(karar)
    assert "_hata" in sinir.r_oku(karar.replace("Diğer Hizmetler | 0,78", "Diğer Hizmetler | 1,78"))   # 0,5 < R < 1
    assert "_hata" in sinir.r_oku(karar.replace("Sigorta Hizmetleri | 0,74\n", ""))   # satır eksik
    assert "_hata" in sinir.r_oku(karar.replace("Araç Kiralama Hizmetleri", "Araç Kiralama"))   # grup adı değişti
    yer = karar.replace("Mühendislik Hizmetleri | 0,72\nSigorta Hizmetleri | 0,74", "Sigorta Hizmetleri | 0,74\nMühendislik Hizmetleri | 0,72")
    assert yer != karar and "_hata" in sinir.r_oku(yer)             # sıra değişti
    assert "_hata" in sinir.r_oku(karar.replace("1/2/2026 ve sonrasında", "ve sonrasında"))   # başlangıç cümlesi yok
    assert "_hata" in sinir.r_oku(karar.replace("1/2/2026 ve sonrasında", "1/7/2026 ve sonrasında"))   # 1 Şubat değil
    assert "_hata" in sinir.r_oku(karar.replace("(2026 YILI)", "(2025 YILI)"))   # yıl başlığı tarihle çelişiyor
    assert "_hata" in sinir.r_oku(karar + "\nDiğer Hizmetler | 0,80")   # aynı grup iki kez
    # kural satırları: hepsi etkin, ham formül tek işlemle bozulunca kapanır
    sd_kurallar = [k for k in kurallar.KURALLAR if k["konu"] == "sinir"]
    beklenen_id = {"sd_yapim_aralik", "sd_yapim_ort", "sd_yapim_k", "sd_yapim_formul", "sd_yapim_n", "sd_yapim_tek",
                   "sd_hizmet_personel", "sd_hizmet_formul", "sd_r", "sd_sonuc_hizmet", "sd_sonuc_yapim",
                   "sd_esik_yari_hizmet", "sd_esik_yari_yapim", "sd_liste", "sd_mal_yok"}
    assert beklenen_id <= {k["id"] for k in sd_kurallar}, {k["id"] for k in sd_kurallar}
    etkin = kurallar.etkin_kurallar(db, yenile=True)
    assert all(etkin[k["id"]] for k in sd_kurallar), [k["id"] for k in sd_kurallar if not etkin[k["id"]]]
    bozuk = {**kurallar.KURAL["sd_yapim_formul"], "kanit": "(K×Tort2)/(C×N×2)"}; assert not kurallar.kural_durumu(bozuk, db)
    assert kurallar.KURAL["sd_yapim_formul"]["ham"] == "(K×Tort2)/(C×N)"
    bozuk = {**kurallar.KURAL["sd_yapim_formul"], "ham": "(K×Tort2)/(C+N)"}   # tek işlem değişti: _duz aynı, ham farklı
    assert rag._duz(bozuk["ham"]) == rag._duz(kurallar.KURAL["sd_yapim_formul"]["ham"])   # kanıt kontrolü tek başına yakalamazdı
    assert not kurallar.kural_durumu(bozuk, db)
    for kid, eski, yeni in [("sd_yapim_k", "K=(3,2 C-C^2-0,6)/(C+1)", "K=(3,2 C-C^2+0,6)/(C+1)"),
                            ("sd_yapim_k", "C < 0,60 → K=C", "C < 0,50 → K=C"),
                            ("sd_yapim_n", "(1,20)", "(1,25)"),
                            ("sd_hizmet_formul", "bc06300b9e6d", "bc06300b9e6e"),
                            ("sd_yapim_ort", "(n-1)", "(n)")]:
        k = kurallar.KURAL[kid]
        hamlar = k["ham"] if isinstance(k["ham"], tuple) else (k["ham"],)
        assert any(eski in h for h in hamlar), (kid, eski)
        yeni_ham = tuple(h.replace(eski, yeni) for h in hamlar)
        assert not kurallar.kural_durumu({**k, "ham": yeni_ham if isinstance(k["ham"], tuple) else yeni_ham[0]}, db), kid
    assert kurallar.kural_durumu({**kurallar.KURAL["sd_yapim_formul"], "ham": " (K×Tort2)/(C×N)\n"}, db)   # boşluk farkı önemsiz
    eski_kural = kurallar.KURAL["tem_gecici"]; assert "ham" not in eski_kural and kurallar.kural_durumu(eski_kural, db)
    # sabitler kanıta bağlı: 0,40 / 1,20 / 0,60 / N ifadeleri ilgili satırların kanıtında
    assert "% 120’sinin üzerindeki ve % 40’ının altındaki" in kurallar.KURAL["sd_yapim_aralik"]["kanit"]
    assert "yüzde 60’ından düşük ve yaklaşık maliyetten yüksek olanlar dışındaki" in kurallar.KURAL["sd_hizmet_formul"]["kanit"]
    assert "(1,00)" in kurallar.KURAL["sd_yapim_n"]["kanit"] and "(1,20)" in kurallar.KURAL["sd_yapim_n"]["kanit"]
    assert "0,855" in kurallar.KURAL["sd_yapim_k"]["aciklama"]
    assert sinir.ALT_ORAN == D("0.40") and sinir.UST_ORAN == D("1.20") and sinir.HIZMET_ALT == D("0.60")
    assert all(k["zincir"] == mh.R_ZINCIR for k in sd_kurallar if k["id"] == "sd_r")
    assert "sd_yapim_formul" in kurallar.uzman_sayfasi() and "(K×Tort2)/(C×N)" in kurallar.uzman_sayfasi()
    # girdi tespiti: tür
    st = sinir.sinir_turu
    for s_, b_ in [("sınır değer ne olur ym 5 milyon teklifler 4,1 4,3 milyon", "hesap"),
                   ("teklifimiz aşırı düşük sayılır mı", "hesap"), ("sinir degerin altinda miyiz", "hesap"),
                   ("SD ne çıkar ym 1 milyon", "hesap"), ("sınır değerin altında mıyız, kesin teminat ne kadar", "hesap"),
                   ("R katsayısı kaç", "tanim_r"), ("diğer hizmetlerde r katsayisi nedir", "tanim_r"),
                   ("sınır değer tespit katsayısı nedir", "tanim_r"),
                   ("aşırı düşük teklif açıklaması nasıl yazılır", None), ("aşırı düşük açıklamada hangi belgeler istenir", None),
                   ("aşırı düşük sorgulamasında %80 iş kalemleri", None), ("aşırı düşük açıklama süresi kaç gün", None),
                   ("sınır değerin altındayız kesin teminat ne kadar", None), ("kesin teminat ne kadar", None),
                   ("aşırı düşük teklif tutanağı", None), ("aşırı düşük analiz nasıl hazırlanır", None),
                   ("ihale ne zaman", None), ("merhaba", None)]:
        assert st(s_) == b_, (s_, st(s_), b_)
    # personel, R grubu, N
    sd_ = kurallar.sade
    assert sinir.personel_mi(sd_("temizlik ihalesi")) is None and sinir.personel_mi(sd_("güvenlik hizmeti")) is None
    assert sinir.personel_mi(sd_("personel çalıştırılmasına dayalı hizmet")) is True
    assert sinir.personel_mi(sd_("personel çalıştırılmasına dayalı olmayan hizmet")) is False
    assert sinir.personel_mi(sd_("personele dayalı değil")) is False
    assert len(sinir.r_grubu(sd_("yemek ihalesi sınır değer"))) == 2                                   # yemek_belirsiz
    assert sinir.r_grubu(sd_("yemek ihalesi")) == ["Malzemeli Yemek Hizmetleri", "Diğer Hizmetler"]
    assert sinir.r_grubu(sd_("malzemeli yemek hizmeti")) == ["Malzemeli Yemek Hizmetleri"]
    assert sinir.r_grubu(sd_("araç kiralama ihalesi")) == ["Araç Kiralama Hizmetleri"]
    assert sinir.r_grubu(sd_("öğrenci taşıma")) == ["Personel/Öğrenci Taşıma Hizmetleri"]
    assert sinir.r_grubu(sd_("yazılım bakım hizmeti")) == ["Bilgisayar Sistemlerine Yönelik Hizmetler"]
    assert sinir.r_grubu(sd_("temizlik")) == ["Diğer Hizmetler"]
    assert sinir.r_grubu(sd_("araç kiralama ve temizlik")) == ["Araç Kiralama Hizmetleri", "Diğer Hizmetler"]
    assert sinir.r_grubu(sd_("ihale")) == []                       # bilinmiyor: sorulacak
    assert sinir.r_grubu(sd_("sosyal sigorta primleri dahil temizlik")) == ["Diğer Hizmetler"]   # sigorta primi grup değil
    assert sinir.n_bul(sd_("sınır değer katsayısı (N) 1,00")) == D("1.00")
    assert sinir.n_bul(sd_("N 1,2")) == D("1.20") and sinir.n_bul(sd_("n=1.20")) == D("1.20")
    assert sinir.n_bul(sd_("n katsayısı 1")) == D("1.00")
    assert sinir.n_bul(sd_("bina yapım işi")) is None and sinir.n_bul(sd_("n 12 teklif")) is None   # aralık dışı
    assert sinir.n_bul(sd_("N 1,00 mı 1,20 mi")) is None           # iki farklı N: sorulur
    assert sinir.n_tahmin(sd_("okul binası yapımı")) == [D("1.00")]
    assert sinir.n_tahmin(sd_("köprü yapım işi")) == [D("1.20")]
    assert sinir.n_tahmin(sd_("yapım işi")) == [D("1.00"), D("1.20")]
    assert sinir.n_tahmin(sd_("hastane yolu yapımı")) == [D("1.00"), D("1.20")]   # iki ipucu: belirsiz
    assert sinir.n_tahmin(sd_("ihale yoluyla bina yapımı")) == [D("1.00")]   # "yoluyla" yol işi değil
    # girdiler: tutar listesi
    G = sinir.girdiler
    g = G(["ym 5 milyon, teklifler 4,1 milyon; 4.250.000 TL; 4 milyon 300 bin; 3.950.000"], B)   # liste_yazimlari
    assert g["ym"] == D(5000000) and sorted(g["teklifler"]) == [D(3950000), D(4100000), D(4250000), D(4300000)] and not g["_soru"], g
    assert G(["ym 5 milyon teklifler 4,2 milyon 4,2 milyon 4,6 milyon"], B)["_soru"]           # ayni_tutar_iki_kez
    g = G(["5 milyon ym, teklifler 4,2 4,4 5,1 milyon"], B)                                     # ym_sonra_etiket
    assert g["ym"] == D(5000000) and g["teklifler"] == [D(4200000), D(4400000), D(5100000)] and not g["_soru"], g
    g = G(["yaklaşık maliyet 5 milyon. Teklifler 4,1 / 4,3 / 4,5 milyon"], B)
    assert g["teklifler"] == [D(4100000), D(4300000), D(4500000)] and not g["_soru"], g
    g = G(["ym 1 milyon teklifler 850 bin, 900 bin ve 780 bin"], B)
    assert g["teklifler"] == [D(850000), D(900000), D(780000)] and not g["_soru"], g
    g = G(["ym 100 bin, teklifler 44 bin, 48 bin, 55 bin; 44 bin TL'lik teklif elendi"], B)
    assert g["teklifler"] == [D(48000), D(55000)] and g["gecersiz"] == [D(44000)] and not g["_soru"], g   # elenen çıkar
    g = G(["ym 100 bin, teklifler 48 bin 55 bin 62 bin, bizim teklif 50 bin"], B)
    assert D(50000) in g["teklifler"] and g["benim"] == D(50000) and len(g["teklifler"]) == 4 and g["benim_eklendi"], g   # kendi teklifi eklenir
    g = G(["ym 100 bin, teklifler 48 bin 50 bin 62 bin, bizim teklif 50 bin"], B)
    assert g["teklifler"] == [D(48000), D(50000), D(62000)] and not g["benim_eklendi"] and not g["_soru"], g   # listede: iki kez sayılmaz
    g = G(["teklifimiz 50 bin, yaklaşık maliyet 100 bin"], B)
    assert g["benim"] == D(50000) and g["ym"] == D(100000) and g["teklifler"] == [] and not g["_soru"], g   # teklif öncesi
    g = G(["kar hariç yaklaşık maliyet 900 bin, teklifimiz 850 bin"], B)
    assert g["kar_haric_ym"] == D(900000) and g["ym"] is None and g["benim"] == D(850000), g
    g = G(["teklifler 48 bin 55 bin 62 bin"], B); assert g["ym"] is None and len(g["teklifler"]) == 3, g   # YM yok: Task 6 sorar
    assert G(["ym 100 bin, 48 bin ile altında mıyız"], B)["_soru"]  # tek etiketsiz tutar: sizin mi rakip mi
    assert G(["ym 5 milyon ym 6 milyon teklifler 4 milyon 4,5 milyon"], B)["_soru"]   # iki farklı YM
    assert G(["teklifler 4,2 4,4 milyon ym 5 milyon 5,5 milyon"], B)["_soru"]  # ym hangisi: belirsiz
    assert G(["ym 5, teklifler 4,2 4,4 milyon"], B)["_soru"]        # birimsiz "5" okunamadı
    assert G(["ym 5 milyon teklifler 4100000 4250000 4300000"], B)["teklifler"] == [D(4100000), D(4250000), D(4300000)]
    g = G(["ym 100 bin, teklifler 44 bin 48 bin 55 bin, 44 bin elenmiş olabilir"], B)
    assert g["teklifler"] == [D(44000), D(48000), D(55000)] and g["supheli"] == [D(44000)] and not g["_soru"], g
    g = G(["ym 100 bin, 3 firma teklif verdi: 44 bin, 48 bin, 55 bin"], B)
    assert g["teklifler"] == [D(44000), D(48000), D(55000)] and not g["_soru"], g   # "3 firma" sayı ama tutar değil
    g = G(["ilan tarihi 15.03.2026, ym 100 bin teklifler 48 bin 55 bin"], B)
    assert g["ilan"] == date(2026, 3, 15) and g["teklifler"] == [D(48000), D(55000)], g
    g = G(["teklifler 44 bin 48 bin 55 bin", "ym 100 bin sınır değer ne"], B)   # takip: yeni mesaj (önce) + eski liste
    assert g["ym"] == D(100000) and g["teklifler"] == [D(44000), D(48000), D(55000)] and not g["_soru"], g
    g = G(["44 bin elendi", "ym 100 bin teklifler 44 bin 48 bin 55 bin"], B)   # sonraki mesajda eleme
    assert g["teklifler"] == [D(48000), D(55000)] and g["gecersiz"] == [D(44000)], g
    assert G(["ym 100 bin teklifler 44 bin 48 bin, 60 bin elendi"], B)["teklifler"] == [D(44000), D(48000)]   # listede olmayan elenen
    assert G(["sınır değer 52 bin çıktı, ym 100 bin, teklifler 48 bin 55 bin"], B)["teklifler"] == [D(48000), D(55000)]   # SD tutarı teklif değil
    # okunamayan yazımlar: tahmin yok, sorulur (yerel denemede bulunanlar)
    assert G(["ym 1 milyon teklifler 700 800 900 bin"], B)["_soru"]   # boşluklu binlik mi üç teklif mi
    assert G(["ym 1 milyon teklifler 700-800 bin"], B)["_soru"]     # aralık: 700 sessizce düşmesin
    assert G(["teklifler 4.1 4.3 4.5 milyon, ym 5 milyon"], B)["_soru"]   # noktalı ondalık birim paylaşmaz
    assert G(["ym 5 milyon 4,2 4,4"], B)["_soru"]                   # "5 milyon 4,2" zinciri şüpheli
    assert G(["ym 2 500 000 TL"], B)["ym"] == D(2500000) and not G(["ym 2 500 000 TL"], B)["_soru"]   # tek YM: okunur
    assert not G(["ym 100 bin teklifler 48 bin 55 bin, ilk 3 sırada"], B)["_soru"]   # sıra sayısı tutar değil
    g = G(["ym 5 milyon, en düşük teklif 3,9 milyon, diğerleri 4,2 ve 4,5 milyon"], B)
    assert g["teklifler"] == [D(3900000), D(4200000), D(4500000)] and not g["_soru"], g   # metindeki sırayla
    assert st("sınır değer nasıl hesaplanır") is None and st("sınır değer kaç olur") == "hesap"
    # ---- Task 5 inceleme bulguları: emin dille yanlış değer yok (doğru değer ya da _soru) ----
    def dogru_ya_da_soru(metin, teklifler, gecersiz=None):
        g = G([metin], B)
        ok = g["_soru"] or (g["teklifler"] == [D(x) for x in teklifler] and
                            (gecersiz is None or g["gecersiz"] == [D(x) for x in gecersiz]))
        assert ok, (metin, g)
        return g
    # 1) telefon / vergi / dosya numarası teklif değil
    for m_ in ["ym 150 bin, teklifler 110 bin, 125 bin, 140 bin. tel 05321234567",
               "vergi no 1234567890, ym 150 bin, teklifler 110 bin 125 bin 140 bin",
               "dosya no 123456, ym 150 bin, teklifler 110 bin 125 bin 140 bin"]:
        dogru_ya_da_soru(m_, [110000, 125000, 140000])
    assert G(["ym 150 bin teklifler 110 bin 125 bin, ayrıca 998877"], B)["_soru"]   # bağlanamayan uzun sayı: sorulur
    assert G(["ym 150 bin teklifler 110 bin 125 bin, ref 998877"], B)["teklifler"] == [D(110000), D(125000)]   # numara: yok sayılır
    # 2) liste etiketinden önceki etiketsiz tutar teklif değil
    g = G(["5 milyonluk yapım işinde teklifler 4,1 milyon, 4,3 milyon, 4,6 milyon geldi"], B)
    assert g["_soru"] and D(5000000) not in g["teklifler"], g
    # 3) eleme ifadeleri
    dogru_ya_da_soru("ym 100 bin, teklifler 48 bin 55 bin 62 bin; 44 bin teklifin teminatı eksikti", [48000, 55000, 62000], [44000])
    dogru_ya_da_soru("ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin teklif değerlendirmeye alınmadı", [48000, 55000], [44000])
    dogru_ya_da_soru("ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin veren firma da elendi", [48000, 55000], [44000])
    dogru_ya_da_soru("ym 100 bin, teklifler 48 bin 55 bin 62 bin, 70 bin teklif veren firma yeterlik alamadı", [48000, 55000, 62000], [70000])
    dogru_ya_da_soru("ym 100 bin, teklifler 44 bin 48 bin 55 bin, 44 bin teklifin teminati eksik", [48000, 55000], [44000])
    g = G(["ym 100 bin, teklifler 44 bin 48 bin 55 bin, bir teklif uygun bulunmadı"], B)
    assert g["_soru"], g                                           # hangisi elendi belli değil
    # 4) sonek etiketli teklif dışı tutarlar
    for m_ in ["ym 5 milyon teklifler 4,1 milyon 4,3 milyon, 2 milyonluk teminat",
               "ym 5 milyon teklifler 4,1 milyon 4,3 milyon, 300 bin kesin teminat yatırdık",
               "ym 5 milyon teklifler 4,1 milyon 4,3 milyon, bize 2 milyon iş deneyimi lazım"]:
        dogru_ya_da_soru(m_, [4100000, 4300000])
    # 5) olumsuzluk / soru biçimleri
    for m_ in ["bu ihale personele dayalı mı?", "personel çalıştırılmasına dayalı hizmet alımı mı değil mi bilmiyorum",
               "personel çalıştırılmasına dayalı olup olmadığını bilmiyorum"]:
        assert sinir.personel_mi(sd_(m_)) is None, m_
    assert sinir.n_bul(sd_("N 1,20 değil 1,00")) == D("1.00") and sinir.n_bul(sd_("N katsayısı 1,20 değil, 1,00")) == D("1.00")
    assert sinir.n_bul(sd_("N 1,20 değil")) is None                 # sadece olumsuz: değer yok
    assert "Malzemeli Yemek Hizmetleri" not in sinir.r_grubu(sd_("yemek malzemeli değil"))
    assert sinir.r_grubu(sd_("yemek malzemeli mi bilmiyorum")) == ["Malzemeli Yemek Hizmetleri", "Diğer Hizmetler"]
    # 6) iki tutar tek tutara birleşmesin
    assert G(["ym 5 milyon teklifler 4,1 milyon 4,3 milyon 450 bin"], B)["_soru"]
    assert G(["ym 5 milyon teklifler 4 milyon 300 bin, 4,5 milyon"], B)["teklifler"] == [D(4300000), D(4500000)]   # tam sayılı zincir okunur
    # 7) tanım / kural sorusu (tutarsız) model yoluna
    for m_ in ["sınır değer nedir", "sınır değer ne demek", "sınır değerin altında kalan teklif reddedilir mi"]:
        assert st(m_) is None, (m_, st(m_))
    assert st("R katsayısı kaç") == "tanim_r" and st("ym 1 milyon teklifimiz 700 bin sınır değerin altında mı") == "hesap"
    assert G(["ym 100 bin teklifler %48 %55 %62"], B)["_soru"]     # oranla liste: tutar değil, sessizce boş liste olmasın
    # ---- Task 5 inceleme 2. tur ----
    def tam(metin, teklifler, gecersiz=None):                       # soru YOK, değerler birebir
        g = G([metin], B)
        assert not g["_soru"] and g["teklifler"] == [D(x) for x in teklifler], (metin, g)
        assert gecersiz is None or g["gecersiz"] == [D(x) for x in gecersiz], (metin, g)
        return g
    # N1) ölçü/sayaç sözcüklü sayı tutar değil
    for m_ in ["ym 5 milyon, teklifler 4,1 milyon, 4,3 milyon, 36500 öğün", "ym 5 milyon, teklifler 4,1 milyon, 4,3 milyon, 25000 metrekare",
               "ym 5 milyon, teklifler 4,1 milyon, 4,3 milyon ve 12000 kişilik yemek", "ym 5 milyon, teklifler 4,1 milyon, 4,3 milyon, 12345 adet",
               ]:
        tam(m_, [4100000, 4300000])
    assert G(["ym 5 milyon, teklifler 4,1 milyon, 4,3 milyon, 12 bin kişilik yemek"], B)["_soru"]   # 3. tur: birimli tutar atılmaz, sorulur
    # N2) sorudaki eleme sözcüğü eleme bildirimi değil
    for m_ in ["ym 100 bin teklifler 44 bin 48 bin 55 bin. Aşırı düşük teklif reddedilir mi?",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, kaç teklif değerlendirme dışı kalır",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, hangileri reddedilir",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, kimse elenmedi",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, elenen yok",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, geçersiz teklif yok"]:
        tam(m_, [44000, 48000, 55000])
    g = tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, teklifimiz 50 bin, değerlendirme dışı kalır mıyız", [44000, 48000, 55000, 50000])
    assert g["benim"] == D(50000) and g["gecersiz"] == [], g
    g = G(["sınır değer kaç, ym 100 bin teklifler 44 bin 48 bin 55 bin, açıklama yetersiz olursa ne olur"], B)
    assert not g["_soru"] and g["teklifler"] == [D(44000), D(48000), D(55000)], g
    tam("ym 100 bin, teklifler 48 bin 55 bin 62 bin; 44 bin teklifin teminatı eksikti", [48000, 55000, 62000], [44000])   # 1. tur korunur
    tam("ym 100 bin, teklifler 48 bin 55 bin 62 bin, 70 bin teklif veren firma yeterlik alamadı", [48000, 55000, 62000], [70000])
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin teklif değerlendirmeye alınmadı", [48000, 55000], [44000])
    # N3) "ne anlama gelir" tanım
    assert st("sınır değer ne anlama gelir") is None
    # N4) "en düşük teklif X" listedekine atıf; "teklif listesi" liste etiketi
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, en düşük teklif 44 bin", [44000, 48000, 55000])
    tam("ym 5 milyon teklif listesi 4100000, 4300000", [4100000, 4300000])
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, yetersiz bilgi varsa sorun mu", [44000, 48000, 55000])   # koşul: bildirim değil
    assert G(["ym 600 bin teklifler 450 bin 520 bin 530 bin, 450 bin teklif sahibi açıklama yapamazsa elenecek"], B)["_soru"]   # 3. tur: geri atıfsız "teklif sahibi" sorulur
    tam("ym 600 bin teklifler 450 bin 520 bin 530 bin, bu 450 bin teklif sahibi açıklama yapamazsa elenecek", [450000, 520000, 530000])   # "bu": atıf
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin elendi 48 bin ise geçerli", [48000, 55000], [44000])   # "ise" koşul değil
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin, 70 bin teklif veren firma elendi", [44000, 48000, 55000], [70000])   # eleme atıftan önce
    # ---- Task 5 inceleme 3. tur: sezgi hiçbir değeri sessizce atamaz / birleştiremez ----
    L3 = "ym 100 bin teklifler 44 bin 48 bin 55 bin, "
    # C1) resmî geçmiş / bildirme kipleri eleme bildirimidir
    for son_ in ["bir teklif elenmiştir", "teklifin biri reddedilmiştir", "bir istekli yeterlik alamamıştır",
                 "bir firmanın teminatı yetersizdir", "teklifin biri reddedildi", "bir teklif değerlendirme dışı bırakılmıştır"]:
        assert G([L3 + son_], B)["_soru"], son_                    # bağlanmamış eleme bildirimi: hangisi?
    for son_ in ["44 bin teklif elenmiştir", "44 bin teklif reddedilmiştir", "44 bin teklif değerlendirmeye alınmamıştır",
                 "44 bin teklifin teminatı yetersizdir", "44 bin teklif elenecek", "44 bin teklif değerlendirme dışı bırakılacak",
                 "44 bin teklif değerlendirme dışı kaldı", "44 bin teklif sahibinin teminatı eksikti"]:
        tam(L3 + son_, [48000, 55000], [44000])
    g = G([L3 + "44 bin teklif geçersiz sayılır"], B)              # geniş zaman + tutar: şüpheli ya da soru, asla sessiz geçerli
    assert g["_soru"] or g["supheli"] == [D(44000)], g
    tam(L3 + "aşırı düşük teklif reddedilir", [44000, 48000, 55000])   # genel kural cümlesi (tutarsız): bildirim değil
    # C2) ölçü sözcüğü para birimli tutarı atamaz
    tam("ym 5 milyon teklifler 4,1 milyon, 4,3 milyon, 4,5 milyon yıllık", [4100000, 4300000, 4500000])
    tam("ym 5 milyon teklifler 4,1 milyon 4,3 milyon aylık bedel", [4100000, 4300000])
    tam("ym 5 milyon, teklifler 4,1 milyon kalemler hariç 4,3 milyon", [4100000, 4300000])
    g = G(["ym 5 milyon, teklifimiz 4,1 milyon personel giderleri dahil, teklifler 4,3 milyon 4,5 milyon"], B)
    assert g["benim"] == D(4100000) and g["ym"] == D(5000000) and not g["_soru"], g
    for m_ in ["ym 5 milyon personel hizmeti, teklifler 4,1 milyon 4,3 milyon", "ym 5 milyon araç kiralama, teklifler 4,1 milyon 4,3 milyon"]:
        g = tam(m_, [4100000, 4300000]); assert g["ym"] == D(5000000), g
    # I1) yeni istekli / geri atıfsız "veren": birleştirme yok
    g = G(["ym 100 bin teklifler 44 bin 48 bin, ayrıca 44 bin veren bir firma daha vardı"], B)
    assert g["_soru"] or g["teklifler"] == [D(44000), D(48000), D(44000)], g
    assert G(["ym 100 bin teklifler 44 bin 48 bin 55 bin, ayrıca 47 bin veren bir firma daha vardı"], B)["teklifler"] == \
        [D(44000), D(48000), D(55000), D(47000)]
    assert G([L3 + "60 bin veren firma"], B)["_soru"]                 # listede yok: yeni mi?
    assert G([L3 + "en düşük teklif 40 bin"], B)["_soru"]             # "en düşük" listede yok: çelişki
    tam(L3 + "en düşük teklif 44 bin elendi", [48000, 55000], [44000])
    # M1) gerekçe cümleciği ikinci eleme değil; "geçerli değil" eleme
    tam(L3 + "44 bin teklif yeterlik alamadığı için elendi", [48000, 55000], [44000])
    tam(L3 + "44 bin teklif geçerli değil", [48000, 55000], [44000])
    tam(L3 + "44 bin teklif geçerli sayılmadı", [48000, 55000], [44000])
    # ---- Task 5 inceleme 4. tur: eleme sözcüğü tutara BEYAZ LİSTE ile bağlanır (noktalamadan bağımsız) ----
    L4 = "ym 100 bin teklifler 44 bin 48 bin 55 bin "                # noktalamasız liste
    for son_ in ["en düşüğü elendi", "geldi ve en düşük olan elendi", "en yükseği elendi", "ama biri elendi",
                 "olup ikisi elendi", "geldi 2 firma elendi", "geldi yetersiz bulunan oldu"]:
        g = G([L4 + son_], B)
        assert g["_soru"], (son_, g)                                # seçici sözcük: hangi teklif? sorulur
    for m_ in ["ym 100 bin teklifler 44 bin ve 48 bin geldi biri elendi", "ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin veren firmanın ortağı elenmişti",
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, 44 bin ve 48 bin elendi", "ym 100 bin teklifler 44 bin 48 bin 55 bin 60 bin elendi"]:
        assert G([m_], B)["_soru"], m_                              # bağlanmayan / çok tutarlı özne: sorulur
    for m_ in [L4 + "44 bin TL'lik teklif elendi",                  # boşlukla bitişik: liste devamı mı (4. teklif) yeniden anma mı?
               "ym 100 bin teklifler 44 bin, 48 bin, 55 bin, 44 bin elendi",   # virgül listenin ayıracı: aynı belirsizlik
               "ym 100 bin teklifler 44 bin 48 bin 55 bin, 55 bin elendi",     # hemen önceki tutarın tekrarı: çift teklif olabilir
               "ym 100 bin teklifler 44 bin 48 bin, 60 bin elendi"]:           # virgülle yeni tutar, tek istekli öznesi yok
        assert G([m_], B)["_soru"], m_
    tam("ym 100 bin, teklifler 44 bin, 48 bin, 55 bin; 44 bin TL'lik teklif elendi", [48000, 55000], [44000])   # ";" cümle sınırı
    tam(L3 + "44 bin TL'lik teklif elendi", [48000, 55000], [44000])   # beyaz liste dolgu: bağlanır
    tam(L3 + "44 bin teklifin geçici teminatı eksikti", [48000, 55000], [44000])
    tam(L3 + "44 bin teklif veren firmanın teminatı olmadığı için elendi", [48000, 55000], [44000])
    # 5. tur: ayraçtan bağımsız — listenin SON tutarındaki eleme yalnız yeniden anma ya da tekil özneyle bağlanır
    for m_ in ["ym 100 bin teklifler 44 bin; 48 bin; 55 bin elendi", "ym 100 bin teklifler 44 bin - 48 bin - 55 bin elendi",
               "ym 100 bin teklifler: 44 bin / 48 bin / 55 bin elendi", "ym 100 bin teklifler 44 bin | 48 bin | 55 bin elendi",
               "ym 100 bin teklifler\n44 bin\n48 bin\n55 bin elendi", "ym 100 bin teklifler 44 bin; 48 bin; 55 bin; 44 bin elendi"]:
        assert G([m_], B)["_soru"], m_
    for son_ in ["teklifi elendi", "firması elendi", "firmanın ortaklığı elendi", "de elendi", "teklif sahibinin bilançosu yetersizdi"]:
        assert G([L4 + son_], B)["_soru"], son_                    # listenin son tutarı (55 bin): tek istekli mi, hepsi mi?
    assert G(["ym 100 bin teklifler 44 bin; 48 bin; 55 bin teklifi elendi"], B)["_soru"]   # liste ayracıyla aynı: son tutar
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin; 44 bin TL'lik teklif elendi", [48000, 55000], [44000])   # ";" sonrası yeniden anma
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin. 55 bin teklif elendi", [44000, 48000], [55000])   # yeni cümlede yeniden anma
    tam("ym 100 bin teklifler 44 bin; 48 bin; 55 bin. 70 bin teklif veren firma yeterlik alamadı", [44000, 48000, 55000], [70000])
    g = tam("ym 100 bin, 44 bin teklif elendi, teklifler 48 bin 55 bin", [48000, 55000], [44000])   # YM komşu liste tutarı değil
    assert g["ym"] == D(100000), g
    # Güvenlik ağı: okunmayan rakam grubu kalırsa sorulur (sessiz kayıp yok)
    g = G(["ym 100 bin teklifler 44 bin/48 bin/55 bin"], B)
    assert g["_soru"] or g["teklifler"] == [D(44000), D(48000), D(55000)], g
    g = G(["ym 100 bin teklifler 44 bin/48 bin/55 bin; 48 bin TL teklifin teminatı yetersizdi"], B)
    assert g["_soru"] or (g["teklifler"] == [D(44000), D(55000)] and g["gecersiz"] == [D(48000)]), g
    for m_ in ["ym 100 bin teklifler 44 bin 48 bin 7a5 kod", "ym 100 bin teklifler 44 bin,48 bin,55 bin",
               "ym 100 bin teklifler 44 bin.48 bin.55 bin"]:
        g = G([m_], B)
        assert g["_soru"] or len(g["teklifler"]) == 3, (m_, g)
    g = tam("İKN 2026/123456, ilan tarihi 15.03.2026, ym 100 bin teklifler 44 bin 48 bin 55 bin", [44000, 48000, 55000])
    tam("ym 100 bin teklifler 44 bin / 48 bin / 55 bin", [44000, 48000, 55000])
    # Kendi teklifinin yanındaki soru / koşul eleme sözcüğü teklifi şüpheli yapmaz
    for m_ in ["ym 100 bin teklifimiz 50 bin değerlendirme dışı kalır mıyız",
               "ym 100 bin teklifimiz 50 bin sınır değerin altında kalırsa reddedilir mi"]:
        g = G([m_], B)
        assert g["benim"] == D(50000) and g["ym"] == D(100000) and not g["_soru"] and g["supheli"] == [], (m_, g)
    # Liste sonundaki tutardan hemen sonra "sınır değer ne" gelirse tutar teklif listesinden DÜŞMEZ (sessiz kayıp = yanlış SD)
    tam("ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne", [700000, 800000, 900000])
    tam("ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değerin altında mı kalır", [700000, 800000, 900000])
    tam("ym 100 bin teklifler 44 bin 48 bin 55 bin kesin teminat ne kadar, sınır değer ne", [44000, 48000, 55000])
    g = G(["ym 100 bin teklifler 44 bin 48 bin, 3 bin kesin teminat yatırdık"], B)   # soru değil: etiket (teminat tutarı)
    assert g["teklifler"] == [D(44000), D(48000)], g
    # N değerinden sonra cümle sonu / virgül gelirse de okunur ("N 1,20. teklifler…")
    for m_ in ["N 1,20. teklifler", "N 1,20, teklifler", "yaklaşık maliyet 100.000 TL, N 1,20. teklifler: 38.700, 44.000 TL"]:
        assert sinir.n_bul(m_) == D("1.20"), m_
    assert sinir.n_bul("N 1,205 teklifler") is None and sinir.n_bul("N 1.200.000") is None   # sayının devamı N değil
    assert sinir.n_bul("N 1,20 değil 1,00.") == D("1.00")
    # Geçerliliği belirsiz teklif ("geçerli mi", "geçerli olmayabilir") geçerli sayılmaz: şüpheli (iki hesap)
    for son_ in ["800 bin geçerli mi bilmiyoruz", "800 bin geçerli olmayabilir", "800 bin geçerli sayılır mı",
                 "800 bin geçerli mi değil mi", "800 bin geçerli mi?", "800 bin geçerli mi emin değiliz"]:
        g = G([f"ym 1 milyon teklifler 700 bin 800 bin 900 bin, {son_}, sınır değer ne"], B)
        assert g["_soru"] or g["supheli"] == [D(800000)], (son_, g)
    g = G(["ym 1 milyon teklifler 700 bin 800 bin 900 bin, 800 bin ise geçerli"], B)   # açık geçerlilik: şüpheli değil
    assert g["supheli"] == [] and g["teklifler"] == [D(700000), D(800000), D(900000)], g
    # ---- Task 6: mevzuat.sinir_cevabi ve yönlendirme (sahte model: model yoluna düşen cevap "MODEL_YOLU") ----
    import re, esik, mevzuat                                        # cevap yolu
    mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None, "dayanaklar": [],
                                          "eksik_bilgi": None}
    eski_model = mevzuat._model_cevabi                              # model yolu: embedding (ücretli) çağrılmasın
    mevzuat._model_cevabi = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None, "kaynaklar": [],
                                             "soru_sor": None}
    RAKAM = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2} TL")             # cevapta TL tutarı

    def sc(soru, *onceki):                                          # onceki: önceki kullanıcı mesajları, yeniden eskiye
        return mevzuat.mevzuat_cevapla(soru, bugun=B, kullanici_metni=soru, kullanici_metinleri=[soru, *onceki], db=db)

    def etiketler(r):
        return " | ".join(k["etiket"] + " :: " + k["alinti"] for k in r["kaynaklar"])
    E = esik.degerler(db, B)                                        # eşik değerler (tebliğden)
    T45 = "38.700, 44.000, 48.000, 49.500, 55.000, 62.000, 68.200, 69.000, 72.200, 82.000, 112.800, 123.300"
    r = sc(f"yapım işi, yaklaşık maliyet 100.000 TL, N 1,20. teklifler: {T45} TL. teklifim 49.500, sınır değer ne")
    c = r["cevap"]
    assert r.get("kural") and "52.281,00" in c and ("ALTINDA" in c or "altında" in c), c
    assert "Kamu İhale Genel Tebliği" in etiketler(r), etiketler(r)
    assert D(100000) < D(E["esik_yapim"]) / 2                       # 45.2 örneği eşik yarısının altında
    assert "ilan" in c and "açıklama istenmeksizin" in c and "olup olmadığını" in c and "kontrol edin" in c, c
    assert "Varsayımlar:" in c and "geçerli" in c and "N 1,20 (sizin yazdığınız)" in c and "iki sonuç" not in c, c
    assert c.count(mevzuat.SON_NOT) == 1, c
    # hizmet, diğer: R tablodan; liste sonundaki "1,05 milyon sınır değer ne" de okunur (hesaba alınmayan)
    r = sc("hizmet alımı, Diğer Hizmetler grubunda bakım onarım hizmeti, personel çalıştırmaya dayalı değil. ym 1.000.000 TL, "
           "teklifler 700 bin, 800 bin, 900 bin, 550 bin, 1,05 milyon sınır değer ne")
    c = r["cevap"]
    assert r.get("kural") and "663.000,00" in c and "0,78" in c and "1.050.000,00" in c, c
    assert any("Diğer Hizmetler" in k["alinti"] for k in r["kaynaklar"]), etiketler(r)
    assert "yuvarla" in c, c                                        # hizmette yuvarlama varsayımı yazılır
    # personele dayalı: SD = kâr hariç YM
    r = sc("personel çalıştırılmasına dayalı hizmet alımı, kar hariç ym 2.400.000, teklifim 2.350.000, sınır değerin altında mıyım")
    c = r["cevap"]
    assert r.get("kural") and "2.400.000,00" in c and ("ALTINDA" in c or "altında" in c), c
    r = sc("personel çalıştırılmasına dayalı hizmet alımı, ym 2.400.000, teklifim 2.350.000, sınır değerin altında mıyım")
    assert r["soru_sor"] and "kâr" in r["soru_sor"] and not RAKAM.search(r["cevap"].split("Varsayımlar")[0].replace(
        "2.400.000,00 TL", "")), r["cevap"]                         # kâr dahil mi belli değil: sorulur
    # teklif öncesi: kesin aralık, tek SD yok
    r = sc("hizmet alımı, diğer hizmetler, personele dayalı değil, ym 1.000.000 TL, sınır değer ne olur")
    c = r["cevap"]
    assert r.get("kural") and "468.000" in c and "780.000" in c and ("tahmini" in c or "yazarsanız" in c), c
    assert "Sınır değer:" not in c, c
    # mal / danışmanlık: formül yok, rakam yok
    r = sc("mal alımında sınır değer nasıl hesaplanır")
    assert r.get("kural") and "formül" in r["cevap"] and not RAKAM.search(r["cevap"]), r["cevap"]
    assert "Mal Alımı İhaleleri Uygulama Yönetmeliği" in etiketler(r), etiketler(r)
    r = sc("danışmanlık hizmet alımında sınır değer nasıl hesaplanır")
    assert r.get("kural") and "formül" in r["cevap"] and not RAKAM.search(r["cevap"]), r["cevap"]
    r = sc("mal alımı ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne")
    assert r.get("kural") and "formül" in r["cevap"] and "Sınır değer:" not in r["cevap"], r["cevap"]
    # eşik yarısı üstü: açıklama istenmesi zorunlu
    r = sc("yapım işi bina inşaatı ym 500 milyon, teklifler 400 milyon, 420 milyon, 450 milyon, 480 milyon. sınır değer ne")
    c = r["cevap"]
    assert D(500000000) >= D(E["esik_yapim"]) / 2, E["esik_yapim"]
    assert r.get("kural") and "açıklama istenmesi zorunlu" in c and "olup olmadığını" in c and "kontrol edin" in c, c
    assert "N 1,00" in c and "kontrol edin" in c, c                 # N iş türünden varsayıldı: yazılır
    # iş türü yok / personel belirsiz: soru, rakam yok
    r = sc("ym 100 bin teklifler 44 bin 48 bin 55 bin sınır değer ne")
    assert r["soru_sor"] and not RAKAM.search(r["cevap"]), r["cevap"]
    r = sc("temizlik ihalesi ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne")
    assert r["soru_sor"] and "personel" in r["soru_sor"] and not RAKAM.search(r["cevap"]), r["cevap"]
    # ilan tarihi R döneminden önce: R yok, rakam yok
    r = sc("hizmet alımı diğer hizmetler personele dayalı değil, ilan 15.01.2026, ym 1 milyon teklifler 700 bin 800 bin "
           "900 bin sınır değer ne")
    c = r["cevap"]
    assert r.get("kural") and "663.000" not in c and "yüklü değil" in c and not RAKAM.search(c), c
    # takip: önce soru, sonra liste (12 kelimeyi aşsa bile)
    r = sc("yapım işi sınır değer hesapla N 1,00")
    assert r["soru_sor"] and not RAKAM.search(r["cevap"]), r["cevap"]   # YM yok: sorulur
    s4 = sinir.yapim_sd(D(100000), [D(44000), D(48000), D(55000), D(62000)], D(1))
    r = sc("ym 100 bin teklifler 44 bin 48 bin 55 bin 62 bin", "yapım işi sınır değer hesapla N 1,00")
    assert r.get("kural") and kurallar.tl(s4["sd"]) in r["cevap"], (kurallar.tl(s4["sd"]), r["cevap"])
    uzun = "ym 100 bin teklifler 44 bin, 48 bin, 55 bin, 62 bin, 64 bin, 66 bin, 70 bin, 75 bin, 80 bin"
    s9 = sinir.yapim_sd(D(100000), [D(x * 1000) for x in (44, 48, 55, 62, 64, 66, 70, 75, 80)], D(1))
    r = sc(uzun, "yapım işi sınır değer hesapla N 1,00")
    assert len(uzun.split()) > 12 and r.get("kural") and kurallar.tl(s9["sd"]) in r["cevap"], r["cevap"]
    # ilgisiz eski mesajdaki YM kullanılmaz (zincir dışı)
    r = sc("yapım işi N 1,00 teklifler 44 bin 48 bin 55 bin sınır değer ne", "ym 5 milyon itirazen şikayet bedeli ne kadar")
    assert r["soru_sor"] and not RAKAM.search(r["cevap"]), r["cevap"]
    # aynı mesajda sınır değer + kesin teminat: iki cevap, son not bir kez
    r = sc("yapım işi bina, ym 100 bin, teklifler 44 bin 48 bin 55 bin 62 bin, teklifim 48 bin. sınır değer ne çıkar ve "
           "kesin teminat ne kadar")
    c = r["cevap"]
    assert r.get("kural") and kurallar.tl(s4["sd"]) in c and "teminat" in c.lower() and c.count(mevzuat.SON_NOT) == 1, c
    assert "---" in c, c                                            # _birlestir ayırıcısı
    # yanlış öncül
    r = sc("hizmet alımında sınır değer yaklaşık maliyetin %80'i değil mi")
    assert "Dikkat" in r["cevap"], r["cevap"]
    r = sc("hizmet alımı diğer hizmetler personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin R 0,80 değil mi "
           "sınır değer ne")
    assert "Dikkat" in r["cevap"] and "0,78" in r["cevap"] and "663.000,00" in r["cevap"], r["cevap"]
    # şartname istemez
    assert mevzuat.kural_konusu_mu("bu ihalede teklifler 4,1 4,3 milyon ym 5 milyon sınır değer ne")
    # varsayımlar: elenen, eklenen teklif görünür
    r = sc("yapım işi bina ym 100 bin teklifler 44 bin 48 bin 55 bin 62 bin, 70 bin teklif veren firma elendi, teklifim 50 bin "
           "sınır değer ne")
    c = r["cevap"]
    assert r.get("kural") and "70.000,00 TL" in c and "Elendiği" in c and "eklendi" in c, c
    # şüpheli teklif: sonuç değişirse sorulur, değişmezse varsayım yazılır
    m_ = "yapım işi bina ym 100 bin, teklifler 44 bin 70 bin 75 bin 80 bin, 44 bin elenmiş olabilir, teklifim 72 bin sınır değer ne"
    assert sinir.girdiler([m_], B)["supheli"] == [D(44000)], sinir.girdiler([m_], B)   # gerçekten şüpheli yolu
    a1 = sinir.yapim_sd(D(100000), [D(x * 1000) for x in (44, 70, 75, 80, 72)], D(1))
    a2 = sinir.yapim_sd(D(100000), [D(x * 1000) for x in (70, 75, 80, 72)], D(1))
    assert a1["sd"] != a2["sd"]                                     # bu örnekte sonuç değişiyor
    r = sc(m_)
    assert r["soru_sor"] and "44.000,00 TL" in r["soru_sor"] and not RAKAM.search(r["cevap"].split("Varsayımlar")[0].replace(
        "44.000,00 TL", "")), r["cevap"]
    m_ = "yapım işi bina ym 100 bin, teklifler 30 bin 48 bin 55 bin 62 bin, 30 bin elenmiş olabilir, teklifim 50 bin sınır değer ne"
    s_ = sinir.yapim_sd(D(100000), [D(x * 1000) for x in (30, 48, 55, 62, 50)], D(1))   # 30 bin aralık dışı: sonuç aynı
    r = sc(m_)
    assert r.get("kural") and not r["soru_sor"] and kurallar.tl(s_["sd"]) in r["cevap"] and "dahil ve hariç" in r["cevap"], r["cevap"]
    # geçmiş yıl: model yolu
    r = sc("2023 yılında yapım işinde sınır değer hesaplama nasıldı ym 100 bin teklifler 44 bin 48 bin")
    assert not r.get("kural"), r["cevap"]
    # hesap hatası çökertmez: rakam yok
    eski_yapim = sinir.yapim_sd
    sinir.yapim_sd = lambda *a, **k: (_ for _ in ()).throw(ValueError("test"))
    try:
        r = sc("yapım işi N 1,00 ym 100 bin teklifler 44 bin 48 bin 55 bin sınır değer ne")
        assert not RAKAM.search(r["cevap"].split("Varsayımlar")[0]), r["cevap"]
    finally:
        sinir.yapim_sd = eski_yapim
    eski_girdi = sinir.girdiler                                     # girdi okuyucusu beklenmedik hata verirse de çökmez
    sinir.girdiler = lambda *a, **k: (_ for _ in ()).throw(KeyError("test"))
    try:
        r = sc("yapım işi N 1,00 ym 100 bin teklifler 44 bin 48 bin 55 bin sınır değer ne")
        assert not RAKAM.search(r["cevap"]) and mevzuat.KURAL_NOTU in r["cevap"], r["cevap"]
    finally:
        sinir.girdiler = eski_girdi
    # kural kapalı: rakam yok, not
    et = kurallar.etkin_kurallar(db)
    et["sd_yapim_formul"] = False
    try:
        r = sc("yapım işi N 1,00 ym 100 bin teklifler 44 bin 48 bin 55 bin sınır değer ne")
        assert "52.281" not in r["cevap"] and mevzuat.KURAL_NOTU in r["cevap"] and not RAKAM.search(r["cevap"]), r["cevap"]
    finally:
        et["sd_yapim_formul"] = True
    # inceleme düzeltmeleri: geçerliliği belirsiz teklif sonucu değiştiriyorsa sorulur (karar 3)
    for son_ in ["800 bin geçerli mi bilmiyoruz", "800 bin geçerli olmayabilir"]:
        r = sc(f"hizmet alımı diğer hizmetler personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin, {son_}, "
               "sınır değer ne")
        assert r["soru_sor"] and "663.000" not in r["cevap"] and "676.000" not in r["cevap"], r["cevap"]
    # danışmanlık: sistem kapsamlı, temkinli ifade + 45.1 / 79.1 kanıt alıntıları; hesap notu yok
    r = sc("danışmanlık hizmet alımında sınır değer nasıl hesaplanır")
    assert "Bu sistemde yüklü" in r["cevap"] and "danışın" in r["cevap"], r["cevap"]
    assert "Madde 45.1" in etiketler(r) and "Madde 79.1" in etiketler(r), etiketler(r)
    for m_ in ["danışmanlık hizmet alımında sınır değer nasıl hesaplanır", "mal alımında sınır değer nasıl hesaplanır",
               "R katsayısı kaç", "hizmet alımı diğer hizmetler personele dayalı değil, ilan 15.01.2026, ym 1 milyon teklifler "
               "700 bin 800 bin 900 bin sınır değer ne"]:
        assert mevzuat.SINIR_KAPSAM not in sc(m_)["cevap"], m_     # hesap yapılmadı: hesap notu yok
    assert mevzuat.SINIR_KAPSAM in sc(f"yapım işi, yaklaşık maliyet 100.000 TL, N 1,20. teklifler: {T45} TL. sınır değer ne")["cevap"]
    # iki N: altında kalan yoksa açıkça söylenir
    r = sc("yapım işi ym 100 bin teklifler 44 bin 48 bin 55 bin 62 bin sınır değer ne")
    assert "N 1,20 ile sınır değerin altında kalan teklif yok" in r["cevap"], r["cevap"]
    # R tablosu sorusu
    r = sc("R katsayısı kaç")
    assert r.get("kural") and "0,87" in r["cevap"] and "Bilgisayar" in r["cevap"] and "2026/DK.D-25" in r["cevap"], r["cevap"]
    # sınır değer yolu dışındaki mesaj eskisi gibi (teminat: sınır değeri sorar)
    r = sc("yapım işi teklifim 2 milyon ym 2,5 milyon sınır değerin altındayız kesin teminat ne kadar")
    assert "Sınır değer:" not in r["cevap"], r["cevap"]
    # teminat sorusunun parçası / takip cevabı sınır değer yoluna gitmez (eski davranış korunur)
    for m_, gecmis_ in [("sınır değerin altındayız", ["hizmet alımı teklifimiz 2 milyon ym 2,5 milyon kesin teminat ne kadar"]),
                        ("yapim isi teklif 2 milyon ym 2,5 milyon sinir degerin altinda mi kaliriz bilmiyoruz kesin teminat "
                         "ne kadar olur", []),
                        ("sınır değerin altındayız", []),
                        ("Yapım işlerinde aşırı düşük teklifler nasıl değerlendirilir?", []),   # mevzuat_testi sorusu: model
                        ("ym 2 milyon", ["sınır değerin altındayız"])]:   # önceki mesaj sınır değer sorusu değildi
        assert mevzuat.sinir_sorusu([m_, *gecmis_], B) == (None, []), m_
    # takip: personel sorusuna cevap, önceki soruyla birleşir
    r = sc("personele dayalı değil", "temizlik ihalesi ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne")
    assert r.get("kural") and "663.000,00" in r["cevap"] and "Diğer Hizmetler" in r["cevap"], r["cevap"]
    # yemek: malzemeli mi belli değil, R farklı (0,77 / 0,78): sorulur
    r = sc("yemek hizmeti personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne")
    assert r["soru_sor"] and "Malzemeli" in r["soru_sor"] and not RAKAM.search(r["cevap"]), r["cevap"]
    mevzuat._model_cevabi = eski_model
    print("sinir: hepsi geçti")


# ---------- Sınır değer: alt ajan bulguları (zorlayıcı test + kod inceleme, 2026-12-01) ----------
if kos("sinir_ajan"):
    import re                                                       # rakam arama
    from decimal import Decimal as D                                # kesin ondalık
    import sinir, mevzuat, mevzuat_db, kurallar                     # test edilen modüller
    db = mevzuat_db.baglan()                                        # mevzuat veritabanı
    B = date(2026, 12, 1)                                           # sabit bugün
    G = sinir.girdiler                                              # girdi okuyucu
    mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None, "dayanaklar": [],
                                          "eksik_bilgi": None}      # sahte model
    eski_model = mevzuat._model_cevabi                              # model yolu (embedding ücretli) kesilir
    mevzuat._model_cevabi = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None, "kaynaklar": [],
                                             "soru_sor": None}
    RAKAM = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2} TL")             # cevapta TL tutarı

    def sc(soru, *onceki):                                          # onceki: önceki kullanıcı mesajları, yeniden eskiye
        return mevzuat.mevzuat_cevapla(soru, bugun=B, kullanici_metni=soru, kullanici_metinleri=[soru, *onceki], db=db)

    # K1: mesaj "... <son tutar> sınır değer" diye bitince son teklif düşmemeli
    for son in ["sınır değer", "sınır değeri", "sınır değer.", "sınır değer hesaplar mısın"]:
        g = G([f"yapım işi bina ym 5 milyon N 1,00 teklifler 3,9 milyon 4,2 milyon 4,5 milyon {son}"], B)
        assert g["teklifler"] == [D(3900000), D(4200000), D(4500000)] and not g["_soru"], (son, g)
    g = G(["ym 1 milyon teklifler 700 bin 800 bin 900 bin, sınır değer 650 bin çıktı"], B)   # SD etiketi: teklif değil
    assert D(650000) not in g["teklifler"], g
    # K2: madde numarası teklif sayılmamalı
    g = G(["yapım N 1,00 ym 100 bin teklifler 44 bin 48 bin madde 59 55 bin"], B)
    assert D(59000) not in g["teklifler"] and (g["_soru"] or g["teklifler"] == [D(44000), D(48000), D(55000)]), g
    # K3: personele dayalı olumsuzluğu cümle içinde de okunmalı; soru biçimi belirsiz
    for m in ["personele dayalı bir ihale değil", "personel çalıştırılmasına dayalı hizmet alımı değildir",
              "personel çalıştırılmasına dayalı sayılmaz", "personele dayalı olmayan bir iş"]:
        assert sinir.personel_mi(kurallar.sade(m)) is False, m
    for m in ["personele dayalı değil miydi", "personele dayalı, değil mi?", "personele dayalı mıydı"]:
        assert sinir.personel_mi(kurallar.sade(m)) is None, m
    assert sinir.personel_mi(kurallar.sade("personel çalıştırılmasına dayalı hizmet alımı")) is True
    # K4: dönem dışı ilan ipucu varken 2026 R'si kullanılmamalı (rakam yok)
    H = "hizmet alımı Diğer Hizmetler bakım onarım personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin "
    for ek in ["ilanı 20 Ocak'ta yapıldı sınır değer ne", "2025 ihalesi sınır değer ne",
               "geçen yıl ilan edilen ihale sınır değer ne", "ocak ayında ilan edildi sınır değer ne"]:
        r = sc(H + ek)
        assert "663.000,00" not in r["cevap"] and "641.666,67" not in r["cevap"], (ek, r["cevap"])
    # K5: "temizliği / eğitimi" asıl işi gösterir; başka grubun adı geçiyor diye o R seçilmemeli
    for m, yanlis in [("mühendislik fakültesi temizliği", "Mühendislik Hizmetleri"),
                      ("bilgisayar dersi eğitimi", "Bilgisayar Sistemlerine Yönelik Hizmetler"),
                      ("araç kiralama şirketinin binasının temizliği", "Araç Kiralama Hizmetleri")]:
        assert sinir.r_grubu(kurallar.sade(m)) != [yanlis], (m, sinir.r_grubu(kurallar.sade(m)))
    # Ö: sıra numarası, saat, madde numarası tutara yapışmamalı (gereksiz soru / yanlış zincir)
    Y = "yapım bina N 1,00 "
    for m, beklenen in [(Y + "ym 5 milyon 1. firma 4,1 milyon 2. firma 4,3 milyon 3. firma 4,6 milyon sınır değer ne",
                         [D(4100000), D(4300000), D(4600000)]),
                        (Y + "ym 100 bin teklifler 1) 44 bin 2) 48 bin 3) 55 bin sınır değer ne", [D(44000), D(48000), D(55000)]),
                        (Y + "ym 100 bin saat 10.30'da açılan ihalede teklifler 44 bin 48 bin 55 bin sınır değer ne",
                         [D(44000), D(48000), D(55000)]),
                        (Y + "ym 100 bin ihale saat 14:00 teklifler 44 bin 48 bin 55 bin sınır değer ne", [D(44000), D(48000), D(55000)]),
                        (Y + "ym 100 bin 45.1.1'e göre teklifler 44 bin 48 bin 55 bin sınır değer ne", [D(44000), D(48000), D(55000)]),
                        (Y + "ym 1,5 milyon tek teklif geldi 1,4 milyon sınır değer ne", [D(1400000)])]:
        g = G([m], B)
        assert g["teklifler"] == beklenen and not g["_soru"] and g["ym"] in (D(5000000), D(100000), D(1500000)), (m, g)
    g = G(["ym 5 milyon teklifler 4.1 milyon, 4,3 milyon"], B)       # "4.1 milyon" ondalık: sıra no değil
    assert D(4100000) in g["teklifler"] or g["_soru"], g
    # Ö: "personele dayalı mı?" sorusuna çıplak evet / hayır cevabı (sistem bu soruyu sorduktan sonra)
    ilk = "temizlik hizmeti ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne"
    r = sc(ilk)
    assert r["soru_sor"] and "personel" in r["soru_sor"], r["cevap"]  # önce personel sorusu
    for cevap in ["hayır", "hayir", "dayalı değil", "değil", "yok"]:
        r = sc(cevap, ilk)
        assert r.get("kural") and "663.000,00" in r["cevap"], (cevap, r["cevap"])
    r = sc("evet", ilk)                                             # personele dayalı: kâr hariç YM sorulur, 663.000 YOK
    assert "663.000,00" not in r["cevap"] and r["soru_sor"] and "kâr" in r["soru_sor"].lower(), r["cevap"]
    r = sc("evet", "yapım işi ym 100 bin teklifler 44 bin 48 bin 55 bin sınır değer ne")   # personel sorulmadı: bağlanmaz
    assert "MODEL_YOLU" in r["cevap"] or not r.get("kural") or "personel" not in (r.get("soru_sor") or ""), r["cevap"]
    # Ö1: kodun 4-5 adımlı soru dizisi takipte kopmamalı (tür -> personel -> YM -> R grubu)
    z = ["sınır değer hesapla", "hizmet alımı", "personele dayalı değil", "ym 1 milyon teklifler 700 bin 800 bin 900 bin",
         "diğer hizmetler"]
    r = sc(z[4], *reversed(z[:4]))
    assert r.get("kural") and "663.000,00" in r["cevap"], r["cevap"]
    # Ö2: hukuki yol / kapsam dışı sorular sınır değer hesabına girmemeli
    for m in ["ym 1 milyon teklifimiz 600 bin aşırı düşük açıklama istendi ne yapmalıyım",
              "ym 1 milyon teklifimiz 600 bin sınır değer altında diye reddedildi itiraz edebilir miyiz",
              "ym 1 milyon teklifimiz 600 bin sınır değerin altında ret kararı doğru mu"]:
        assert sinir.sinir_turu(m) is None, m
    assert not sinir.SD_KONU.search(kurallar.sade("sd kart 32 gb fiyatı"))
    # Ö4: havalandırma/iklimlendirme C grubu: N 1,00 tahmini ("kanal" geçse bile 1,20 TEK başına değil)
    assert D("1.20") not in sinir.n_tahmin("havalandırma tesisatı işi") and sinir.n_tahmin("havalandırma kanalı yapımı") != [D("1.20")]
    # Ö5: teklife ait yüzde yanlış öncül uyarısı doğurmamalı; Ö6: şartname içeriği sorusu kural konusu değil
    assert mevzuat._dikkat_yuzde(kurallar.sade("teklifimiz ym'nin %35'i sınır değerin altında mıyız"), "yapim") is None
    assert mevzuat._dikkat_yuzde(kurallar.sade("%20 indirimle teklif verdik sınır değerin altında mıyız"), "hizmet") is None
    assert mevzuat._dikkat_yuzde(kurallar.sade("sınır değer ym'nin %80'i değil mi"), "hizmet")   # gerçek yanlış öncül
    assert not mevzuat.kural_konusu_mu("şartnamede N kaç yazıyor, ym 5 milyon teklifler 4,1 milyon 4,3 milyon sınır değer ne")
    assert mevzuat.kural_konusu_mu("yapım ym 5 milyon teklifler 4,1 milyon 4,3 milyon sınır değer ne")
    # son inceleme: ekli "sınır değeri olarak çıktı" etiketi; "Ocak 2026" ilanı R döneminden önce
    for m in ["yapım bina N 1,00 ym 10 milyon teklifler 5 milyon 6 milyon 7 milyon 4,5 milyon sınır değeri olarak çıktı",
              "yapım bina N 1,00 ym 10 milyon teklifler 5 milyon 6 milyon 7 milyon, 4,5 milyon sınır değeri olan ihalede"]:
        g = G([m], B)
        assert D(4500000) not in g["teklifler"] or g["_soru"], (m, g)
    for ek in ["Ocak 2026'da ilan edildi", "ilan ocak 2026", "2026 ocak ilanı"]:
        r = sc("temizlik personele dayalı değil ym 10 milyon teklifler 7 milyon 8 milyon 9 milyon sınır değer ne, " + ek)
        assert "6.630.000,00" not in r["cevap"], (ek, r["cevap"])
    r = sc("temizlik personele dayalı değil ym 10 milyon teklifler 7 milyon 8 milyon 9 milyon sınır değer ne, mart 2026 ilanı")
    assert "6.630.000,00" in r["cevap"], r["cevap"]                 # dönem içi ay+yıl: soru gerekmez
    mevzuat._model_cevabi = eski_model
    print("sinir_ajan: hepsi geçti")
