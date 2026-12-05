"""Şartname uçları. Hesap sadece kendi yüklemelerini görür; ortak içeriğe doğrudan uç yok."""
import uuid                                                           # kimlik

from django.utils import timezone                                     # yumuşak silme
from ninja import File, Router, Status                                # dosya yükleme
from ninja.files import UploadedFile

from ortak.hiz import belge_siniri                                    # hız sınırı
from ortak.yetki import ApiHatasi, bulunamadi                         # hatalar

from . import isleme
from .models import BelgeYukleme

yonlendirici = Router(tags=["şartname"])


def belge_cikti(y):
    """İki hesap için AYNI alanlar (sha256, ilk yükleyen, yükleme sayısı yok)."""
    ic = y.icerik
    kayit = ic.kayit or {}
    return {"id": str(y.id), "ad": y.ad, "durum": ic.durum, "hata_mesaji": ic.hata_mesaji,
            "kart": kayit.get("kart"), "kart_hatasi": ic.kart_hatasi, "istenen": kayit.get("istenen"),
            "okunmayanlar": kayit.get("okunmayanlar") or [],              # paketteki okunamayan dosyalar (ad, neden)
            "belgeler": kayit.get("belgeler") or [],                      # paketteki belgeler (tür, ad, bölüm sayısı)
            "olusturma": y.olusturma.isoformat()}


def yukleme_al(request, belge_id):
    y = BelgeYukleme.objects.select_related("icerik").filter(id=belge_id, kullanici=request.auth).first()
    if y is None:
        raise bulunamadi()
    return y


@yonlendirici.post("/belgeler", response={200: dict, 202: dict}, throttle=belge_siniri())
def belge_yukle(request, dosya: UploadedFile = File(...)):
    if dosya.size and dosya.size > isleme.MAKS_BAYT:                 # okumadan önce boyut
        raise ApiHatasi("dosya_gecersiz", isleme.buyuk_mesaji(dosya.name), 422)
    bayt = dosya.read(isleme.MAKS_BAYT + 1)
    try:
        y, yeni = isleme.yukle(request.auth, bayt, dosya.name)
    except isleme.DosyaGecersiz as e:
        raise ApiHatasi("dosya_gecersiz", str(e), 422)
    y.refresh_from_db()
    return Status(202 if yeni else 200, belge_cikti(y))


@yonlendirici.get("/belgeler")
def belge_listesi(request):
    kayitlar = BelgeYukleme.objects.filter(kullanici=request.auth).select_related("icerik").order_by("-olusturma")[:100]
    return {"belgeler": [belge_cikti(y) for y in kayitlar]}


@yonlendirici.get("/belgeler/{uuid:belge_id}")
def belge_getir(request, belge_id: uuid.UUID):
    return belge_cikti(yukleme_al(request, belge_id))


@yonlendirici.delete("/belgeler/{uuid:belge_id}", response={204: None})
def belge_sil(request, belge_id: uuid.UUID):
    y = yukleme_al(request, belge_id)
    y.silindi = timezone.now()                                        # yumuşak silme (30 gün sonra temizlik)
    y.save(update_fields=["silindi", "guncelleme"])
    return Status(204, None)
