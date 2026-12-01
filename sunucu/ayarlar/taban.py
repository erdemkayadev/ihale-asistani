"""Ortak Django ayarları. Gizli değerler proje kökündeki .env'den okunur (asla koda yazılmaz)."""
import os                                                             # yol işlemleri
from pathlib import Path                                              # klasör yolları

import environ                                                        # .env okuma (django-environ)

SUNUCU = Path(__file__).resolve().parent.parent                       # sunucu klasörü
PROJE_KOKU = SUNUCU.parent                                            # proje kökü (.env, ihaleler.db burada)

env = environ.Env()                                                   # ortam değişkeni okuyucu
environ.Env.read_env(PROJE_KOKU / ".env")                             # .env (yoksa sessiz geçer)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="gelistirme-anahtari-uretimde-kullanilmaz")   # üretimde .env zorunlu
DEBUG = env.bool("DJANGO_DEBUG", default=False)                       # varsayılan kapalı
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])   # izinli alan adları


def _veritabani_adresi():
    """API veritabanı: API_VERITABANI_URL; yoksa mevzuat bağlantısındaki (PG_URL) sunucuda 'ihale_api' veritabanı."""
    adres = env("API_VERITABANI_URL", default=None)
    if adres:
        return adres
    pg = env("PG_URL")                                                # aynı PostgreSQL sunucusu
    return pg.rsplit("/", 1)[0] + "/ihale_api"                        # sadece veritabanı adı değişir


DATABASES = {"default": env.db_url_config(_veritabani_adresi())}      # PostgreSQL
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"                  # (modellerimiz UUID kullanır)

INSTALLED_APPS = [
    "django.contrib.admin",                                           # yönetim paneli
    "django.contrib.auth",                                            # kimlik altyapısı
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ortak",                                                          # ortak taban model, yetki yardımcıları
    "hesaplar",                                                       # kullanıcı modeli
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",                  # güvenlik başlıkları
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "ayarlar.urls"                                         # adres tablosu
WSGI_APPLICATION = "ayarlar.wsgi.application"                         # gunicorn giriş noktası
AUTH_USER_MODEL = "hesaplar.Kullanici"                                # özel kullanıcı modeli (ilk migration'dan önce)

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",     # sadece yönetim paneli ve e-posta için
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",               # en güçlü: yeni şifreler bununla
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",               # yedek (eski özetleri okumak için)
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},   # e-postaya benzemesin
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},           # "12345678" gibi olmasın
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},          # sadece rakam olmasın
]

LANGUAGE_CODE = "tr"                                                  # Türkçe mesajlar
TIME_ZONE = "Europe/Istanbul"                                         # tüm hesaplar İstanbul saatiyle
USE_I18N = True
USE_TZ = True                                                         # veritabanında UTC, gösterimde İstanbul

STATIC_URL = "statik/"                                                # yönetim paneli dosyaları
STATIC_ROOT = SUNUCU / "statik"
MEDIA_ROOT = Path(env("API_MEDYA_KLASORU", default=str(SUNUCU / "medya")))   # yüklenen şartnameler (web'den sunulmaz)
