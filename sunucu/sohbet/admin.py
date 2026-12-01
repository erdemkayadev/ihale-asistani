"""Panelde sohbetler (meta). Mesaj metni Görev 10'da izinle."""
from django.contrib import admin                                      # panel

from .models import Sohbet


@admin.register(Sohbet)
class SohbetAdmin(admin.ModelAdmin):
    list_display = ("id", "kullanici", "baslik", "olusturma", "silindi")
    list_filter = ("silindi",)

    def get_queryset(self, request):
        return Sohbet.tum.all()                                       # silinenler de görünsün
