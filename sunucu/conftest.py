"""pytest başlangıcı: çekirdek modüller için çalışma klasörü proje kökü, import yolu kök + sunucu."""
import os                                                             # klasör
import sys                                                            # import yolu

SUNUCU = os.path.dirname(os.path.abspath(__file__))                   # sunucu klasörü
PROJE_KOKU = os.path.dirname(SUNUCU)                                  # proje kökü
os.chdir(PROJE_KOKU)                                                  # çekirdek göreli yolları kökten okur
sys.path[:0] = [SUNUCU, PROJE_KOKU]                                   # uygulamalar ve çekirdek

import pytest                                                         # noqa: E402  test araçları


@pytest.fixture(autouse=True)
def _onbellek_temiz():
    """Her test temiz önbellekle başlar (allauth hız sınırları testler arasında birikmesin)."""
    from django.core.cache import cache                               # varsayılan önbellek (hız sınırı sayaçları)
    cache.clear()
    yield
    cache.clear()
