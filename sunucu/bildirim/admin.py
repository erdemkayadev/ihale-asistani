"""Panelde takip, olay, bildirim."""
from django.contrib import admin

from .models import Bildirim, Olay, Takip


@admin.register(Takip)
class TakipAdmin(admin.ModelAdmin):
    list_display = ("kullanici", "tur", "aktif", "olusturma")
    list_filter = ("tur", "aktif")


@admin.register(Olay)
class OlayAdmin(admin.ModelAdmin):
    list_display = ("tur", "anahtar", "olusturma")
    search_fields = ("anahtar",)


@admin.register(Bildirim)
class BildirimAdmin(admin.ModelAdmin):
    list_display = ("kullanici", "olay", "kanal", "durum", "okundu")
    list_filter = ("kanal", "durum")
