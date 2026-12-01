"""Sohbet ve mesajlar. Sohbet hesaba aittir; silme yumuşaktır (30 gün sonra temizlik işi gerçekten siler)."""
from django.conf import settings                                      # AUTH_USER_MODEL
from django.core.serializers.json import DjangoJSONEncoder           # tarih/Decimal de JSON'a yazılsın
from django.db import models                                          # alanlar

from ortak.models import TabanModel                                   # UUID + zaman


class GorunurSohbetler(models.Manager):
    """Varsayılan: silinmemiş sohbetler."""
    def get_queryset(self):
        return super().get_queryset().filter(silindi__isnull=True)


class Sohbet(TabanModel):
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sohbetler")
    baslik = models.CharField(max_length=120, blank=True)             # ilk sorudan kısaltılır, değiştirilebilir
    belge = models.ForeignKey("belgeler.BelgeYukleme", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="sohbetler")                   # sohbete bağlı şartname
    silindi = models.DateTimeField(null=True, blank=True, db_index=True)   # yumuşak silme zamanı

    objects = GorunurSohbetler()                                      # uçlar bunu kullanır
    tum = models.Manager()                                            # silinenler dahil (temizlik, panel)

    class Meta:
        verbose_name = "sohbet"
        verbose_name_plural = "sohbetler"
        indexes = [models.Index(fields=["kullanici", "-guncelleme"])]  # liste sorgusu
        permissions = [("metin_gor", "Mesaj metinlerini görebilir")]  # panelde mesaj metni ayrı yetki

    def __str__(self):
        return str(self.id)                                           # başlık soru içeriğidir: panelde kimlik görünür


class Mesaj(TabanModel):
    ROLLER = [("user", "kullanıcı"), ("assistant", "asistan")]
    DURUMLAR = [("bekliyor", "bekliyor"), ("isleniyor", "işleniyor"), ("tamam", "tamam"), ("hata", "hata")]
    sohbet = models.ForeignKey(Sohbet, on_delete=models.CASCADE, related_name="mesajlar")
    rol = models.CharField(max_length=10, choices=ROLLER)
    metin = models.TextField(blank=True)                              # soru ya da cevap metni
    durum = models.CharField(max_length=10, choices=DURUMLAR, default="tamam", db_index=True)
    veri = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)                 # ajan.sor sözlüğü (+ not): tablolar, kaynaklar...
    iz = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)                   # güven izi: model, çekirdek sürümü, bülten tarihi
    hata_kodu = models.CharField(max_length=40, blank=True)
    sure_ms = models.PositiveIntegerField(null=True, blank=True)       # cevap süresi
    hak_iade = models.BooleanField(default=False)                     # hata: soru hakkı geri verildi

    class Meta:
        verbose_name = "mesaj"
        verbose_name_plural = "mesajlar"
        ordering = ["olusturma"]                                      # eskiden yeniye
        indexes = [models.Index(fields=["sohbet", "olusturma"])]
