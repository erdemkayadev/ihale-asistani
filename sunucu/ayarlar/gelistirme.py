"""Geliştirme ayarları (yerel bilgisayar)."""
from .taban import *                                                  # noqa: F401,F403  ortak ayarlar

DEBUG = True                                                          # ayrıntılı hata sayfası
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"      # e-postalar terminale yazılır
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]                # statik dosyaları Django sunar (derleme yok)
