"""Panelde sohbetler ve mesajlar. Soru içeriği (başlık, metin, cevap, araç parametreleri) sadece 'sohbet.metin_gor'
izni olana görünür (KVKK). İzinsiz personel sadece kimlik, durum, süre, model gibi işletim bilgilerini görür."""
from django.contrib import admin                                      # panel

from .models import Mesaj, Sohbet

IZIN = "sohbet.metin_gor"                                             # içerik görme izni


def _izinli(request):
    return request.user.has_perm(IZIN)


@admin.register(Sohbet)
class SohbetAdmin(admin.ModelAdmin):
    list_filter = ("silindi",)
    list_select_related = ("kullanici",)

    def get_queryset(self, request):
        return Sohbet.tum.select_related("kullanici")                 # silinenler de görünsün

    def get_list_display(self, request):
        temel = ("id", "kullanici", "olusturma", "silindi")
        return temel[:2] + ("baslik",) + temel[2:] if _izinli(request) else temel

    def get_fields(self, request, obj=None):
        temel = ["kullanici", "belge", "olusturma", "silindi"]
        return ["baslik"] + temel if _izinli(request) else temel

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj)                          # panelden değiştirilmez

    def has_add_permission(self, request):
        return False


@admin.register(Mesaj)
class MesajAdmin(admin.ModelAdmin):
    list_filter = ("durum", "rol")

    def get_list_display(self, request):
        temel = ("id", "sohbet_id", "rol", "durum", "hata_kodu", "sure_ms", "olusturma")
        return temel + ("metin",) if _izinli(request) else temel

    def get_fields(self, request, obj=None):
        temel = ["sohbet_id", "rol", "durum", "hata_kodu", "sure_ms", "hak_iade", "iz_ozeti"]
        return temel + ["metin", "veri", "iz"] if _izinli(request) else temel

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj)

    @admin.display(description="iz (içeriksiz)")
    def iz_ozeti(self, obj):
        """Araç parametreleri (firma, konu, idare) soru içeriğidir: izinsizlere sadece araç ADLARI."""
        iz = dict(obj.iz or {})
        iz["araclar"] = [a[0] if isinstance(a, (list, tuple)) and a else "?" for a in iz.get("araclar", [])]
        return iz

    def has_add_permission(self, request):
        return False
