"""pytest başlangıcı: çekirdek modüller için çalışma klasörü proje kökü, import yolu kök + sunucu."""
import os                                                             # klasör
import sys                                                            # import yolu

SUNUCU = os.path.dirname(os.path.abspath(__file__))                   # sunucu klasörü
PROJE_KOKU = os.path.dirname(SUNUCU)                                  # proje kökü
os.chdir(PROJE_KOKU)                                                  # çekirdek göreli yolları kökten okur
sys.path[:0] = [SUNUCU, PROJE_KOKU]                                   # uygulamalar ve çekirdek
