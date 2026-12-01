"""Şartnameler. İşlenmiş içerik dosyanın sha256'sına göre ORTAK (bir kez işlenir, bir kez ödenir);
hesap sadece kendi yükleme kaydını görür. Kimin yüklediği hiçbir yanıtta yoktur."""
from django.conf import settings                                      # AUTH_USER_MODEL
from django.core.serializers.json import DjangoJSONEncoder           # kayıtta tarih vb. olabilir
from django.db import models                                          # alanlar
from pgvector.django import HnswIndex, VectorField                    # vektör alanı ve indeksi

from ortak.models import TabanModel                                   # UUID + zaman

VEKTOR_BOYUTU = 1536                                                  # text-embedding-3-small


class BelgeIcerik(TabanModel):
    """Ortak işlenmiş içerik (hesaba bağlı değil). kayit = rag.belge_kaydi çıktısı (ad nötr: 'belge')."""
    DURUMLAR = [("isleniyor", "işleniyor"), ("hazir", "hazır"), ("hata", "hata")]
    sha256 = models.CharField(max_length=64, unique=True)            # dosya içeriğinin parmak izi
    dosya = models.FileField(upload_to="icerik/", max_length=200)    # özel depolama (web'den sunulmaz)
    boyut = models.PositiveIntegerField()                             # bayt
    sayfa = models.PositiveIntegerField(null=True, blank=True)        # PDF sayfa sayısı
    uzanti = models.CharField(max_length=5)                           # .pdf / .docx
    durum = models.CharField(max_length=10, choices=DURUMLAR, default="isleniyor", db_index=True)
    hata_mesaji = models.CharField(max_length=300, blank=True)        # sade Türkçe
    kayit = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)   # maddeler, istenen belgeler, kart
    kart_hatasi = models.CharField(max_length=300, blank=True)        # kart çıkmadıysa sebebi
    tam = models.BooleanField(default=True)                           # küçük belge: vektör yok
    deneme = models.PositiveSmallIntegerField(default=0)              # kaç kez işlendi (en çok MAKS_DENEME: para sınırı)
    isci_basladi = models.DateTimeField(null=True, blank=True)        # işçi şu an işliyor (takılı kontrolü + çift iş kilidi)

    class Meta:
        verbose_name = "şartname içeriği"
        verbose_name_plural = "şartname içerikleri"


class BelgeParca(TabanModel):
    """Büyük belgenin bölüm metinleri ve vektörleri (anlam araması için)."""
    icerik = models.ForeignKey(BelgeIcerik, on_delete=models.CASCADE, related_name="parcalar")
    sira = models.PositiveIntegerField()                              # bölüm sırası (rag'daki "sira")
    metin = models.TextField()                                        # ilk 6000 karakter
    embedding = VectorField(dimensions=VEKTOR_BOYUTU, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["icerik", "sira"], name="parca_icerik_sira_tekil")]
        indexes = [HnswIndex(name="parca_vektor_hnsw", fields=["embedding"], m=16, ef_construction=64,
                             opclasses=["vector_cosine_ops"])]


class GorunurYuklemeler(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(silindi__isnull=True)


class BelgeYukleme(TabanModel):
    """Hesabın gördüğü şartname kaydı: kendi dosya adı + ortak içerik."""
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="belgeler")
    icerik = models.ForeignKey(BelgeIcerik, on_delete=models.PROTECT, related_name="yuklemeler")
    ad = models.CharField(max_length=200)                             # kullanıcının dosya adı
    silindi = models.DateTimeField(null=True, blank=True, db_index=True)

    objects = GorunurYuklemeler()
    tum = models.Manager()

    class Meta:
        verbose_name = "şartname yüklemesi"
        verbose_name_plural = "şartname yüklemeleri"
        constraints = [models.UniqueConstraint(fields=["kullanici", "icerik"], name="yukleme_kullanici_icerik_tekil")]
