"""gunicorn giriş noktası. Çalışma klasörü proje kökü olmalı (Docker WORKDIR)."""
import os                                                             # ortam değişkeni
import sys                                                            # import yolu

SUNUCU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # sunucu klasörü
PROJE_KOKU = os.path.dirname(SUNUCU)                                  # proje kökü
os.chdir(PROJE_KOKU)                                                  # çekirdek göreli yollar
sys.path[:0] = [SUNUCU, PROJE_KOKU]                                   # uygulamalar + çekirdek
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ayarlar.uretim")     # sunucuda üretim ayarı

from django.core.wsgi import get_wsgi_application                     # noqa: E402

application = get_wsgi_application()
