"""Yönetim panelinde kullanıcılar."""
from django.contrib import admin                                      # panel
from django.contrib.auth.admin import UserAdmin                       # şifre değiştirme formu vb.

from .models import Kullanici


@admin.register(Kullanici)
class KullaniciAdmin(UserAdmin):
    ordering = ("-olusturma",)                                        # yeni önce
    list_display = ("email", "ad", "firma_adi", "is_active", "olusturma")
    search_fields = ("email", "ad", "firma_adi")
    list_filter = ("is_active", "is_staff")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Bilgiler", {"fields": ("ad", "firma_adi")}),
        ("Yetki", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = ((None, {"fields": ("email", "password1", "password2")}),)   # panelden yeni kullanıcı
