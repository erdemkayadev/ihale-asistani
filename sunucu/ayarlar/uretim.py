"""Üretim ayarları (sunucu). Ayrıntılar Görev 11'de."""
from .taban import *                                                  # noqa: F401,F403  ortak ayarlar

SECRET_KEY = env("DJANGO_SECRET_KEY")                                 # üretimde .env'de ZORUNLU (yoksa başlamaz)
DEBUG = False
