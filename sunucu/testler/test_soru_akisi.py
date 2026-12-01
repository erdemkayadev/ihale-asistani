"""Soru akışı: POST -> 202 + iş kuyruğu -> işçi ajan.sor (SAHTE) -> mesaj tamam. Kota, 409, hata iadesi, idempotent."""
import threading                                                      # eşzamanlı istek testi
from datetime import date                                             # JSON'a girmeyen tür denemesi

import pytest
from django.contrib.auth import get_user_model
from django.db import connection                                      # iş parçacığında bağlantı kapatma
from django.test import Client
from procrastinate.contrib.django import app as kuyruk                 # iş kuyruğu uygulaması
from procrastinate.testing import InMemoryConnector                   # testte bellek içi kuyruk

import ajan
import kullanim
from sohbet import kopru
from sohbet.models import Mesaj, Sohbet
from tuketim.models import Kota, Kullanim
from testler.yardimci import api, kayit_ol

pytestmark = pytest.mark.django_db
SAHTE_SONUC = {"cevap": "Geçici teminat %3'tür.", "araclar": [["mevzuat_sor", {}]], "tablolar": {}, "kaynaklar": [],
               "dogrulanmayan": []}


@pytest.fixture
def bellek_kuyruk():
    """Testte işler PostgreSQL kuyruğuna değil belleğe yazılır."""
    baglanti = InMemoryConnector()
    with kuyruk.replace_connector(baglanti):
        yield baglanti


@pytest.fixture
def sahte_sor(monkeypatch):
    """ajan.sor sahtesi: çağrıları sayar, sayaca bir model çağrısı yazar (OpenAI'ye gitmez)."""
    cagrilar = []

    def sor(soru, gecmis=None, belge=None, model=None):
        cagrilar.append({"soru": soru, "gecmis": gecmis, "belge": belge})
        kullanim.kaydet("ajan", "gpt-6-luna", None)                   # sayaç bağını test etmek için
        return dict(SAHTE_SONUC)
    monkeypatch.setattr(ajan, "sor", sor)
    return cagrilar


@pytest.fixture
def a(client):
    return kayit_ol(client, "a@x.com")


def _sohbet(client, token):
    return api(client, "post", "/sohbetler", token).json()["id"]


def _sor(client, token, sid, metin="geçici teminat oranı nedir"):
    return api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin=metin)


def _isle_hepsi(bellek_kuyruk):
    """Kuyruktaki soru/seçim işlerini sırayla çalıştırır (işçinin yaptığını yapar)."""
    for is_ in list(bellek_kuyruk.jobs.values()):
        if is_["status"] == "todo":
            if is_["task_name"].endswith("soru_isi"):
                kopru.soru_isle(is_["args"]["mesaj_id"])
            elif is_["task_name"].endswith("secim_isi"):
                kopru.secim_isle(is_["args"]["mesaj_id"], is_["args"]["anahtar"])
            is_["status"] = "succeeded"


def test_soru_202_sonra_tamam(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        r = _sor(client, a, sid)
    assert r.status_code == 202
    cevap_id = r.json()["asistan_mesaji"]["id"]
    assert r.json()["asistan_mesaji"]["durum"] == "bekliyor"
    assert len(bellek_kuyruk.jobs) == 1                               # iş kuyruğa girdi (commit sonrası)
    _isle_hepsi(bellek_kuyruk)
    m = api(client, "get", f"/mesajlar/{cevap_id}", a).json()
    assert m["durum"] == "tamam" and m["metin"] == SAHTE_SONUC["cevap"] and "not" in m["veri"]
    assert Sohbet.objects.get(id=sid).baslik == "geçici teminat oranı nedir"   # ilk sorudan başlık


def test_is_commit_olmadan_kuyruga_girmez(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=False):
        _sor(client, a, sid)
    assert len(bellek_kuyruk.jobs) == 0


def test_gecmis_app_ile_ayni(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    for i in range(5):                                                # 5 soru: sonuncusunda önceki 8 mesajdan son 6
        with django_capture_on_commit_callbacks(execute=True):
            _sor(client, a, sid, f"soru {i}")
        _isle_hepsi(bellek_kuyruk)
    son = sahte_sor[-1]
    assert son["soru"] == "soru 4"
    assert len(son["gecmis"]) == 6                                    # son 6 mesaj (app.py GECMIS_MESAJ)
    assert son["gecmis"][0] == {"role": "user", "content": "soru 1"}  # en eski görünen
    assert son["gecmis"][-1]["role"] == "assistant" and son["gecmis"][-1]["content"].startswith(SAHTE_SONUC["cevap"])


def test_kullanim_yazilir(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    _isle_hepsi(bellek_kuyruk)
    k = Kullanim.objects.get()
    assert k.tur == "soru" and str(k.mesaj_id) == cevap_id and k.kullanici.email == "a@x.com"


def test_iz_yazilir(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    _isle_hepsi(bellek_kuyruk)
    iz = Mesaj.objects.get(id=cevap_id).iz
    assert iz["araclar"] == SAHTE_SONUC["araclar"] and iz["cekirdek"] and "son_bulten" in iz and "model" in iz


def test_kota_doldu_429(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    Kota.objects.create(kullanici=get_user_model().objects.get(), aylik_soru=1, aylik_belge=1)
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        assert _sor(client, a, sid).status_code == 202
    _isle_hepsi(bellek_kuyruk)
    with django_capture_on_commit_callbacks(execute=True):
        r = _sor(client, a, sid)
    assert r.status_code == 429 and r.json()["kod"] == "kota_doldu" and len(bellek_kuyruk.jobs) == 1


def test_kullanim_ucu(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        _sor(client, a, sid)
    r = api(client, "get", "/kullanim", a).json()
    assert r == {"soru_kullanilan": 1, "soru_sinir": 300, "belge_kullanilan": 0, "belge_sinir": 30}


def test_hata_hak_iade(client, a, monkeypatch, bellek_kuyruk, django_capture_on_commit_callbacks):
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: {**SAHTE_SONUC, "cevap": "Servise ulaşılamıyor.", "hata": "APIConnectionError"})
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    _isle_hepsi(bellek_kuyruk)
    m = Mesaj.objects.get(id=cevap_id)
    assert m.durum == "hata" and m.hak_iade and m.hata_kodu == "APIConnectionError"
    assert api(client, "get", "/kullanim", a).json()["soru_kullanilan"] == 0


def test_beklenmedik_istisna_hata_ve_iade(client, a, monkeypatch, bellek_kuyruk, django_capture_on_commit_callbacks):
    def patla(*x, **k):
        raise RuntimeError("çekirdek hatası")
    monkeypatch.setattr(ajan, "sor", patla)
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    _isle_hepsi(bellek_kuyruk)
    m = Mesaj.objects.get(id=cevap_id)
    assert m.durum == "hata" and m.hak_iade and "çekirdek" not in m.metin   # iç ayrıntı kullanıcıya gitmez


def test_bekleyen_mesaj_409(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        _sor(client, a, sid)
        r = _sor(client, a, sid)                                      # ilki işlenmeden
    assert r.status_code == 409 and r.json()["kod"] == "mesaj_bekliyor"


def test_bos_soru_422(client, a, sahte_sor, bellek_kuyruk):
    sid = _sohbet(client, a)
    assert _sor(client, a, sid, "   ").status_code == 422
    assert not Mesaj.objects.exists()


def test_500_karakter_kesilir(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        _sor(client, a, sid, "a" * 900)
    assert len(Mesaj.objects.get(rol="user").metin) == 500


def test_idempotent(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    kopru.soru_isle(cevap_id)
    kopru.soru_isle(cevap_id)                                         # iş iki kez çalıştı
    assert len(sahte_sor) == 1


def test_hesap_silinince_is_sessiz(client, a, sahte_sor, bellek_kuyruk, django_capture_on_commit_callbacks):
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    api(client, "delete", "/ben", a)
    kopru.soru_isle(cevap_id)                                         # çökmez
    assert sahte_sor == []


def test_json_olmayan_deger_kaydedilir(client, a, monkeypatch, bellek_kuyruk, django_capture_on_commit_callbacks):
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: {**SAHTE_SONUC, "tablolar": {"t": [{"Tarih": date(2026, 1, 2)}]}})
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = _sor(client, a, sid).json()["asistan_mesaji"]["id"]
    _isle_hepsi(bellek_kuyruk)
    assert Mesaj.objects.get(id=cevap_id).durum == "tamam"


def test_secim_modelsiz(client, a, monkeypatch, bellek_kuyruk, django_capture_on_commit_callbacks):
    cagrilar = []
    monkeypatch.setattr(ajan, "firma_dogrudan", lambda anahtar_: cagrilar.append(anahtar_) or dict(SAHTE_SONUC))
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: pytest.fail("model çağrıldı"))
    sid = _sohbet(client, a)
    with django_capture_on_commit_callbacks(execute=True):
        r = api(client, "post", f"/sohbetler/{sid}/secim", a, anahtar="sibort temizlik", ad="Sibort Temizlik")
    assert r.status_code == 202 and r.json()["kullanici_mesaji"]["metin"] == "Sibort Temizlik profili"
    _isle_hepsi(bellek_kuyruk)
    assert cagrilar == ["sibort temizlik"]
    assert api(client, "get", "/kullanim", a).json()["soru_kullanilan"] == 1   # seçim de 1 soru


def test_baska_hesap_sohbetine_post_404(client, a, sahte_sor, bellek_kuyruk):
    sid = _sohbet(client, a)
    b = kayit_ol(client, "b@x.com")
    assert _sor(client, b, sid).status_code == 404
    assert api(client, "post", f"/sohbetler/{sid}/secim", b, anahtar="x", ad="x").status_code == 404


def test_maliyet_siniri_429(client, a, sahte_sor, bellek_kuyruk):
    from decimal import Decimal
    u = get_user_model().objects.get()
    Kota.objects.create(kullanici=u, aylik_soru=100, aylik_belge=1, aylik_maliyet_usd=Decimal("0.01"))
    Kullanim.objects.create(kullanici=u, tur="soru", ad="ajan", model="m", maliyet_usd=Decimal("0.02"))
    sid = _sohbet(client, a)
    assert _sor(client, a, sid).status_code == 429


@pytest.mark.django_db(transaction=True)
def test_esz_kota_siniri(sahte_sor, bellek_kuyruk):
    c = Client()
    token = kayit_ol(c, "a@x.com")
    u = get_user_model().objects.get()
    Kota.objects.create(kullanici=u, aylik_soru=1, aylik_belge=1)
    sid1, sid2 = _sohbet(c, token), _sohbet(c, token)                 # iki ayrı sohbet: 409 değil kota yarışı
    sonuclar = []

    def gonder(sid):
        sonuclar.append(_sor(Client(), token, sid).status_code)
        connection.close()                                            # iş parçacığının bağlantısını kapat
    iplikler = [threading.Thread(target=gonder, args=(s,)) for s in (sid1, sid2)]
    [t.start() for t in iplikler]
    [t.join() for t in iplikler]
    assert sorted(sonuclar) == [202, 429]
