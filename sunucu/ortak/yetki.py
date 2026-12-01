"""API kimlik doğrulaması ve ortak hata biçimi: {"kod": ..., "mesaj": ...}."""
from django.http import JsonResponse                                  # JSON yanıt
from allauth.headless.contrib.ninja.security import XSessionTokenAuth # allauth oturum tokenı (X-Session-Token)


class Oturum(XSessionTokenAuth):
    """X-Session-Token geçerliyse request.auth = Kullanici; değilse 401 (bizim biçimimizle, api.py'de)."""


oturum = Oturum()                                                     # bütün uçların varsayılan kimlik doğrulaması


class ApiHatasi(Exception):
    """Uçlardan fırlatılır; api.py bunu {"kod", "mesaj"} yanıtına çevirir."""
    def __init__(self, kod, mesaj, durum):
        super().__init__(mesaj)
        self.kod, self.mesaj, self.durum = kod, mesaj, durum          # makine kodu, sade Türkçe mesaj, HTTP kodu


def hata(kod, mesaj, durum):
    """Hata yanıtı üretir."""
    return JsonResponse({"kod": kod, "mesaj": mesaj}, status=durum)


def bulunamadi():
    """Başka hesabın kaydı da 'yok' görünür (varlığı sızdırılmaz)."""
    return ApiHatasi("bulunamadi", "Kayıt bulunamadı.", 404)
