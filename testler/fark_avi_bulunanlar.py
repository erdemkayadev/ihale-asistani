"""Fark avında (K4) bulunan en küçük örnekler: kalıcı regresyon testi. Her biri önce burada BAŞARISIZ olur, sonra
düzeltilir. Yeni örnek: ORNEKLER'e (araç, girdi) ekle."""
import pytest

import araclar
import fark_avi
import firma
import veri

ORNEKLER = [                                                          # (araç adı, girdi) — fark avının bulduğu en küçük örnekler
]


@pytest.mark.parametrize("ad, girdi", ORNEKLER)
def test_bulunan_ornek(ad, girdi):
    try:
        veri.kaynak_sec("postgres")
        veri.sorgu("SELECT 1 FROM sonuclar LIMIT 1 /* sira: kume */")
    except Exception:
        pytest.skip("ihale_api.bulten yok")
    fark_avi.hazirla()
    fonk = getattr(firma, ad) if ad in ("firma_profili", "eslestir") else getattr(araclar, ad)
    a, b = fark_avi.iki_kaynakta(fonk, **girdi)
    assert a == b, fark_avi.sinifla(a, b)
