"""Rastgele fark avı (K4). Varsayılan 300 örnek/araç (hızlı); FARK_AVI_ORNEK=20000 ile derin koşu. Model yok.
Fark bulunursa: fark_avi_raporu.md'de en küçük girdi + sınıf; o girdi testler/fark_avi_bulunanlar.py'ye kalıcı eklenir."""
import pytest

pytest.skip("EMEKLİ (Erdem kararı, 2026-12-04): PostgreSQL donmuş SQLite arşiviyle karşılaştırılıyordu; bülten okuyucu düzeltmesiyle 351 dosya yeniden yazıldı, iki kaynak bilerek farklı. Dosya iz için duruyor.", allow_module_level=True)   # K3/K4 emekli
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

import araclar
import fark_avi
import firma
import veri

AYAR = settings(max_examples=fark_avi.ORNEK, deadline=None, derandomize=False,
                suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large, HealthCheck.filter_too_much])


@pytest.fixture(scope="module", autouse=True)
def iki_kaynak_hazir():
    try:
        veri.kaynak_sec("postgres")
        veri.sorgu("SELECT 1 FROM sonuclar LIMIT 1 /* sira: kume */")
    except Exception:
        pytest.skip("ihale_api.bulten yok (önce python bulten_tasi.py)")
    fark_avi.hazirla()
    yield
    veri.kaynak_sec("sqlite")


KELIMELER = None
ALIM_ST = st.sampled_from([None, None, "hepsi", "ihale", "ihalesiz"])     # ihalesiz alımlar (2026-12-02)


def _kelimeler():
    global KELIMELER
    if KELIMELER is None:
        KELIMELER = fark_avi.veri_kelimeleri()
    return KELIMELER


def _ayni(ad, fonk, **k):
    a, b = fark_avi.iki_kaynakta(fonk, **k)
    if a != b:
        fark_avi.raporla(ad, k, a, b)
    assert a == b, f"{ad} {k}: {fark_avi.sinifla(a, b)}"


def _filtre_st():
    return st.fixed_dictionaries({}, optional={"tur": fark_avi.tur_st, "usul": fark_avi.usul_st, "il": fark_avi.il_st(),
                                               "konu": fark_avi.konu_st(_kelimeler()), "haric": fark_avi.konu_st(_kelimeler()),
                                               "idare": st.sampled_from(["belediye", "SAĞLIK", "universite", "il özel", "x"])})


@AYAR
@given(st.data())
def test_sonuc_istatistigi(data):
    k = data.draw(_filtre_st())
    bas, son = data.draw(fark_avi.donem_st)
    alim = data.draw(ALIM_ST)
    _ayni("sonuc_istatistigi", araclar.sonuc_istatistigi, **k, baslangic=bas, bitis=son, alim=alim)


@AYAR
@given(st.data())
def test_sonuc_listesi(data):
    k = data.draw(_filtre_st())
    bas, son = data.draw(fark_avi.donem_st)
    sirala = data.draw(st.sampled_from(["yeni", "bedel", "yaklasik_maliyet", None]))
    yk = data.draw(st.one_of(st.none(), st.sampled_from(["ltd", "anonim", "İNŞAAT", "gida", "temizlik", "ı"])))
    alim = data.draw(ALIM_ST)
    _ayni("sonuc_listesi", araclar.sonuc_listesi, **k, baslangic=bas, bitis=son, sirala=sirala, yuklenici=yk, alim=alim)


@AYAR
@given(st.data())
def test_firma_siralamasi(data):
    k = data.draw(_filtre_st())
    bas, son = data.draw(fark_avi.donem_st)
    alim = data.draw(ALIM_ST)
    _ayni("firma_siralamasi", araclar.firma_siralamasi, **k, baslangic=bas, bitis=son, alim=alim)


@AYAR
@given(st.data())
def test_acik_ihaleler(data):
    _ayni("acik_ihaleler", araclar.acik_ihaleler, **data.draw(_filtre_st()))


@AYAR
@given(st.data())
def test_firma_profili(data):
    kelime = data.draw(st.sampled_from(fark_avi.firma_kelimeleri()).flatmap(fark_avi._bozuk))
    il = data.draw(fark_avi.il_st())
    tur = data.draw(st.sampled_from([None, "Mal", "Hizmet", "Yapım"]))
    konu = data.draw(st.one_of(st.none(), st.sampled_from(_kelimeler()[:40])))
    _ayni("firma_profili", firma.firma_profili, firma=kelime, il=il, tur=tur, konu=konu)


@AYAR
@given(st.data())
def test_eslestir(data):
    kelime = data.draw(st.sampled_from(fark_avi.firma_kelimeleri()).flatmap(fark_avi._bozuk))
    _ayni("eslestir", firma.eslestir, aranan=kelime)
