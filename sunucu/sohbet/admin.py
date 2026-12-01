"""Panelde sohbetler ve mesajlar. Mesaj METNİ ve cevap verisi sadece 'metin_gor' izni olana görünür (KVKK)."""
from django.contrib import admin                                      # panel

from .models import Mesaj, Sohbet


@admin.register(Sohbet)
class SohbetAdmin(admin.ModelAdmin):
    list_display = ("id", "kullanici", "baslik", "olusturma", "silindi")
    list_filter = ("silindi",)
    readonly_fields = ("kullanici", "belge")

    def get_queryset(self, request):
        return Sohbet.tum.select_related("kullanici")                 # silinenler de görünsün

    def get_list_display(self, request):
        if request.user.has_perm("sohbet.metin_gor"):
            return self.list_display
        return ("id", "kullanici", "olusturma", "silindi")            # başlık da soru metninden gelir


@admin.register(Mesaj)
class MesajAdmin(admin.ModelAdmin):
    list_filter = ("durum", "rol")
    list_select_related = ("sohbet__kullanici",)

    def _metin_izni(self, request):
        return request.user.has_perm("sohbet.metin_gor")

    def get_list_display(self, request):
        temel = ("id", "rol", "durum", "hata_kodu", "sure_ms", "olusturma")
        return temel + ("metin",) if self._metin_izni(request) else temel

    def get_fields(self, request, obj=None):
        temel = ["sohbet", "rol", "durum", "hata_kodu", "sure_ms", "hak_iade", "iz"]
        return temel + ["metin", "veri"] if self._metin_izni(request) else temel

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj)                          # panelden değiştirilmez

    def has_add_permission(self, request):
        return False
