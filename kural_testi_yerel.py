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
