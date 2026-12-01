"""Kullanım ve kota servisi: maliyet hesabı (o tarihteki fiyatla), varsayılan kota, İstanbul takvim ayı."""
from datetime import date, datetime                                   # tarih
from decimal import Decimal                                           # para hesabı (kayan nokta değil)
from zoneinfo import ZoneInfo                                         # İstanbul saat dilimi

import pytest
from django.contrib.auth import get_user_model

from kullanim import Cagri                                            # çekirdek sayaç kaydı
from tuketim import servis
from tuketim.models import Kota, Kullanim, ModelFiyati

pytestmark = pytest.mark.django_db
IST = ZoneInfo("Europe/Istanbul")
SIMDI = datetime(2026, 12, 1, 12, 0, tzinfo=IST)


@pytest.fixture
def terra():
    return ModelFiyati.objects.create(model="gpt-6.1-terra", giris_usd_1m=Decimal("1"), cikis_usd_1m=Decimal("5"),
                                      onbellek_okuma_usd_1m=Decimal("0.05"), gecerli_bas=date(2026, 1, 1))


def test_maliyet_onbellekli(terra):
    # (1000-800)*1 + 800*0.05 + 50*5 = 200 + 40 + 250 = 490 -> /1e6
    assert servis.maliyet(Cagri("kart", "gpt-6.1-terra", 1000, 800, 50), SIMDI) == Decimal("0.000490")


def test_maliyet_onbellek_fiyati_yoksa_giris_fiyati():
    ModelFiyati.objects.create(model="m", giris_usd_1m=Decimal("2"), cikis_usd_1m=Decimal("4"), gecerli_bas=date(2026, 1, 1))
    assert servis.maliyet(Cagri("x", "m", 1000, 500, 0), SIMDI) == Decimal("0.002000")


def test_maliyet_embedding_ciktisiz(terra):
    assert servis.maliyet(Cagri("e", "gpt-6.1-terra", 1000, None, None), SIMDI) == Decimal("0.001000")


def test_maliyet_fiyatsiz_none():
    assert servis.maliyet(Cagri("x", "bilinmeyen", 100, 0, 10), SIMDI) is None


def test_maliyet_token_yok_none(terra):
    assert servis.maliyet(Cagri("x", "gpt-6.1-terra", None, None, None), SIMDI) is None


def test_eski_fiyat_tarihe_gore(terra):
    ModelFiyati.objects.create(model="gpt-6.1-terra", giris_usd_1m=Decimal("2"), cikis_usd_1m=Decimal("10"),
                               gecerli_bas=date(2027, 1, 1))          # gelecekteki zam
    assert servis.maliyet(Cagri("x", "gpt-6.1-terra", 1_000_000, 0, 0), SIMDI) == Decimal("1.000000")
    assert servis.maliyet(Cagri("x", "gpt-6.1-terra", 1_000_000, 0, 0), datetime(2027, 2, 1, tzinfo=IST)) == Decimal("2.000000")


def test_yaz(terra):
    u = get_user_model().objects.create_user(email="a@x.com", password="Guclu-sifre-2026")
    servis.yaz([Cagri("ajan", "gpt-6.1-terra", 1000, 800, 50), Cagri("x", "bilinmeyen", 1, 0, 1)], u, "soru")
    kayitlar = list(Kullanim.objects.order_by("ad"))
    assert [k.ad for k in kayitlar] == ["ajan", "x"] and kayitlar[0].maliyet_usd == Decimal("0.000490")
    assert kayitlar[1].maliyet_usd is None and kayitlar[0].tur == "soru" and kayitlar[0].kullanici == u


def test_varsayilan_kota():
    u = get_user_model().objects.create_user(email="a@x.com", password="Guclu-sifre-2026")
    assert servis.sinirlar(u) == (300, 30, None)
    Kota.objects.create(kullanici=u, aylik_soru=1000, aylik_belge=100, aylik_maliyet_usd=Decimal("5"))
    assert servis.sinirlar(u) == (1000, 100, Decimal("5"))


def test_ay_araligi_istanbul():
    bas, son = servis.ay_araligi(datetime(2026, 12, 31, 23, 30, tzinfo=IST))   # UTC'de 20:30, hâlâ Aralık
    assert bas == datetime(2026, 12, 1, tzinfo=IST) and son == datetime(2027, 1, 1, tzinfo=IST)


def test_ay_araligi_utc_girdi():
    bas, _ = servis.ay_araligi(datetime(2026, 11, 30, 22, 30, tzinfo=ZoneInfo("UTC")))   # İstanbul'da 1 Aralık 01:30
    assert bas == datetime(2026, 12, 1, tzinfo=IST)


def test_eksik_fiyatlar(terra):
    assert servis.eksik_fiyatlar(["gpt-6.1-terra", "gpt-6-luna", None, ""]) == ["gpt-6-luna"]


def test_kullanici_silinince_kullanim_kalir(terra):
    u = get_user_model().objects.create_user(email="a@x.com", password="Guclu-sifre-2026")
    servis.yaz([Cagri("ajan", "gpt-6.1-terra", 10, 0, 1)], u, "soru")
    u.delete()
    assert Kullanim.objects.get().kullanici is None                   # istatistik kalır, kişi bağı kalkar


def test_yaz_mesaja_bagli(terra):
    from sohbet.models import Mesaj, Sohbet                           # mesaj bağı
    u = get_user_model().objects.create_user(email="a@x.com", password="Guclu-sifre-2026")
    m = Mesaj.objects.create(sohbet=Sohbet.objects.create(kullanici=u), rol="assistant")
    servis.yaz([Cagri("ajan", "gpt-6.1-terra", 10, 0, 1)], u, "soru", mesaj=m)
    assert Kullanim.objects.get().mesaj == m
