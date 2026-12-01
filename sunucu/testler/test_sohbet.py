"""Sohbet uçları: oluştur, listele, güncelle, sil, mesajları oku; başka hesabın kaydı her uçta 404."""
import pytest

from sohbet.models import Mesaj, Sohbet
from testler.yardimci import api, kayit_ol

pytestmark = pytest.mark.django_db


@pytest.fixture
def a(client):
    return kayit_ol(client, "a@x.com")                                # A hesabının tokenı


@pytest.fixture
def b(client):
    return kayit_ol(client, "b@x.com")                                # B hesabının tokenı


def _mesaj_ekle(sohbet_id, rol, metin, durum="tamam"):
    return Mesaj.objects.create(sohbet_id=sohbet_id, rol=rol, metin=metin, durum=durum)


def test_olustur_listele(client, a):
    r = api(client, "post", "/sohbetler", a, baslik="Teminat sorusu")
    assert r.status_code == 201 and r.json()["baslik"] == "Teminat sorusu"
    api(client, "post", "/sohbetler", a)                              # başlıksız da olur
    liste = api(client, "get", "/sohbetler", a).json()
    assert len(liste["sohbetler"]) == 2 and liste["sonraki"] is False


def test_liste_sayfali(client, a):
    for i in range(25):
        api(client, "post", "/sohbetler", a, baslik=f"s{i}")
    s1 = api(client, "get", "/sohbetler?sayfa=1", a).json()
    s2 = api(client, "get", "/sohbetler?sayfa=2", a).json()
    assert len(s1["sohbetler"]) == 20 and s1["sonraki"] is True and len(s2["sohbetler"]) == 5
    assert s1["sohbetler"][0]["baslik"] == "s24"                      # yeni önce


def test_patch_baslik(client, a):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    assert api(client, "patch", f"/sohbetler/{sid}", a, baslik="Yeni").json()["baslik"] == "Yeni"


def test_silinen_listede_yok(client, a):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    assert api(client, "delete", f"/sohbetler/{sid}", a).status_code == 204
    assert api(client, "get", "/sohbetler", a).json()["sohbetler"] == []
    assert api(client, "get", f"/sohbetler/{sid}", a).status_code == 404
    assert Sohbet.tum.filter(id=sid).exists()                         # yumuşak silme: 30 gün sonra temizlenir


def test_mesajlar_sirali_ve_sonra(client, a):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    m = [_mesaj_ekle(sid, "user" if i % 2 == 0 else "assistant", f"m{i}") for i in range(4)]
    tum = api(client, "get", f"/sohbetler/{sid}/mesajlar", a).json()["mesajlar"]
    assert [x["metin"] for x in tum] == ["m0", "m1", "m2", "m3"]      # eskiden yeniye
    sonra = api(client, "get", f"/sohbetler/{sid}/mesajlar?sonra={m[1].id}", a).json()["mesajlar"]
    assert [x["metin"] for x in sonra] == ["m2", "m3"]


def test_mesaj_getir_iz_yok(client, a):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    m = _mesaj_ekle(sid, "assistant", "cevap")
    m.iz = {"model": "gizli"}
    m.save()
    r = api(client, "get", f"/mesajlar/{m.id}", a).json()
    assert r["metin"] == "cevap" and r["durum"] == "tamam" and "iz" not in r


def test_baska_hesap_404(client, a, b):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    m = _mesaj_ekle(sid, "user", "gizli soru")
    for yontem, yol in [("get", f"/sohbetler/{sid}"), ("patch", f"/sohbetler/{sid}"), ("delete", f"/sohbetler/{sid}"),
                        ("get", f"/sohbetler/{sid}/mesajlar"), ("get", f"/mesajlar/{m.id}")]:
        r = api(client, yontem, yol, b, baslik="x")
        assert r.status_code == 404 and r.json()["kod"] == "bulunamadi", (yontem, yol)
    assert api(client, "get", "/sohbetler", b).json()["sohbetler"] == []
    assert Sohbet.objects.get(id=sid).baslik == ""                    # B değiştiremedi


def test_gecersiz_uuid_404(client, a):
    assert api(client, "get", "/sohbetler/abc", a).status_code in (404, 422)


def test_hesap_silinince_sohbetler_gider(client, a):
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    _mesaj_ekle(sid, "user", "x")
    api(client, "delete", "/ben", a)
    assert not Sohbet.tum.exists() and not Mesaj.objects.exists()
