"""Bülten veritabanına ulaşılamazsa API cevabı yine 'tamam' (güven izinde son_bulten boş); asla ic_hata olmaz."""
import pytest
from procrastinate.contrib.django import app as kuyruk
from procrastinate.testing import InMemoryConnector

import ajan
from sohbet import kopru
from sohbet.models import Mesaj
from testler.yardimci import api, kayit_ol

pytestmark = pytest.mark.django_db


def test_bulten_kesintisinde_cevap_tamam(client, monkeypatch):
    monkeypatch.setattr(ajan, "sor", lambda *a, **k: {"cevap": "c", "araclar": [], "tablolar": {}, "kaynaklar": []})

    def patla():
        raise RuntimeError("bülten veritabanına ulaşılamıyor")
    monkeypatch.setattr(kopru, "son_bulten", patla)
    t = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", t).json()["id"]
    with kuyruk.replace_connector(InMemoryConnector()):
        mid = api(client, "post", f"/sohbetler/{sid}/mesajlar", t, metin="soru").json()["asistan_mesaji"]["id"]
    kopru.soru_isle(mid)
    m = Mesaj.objects.get(id=mid)
    assert m.durum == "tamam" and m.iz["son_bulten"] is None and m.iz["cekirdek"]


def test_api_testi_bulten_veritabanina_baglanamaz():
    """API testlerinde bülten kaynağı kapalı: yanlışlıkla gerçek veritabanına bağlanan test patlar."""
    import veri
    with pytest.raises(RuntimeError):
        veri.sorgu("SELECT 1 /* sira: kume */")


def test_son_bulten_hatasi_onbellege_alinir(monkeypatch):
    """Bülten veritabanı kesikken son_bulten her mesajda yeniden denemez (her deneme bekletir): 60 sn None döner."""
    import araclar
    sayac = []

    def patla():
        sayac.append(1)
        raise RuntimeError("kesinti")
    monkeypatch.setattr(araclar, "kapsam", patla)
    monkeypatch.setattr(kopru, "_bulten", {"zaman": 0.0, "deger": None})
    assert kopru._son_bulten_gercek() is None and kopru._son_bulten_gercek() is None
    assert len(sayac) == 1
