"""Panelde şartname içerikleri (durum) ve yüklemeler."""
from django.contrib import admin                                      # panel

from .models import BelgeIcerik, BelgeYukleme


@admin.register(BelgeIcerik)
class BelgeIcerikAdmin(admin.ModelAdmin):
    list_display = ("sha256", "uzanti", "sayfa", "durum", "tam", "olusturma")
    list_filter = ("durum", "tam")
    exclude = ("kayit",)                                              # büyük JSON panelde gösterilmez


@admin.register(BelgeYukleme)
class BelgeYuklemeAdmin(admin.ModelAdmin):
    list_display = ("ad", "kullanici", "olusturma", "silindi")

    def get_queryset(self, request):
        return BelgeYukleme.tum.select_related("kullanici")
