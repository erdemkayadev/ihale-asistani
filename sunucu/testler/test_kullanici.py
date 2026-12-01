"""Kullanıcı modeli: e-posta ile giriş, küçük harf, benzersiz, argon2."""
import pytest
from django.contrib.auth import get_user_model                        # ayardaki kullanıcı modeli
from django.db import IntegrityError                                  # benzersizlik ihlali

pytestmark = pytest.mark.django_db                                    # her test kendi veritabanı işleminde


def test_ozel_model():
    assert get_user_model()._meta.label == "hesaplar.Kullanici"       # AUTH_USER_MODEL doğru


def test_email_kucuk_harf():
    u = get_user_model().objects.create_user(email="Ali@X.com", password="Gizli-sifre-123")
    assert u.email == "ali@x.com"                                     # büyük harf küçüldü


def test_email_benzersiz():
    get_user_model().objects.create_user(email="ali@x.com", password="Gizli-sifre-123")
    with pytest.raises(IntegrityError):                               # aynı adres (harf farkı önemsiz) ikinci kez olmaz
        get_user_model().objects.create_user(email="ALI@x.com", password="Gizli-sifre-123")


def test_sifre_argon2():
    u = get_user_model().objects.create_user(email="a@x.com", password="Gizli-sifre-123")
    assert u.password.startswith("argon2") and u.check_password("Gizli-sifre-123")


def test_superuser():
    u = get_user_model().objects.create_superuser(email="yon@x.com", password="Gizli-sifre-123")
    assert u.is_staff and u.is_superuser and u.is_active


def test_uuid_ve_alanlar():
    u = get_user_model().objects.create_user(email="b@x.com", password="Gizli-sifre-123", ad="Ayşe", firma_adi="Yıldız")
    assert len(str(u.pk)) == 36 and u.ad == "Ayşe" and u.firma_adi == "Yıldız"
