"""Üretim ayarları (sunucu). Gizli değerler .env'den; eksikse uygulama başlamaz."""
from .taban import *                                                  # noqa: F401,F403  ortak ayarlar
from .taban import env

SECRET_KEY = env("DJANGO_SECRET_KEY")                                 # ZORUNLU (yoksa başlamaz)
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")                      # ZORUNLU: api alan adı

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")         # HTTPS'i önündeki sunucu (nginx) sonlandırır
SECURE_SSL_REDIRECT = env.bool("HTTPS_YONLENDIR", default=True)       # http -> https
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365                              # tarayıcı 1 yıl sadece https kullansın
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True                                          # çerezler sadece https
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache",   # hız sınırı sayaçları bütün
                      "LOCATION": "onbellek"}}                                     # süreçlerde ortak (createcachetable)

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"         # doğrulama/sıfırlama kodları
EMAIL_HOST = env("EPOSTA_SUNUCU", default="")
EMAIL_PORT = env.int("EPOSTA_PORT", default=587)
EMAIL_HOST_USER = env("EPOSTA_KULLANICI", default="")
EMAIL_HOST_PASSWORD = env("EPOSTA_SIFRE", default="")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env("EPOSTA_GONDEREN", default="İhale Asistanı <bildirim@localhost>")

ALLAUTH_TRUSTED_PROXY_COUNT = env.int("GUVENILIR_PROXY", default=1)   # nginx: gerçek istemci IP'si X-Forwarded-For'dan
