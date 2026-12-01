"""Model kullanımı (token, maliyet), model fiyatları ve hesap kotası."""
from django.conf import settings                                      # AUTH_USER_MODEL
from django.db import models                                          # alanlar

from ortak.models import TabanModel                                   # UUID + zaman


class ModelFiyati(TabanModel):
    """Bir modelin belli tarihten itibaren geçerli fiyatı (1M token, USD). Fiyat değişince yeni satır eklenir."""
    model = models.CharField(max_length=100, db_index=True)
    giris_usd_1m = models.DecimalField(max_digits=10, decimal_places=4)               # girdi fiyatı
    cikis_usd_1m = models.DecimalField(max_digits=10, decimal_places=4)               # çıktı fiyatı
    onbellek_okuma_usd_1m = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)   # bilinmiyorsa boş
    gecerli_bas = models.DateField()                                                  # bu tarihten itibaren

    class Meta:
        verbose_name = "model fiyatı"
        verbose_name_plural = "model fiyatları"
        constraints = [models.UniqueConstraint(fields=["model", "gecerli_bas"], name="fiyat_model_tarih_tekil")]

    def __str__(self):
        return f"{self.model} ({self.gecerli_bas})"


class Kullanim(TabanModel):
    """Tek model çağrısı. Hesap silinince kişi bağı kalkar, maliyet istatistiği kalır."""
    IS_TURLERI = [("soru", "soru"), ("kart", "ihale kartı"), ("embedding", "embedding"), ("diger", "diğer")]
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="kullanimlar")
    mesaj = models.ForeignKey("sohbet.Mesaj", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="kullanimlar")                 # hangi cevap için
    icerik = models.ForeignKey("belgeler.BelgeIcerik", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="kullanimlar")                # hangi şartname işlemesi için
    tur = models.CharField("iş türü", max_length=20, choices=IS_TURLERI)   # hangi iş için
    ad = models.CharField(max_length=60)                               # çağrının adı (ajan, kart, mevzuat_vektor...)
    model = models.CharField(max_length=100)
    girdi_token = models.PositiveIntegerField(null=True, blank=True)   # bilinmiyorsa boş (uydurma yok)
    onbellek_token = models.PositiveIntegerField(null=True, blank=True)
    cikti_token = models.PositiveIntegerField(null=True, blank=True)
    maliyet_usd = models.DecimalField(max_digits=12, decimal_places=6, null=True, blank=True)   # fiyat/token yoksa boş

    class Meta:
        verbose_name = "kullanım"
        verbose_name_plural = "kullanımlar"
        indexes = [models.Index(fields=["kullanici", "olusturma"])]   # aylık toplam sorgusu


class Kota(TabanModel):
    """Hesabın aylık sınırları. Kayıt yoksa ayardaki VARSAYILAN_KOTA geçerli. Ödeme gelince paketler buraya yazar."""
    kullanici = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="kota")
    aylik_soru = models.PositiveIntegerField()
    aylik_belge = models.PositiveIntegerField()
    aylik_maliyet_usd = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)   # boş = sınırsız

    class Meta:
        verbose_name = "kota"
        verbose_name_plural = "kotalar"
