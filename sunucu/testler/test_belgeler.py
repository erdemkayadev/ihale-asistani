"""Şartname yükleme: dosya kontrolü, ortak içerik (aynı dosya bir kez işlenir ve bir kez ödenir), kota, hesap izolasyonu.
rag.belge_hazirla GERÇEK (örnek dosyalarla); ajan.kart_hazirla ve kullanim.embedding_al SAHTE (OpenAI'ye istek yok)."""
import glob                                                           # örnek dosyalar
import io                                                             # bellekte dosya
import threading                                                      # eşzamanlı yükleme
import zipfile                                                        # sahte docx

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from procrastinate.contrib.django import app as kuyruk
from procrastinate.testing import InMemoryConnector

import ajan
import kullanim
import rag
from belgeler import isleme
from belgeler.models import BelgeIcerik, BelgeParca, BelgeYukleme
from tuketim.models import Kota, Kullanim
from testler.yardimci import kayit_ol

pytestmark = pytest.mark.django_db
ORNEK_PDF = sorted(glob.glob("belgeler/sartnameler/s02_*.pdf"))[0]   # küçük metinli PDF
ORNEK_DOCX = sorted(glob.glob("belgeler/sartnameler/s01_*.docx"))[0]


@pytest.fixture(autouse=True)
def medya(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path                                    # yüklenen dosyalar geçici klasöre


@pytest.fixture
def bellek_kuyruk():
    baglanti = InMemoryConnector()
    with kuyruk.replace_connector(baglanti):
        yield baglanti


@pytest.fixture
def sahteler(monkeypatch):
    """Kart ve embedding sahte; kaç kez çağrıldığı sayılır."""
    sayac = {"kart": 0, "embedding": 0}

    def kart(belge):
        sayac["kart"] += 1
        kullanim.kaydet("ihale_karti", "gpt-6.1-terra", None)
        belge["kart"] = {"idare": "Örnek İdare"}
        return None

    def embedding(metinler, ad="embedding"):
        sayac["embedding"] += 1
        return [[0.0] * 1536 for _ in metinler]
    monkeypatch.setattr(ajan, "kart_hazirla", kart)
    monkeypatch.setattr(kullanim, "embedding_al", embedding)
    return sayac


def _bayt(yol):
    with open(yol, "rb") as f:
        return f.read()


def _yukle(client, token, bayt, ad="sartname.pdf"):
    """Çok parçalı (multipart) dosya yükleme isteği."""
    return client.post("/api/v1/belgeler", {"dosya": _dosya(bayt, ad)}, HTTP_X_SESSION_TOKEN=token)


def _dosya(bayt, ad):
    f = io.BytesIO(bayt)
    f.name = ad                                                       # Django test istemcisi dosya adını buradan alır
    return f


def _isle_hepsi(bellek_kuyruk):
    for is_ in list(bellek_kuyruk.jobs.values()):
        if is_["status"] == "todo" and is_["task_name"] == "belge_isi":
            isleme.belge_isle(is_["args"]["icerik_id"])
            is_["status"] = "succeeded"


@pytest.fixture
def a(client):
    return kayit_ol(client, "a@x.com")


def test_yukle_isle_hazir(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, _bayt(ORNEK_PDF), "Güvenlik İhalesi.pdf")
    assert r.status_code == 202 and r.json()["durum"] == "isleniyor" and r.json()["ad"] == "Güvenlik İhalesi.pdf"
    _isle_hepsi(bellek_kuyruk)
    d = client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).json()
    assert d["durum"] == "hazir" and d["kart"] == {"idare": "Örnek İdare"} and d["istenen"]
    assert sahteler == {"kart": 1, "embedding": 0}                    # küçük belgede embedding yok
    assert BelgeIcerik.objects.get().kayit["ad"] == "belge"           # ortak içerikte nötr ad


def test_docx_kabul(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, _bayt(ORNEK_DOCX), "teknik.docx")
    assert r.status_code == 202
    _isle_hepsi(bellek_kuyruk)
    assert BelgeIcerik.objects.get().durum == "hazir"


def test_iki_hesap_tek_isleme(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        ra = _yukle(client, a, _bayt(ORNEK_PDF), "a.pdf")
    _isle_hepsi(bellek_kuyruk)
    b = kayit_ol(client, "b@x.com")
    with django_capture_on_commit_callbacks(execute=True):
        rb = _yukle(client, b, _bayt(ORNEK_PDF), "b.pdf")
    _isle_hepsi(bellek_kuyruk)
    assert sahteler["kart"] == 1 and BelgeIcerik.objects.count() == 1 and BelgeYukleme.objects.count() == 2
    assert set(ra.json()) == set(rb.json()) and rb.json()["ad"] == "b.pdf"   # aynı alanlar; kimin yüklediği yok
    assert "sha256" not in rb.json()
    assert list(Kullanim.objects.values_list("kullanici__email", flat=True)) == ["a@x.com"]   # maliyet ilk yükleyende


def test_ayni_hesap_tekrar_kota_dusmez(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r1 = _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    r2 = _yukle(client, a, _bayt(ORNEK_PDF))
    assert r2.status_code == 200 and r2.json()["id"] == r1.json()["id"]
    assert client.get("/api/v1/kullanim", HTTP_X_SESSION_TOKEN=a).json()["belge_kullanilan"] == 1


def test_belge_kotasi(client, a, sahteler, bellek_kuyruk):
    Kota.objects.create(kullanici=get_user_model().objects.get(), aylik_soru=10, aylik_belge=1)
    assert _yukle(client, a, _bayt(ORNEK_PDF)).status_code == 202
    r = _yukle(client, a, _bayt(ORNEK_DOCX), "x.docx")
    assert r.status_code == 429 and r.json()["kod"] == "kota_doldu"


def test_imza_yanlis_422(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, b"bu bir pdf degil" * 100, "sahte.pdf")
    assert r.status_code == 422 and r.json()["kod"] == "dosya_gecersiz" and not BelgeIcerik.objects.exists()


def test_uzanti_yanlis_422(client, a, sahteler, bellek_kuyruk):
    assert _yukle(client, a, _bayt(ORNEK_PDF), "virus.exe").status_code == 422


def test_10mb_ustu_422(client, a, sahteler, bellek_kuyruk):
    assert _yukle(client, a, b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024), "buyuk.pdf").status_code == 422


def test_bozuk_pdf_422(client, a, sahteler, bellek_kuyruk):
    assert _yukle(client, a, b"%PDF-1.4\nbozuk icerik", "bozuk.pdf").status_code == 422


def test_zip_bombasi_docx_422(client, a, sahteler, bellek_kuyruk):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * (200 * 1024 * 1024))   # açılınca 200 MB
    assert _yukle(client, a, tampon.getvalue(), "bomba.docx").status_code == 422


def test_tarali_pdf_hata(client, a, sahteler, bellek_kuyruk, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(rag, "belge_hazirla", lambda *x, **k: None)   # metinsiz belge
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    d = client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).json()
    assert d["durum"] == "hata" and "taranmış" in d["hata_mesaji"].lower() and sahteler["kart"] == 0


def test_hata_sonrasi_yeniden_dener(client, a, sahteler, bellek_kuyruk, monkeypatch, django_capture_on_commit_callbacks):
    gercek = rag.belge_hazirla
    monkeypatch.setattr(rag, "belge_hazirla", lambda *x, **k: (_ for _ in ()).throw(RuntimeError("geçici")))
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    assert BelgeIcerik.objects.get().durum == "hata"
    monkeypatch.setattr(rag, "belge_hazirla", gercek)
    b = kayit_ol(client, "b@x.com")
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, b, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    assert BelgeIcerik.objects.get().durum == "hazir"


def test_kart_hatasi_sonra_yeniden(client, a, sahteler, bellek_kuyruk, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: "Asistan şu an kullanılamıyor (kullanım limiti doldu).")
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    ic = BelgeIcerik.objects.get()
    assert ic.durum == "hazir" and ic.kart_hatasi                     # kartsız da kullanılabilir
    sayac = []
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: sayac.append(1) or belge.update(kart={"x": 1}))
    b = kayit_ol(client, "b@x.com")
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, b, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    ic.refresh_from_db()
    assert sayac == [1] and ic.kayit["kart"] == {"x": 1} and not ic.kart_hatasi


def test_buyuk_belgede_parcalar(client, a, sahteler, bellek_kuyruk, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(rag, "TAM_SINIR", 10_000)                     # örneği "büyük belge" yap
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    ic = BelgeIcerik.objects.get()
    assert ic.tam is False and BelgeParca.objects.filter(icerik=ic).count() == len(ic.kayit["bolumler"])
    assert sahteler["embedding"] == 1


def test_idempotent_isleme(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, a, _bayt(ORNEK_PDF))
    ic = BelgeIcerik.objects.get()
    isleme.belge_isle(ic.id)
    isleme.belge_isle(ic.id)                                          # iş iki kez çalıştı
    assert sahteler["kart"] == 1


def test_baska_hesabin_belgesi_404(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, _bayt(ORNEK_PDF))
    b = kayit_ol(client, "b@x.com")
    assert client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=b).status_code == 404
    assert client.delete(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=b).status_code == 404
    assert client.get("/api/v1/belgeler", HTTP_X_SESSION_TOKEN=b).json()["belgeler"] == []


def test_sil_ve_listele(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, _bayt(ORNEK_PDF))
    assert len(client.get("/api/v1/belgeler", HTTP_X_SESSION_TOKEN=a).json()["belgeler"]) == 1
    assert client.delete(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).status_code == 204
    assert client.get("/api/v1/belgeler", HTTP_X_SESSION_TOKEN=a).json()["belgeler"] == []


def test_silinen_tekrar_yuklenince_geri_gelir(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, _bayt(ORNEK_PDF))
    client.delete(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a)
    r2 = _yukle(client, a, _bayt(ORNEK_PDF))
    assert r2.json()["id"] == r.json()["id"] and len(client.get("/api/v1/belgeler", HTTP_X_SESSION_TOKEN=a).json()["belgeler"]) == 1


@pytest.mark.django_db(transaction=True)
def test_esz_ayni_dosya_tek_is(sahteler, bellek_kuyruk, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    c = Client()
    tokenler = [kayit_ol(c, "a@x.com"), kayit_ol(c, "b@x.com")]
    bayt = _bayt(ORNEK_PDF)
    durumlar = []

    def yukle(t):
        durumlar.append(_yukle(Client(), t, bayt).status_code)
        connection.close()
    iplikler = [threading.Thread(target=yukle, args=(t,)) for t in tokenler]
    [t.start() for t in iplikler]
    [t.join() for t in iplikler]
    assert sorted(durumlar) == [202, 202] or sorted(durumlar) == [200, 202]
    assert BelgeIcerik.objects.count() == 1 and BelgeYukleme.objects.count() == 2
    assert sum(1 for j in bellek_kuyruk.jobs.values() if j["task_name"] == "belge_isi") == 1


# ---------- EKAP paketi (zip) ve EKAP HTML .doc (2026-12-06) ----------

def _ekap_html(baslik, maddeler):
    """EKAP'ın .doc uzantılı HTML belgesi (iso-8859-9)."""
    govde = "".join(f"<p>Madde {no} - {b}</p><p>{g}</p>" for no, b, g in maddeler)
    return (f'<html><head><meta http-equiv="Content-Type" content="text/html; charset=iso-8859-9"/></head><body>'
            f"<p>{baslik}</p>{govde}</body></html>").encode("iso-8859-9")


UZUN = "Bu maddede ilgili bilgiler ayrıntılı olarak yer almaktadır. " * 3
IDARI = _ekap_html("X İHALESİNE AİT İDARİ ŞARTNAME", [
    (1, "İdareye ilişkin bilgiler", "e) İlgili personelinin adı, soyadı ve unvanı: Ali VELİ - Mühendis"),
    (2, "İhale konusu işe ilişkin bilgiler", UZUN), (3, "İhaleye ilişkin bilgiler", UZUN),
    (7, "Katılım ve yeterlik kriterleri", "7.1. İstekliler aşağıdaki belgeleri sunar: a) Teklif mektubu b) Geçici teminat")])


def _zip(dosyalar):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, icerik in dosyalar.items():
            z.writestr(ad, icerik)
    return tampon.getvalue()


def test_zip_kabul(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    paket = _zip({"a_idari_sartname.doc": IDARI, "proje.rar": b"Rar!\x1a\x07\x00" + b"x" * 50})
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, paket, "ihale_dokumani_2026_1.zip")
    assert r.status_code == 202
    ic = BelgeIcerik.objects.get()
    assert ic.uzanti == ".zip" and ic.sayfa is None
    _isle_hepsi(bellek_kuyruk)
    d = client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).json()
    assert d["durum"] == "hazir" and d["istenen"]
    assert d["okunmayanlar"] == [{"ad": "proje.rar", "neden": "arşiv (.rar/.7z) açılamıyor"}]
    assert [x["tur"] for x in d["belgeler"]] == ["İdari Şartname"]
    assert "Ali VELİ" not in str(BelgeIcerik.objects.get().kayit)    # kişisel veri ortak kayda girmez


def test_html_doc_kabul(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, IDARI, "2026-1_idari_sartname.doc")
    assert r.status_code == 202 and BelgeIcerik.objects.get().uzanti == ".doc"
    _isle_hepsi(bellek_kuyruk)
    assert BelgeIcerik.objects.get().durum == "hazir"


def test_ole_doc_red_422_mesaj(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 100, "eski.doc")
    assert r.status_code == 422 and "eski word" in r.json()["mesaj"].lower() and not BelgeIcerik.objects.exists()


def test_paket_bombasi_422(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, _zip({"Teknik.docx": b"\x00" * (5 * 1024 * 1024)}), "p.zip")   # oran > 100
    assert r.status_code == 422 and not BelgeIcerik.objects.exists()


def test_okunabilir_belgesiz_paket_422(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, _zip({"proje.rar": b"Rar!" + b"x" * 30}), "p.zip")
    assert r.status_code == 422 and "okunabilir" in r.json()["mesaj"]


def test_buyuk_zip_mesaji(client, a, sahteler, bellek_kuyruk):
    r = _yukle(client, a, b"PK\x03\x04" + b"0" * (10 * 1024 * 1024), "ihale_dokumani.zip")
    assert r.status_code == 422 and "idari şartnameyi" in r.json()["mesaj"]


def test_eski_kayit_okunmayanlar_bos(client, a, sahteler, bellek_kuyruk, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, _bayt(ORNEK_PDF))
    _isle_hepsi(bellek_kuyruk)
    ic = BelgeIcerik.objects.get()
    ic.kayit = {k: v for k, v in ic.kayit.items() if k not in ("okunmayanlar", "belgeler")}   # değişiklik öncesi kayıt
    ic.save()
    d = client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).json()
    assert d["okunmayanlar"] == [] and d["belgeler"] == []


def test_iscide_paket_hatasi_mesaji(client, a, sahteler, bellek_kuyruk, monkeypatch, django_capture_on_commit_callbacks):
    # on_kontrol'ü geçip işçide reddedilen paket (ör. 151 sayfalık PDF): "tekrar yükleyin" değil asıl neden yazılır
    import paket
    def patla(*a, **k):
        raise paket.PaketHatasi("Belge 151 sayfa; en fazla 150 sayfa okunur.")
    monkeypatch.setattr(rag, "belge_hazirla", patla)
    with django_capture_on_commit_callbacks(execute=True):
        r = _yukle(client, a, _zip({"a_idari_sartname.doc": IDARI}), "p.zip")
    _isle_hepsi(bellek_kuyruk)
    d = client.get(f"/api/v1/belgeler/{r.json()['id']}", HTTP_X_SESSION_TOKEN=a).json()
    assert d["durum"] == "hata" and "151 sayfa" in d["hata_mesaji"]
