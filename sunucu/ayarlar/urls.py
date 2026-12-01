"""Adres tablosu."""
from django.contrib import admin                                      # yönetim paneli
from django.urls import include, path                                 # adres tanımı

from api import api                                                   # /api/v1 uçları

urlpatterns = [
    path("yonetim/", admin.site.urls),                                # yönetim paneli (varsayılan /admin değil)
    path("_allauth/", include("allauth.headless.urls")),              # kayıt, giriş, kodla doğrulama, şifre sıfırlama
    path("api/v1/", api.urls),                                        # bizim API
]
