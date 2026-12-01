"""Test ayarları: hızlı şifre özeti, e-postalar bellekte."""
from .taban import *                                                  # noqa: F401,F403  ortak ayarlar

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"       # mail.outbox'tan okunur
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]   # testte de argon2 (test bunu doğrular)
MEDIA_ROOT = SUNUCU / "medya_test"                                    # testte yüklenen dosyalar ayrı klasörde
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]                # statik dosyaları Django sunar (derleme yok)
