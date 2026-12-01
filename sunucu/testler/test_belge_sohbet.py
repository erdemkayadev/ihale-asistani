"""Sohbete şartname bağlama: sadece kendi belgesi, hazır değilse 409, ajan.sor'a doğru belge gider, pgvector araması."""
import glob

import pytest
from procrastinate.contrib.django import app as kuyruk
from procrastinate.testing import InMemoryConnector

import ajan
import kullanim
from belgeler import arama, isleme
from belgeler.models import BelgeIcerik, BelgeParca
from sohbet import kopru
from sohbet.models import Mesaj
from testler.yardimci import api, kayit_ol

pytestmark = pytest.mark.django_db
ORNEK_PDF = sorted(glob.glob("belgeler/sartnameler/s02_*.pdf"))[0]
SONUC = {"cevap": "Madde 7.3.8'e göre isteniyor.", "araclar": [], "tablolar": {}, "kaynaklar": [], "dogrulanmayan": []}


@pytest.fixture(autouse=True)
def ortam(settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: belge.update(kart={"idare": "X"}))
    kopru.belge_onbellegi_temizle()                                   # süreç içi belge önbelleği testler arası temiz


@pytest.fixture
def bellek_kuyruk():
    baglanti = InMemoryConnector()
    with kuyruk.replace_connector(baglanti):
        yield baglanti


@pytest.fixture
def sahte_sor(monkeypatch):
    gelen = []
    monkeypatch.setattr(ajan, "sor", lambda soru, gecmis=None, belge=None, model=None: gelen.append(belge) or dict(SONUC))
    return gelen


def _yukle(client, token, ad="Benim Şartnamem.pdf"):
    import io
    with open(ORNEK_PDF, "rb") as f:
        dosya = io.BytesIO(f.read())
    dosya.name = ad
    return client.post("/api/v1/belgeler", {"dosya": dosya}, HTTP_X_SESSION_TOKEN=token).json()["id"]


def _isle(bellek_kuyruk):
    for is_ in list(bellek_kuyruk.jobs.values()):
        if is_["status"] == "todo":
            if is_["task_name"] == "belge_isi":
                isleme.belge_isle(is_["args"]["icerik_id"])
            elif is_["task_name"] == "soru_isi":
                kopru.soru_isle(is_["args"]["mesaj_id"])
            is_["status"] = "succeeded"


@pytest.fixture
def a(client):
    return kayit_ol(client, "a@x.com")


def test_baska_hesabin_belgesi_baglanamaz_404(client, a, bellek_kuyruk):
    bid = _yukle(client, a)
    b = kayit_ol(client, "b@x.com")
    sid = api(client, "post", "/sohbetler", b).json()["id"]
    assert api(client, "patch", f"/sohbetler/{sid}", b, belge=bid).status_code == 404


def test_hazir_olmayan_belge_409(client, a, bellek_kuyruk, sahte_sor, django_capture_on_commit_callbacks):
    bid = _yukle(client, a)                                           # iş çalışmadı: isleniyor
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    assert api(client, "patch", f"/sohbetler/{sid}", a, belge=bid).json()["belge"] == bid
    r = api(client, "post", f"/sohbetler/{sid}/mesajlar", a, metin="iş deneyimi isteniyor mu")
    assert r.status_code == 409 and r.json()["kod"] == "belge_hazir_degil"
    assert api(client, "get", "/kullanim", a).json()["soru_kullanilan"] == 0   # hak düşmedi


def test_sor_belgeyle_cagrilir(client, a, bellek_kuyruk, sahte_sor, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        bid = _yukle(client, a, "Benim Şartnamem.pdf")
    _isle(bellek_kuyruk)
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    api(client, "patch", f"/sohbetler/{sid}", a, belge=bid)
    with django_capture_on_commit_callbacks(execute=True):
        cevap_id = api(client, "post", f"/sohbetler/{sid}/mesajlar", a, metin="iş deneyimi").json()["asistan_mesaji"]["id"]
    _isle(bellek_kuyruk)
    belge = sahte_sor[-1]
    ic = BelgeIcerik.objects.get()
    assert belge["ad"] == "Benim Şartnamem.pdf"                       # kendi dosya adı (ortaktaki nötr ad değil)
    assert len(belge["bolumler"]) == len(ic.kayit["bolumler"]) and belge["kart"] == {"idare": "X"}
    assert Mesaj.objects.get(id=cevap_id).iz["belge_sha256"] == ic.sha256


def test_ikinci_hesap_kendi_adini_gorur(client, a, bellek_kuyruk, sahte_sor, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, a, "A Firmasının Gizli Adı.pdf")
    _isle(bellek_kuyruk)
    b = kayit_ol(client, "b@x.com")
    bid = _yukle(client, b, "b.pdf")
    sid = api(client, "post", "/sohbetler", b).json()["id"]
    api(client, "patch", f"/sohbetler/{sid}", b, belge=bid)
    with django_capture_on_commit_callbacks(execute=True):
        api(client, "post", f"/sohbetler/{sid}/mesajlar", b, metin="soru")
    _isle(bellek_kuyruk)
    assert sahte_sor[-1]["ad"] == "b.pdf"


def test_belge_kaldirilir(client, a, bellek_kuyruk):
    bid = _yukle(client, a)
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    api(client, "patch", f"/sohbetler/{sid}", a, belge=bid)
    assert api(client, "patch", f"/sohbetler/{sid}", a, belge=None).json()["belge"] is None


def test_silinen_belge_baglanamaz(client, a, bellek_kuyruk):
    bid = _yukle(client, a)
    api(client, "delete", f"/belgeler/{bid}", a)
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    assert api(client, "patch", f"/sohbetler/{sid}", a, belge=bid).status_code == 404


def test_pgarama_en_yakin(monkeypatch):
    from django.contrib.auth import get_user_model
    ic = BelgeIcerik.objects.create(sha256="x" * 64, boyut=1, uzanti=".pdf", durum="hazir", tam=False)
    for sira, eksen in [(0, 0), (1, 1), (2, 2)]:                      # her parça farklı eksende
        v = [0.0] * 1536
        v[eksen] = 1.0
        BelgeParca.objects.create(icerik=ic, sira=sira, metin=f"p{sira}", embedding=v)
    soru_vektoru = [0.0] * 1536
    soru_vektoru[2], soru_vektoru[1] = 1.0, 0.5                       # en yakın 2, sonra 1
    monkeypatch.setattr(kullanim, "embedding_al", lambda metinler, ad="": [soru_vektoru])
    sonuc = arama.PgArama(ic.id).similarity_search("soru", k=2)
    assert [d.metadata["sira"] for d in sonuc] == [2, 1]
