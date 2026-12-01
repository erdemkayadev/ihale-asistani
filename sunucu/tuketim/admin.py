"""Yönetim panelinde kullanım, fiyat, kota (Görev 10'da genişler)."""
from django.contrib import admin                                      # panel

from .models import Kota, Kullanim, ModelFiyati

admin.site.register(ModelFiyati)                                      # fiyatlar elle girilir
admin.site.register(Kota)                                             # hesap kotası
admin.site.register(Kullanim)                                         # çağrı kayıtları
