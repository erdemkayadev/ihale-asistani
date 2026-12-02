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
                                         "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME"}
    assert set(araclar.REKABETLI) | set(araclar.IHALESIZ) == set(araclar.ALIM_TURLERI)


def test_oran_ihalesiz_yok():
    assert araclar._oran(_satir(sozlesme_bedeli=90, yaklasik_maliyet=100)) == (None, "ihalesiz")   # aralıkta olsa da yok
    assert araclar._oran(_satir(sozlesme_bedeli=90, yaklasik_maliyet=100,
                                ilan_turu="ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME"))[0] == 0.9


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
    assert s["oran_ortanca_yuzde"] is None and s["sozlesme_sayisi"] == 0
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


@pytest.mark.parametrize("soru", ["sadece ihale yoluyla alınanlar", "istisna hariç", "ihaleyle alınanlar"])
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
