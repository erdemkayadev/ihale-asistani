"""Bütün tabloların ortak alanları."""
import uuid                                                           # tahmin edilemez kimlik

from django.db import models                                          # Django modelleri


class TabanModel(models.Model):
    """id (UUID), oluşturma ve güncelleme zamanı. Soyut: kendi tablosu yok."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)   # dışarı sızan sıra numarası yok
    olusturma = models.DateTimeField(auto_now_add=True, db_index=True)            # kayıt zamanı
    guncelleme = models.DateTimeField(auto_now=True)                              # son değişiklik

    class Meta:
        abstract = True
