"""Kanıt testinin hızlı sürümü (K3): gerçek ihale_api.bulten ile SQLite aynı çıktıyı veriyor mu? Model yok.
Tam koşu: python veri_kanit_testi.py (1.600 çağrı + 500 firma)."""
import pytest

pytest.skip("EMEKLİ (Erdem kararı, 2026-12-04): PostgreSQL donmuş SQLite arşiviyle karşılaştırılıyordu; bülten okuyucu düzeltmesiyle 351 dosya yeniden yazıldı, iki kaynak bilerek farklı. Dosya iz için duruyor.", allow_module_level=True)   # K3/K4 emekli

import veri
import veri_kanit_testi


@pytest.fixture(scope="module")
def bulten_var():
    try:
        veri.kaynak_sec("postgres")
        veri.sorgu("SELECT 1 FROM sonuclar LIMIT 1 /* sira: kume */")
    except Exception:
        pytest.skip("ihale_api.bulten yok (önce python bulten_tasi.py)")
    finally:
        veri.kaynak_sec("sqlite")


def test_kanit_hizli(bulten_var):
    sonuc = veri_kanit_testi.kanit(150, 30)
    assert sonuc.fark_sayisi == 0, [(ad, k) for ad, k, _, _ in sonuc.farklar]
    assert sonuc.pg_tekrar_farki == []
