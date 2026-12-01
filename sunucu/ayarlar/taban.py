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
    "allauth",                                                        # kimlik: kayıt, giriş, doğrulama
    "allauth.account",
    "allauth.headless",                                               # arayüzsüz (API) kimlik uçları
    "allauth.usersessions",                                           # oturum kaydı (token iptali)
    "ninja",                                                          # API çatısı
    "corsheaders",                                                    # web sitesinden (başka alan adı) istek izni
    "procrastinate.contrib.django",                                   # iş kuyruğu (PostgreSQL üzerinde)
    "ortak",                                                          # ortak taban model, yetki yardımcıları
    "hesaplar",                                                       # kullanıcı modeli
    "tuketim",                                                        # model kullanımı, maliyet, kota
    "sohbet",                                                         # sohbetler ve mesajlar
    "belgeler",                                                       # şartnameler (ortak önbellek)
    "bildirim",                                                       # takip, olay, bildirim
]

MIDDLEWARE = [
    "ortak.izleme.IstekKaydi",                                        # istek kimliği + kayıt (gövdesiz)
    "django.middleware.security.SecurityMiddleware",                  # güvenlik başlıkları
    "whitenoise.middleware.WhiteNoiseMiddleware",                     # panel CSS/JS dosyaları (nginx gerekmeden)
    "corsheaders.middleware.CorsMiddleware",                          # CORS (CommonMiddleware'den önce)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",                   # allauth akış durumu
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

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",                      # yönetim paneli girişi
    "allauth.account.auth_backends.AuthenticationBackend",            # e-posta + şifre girişi
]

# ---------- allauth: sadece API (headless), e-posta ile giriş, 6 haneli KOD ile doğrulama ve şifre sıfırlama ----------
HEADLESS_ONLY = True                                                  # allauth'un kendi HTML sayfaları yok
HEADLESS_CLIENTS = ("app",)                                           # web ve mobil aynı: X-Session-Token başlığı
ACCOUNT_LOGIN_METHODS = {"email"}                                     # kullanıcı adı yok
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]                      # kayıtta sadece e-posta + şifre
ACCOUNT_USER_MODEL_USERNAME_FIELD = None                              # modelde username alanı yok
ACCOUNT_UNIQUE_EMAIL = True                                           # bir e-postaya bir hesap
ACCOUNT_EMAIL_VERIFICATION = "mandatory"                              # doğrulamadan giriş yok
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True                     # bağlantı değil kod
ACCOUNT_PASSWORD_RESET_BY_CODE_ENABLED = True                         # şifre sıfırlama da kodla
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True                            # doğrulayınca giriş yapılmış olur
ACCOUNT_PREVENT_ENUMERATION = True                                    # "bu e-posta kayıtlı mı" sızdırılmaz
ALLAUTH_USER_CODE_FORMAT = {"numeric": True, "length": 6, "dashed": False}   # "482913" biçimi
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[İhale Asistanı] "                    # e-posta konusu
USERSESSIONS_TRACK_ACTIVITY = True                                    # oturum son kullanım zamanı

VARSAYILAN_KOTA = (300, 30, None)                                     # aylık soru, belge, maliyet USD (None = sınırsız)

# ---------- iş kuyruğu (procrastinate) ----------
PROCRASTINATE_IMPORT_PATHS = ["isler"]                                # görevler sunucu/isler.py'de
GECMIS_MESAJ = 6                                                      # modele giden son mesaj sayısı (app.py ile aynı)
SORU_UZUNLUGU = 500                                                   # soru en çok bu kadar karakter (app.py ile aynı)

TAKILI_DAKIKA = 10                                                    # bu kadar dakika bekleyen cevap hata sayılır
KALICI_SILME_GUN = 30                                                 # silinen kayıtlar bu kadar gün sonra kalıcı silinir

HIZ_SORU = "10/m"                                                     # kullanıcı başına dakikada en çok 10 soru
HIZ_BELGE = "10/m"                                                    # kullanıcı başına dakikada en çok 10 yükleme
CORS_ALLOWED_ORIGINS = env.list("CORS_IZINLI", default=[])            # web sitesi adresleri (üretimde .env)
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS                           # yönetim paneli formları için
CORS_ALLOW_HEADERS = ("accept", "content-type", "x-session-token")    # API başlıkları

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"duz": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"konsol": {"class": "logging.StreamHandler", "formatter": "duz"}},
    "loggers": {
        "istek": {"handlers": ["konsol"], "level": "INFO", "propagate": False},       # istek satırları
        "sohbet": {"handlers": ["konsol"], "level": "INFO", "propagate": False},      # işçi hataları
        "belgeler": {"handlers": ["konsol"], "level": "INFO", "propagate": False},
    },
    "root": {"handlers": ["konsol"], "level": "WARNING"},
}

WEB_ADRES = env("WEB_ADRES", default="https://ihaleasistani.com.tr")  # web sitesi (e-postadaki bağlantılar için)
HEADLESS_FRONTEND_URLS = {                                            # allauth e-postalarında kullanılır; yoksa 500 verir
    "account_signup": f"{WEB_ADRES}/kayit",                           # "bu e-postayla hesap yok/zaten var" e-postası
    "account_confirm_email": f"{WEB_ADRES}/eposta-dogrula/{{key}}",
    "account_reset_password": f"{WEB_ADRES}/sifre-sifirla",
    "account_reset_password_from_key": f"{WEB_ADRES}/sifre-sifirla/{{key}}",
}
TAKILI_BELGE_DAKIKA = 30                                              # bu kadar süredir işlenen şartname takılı sayılır
