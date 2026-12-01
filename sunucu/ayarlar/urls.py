"""Adres tablosu."""
from django.contrib import admin                                      # yönetim paneli
from django.urls import path                                          # adres tanımı

urlpatterns = [
    path("yonetim/", admin.site.urls),                                # yönetim paneli (varsayılan /admin değil)
]
