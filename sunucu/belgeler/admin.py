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
    """Dosya adı ("X Hastanesi temizlik ihalesi") kullanıcının işi hakkında bilgi verir: sadece içerik izniyle."""

    def get_queryset(self, request):
        return BelgeYukleme.tum.select_related("kullanici")

    def get_list_display(self, request):
        temel = ("id", "kullanici", "olusturma", "silindi")
        return ("ad",) + temel if request.user.has_perm("sohbet.metin_gor") else temel

    def get_fields(self, request, obj=None):
        temel = ["kullanici", "icerik", "olusturma", "silindi"]
        return ["ad"] + temel if request.user.has_perm("sohbet.metin_gor") else temel

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj)
