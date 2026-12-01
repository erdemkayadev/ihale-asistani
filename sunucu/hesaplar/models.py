"""Kullanıcı modeli: giriş e-postayla (kullanıcı adı yok). Her hesap tek; firmada birden çok kişi aynı hesabı kullanabilir."""
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager   # şifre altyapısı
from django.contrib.auth.models import PermissionsMixin                       # yönetim paneli izinleri
from django.db import models                                                  # alanlar
from django.utils import timezone                                             # kayıt zamanı

from ortak.models import TabanModel                                           # UUID + zaman alanları


class KullaniciYoneticisi(BaseUserManager):
    """create_user / create_superuser: e-postayı küçük harfe çevirir."""
    use_in_migrations = True

    def _olustur(self, email, password, **alanlar):
        if not email:
            raise ValueError("E-posta zorunlu.")
        email = self.normalize_email(email).lower()                   # "Ali@X.com" -> "ali@x.com"
        kullanici = self.model(email=email, **alanlar)
        kullanici.set_password(password)                              # argon2 özeti
        kullanici.save(using=self._db)
        return kullanici

    def create_user(self, email, password=None, **alanlar):
        alanlar.setdefault("is_staff", False)
        alanlar.setdefault("is_superuser", False)
        return self._olustur(email, password, **alanlar)

    def create_superuser(self, email, password=None, **alanlar):
        alanlar.update(is_staff=True, is_superuser=True)              # panele girer, her izni var
        return self._olustur(email, password, **alanlar)


class Kullanici(TabanModel, AbstractBaseUser, PermissionsMixin):
    """Hesap. Sohbetler, şartnameler, soru hakkı bu hesaba aittir."""
    email = models.EmailField("e-posta", max_length=254, unique=True)   # giriş adı (her kayıtta küçük harfe çevrilir)
    ad = models.CharField("ad", max_length=150, blank=True)           # görünen ad (isteğe bağlı)
    firma_adi = models.CharField("firma adı", max_length=200, blank=True)   # sadece gösterim
    is_active = models.BooleanField("aktif", default=True)            # pasif hesap giriş yapamaz
    is_staff = models.BooleanField("yönetici", default=False)         # yönetim paneline girer
    date_joined = models.DateTimeField("katılma", default=timezone.now)

    objects = KullaniciYoneticisi()
    USERNAME_FIELD = "email"                                          # giriş e-postayla
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []                                              # createsuperuser sadece e-posta + şifre sorar

    class Meta:
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()               # her kayıtta küçük harf (panelden de)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email
