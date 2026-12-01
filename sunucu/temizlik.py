"""Zamanlanmış temizlik işleri: takılı kalan cevaplar ve 30 günü geçmiş silinmiş kayıtlar."""
from datetime import timedelta                                        # süre

from django.conf import settings                                      # süreler
from django.db.models import Q                                        # sorgu
from django.utils import timezone                                     # şimdi

TAKILI_MESAJ = "Cevap üretilemedi, lütfen tekrar sorun."             # kullanıcıya sade mesaj


def takili_mesajlar(simdi=None):
    """TAKILI_DAKIKA'dan uzun süredir bekleyen/işlenen cevap: hata + hak iadesi (işçi ölmüş olabilir). Döner: adet."""
    from sohbet.models import Mesaj
    simdi = simdi or timezone.now()
    sinir = simdi - timedelta(minutes=settings.TAKILI_DAKIKA)
    return Mesaj.objects.filter(rol="assistant", durum__in=("bekliyor", "isleniyor"), guncelleme__lt=sinir).update(
        durum="hata", hata_kodu="zaman_asimi", hak_iade=True, metin=TAKILI_MESAJ, guncelleme=simdi)


def kalici_temizlik(simdi=None):
    """30 günü geçmiş silinmiş sohbet ve yüklemeleri, hiç yüklemesi kalmamış eski içerikleri (dosyasıyla) siler."""
    from belgeler.models import BelgeIcerik, BelgeYukleme
    from sohbet.models import Sohbet
    simdi = simdi or timezone.now()
    sinir = simdi - timedelta(days=settings.KALICI_SILME_GUN)
    sohbet = Sohbet.tum.filter(silindi__lt=sinir).delete()[0]
    yukleme = BelgeYukleme.tum.filter(silindi__lt=sinir).delete()[0]
    icerik = 0
    for ic in BelgeIcerik.objects.filter(yuklemeler__isnull=True, guncelleme__lt=sinir).distinct():
        if ic.dosya:
            ic.dosya.delete(save=False)                               # diskteki dosya da gitsin
        ic.delete()
        icerik += 1
    return {"sohbet": sohbet, "yukleme": yukleme, "icerik": icerik}


def takili_belgeler(simdi=None):
    """İşçisi TAKILI_BELGE_DAKIKA'dır bitmeyen içerik: okuma aşamasındaysa 'hata' (yeniden yüklemede tekrar denenir),
    kart denemesindeyse sadece kilit bırakılır. Kuyrukta bekleyen (işçi başlamamış) içeriğe dokunmaz. Döner: adet."""
    from belgeler.isleme import OKUNAMADI
    from belgeler.models import BelgeIcerik
    simdi = simdi or timezone.now()
    sinir = simdi - timedelta(minutes=settings.TAKILI_BELGE_DAKIKA)
    takili = BelgeIcerik.objects.filter(isci_basladi__lt=sinir)
    okuma = takili.filter(durum="isleniyor").update(durum="hata", hata_mesaji=OKUNAMADI, isci_basladi=None,
                                                     guncelleme=simdi)
    kart = takili.exclude(durum="isleniyor").update(isci_basladi=None, guncelleme=simdi)
    return okuma + kart
