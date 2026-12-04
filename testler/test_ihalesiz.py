"""İhalesiz alımlar (istisna / kapsam dışı) ve çerçeve münferit sözleşmeler araçlarda (2026-12-02). Gerçek veri, model yok."""
import pytest

import ajan
import araclar
import firma
import veri

ISTISNA = "İSTİSNA SONUÇLARININ İLANLARI"


@pytest.fixture(scope="module", autouse=True)
def gercek_veri():
    try:
        veri.kaynak_sec("postgres")
        veri.sorgu("SELECT 1 FROM sonuclar LIMIT 1 /* sira: kume */")
    except Exception:
        pytest.skip("ihale_api.bulten yok")
    firma.ad_tablosu.cache_clear()
    yield
    firma.ad_tablosu.cache_clear()


def _satir(**k):
    r = {"sozlesme_bedeli": 47333.97, "yaklasik_maliyet": 76005992.82, "kisim_yaklasik": None, "kisimli": 0,
         "para_birimi": "TRY", "ilan_turu": ISTISNA}
    r.update(k)
    return r


# ---------- Task 1: temel kurallar ----------
def test_alim_turleri_sabit():
    assert set(araclar.ALIM_TURLERI) == {"İHALE SONUÇLARININ İLANLARI", ISTISNA, "KAPSAM DIŞI SONUÇLARININ İLANLARI",
                                         "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI",
                                         "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI",
                                         "13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI",
                                         araclar.ESKI_MUNFERIT}     # eski kesik ad (SQLite arşivi)
    assert set(araclar.REKABETLI) | set(araclar.IHALESIZ) == set(araclar.ALIM_TURLERI)
    assert not set(araclar.REKABETLI) & set(araclar.IHALESIZ)
    import bulten                                                   # araç adları okuyucunun bildiği tam başlıklar olmalı
    assert set(araclar.ALIM_TURLERI) - {araclar.ESKI_MUNFERIT} <= bulten.BILINEN
    assert set(araclar.ASIL_ILANLAR) | set(araclar.DEGISIKLIK_ILANLARI) <= bulten.BILINEN


def test_oran_ihalesiz_yok():
    assert araclar._oran(_satir(sozlesme_bedeli=90, yaklasik_maliyet=100)) == (None, "ihalesiz")   # aralıkta olsa da yok
    for tur in ("ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI",
                "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI"):
        assert araclar._oran(_satir(sozlesme_bedeli=90, yaklasik_maliyet=100, ilan_turu=tur))[0] == 0.9


def test_kendi_yaklasik_ihalesiz_bos():
    assert araclar._kendi_yaklasik(_satir()) is None
    assert araclar._kendi_yaklasik(_satir(ilan_turu="İHALE SONUÇLARININ İLANLARI")) == 76005992.82


@pytest.mark.parametrize("fonk", [araclar.sonuc_istatistigi, araclar.sonuc_listesi, araclar.firma_siralamasi])
def test_gecersiz_alim_hata(fonk):
    assert "hata" in fonk(alim="dmo")


# ---------- Task 2: araçlar ----------
def test_istatistik_orani_sadece_rekabetli():
    hepsi = araclar.sonuc_istatistigi(konu="tıbbi sarf")
    ihale = araclar.sonuc_istatistigi(konu="tıbbi sarf", alim="ihale")
    assert hepsi["oran_ortanca_yuzde"] == ihale["oran_ortanca_yuzde"] is not None
    assert hepsi["sozlesme_sayisi"] == ihale["sozlesme_sayisi"]
    assert hepsi["ihalesiz"]["sozlesme_sayisi"] > 0 and hepsi["ihalesiz"]["alim_sayisi"] > 0
    assert "ihalesiz" not in ihale


def test_istatistik_sadece_ihalesiz():
    s = araclar.sonuc_istatistigi(konu="tıbbi sarf", alim="ihalesiz")
    assert s["oran_ortanca_yuzde"] is None and s["sozlesme_sayisi"] is None
    assert s["ihalesiz"]["sozlesme_sayisi"] > 0


def test_liste_etiket_ve_yaklasik():
    s = araclar.sonuc_listesi(konu="tıbbi sarf", alim="ihalesiz", sirala="yaklasik_maliyet")
    assert s["sonuclar"] and all(r["alim_turu"] in ("İstisna", "Kapsam dışı") for r in s["sonuclar"])
    assert all(r["yaklasik_maliyet"] is None and r["oran_yuzde"] is None for r in s["sonuclar"])
    h = araclar.sonuc_listesi(konu="tıbbi sarf")
    assert set(h["alim_dagilimi"]) >= {"İhale", "İstisna"}
    assert sum(h["alim_dagilimi"].values()) == h["eslesen_sozlesme"]


def test_liste_yaklasik_siralamada_istisna_one_gecmez():
    s = araclar.sonuc_listesi(konu="ilaç", sirala="yaklasik_maliyet")
    assert s["sonuclar"][0]["yaklasik_maliyet"] is not None


def test_siralama_ihalesiz_sutunu():
    s = araclar.firma_siralamasi(konu="ilaç")
    assert any(f["ihalesiz_alim"] > 0 for f in s["firmalar"])
    assert all(f["ihale_sayisi"] + f["ihalesiz_alim"] > 0 for f in s["firmalar"])
    i = araclar.firma_siralamasi(konu="ilaç", alim="ihale")
    assert all(f["ihalesiz_alim"] == 0 for f in i["firmalar"])


# ---------- Task 3: firma ----------
def test_polifarma_profili():
    p = firma.firma_profili(firma="Polifarma İlaç")
    assert p["durum"] == "profil", p.get("durum")
    assert p["ihale_sayisi"] == 0 and p["ihalesiz_alim"] > 0 and p["ihalesiz_sozlesme"] >= p["ihalesiz_alim"]
    assert p["oran_ortanca_yuzde"] is None
    metin = firma.ozet(p)
    assert "İhalesiz alım" in metin and "ihale yoluyla kazandığı sözleşme yok" in metin


def test_iki_turlu_firma_profili():
    p = firma.firma_profili(firma="Aksel Ecza Deposu")
    assert p["durum"] == "profil" and p["ihale_sayisi"] > 0 and p["ihalesiz_alim"] > 0
    assert {r["alim_turu"] for r in p["sonuclar"]} <= set(araclar.ALIM_TURLERI.values())


def test_aday_etiketi_ihalesiz():
    assert "ihalesiz alım" in firma.aday_etiketi({"ad": "X", "ihale": 5, "ihaleli": 2, "ihalesiz": 3})
    assert firma.aday_etiketi({"ad": "X", "ihale": 5, "ihaleli": 5, "ihalesiz": 0}) == "X · 5 ihale"


# ---------- Task 4: ajan ----------
@pytest.mark.parametrize("soru", ["DMO ilaç alımlarını kim kazanıyor", "istisna alımlar", "ihalesiz alımlarda kim var",
                                  "kapsam dışı alımlar", "kapsam disi alimlar", " 3 g alımları kim aldı",
                                  "DMO'nun ilaç alımları", "istisnalar"])
def test_alim_temizle_kalir_ihalesiz(soru):
    assert ajan.alim_temizle({"alim": "ihalesiz"}, soru) == ({"alim": "ihalesiz"}, [])


@pytest.mark.parametrize("soru", ["sadece ihale yoluyla alınanlar", "istisna hariç", "sadece ihaleyle alınanlar"])
def test_alim_temizle_kalir_ihale(soru):
    assert ajan.alim_temizle({"alim": "ihale"}, soru)[0] == {"alim": "ihale"}


@pytest.mark.parametrize("soru", ["istisnai bir durum var mı ilaç ihalesinde", "istisna hariç ilaç alımları"])
def test_alim_temizle_ihalesiz_istenmedi(soru):
    import veri as v
    assert ajan.alim_temizle({"alim": "ihalesiz"}, v.arama_metni(soru))[0] == {}


@pytest.mark.parametrize("parametre", [{"alim": "ihale"}, {"alim": "ihalesiz"}])
def test_alim_temizle_uydurma_silinir(parametre):
    temiz, silinen = ajan.alim_temizle(parametre, "Ankara temizlik ihalelerini kim kazanıyor")
    assert "alim" not in temiz and silinen


def test_tablo_alim_sutunu():
    s = araclar.sonuc_listesi(konu="tıbbi sarf", alim="ihalesiz")
    t = ajan.tablo_yap("sonuc_listesi", s)
    assert t[0]["Alım"] in ("İstisna", "Kapsam dışı") and t[0]["Yaklaşık maliyet"] == "-"
    f = ajan.tablo_yap("firma_siralamasi", araclar.firma_siralamasi(konu="ilaç"))
    assert "İhalesiz alım" in f[0]


def test_iki_kaynak_ayni():
    import fark_avi
    fark_avi.hazirla()
    for fonk, k in [(araclar.sonuc_istatistigi, {"konu": "tıbbi sarf"}),
                    (araclar.sonuc_listesi, {"konu": "ilaç", "alim": "ihalesiz", "sirala": "bedel"}),
                    (araclar.firma_siralamasi, {"konu": "ilaç"}),
                    (firma.firma_profili, {"firma": "Polifarma"})]:
        a, b = fark_avi.iki_kaynakta(fonk, **k)
        assert a == b and "__hata__" not in a, fonk.__name__


# ---------- zorlayıcı ajan bulguları (2026-12-02) ----------
def test_profil_suzgec_ihale_ve_ihalesiz_ayri():
    p = firma.firma_profili(firma="Aksel Ecza", konu="ilaç")
    assert p["suzgec_ihale"] <= p["ihale_sayisi"] and p["suzgec_ihalesiz"] > 0   # 447 ihale + 812 ihalesiz (1259 değil)
    satir = next(l for l in firma.ozet(p).splitlines() if "iş: ilaç" in l and "için" in l)
    assert f"{p['suzgec_ihale']} ihale" in satir and f"{p['suzgec_ihalesiz']} ihalesiz alım" in satir


@pytest.mark.parametrize("gecmis", [["ihalesiz alımları göster, iptal edilenler hariç"],
                                    ["şimdi sadece DMO alımları", "istisna hariç oran neydi"],
                                    ["istisnaya giren alımlar"], ["3g alımları"]])
def test_alim_temizle_ihalesiz_kalir_baglam(gecmis):
    assert ajan.alim_temizle({"alim": "ihalesiz"}, veri.arama_metni(" ".join(gecmis)))[0] == {"alim": "ihalesiz"}


@pytest.mark.parametrize("soru", ["DMO hariç ilaç oranı", "istisnalar dahil değil", "kapsam dışı olanlar hariç",
                                  "istisna olmadan", "ihalesizler hariç"])
def test_alim_temizle_dislama_ihale_demek(soru):
    assert ajan.alim_temizle({"alim": "ihale"}, veri.arama_metni(soru))[0] == {"alim": "ihale"}
    assert ajan.alim_temizle({"alim": "ihalesiz"}, veri.arama_metni(soru))[0] == {}


def test_idare_dmo_hepsini_bulur():
    a = araclar.sonuc_istatistigi(idare="dmo")["ihalesiz"]["alim_sayisi"]
    b = araclar.sonuc_istatistigi(idare="devlet malzeme ofisi")["ihalesiz"]["alim_sayisi"]
    assert a == b


@pytest.mark.parametrize("deger", [["ihale"], 5, True])
def test_alim_tipi_hata(deger):
    assert "hata" in araclar.sonuc_listesi(alim=deger)
    assert ajan.alim_temizle({"alim": deger}, "istisna")[0] == {}


def test_ozet_metni_ihalesizi_kapsar():
    metin = firma.ozet(firma.firma_profili(firma="Polifarma"))
    assert "sadece kazandığı ihaleleri kapsar" not in metin and "TL sözleşmeler" in metin


# ---------- kod inceleme bulguları (2026-12-02) ----------
def test_siralama_ihale_sayisina_gore():
    hepsi = araclar.firma_siralamasi()["firmalar"]
    ihale = araclar.firma_siralamasi(alim="ihale")["firmalar"]
    assert [f["ihale_sayisi"] for f in hepsi] == [f["ihale_sayisi"] for f in ihale]   # "en çok ihale kazanan" korunur
    assert {f["yuklenici"] for f in hepsi} == {f["yuklenici"] for f in ihale}   # eşitlikte sıra farklı olabilir
    assert [f["ihale_sayisi"] for f in hepsi] == sorted((f["ihale_sayisi"] for f in hepsi), reverse=True)


def test_siralama_ihalesiz_liderleri_ayri():
    s = araclar.firma_siralamasi(konu="ilaç")
    assert s["ihalesiz_ilk"] and s["ihalesiz_ilk"][0]["ihalesiz_alim"] >= s["ihalesiz_ilk"][-1]["ihalesiz_alim"]
    i = araclar.firma_siralamasi(konu="ilaç", alim="ihalesiz")["firmalar"]
    assert [f["ihalesiz_alim"] for f in i] == sorted((f["ihalesiz_alim"] for f in i), reverse=True)


def test_liste_eslesen_ihale_rekabetli():
    s = araclar.sonuc_listesi(konu="ilaç")
    i = araclar.sonuc_listesi(konu="ilaç", alim="ihale")
    assert s["eslesen_ihale"] == i["eslesen_ihale"] and s["eslesen_ihalesiz_alim"] > 0


def test_profil_dagilimlari_ayri():
    p = firma.firma_profili(firma="Medifar")
    assert sum(n for _, n in p["idareler"]) <= p["ihale_sayisi"] and sum(p["turler"].values()) == p["ihale_sayisi"]
    assert p["ihalesiz_idareler"] and p["ihalesiz_idareler"][0][1] <= p["ihalesiz_alim"]
    metin = firma.ozet(p)
    assert "İhalesiz alımlarda en çok" in metin


def test_profil_ortaklik_ihalesi_rekabetli():
    p = firma.firma_profili(firma="Alermak")
    if p.get("durum") == "profil":
        assert p["ortaklik_ihale"] == 0


def test_istatistik_ihalesiz_modunda_ihale_alanlari_yok():
    s = araclar.sonuc_istatistigi(konu="ilaç", alim="ihalesiz")
    assert s["sozlesme_sayisi"] is None and s["ihale_sayisi"] is None
    assert not any("ihaleyle yapılmış alım yok" in u for u in s["uyarilar"])


@pytest.mark.parametrize("soru", ["ihale ile ilgili bir sorum var", "ihaleyle ilgili ne biliyorsun",
                                  "kapsam dışı soru sorabilir miyim"])
def test_alim_temizle_gundelik_soz_istek_degil(soru):
    for a in ("ihale", "ihalesiz"):
        assert ajan.alim_temizle({"alim": a}, veri.arama_metni(soru))[0] == {}


def test_firma_profili_alim_cokmez():
    assert "hata" not in ajan._araci_calistir("firma_profili", {"firma": "Polifarma", "alim": "ihalesiz"}, None)


def test_istisnasiz_ihalesiz_istegi_degil():
    assert ajan.alim_temizle({"alim": "ihalesiz"}, "istisnasız ihaleler")[0] == {}
    assert ajan.alim_temizle({"alim": "ihale"}, "istisnasız ihaleler")[0] == {"alim": "ihale"}


def test_ihalesiz_blogu_tl_notu():
    assert "sadece TL" in araclar.sonuc_istatistigi(konu="ilaç")["ihalesiz"]["not"]


@pytest.mark.parametrize("soru,beklenen", [("son 3 g içinde", {}), ("4734 3/g alımları", {"alim": "ihalesiz"}),
                                          ("3-g ile yapılan alımlar", {"alim": "ihalesiz"}), ("3g alımları", {"alim": "ihalesiz"})])
def test_3g_baglamli(soru, beklenen):
    assert ajan.alim_temizle({"alim": "ihalesiz"}, soru)[0] == beklenen
