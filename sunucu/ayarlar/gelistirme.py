"""Geliştirme ayarları (yerel bilgisayar)."""
from .taban import *                                                  # noqa: F401,F403  ortak ayarlar

DEBUG = True                                                          # ayrıntılı hata sayfası
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"      # e-postalar terminale yazılır
