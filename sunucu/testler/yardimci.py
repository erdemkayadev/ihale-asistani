"""Testlerde ortak yardımcılar: kayıt + kodla doğrulama + giriş -> oturum tokenı."""
import re                                                             # e-postadaki 6 haneli kodu bulmak için

from django.core import mail                                          # gönderilen e-postalar (locmem)

KOK = "/_allauth/app/v1"                                              # allauth headless "app" istemcisi uçları
SIFRE = "Guclu-sifre-2026"                                            # testlerde kullanılan şifre


def son_kod():
    """Son gönderilen e-postadaki 6 haneli kodu döner."""
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)


def kayit_ol(client, email, sifre=SIFRE):
    """Kayıt olur ve e-postadaki kodla doğrular. Döner: oturum tokenı (giriş yapılmış)."""
    r = client.post(f"{KOK}/auth/signup", {"email": email, "password": sifre}, content_type="application/json")
    token = r.json()["meta"]["session_token"]                         # doğrulama bekleyen oturum
    r = client.post(f"{KOK}/auth/email/verify", {"key": son_kod()}, content_type="application/json",
                    HTTP_X_SESSION_TOKEN=token)
    assert r.status_code == 200, r.content                            # doğrulandı ve giriş yapıldı
    return r.json()["meta"]["session_token"]


def giris(client, email, sifre=SIFRE):
    """Giriş yapar. Döner: (durum kodu, oturum tokenı ya da None)."""
    r = client.post(f"{KOK}/auth/login", {"email": email, "password": sifre}, content_type="application/json")
    meta = r.json().get("meta", {})
    return r.status_code, meta.get("session_token")


def api(client, yontem, yol, token=None, **veri):
    """Kendi API'mize istek. yontem: get/post/patch/delete."""
    ek = {"HTTP_X_SESSION_TOKEN": token} if token else {}
    if yontem == "get":
        return client.get(f"/api/v1{yol}", **ek)
    return getattr(client, yontem)(f"/api/v1{yol}", veri, content_type="application/json", **ek)
