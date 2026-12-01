#!/usr/bin/env python
"""Django yönetim komutu. Çekirdek göreli yollar kullandığı için (ihaleler.db, .env) çalışma klasörü proje köküdür."""
import os                                                             # klasör ve ortam değişkeni
import sys                                                            # import yolu

SUNUCU = os.path.dirname(os.path.abspath(__file__))                   # .../ihale-asistani/sunucu
PROJE_KOKU = os.path.dirname(SUNUCU)                                  # .../ihale-asistani (çekirdek modüller burada)

if __name__ == "__main__":
    os.chdir(PROJE_KOKU)                                              # çekirdek "ihaleler.db" ve ".env"i kökte arar
    sys.path[:0] = [SUNUCU, PROJE_KOKU]                               # Django uygulamaları + çekirdek import edilebilsin
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ayarlar.gelistirme")   # varsayılan: geliştirme ayarı
    from django.core.management import execute_from_command_line      # Django komutları
    execute_from_command_line(sys.argv)
