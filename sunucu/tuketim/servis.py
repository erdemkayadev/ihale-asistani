"""Maliyet hesabı, kullanım kaydı, kota sınırları, İstanbul takvim ayı."""
from datetime import datetime                                         # ay başı
from decimal import Decimal                                           # para hesabı
from zoneinfo import ZoneInfo                                         # İstanbul

from django.conf import settings                                      # VARSAYILAN_KOTA

from .models import Kota, Kullanim, ModelFiyati

IST = ZoneInfo("Europe/Istanbul")                                     # bütün ay hesapları İstanbul saatiyle
MILYON = Decimal(1_000_000)
KURUS = Decimal("0.000001")                                           # maliyet 6 ondalık


def _fiyat(model, zaman):
    """O tarihte geçerli en son fiyat satırı (yoksa None)."""
    gun = zaman.astimezone(IST).date()
    return ModelFiyati.objects.filter(model=model, gecerli_bas__lte=gun).order_by("-gecerli_bas").first()


def maliyet(cagri, zaman):
    """Çağrının USD maliyeti. Token ya da fiyat bilinmiyorsa None (tahmin yok)."""
    if cagri.girdi_token is None:
        return None
    f = _fiyat(cagri.model, zaman)
    if f is None:
        return None
    onbellek = cagri.onbellek_token or 0                              # önbellekten okunan girdi
    onbellek_fiyati = f.onbellek_okuma_usd_1m if f.onbellek_okuma_usd_1m is not None else f.giris_usd_1m
    toplam = ((cagri.girdi_token - onbellek) * f.giris_usd_1m + onbellek * onbellek_fiyati
              + (cagri.cikti_token or 0) * f.cikis_usd_1m)
    return (toplam / MILYON).quantize(KURUS)


def yaz(cagrilar, kullanici, is_, mesaj=None, icerik=None):
    """Sayaçtan gelen çağrıları Kullanim tablosuna yazar (mesaj/icerik bağları sonraki görevlerde)."""
    from django.utils import timezone                                 # şimdiki zaman
    simdi = timezone.now()
    ek = {}                                                           # isteğe bağlı bağlar (alan varsa)
    if mesaj is not None:
        ek["mesaj"] = mesaj
    if icerik is not None:
        ek["icerik"] = icerik
    Kullanim.objects.bulk_create([
        Kullanim(kullanici=kullanici, tur=is_, ad=c.ad[:60], model=c.model or "", girdi_token=c.girdi_token,
                 onbellek_token=c.onbellek_token, cikti_token=c.cikti_token, maliyet_usd=maliyet(c, simdi), **ek)
        for c in cagrilar])


def eksik_fiyatlar(modeller):
    """Fiyatı tanımlı olmayan modeller (boş adlar atlanır)."""
    return [m for m in modeller if m and not ModelFiyati.objects.filter(model=m).exists()]


def sinirlar(kullanici):
    """(aylık soru, aylık belge, aylık maliyet USD ya da None)."""
    k = Kota.objects.filter(kullanici=kullanici).first()
    if k is None:
        return tuple(settings.VARSAYILAN_KOTA)
    return (k.aylik_soru, k.aylik_belge, k.aylik_maliyet_usd)


def ay_araligi(zaman):
    """Zamanın düştüğü İstanbul takvim ayının [başı, sonraki ayın başı)."""
    yerel = zaman.astimezone(IST)
    bas = datetime(yerel.year, yerel.month, 1, tzinfo=IST)
    son = datetime(yerel.year + (yerel.month == 12), yerel.month % 12 + 1, 1, tzinfo=IST)
    return bas, son


def soru_kullanilan(kullanici, zaman):
    """Ayın soru sayısı: her soru bir asistan mesajı üretir; hak iadesi olanlar sayılmaz (silinen sohbetler sayılır)."""
    from sohbet.models import Mesaj                                   # döngüsel import olmasın
    bas, son = ay_araligi(zaman)
    return Mesaj.objects.filter(sohbet__kullanici=kullanici, rol="assistant", hak_iade=False,
                                olusturma__gte=bas, olusturma__lt=son).count()


def belge_kullanilan(kullanici, zaman):
    """Ayın şartname yükleme sayısı (Görev 8'de belgeler uygulaması gelince dolar)."""
    from django.apps import apps                                      # uygulama yoksa 0
    if not apps.is_installed("belgeler"):
        return 0
    from belgeler.models import BelgeYukleme
    bas, son = ay_araligi(zaman)
    return BelgeYukleme.tum.filter(kullanici=kullanici, olusturma__gte=bas, olusturma__lt=son).count()


def maliyet_toplam(kullanici, zaman):
    """Ayın toplam maliyeti (bilinmeyen maliyet 0 sayılır)."""
    from django.db.models import Sum                                  # toplam
    bas, son = ay_araligi(zaman)
    return Kullanim.objects.filter(kullanici=kullanici, olusturma__gte=bas, olusturma__lt=son).aggregate(
        t=Sum("maliyet_usd"))["t"] or Decimal(0)


def soru_hakki_var_mi(kullanici, zaman):
    """Soru sınırı ve (varsa) maliyet sınırı aşılmadıysa True. Çağıran Kullanici satırını kilitlemiş olmalı."""
    soru, _, maliyet_siniri = sinirlar(kullanici)
    if soru_kullanilan(kullanici, zaman) >= soru:
        return False
    return maliyet_siniri is None or maliyet_toplam(kullanici, zaman) < maliyet_siniri
