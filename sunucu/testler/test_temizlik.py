"""Temizlik işleri (takılı mesaj, 30 gün kalıcı silme), bildirim tabloları, işçi fiyat kontrolü, yönetim paneli."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError
from django.utils import timezone

import temizlik
from belgeler.models import BelgeIcerik, BelgeYukleme
from bildirim.models import Bildirim, Olay, Takip
from sohbet.models import Mesaj, Sohbet
from tuketim.models import ModelFiyati

pytestmark = pytest.mark.django_db


@pytest.fixture
def u():
    return get_user_model().objects.create_user(email="a@x.com", password="Guclu-sifre-2026")


def _eskit(nesne, **zaman):
    """olusturma/guncelleme/silindi alanlarını geçmişe çeker (auto_now'u atlamak için update)."""
    nesne.__class__._base_manager.filter(pk=nesne.pk).update(**zaman)


def test_takili_mesaj_hata_ve_iade(u):
    s = Sohbet.objects.create(kullanici=u)
    m = Mesaj.objects.create(sohbet=s, rol="assistant", durum="isleniyor")
    _eskit(m, guncelleme=timezone.now() - timedelta(minutes=11))
    assert temizlik.takili_mesajlar() == 1
    m.refresh_from_db()
    assert m.durum == "hata" and m.hak_iade and m.hata_kodu == "zaman_asimi" and m.metin


def test_yeni_isleniyor_dokunulmaz(u):
    s = Sohbet.objects.create(kullanici=u)
    m = Mesaj.objects.create(sohbet=s, rol="assistant", durum="bekliyor")
    _eskit(m, guncelleme=timezone.now() - timedelta(minutes=5))
    assert temizlik.takili_mesajlar() == 0
    m.refresh_from_db()
    assert m.durum == "bekliyor"


def test_kalici_temizlik_30_gun(u):
    eski = Sohbet.objects.create(kullanici=u)
    yeni = Sohbet.objects.create(kullanici=u)
    _eskit(eski, silindi=timezone.now() - timedelta(days=31))
    _eskit(yeni, silindi=timezone.now() - timedelta(days=5))
    temizlik.kalici_temizlik()
    assert list(Sohbet.tum.values_list("id", flat=True)) == [yeni.id]


def _icerik(sha, tmp_path):
    from django.core.files.base import ContentFile
    ic = BelgeIcerik.objects.create(sha256=sha * 64, boyut=1, uzanti=".pdf", durum="hazir")
    ic.dosya.save(f"{sha}.pdf", ContentFile(b"%PDF"), save=True)
    return ic


def test_kimsesiz_icerik_dosyasiyla_silinir(u, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    ic = _icerik("a", tmp_path)
    yol = ic.dosya.path
    y = BelgeYukleme.objects.create(kullanici=u, icerik=ic, ad="x.pdf")
    _eskit(y, silindi=timezone.now() - timedelta(days=31))
    _eskit(ic, guncelleme=timezone.now() - timedelta(days=31))
    temizlik.kalici_temizlik()
    assert not BelgeYukleme.tum.exists() and not BelgeIcerik.objects.exists()
    import os
    assert not os.path.exists(yol)


def test_paylasilan_icerik_silinmez(u, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    ic = _icerik("b", tmp_path)
    b = get_user_model().objects.create_user(email="b@x.com", password="Guclu-sifre-2026")
    ya = BelgeYukleme.objects.create(kullanici=u, icerik=ic, ad="a.pdf")
    BelgeYukleme.objects.create(kullanici=b, icerik=ic, ad="b.pdf")     # B hâlâ kullanıyor
    _eskit(ya, silindi=timezone.now() - timedelta(days=31))
    _eskit(ic, guncelleme=timezone.now() - timedelta(days=31))
    temizlik.kalici_temizlik()
    assert BelgeIcerik.objects.exists() and BelgeYukleme.tum.count() == 1


def test_hesap_silinince_icerik_sonra_temizlenir(u, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    ic = _icerik("c", tmp_path)
    BelgeYukleme.objects.create(kullanici=u, icerik=ic, ad="a.pdf")
    u.delete()                                                        # yükleme CASCADE ile gitti
    _eskit(ic, guncelleme=timezone.now() - timedelta(days=31))
    temizlik.kalici_temizlik()
    assert not BelgeIcerik.objects.exists()


def test_yeni_kimsesiz_icerik_30_gun_bekler(u, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    _icerik("d", tmp_path)                                            # hiç yüklemesi yok ama yeni
    temizlik.kalici_temizlik()
    assert BelgeIcerik.objects.exists()


def test_olay_anahtar_benzersiz():
    Olay.objects.create(tur="sonuc", anahtar="sonuc:2026/1", veri={})
    with pytest.raises(IntegrityError):
        Olay.objects.create(tur="sonuc", anahtar="sonuc:2026/1", veri={})


def test_bildirim_tekil(u):
    o = Olay.objects.create(tur="sonuc", anahtar="sonuc:2026/2", veri={})
    t = Takip.objects.create(kullanici=u, tur="ihale", hedef={"ikn": "2026/2"})
    Bildirim.objects.create(kullanici=u, olay=o, takip=t, kanal="uygulama")
    with pytest.raises(IntegrityError):
        Bildirim.objects.create(kullanici=u, olay=o, takip=t, kanal="uygulama")


def test_hesap_silinince_takip_ve_bildirim_gider(u):
    o = Olay.objects.create(tur="sonuc", anahtar="k", veri={})
    t = Takip.objects.create(kullanici=u, tur="firma", hedef={"anahtar": "sibort"})
    Bildirim.objects.create(kullanici=u, olay=o, takip=t, kanal="eposta")
    u.delete()
    assert not Takip.objects.exists() and not Bildirim.objects.exists() and Olay.objects.exists()


def test_eksik_fiyat_isci_durur(monkeypatch):
    monkeypatch.setenv("MODEL", "gpt-6-luna")
    monkeypatch.setenv("SARTNAME_MODEL", "gpt-6.1-terra")
    monkeypatch.setenv("EMBED_MODEL", "text-embedding-3-small")
    with pytest.raises(SystemExit):
        call_command("isci_kontrol")
    for m in ("gpt-6-luna", "gpt-6.1-terra", "text-embedding-3-small"):
        ModelFiyati.objects.create(model=m, giris_usd_1m=Decimal("1"), cikis_usd_1m=Decimal("1"), gecerli_bas=date(2026, 1, 1))
    call_command("isci_kontrol")                                      # artık hata yok


def test_admin_sayfalari_acilir(client):
    yonetici = get_user_model().objects.create_superuser(email="y@x.com", password="Guclu-sifre-2026")
    client.force_login(yonetici)
    for yol in ("hesaplar/kullanici", "tuketim/kullanim", "tuketim/kota", "tuketim/modelfiyati", "sohbet/sohbet",
                "sohbet/mesaj", "belgeler/belgeicerik", "belgeler/belgeyukleme", "bildirim/takip", "bildirim/olay",
                "bildirim/bildirim"):
        assert client.get(f"/yonetim/{yol}/").status_code == 200, yol


def test_admin_mesaj_metni_izinsiz_gorunmez(client, u):
    s = Sohbet.objects.create(kullanici=u)
    Mesaj.objects.create(sohbet=s, rol="user", metin="ÇOK GİZLİ SORU")
    from django.contrib.auth.models import Permission
    personel = get_user_model().objects.create_user(email="p@x.com", password="Guclu-sifre-2026", is_staff=True)
    personel.user_permissions.add(Permission.objects.get(codename="view_mesaj"))
    client.force_login(personel)
    assert "ÇOK GİZLİ SORU" not in client.get("/yonetim/sohbet/mesaj/").content.decode()
    personel.user_permissions.add(Permission.objects.get(codename="metin_gor"))
    personel = get_user_model().objects.get(pk=personel.pk)           # izin önbelleği yenilensin
    client.force_login(personel)
    assert "ÇOK GİZLİ SORU" in client.get("/yonetim/sohbet/mesaj/").content.decode()
