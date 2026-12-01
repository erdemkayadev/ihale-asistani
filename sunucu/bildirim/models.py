"""Bildirim sistemi tabloları (özellikler sonraki aşamalarda). Bildirimleri KOD üretir; model çağrısı yok."""
from django.conf import settings                                      # AUTH_USER_MODEL
from django.core.serializers.json import DjangoJSONEncoder           # tarih/Decimal
from django.db import models

from ortak.models import TabanModel                                   # UUID + zaman


class Takip(TabanModel):
    """Kullanıcının takip ettiği şey: ihale (İKN), firma (rakip), konu (süzgeç), mevzuat."""
    TURLER = [("ihale", "ihale"), ("firma", "firma"), ("konu", "konu"), ("mevzuat", "mevzuat")]
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="takipler")
    tur = models.CharField(max_length=10, choices=TURLER)
    hedef = models.JSONField(default=dict, encoder=DjangoJSONEncoder)   # {"ikn": ...} / {"anahtar": ...} / süzgeç
    ayarlar = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)   # kanal, sıklık...
    aktif = models.BooleanField(default=True)
    kaynak_sohbet = models.ForeignKey("sohbet.Sohbet", null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="takipler")       # takip sohbetten açılır

    class Meta:
        verbose_name = "takip"
        verbose_name_plural = "takipler"


class Olay(TabanModel):
    """Günlük işlerin ürettiği olay. anahtar BENZERSİZ: aynı olay iki kez üretilmez (ör. "sonuc:2026/123456")."""
    tur = models.CharField(max_length=30)
    anahtar = models.CharField(max_length=200, unique=True)
    veri = models.JSONField(default=dict, encoder=DjangoJSONEncoder)

    class Meta:
        verbose_name = "olay"
        verbose_name_plural = "olaylar"


class Bildirim(TabanModel):
    """Olayın bir kullanıcıya bir kanaldan gidişi. (kullanıcı, olay, kanal) tekil: iki kez gitmez."""
    KANALLAR = [("uygulama", "uygulama içi"), ("eposta", "e-posta"), ("mobil", "mobil bildirim")]
    DURUMLAR = [("bekliyor", "bekliyor"), ("gonderildi", "gönderildi"), ("hata", "hata")]
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bildirimler")
    olay = models.ForeignKey(Olay, on_delete=models.CASCADE, related_name="bildirimler")
    takip = models.ForeignKey(Takip, null=True, blank=True, on_delete=models.SET_NULL, related_name="bildirimler")
    kanal = models.CharField(max_length=10, choices=KANALLAR)
    durum = models.CharField(max_length=12, choices=DURUMLAR, default="bekliyor")
    okundu = models.BooleanField(default=False)

    class Meta:
        verbose_name = "bildirim"
        verbose_name_plural = "bildirimler"
        constraints = [models.UniqueConstraint(fields=["kullanici", "olay", "kanal"], name="bildirim_tekil")]
