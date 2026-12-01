"""Panelde kullanım (aylık toplam maliyet, sayılamayan çağrı), fiyat, kota."""
from django.contrib import admin
from django.db.models import Count, Q, Sum                            # toplamlar

from .models import Kota, Kullanim, ModelFiyati


@admin.register(ModelFiyati)
class ModelFiyatiAdmin(admin.ModelAdmin):
    list_display = ("model", "giris_usd_1m", "cikis_usd_1m", "onbellek_okuma_usd_1m", "gecerli_bas")


@admin.register(Kota)
class KotaAdmin(admin.ModelAdmin):
    list_display = ("kullanici", "aylik_soru", "aylik_belge", "aylik_maliyet_usd")
    search_fields = ("kullanici__email",)


@admin.register(Kullanim)
class KullanimAdmin(admin.ModelAdmin):
    list_display = ("olusturma", "kullanici", "tur", "ad", "model", "girdi_token", "onbellek_token", "cikti_token",
                    "maliyet_usd")
    list_filter = ("tur", "model", ("olusturma", admin.DateFieldListFilter))
    search_fields = ("kullanici__email",)
    date_hierarchy = "olusturma"                                      # ay ay gezinme
    list_select_related = ("kullanici",)

    def changelist_view(self, request, extra_context=None):
        yanit = super().changelist_view(request, extra_context)
        try:
            sorgu = yanit.context_data["cl"].queryset                 # süzgeçli liste
            ozet = sorgu.aggregate(toplam=Sum("maliyet_usd"), sayilamayan=Count("id", filter=Q(girdi_token__isnull=True)))
            self.message_user(request, f"Toplam maliyet: ${ozet['toplam'] or 0} · Token sayılamayan çağrı: {ozet['sayilamayan']}")
        except (AttributeError, KeyError):
            pass
        return yanit
