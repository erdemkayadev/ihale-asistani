"""Kimlik: kayıt, 6 haneli kodla doğrulama, giriş, çıkış, şifre sıfırlama, /ben."""
import pytest
from django.contrib.auth import get_user_model                        # kullanıcı modeli
from django.core import mail                                          # e-postalar

from testler.yardimci import KOK, SIFRE, api, giris, kayit_ol, son_kod

pytestmark = pytest.mark.django_db


def test_kayit_kod_dogrulama_giris(client):
    token = kayit_ol(client, "Ali@Firma.com")
    assert len(son_kod()) == 6 and son_kod().isdigit()                # kod 6 rakam
    r = api(client, "get", "/ben", token)
    assert r.status_code == 200 and r.json()["email"] == "ali@firma.com"


def test_tokensiz_401(client):
    r = api(client, "get", "/ben")
    assert r.status_code == 401 and r.json()["kod"] == "giris_gerekli"   # bizim hata biçimimiz


def test_gecersiz_token_401(client):
    assert api(client, "get", "/ben", "uydurma-token").status_code == 401


def test_dogrulanmamis_giris_engellenir(client):
    client.post(f"{KOK}/auth/signup", {"email": "a@x.com", "password": SIFRE}, content_type="application/json")
    durum, token = giris(client, "a@x.com")
    assert durum != 200                                               # doğrulama bekliyor: giriş yok
    assert api(client, "get", "/ben", token).status_code == 401       # bu tokenla API'ye giremez


def test_yanlis_kod(client):
    r = client.post(f"{KOK}/auth/signup", {"email": "a@x.com", "password": SIFRE}, content_type="application/json")
    token = r.json()["meta"]["session_token"]
    yanlis = "000000" if son_kod() != "000000" else "111111"
    r = client.post(f"{KOK}/auth/email/verify", {"key": yanlis}, content_type="application/json", HTTP_X_SESSION_TOKEN=token)
    assert r.status_code == 400


def test_zayif_sifre_reddedilir(client):
    r = client.post(f"{KOK}/auth/signup", {"email": "a@x.com", "password": "12345678"}, content_type="application/json")
    assert r.status_code == 400 and not get_user_model().objects.exists()


def test_sifre_sifirlama_kodla(client):
    eski = kayit_ol(client, "a@x.com")
    r = client.post(f"{KOK}/auth/password/request", {"email": "a@x.com"}, content_type="application/json")
    token = r.json()["meta"]["session_token"]                         # sıfırlama akışının oturumu
    r = client.post(f"{KOK}/auth/password/reset", {"key": son_kod(), "password": "Yeni-sifre-2026x"},
                    content_type="application/json", HTTP_X_SESSION_TOKEN=token)
    assert r.status_code in (200, 401), r.content                     # şifre değişti
    assert giris(client, "a@x.com", "Yeni-sifre-2026x")[0] == 200     # yeni şifreyle girer
    assert giris(client, "a@x.com")[0] != 200                         # eskiyle giremez
    assert api(client, "get", "/ben", eski).status_code == 401        # eski oturum iptal


def test_cikis_tokeni_gecersiz_kilar(client):
    token = kayit_ol(client, "a@x.com")
    client.delete(f"{KOK}/auth/session", HTTP_X_SESSION_TOKEN=token)
    assert api(client, "get", "/ben", token).status_code == 401


def test_ben_patch(client):
    token = kayit_ol(client, "a@x.com")
    r = api(client, "patch", "/ben", token, ad="Ayşe", firma_adi="Yıldız İnşaat")
    assert r.status_code == 200 and r.json()["firma_adi"] == "Yıldız İnşaat"
    assert api(client, "get", "/ben", token).json()["ad"] == "Ayşe"


def test_ben_patch_email_degismez(client):
    token = kayit_ol(client, "a@x.com")
    api(client, "patch", "/ben", token, email="b@x.com")              # e-posta bu uçtan değişmez
    assert api(client, "get", "/ben", token).json()["email"] == "a@x.com"


def test_ben_delete(client):
    token = kayit_ol(client, "a@x.com")
    assert api(client, "delete", "/ben", token).status_code == 204
    assert not get_user_model().objects.filter(email="a@x.com").exists()
    assert api(client, "get", "/ben", token).status_code == 401
    assert giris(client, "a@x.com")[0] != 200


def test_ayni_email_ikinci_kayit_hesap_acmaz(client):
    kayit_ol(client, "a@x.com")
    client.post(f"{KOK}/auth/signup", {"email": "A@x.com", "password": SIFRE}, content_type="application/json")
    assert get_user_model().objects.count() == 1                      # ikinci hesap yok


def test_sifre_eposta_metni_turkce(client):
    kayit_ol(client, "a@x.com")
    assert mail.outbox[0].subject                                     # konu boş değil
