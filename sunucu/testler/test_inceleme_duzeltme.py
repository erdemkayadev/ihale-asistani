"""Alt ajan bulguları (kod inceleme + zorlayıcı test, 2026-12-02): her biri önce başarısız test, sonra düzeltme."""
import glob
import io
import subprocess
import sys
import os
import zipfile
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from procrastinate.contrib.django import app as kuyruk
from procrastinate.testing import InMemoryConnector

import ajan
import kullanim
import rag
import temizlik
from belgeler import isleme
from belgeler.models import BelgeIcerik, BelgeYukleme
from sohbet import kopru
from sohbet.models import Mesaj, Sohbet
from tuketim.models import Kullanim
from testler.yardimci import KOK, SIFRE, api, kayit_ol

pytestmark = pytest.mark.django_db
ORNEK_PDF = sorted(glob.glob("belgeler/sartnameler/s02_*.pdf"))[0]
SONUC = {"cevap": "cevap", "araclar": [["sonuc_listesi", {"firma": "GizliFirma"}]], "tablolar": {}, "kaynaklar": [],
         "dogrulanmayan": []}


@pytest.fixture(autouse=True)
def ortam(settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    kopru.belge_onbellegi_temizle()


@pytest.fixture
def bellek_kuyruk():
    baglanti = InMemoryConnector()
    with kuyruk.replace_connector(baglanti):
        yield baglanti


def _pdf():
    with open(ORNEK_PDF, "rb") as f:
        return f.read()


def _yukle(client, token, bayt=None, ad="s.pdf"):
    d = io.BytesIO(bayt if bayt is not None else _pdf())
    d.name = ad
    return client.post("/api/v1/belgeler", {"dosya": d}, HTTP_X_SESSION_TOKEN=token)


def _soru_hazirla(client, monkeypatch, sor):
    """Kayıt + sohbet + soru; döner (token, cevap mesajı id)."""
    monkeypatch.setattr(ajan, "sor", sor)
    token = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", token).json()["id"]
    with kuyruk.replace_connector(InMemoryConnector()):
        r = api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin="soru")
    return token, r.json()["asistan_mesaji"]["id"]


# ---------- K1: e-posta sayımı / 500 ----------
def test_kayit_var_olan_eposta_ayni_yanit(client):
    kayit_ol(client, "a@x.com")
    cache.clear()                                                     # 3 dk hız penceresi dışındaymış gibi
    yeni = client.post(f"{KOK}/auth/signup", {"email": "yeni@x.com", "password": SIFRE}, content_type="application/json")
    cache.clear()
    var = client.post(f"{KOK}/auth/signup", {"email": "a@x.com", "password": SIFRE}, content_type="application/json")
    assert var.status_code == yeni.status_code != 500


def test_sifre_sifirlama_bilinmeyen_eposta_ayni_yanit(client):
    kayit_ol(client, "a@x.com")
    cache.clear()
    bilinen = client.post(f"{KOK}/auth/password/request", {"email": "a@x.com"}, content_type="application/json")
    cache.clear()
    bilinmeyen = client.post(f"{KOK}/auth/password/request", {"email": "yok@x.com"}, content_type="application/json")
    assert bilinen.status_code == bilinmeyen.status_code != 500


# ---------- Ö3 / inceleme 1: iş sürerken hesap silinir ----------
@pytest.mark.django_db(transaction=True)
def test_soru_islenirken_hesap_silinir(client, monkeypatch):
    def sor(*x, **k):
        kullanim.kaydet("ajan", "m", None)
        get_user_model().objects.all().delete()                       # kullanıcı tam bu sırada hesabını sildi
        return dict(SONUC)
    _, mid = _soru_hazirla(client, monkeypatch, sor)
    kopru.soru_isle(mid)                                              # çökmemeli
    assert list(Kullanim.objects.values_list("kullanici", flat=True)) == [None]   # harcama kayda geçti


@pytest.mark.django_db(transaction=True)
def test_belge_islenirken_hesap_silinir(client, monkeypatch, bellek_kuyruk):
    def kart(belge):
        kullanim.kaydet("ihale_karti", "m", None)
        get_user_model().objects.all().delete()
        belge["kart"] = {"x": 1}
    monkeypatch.setattr(ajan, "kart_hazirla", kart)
    token = kayit_ol(client, "a@x.com")
    _yukle(client, token)
    isleme.belge_isle(BelgeIcerik.objects.get().id)                   # çökmemeli
    assert list(Kullanim.objects.values_list("kullanici", flat=True)) == [None]


# ---------- Ö6: zaman aşımından sonra geç biten iş ----------
def test_takili_sonra_isci_bitirir_iade_kalir(client, monkeypatch):
    def sor(*x, **k):
        temizlik.takili_mesajlar(simdi=timezone.now() + timedelta(minutes=30))   # bu arada temizlik çalıştı
        return dict(SONUC)
    _, mid = _soru_hazirla(client, monkeypatch, sor)
    kopru.soru_isle(mid)
    m = Mesaj.objects.get(id=mid)
    assert m.durum == "hata" and m.hak_iade and m.hata_kodu == "zaman_asimi"


# ---------- Ö2: aynı iş eşzamanlı iki kez ----------
def test_ayni_soru_isi_ic_ice_iki_kez(client, monkeypatch):
    cagri = []

    def sor(*x, **k):
        cagri.append(1)
        if len(cagri) == 1:
            kopru.soru_isle(mid_kutu[0])                              # ikinci işçi aynı işi aldı
        return dict(SONUC)
    mid_kutu = []
    monkeypatch.setattr(ajan, "sor", sor)
    token = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", token).json()["id"]
    with kuyruk.replace_connector(InMemoryConnector()):
        mid_kutu.append(api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin="soru").json()["asistan_mesaji"]["id"])
    kopru.soru_isle(mid_kutu[0])
    assert len(cagri) == 1


def test_ayni_belge_isi_ic_ice_iki_kez(client, monkeypatch, bellek_kuyruk):
    cagri = []

    def kart(belge):
        cagri.append(1)
        if len(cagri) == 1:
            isleme.belge_isle(BelgeIcerik.objects.get().id)
        belge["kart"] = {"x": 1}
    monkeypatch.setattr(ajan, "kart_hazirla", kart)
    _yukle(client, kayit_ol(client, "a@x.com"))
    isleme.belge_isle(BelgeIcerik.objects.get().id)
    assert len(cagri) == 1


# ---------- inceleme 2: takılı belge içeriği ----------
def test_takili_belge_kurtarilir(client, monkeypatch, bellek_kuyruk, django_capture_on_commit_callbacks):
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: belge.update(kart={"x": 1}))
    token = kayit_ol(client, "a@x.com")
    _yukle(client, token)
    BelgeIcerik.objects.update(isci_basladi=timezone.now() - timedelta(minutes=31))   # işçi öldü
    assert temizlik.takili_belgeler() == 1
    assert BelgeIcerik.objects.get().durum == "hata"
    bellek_kuyruk.jobs.clear()
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, token)                                         # tekrar yükleme yeniden işler
    assert BelgeIcerik.objects.get().durum == "isleniyor" and len(bellek_kuyruk.jobs) == 1


def test_kuyrukta_bekleyen_belge_takili_sayilmaz(client, bellek_kuyruk):
    _yukle(client, kayit_ol(client, "a@x.com"))
    BelgeIcerik.objects.update(guncelleme=timezone.now() - timedelta(minutes=20))   # sadece kuyrukta bekliyor
    assert temizlik.takili_belgeler() == 0


# ---------- inceleme 3: NUL karakteri + tekrar sınırı ----------
def test_nul_karakterli_belge_kaydedilir(client, monkeypatch, bellek_kuyruk):
    gercek = rag.belge_hazirla

    def nul_li(*x, **k):
        b = gercek(*x, **k)
        b["metin"] += "\x00"
        b["bolumler"][0]["metin"] += "\x00son"
        return b
    monkeypatch.setattr(rag, "belge_hazirla", nul_li)
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: belge.update(kart={"x": "a\x00b"}))
    _yukle(client, kayit_ol(client, "a@x.com"))
    isleme.belge_isle(BelgeIcerik.objects.get().id)
    ic = BelgeIcerik.objects.get()
    assert ic.durum == "hazir" and "\x00" not in str(ic.kayit)


def test_hata_icerik_en_cok_3_deneme(client, monkeypatch, bellek_kuyruk):
    monkeypatch.setattr(rag, "belge_hazirla", lambda *x, **k: (_ for _ in ()).throw(RuntimeError("bozuk")))
    token = kayit_ol(client, "a@x.com")
    for _ in range(5):
        _yukle(client, token)
        icerik_id = BelgeIcerik.objects.get().id
        isleme.belge_isle(icerik_id)
    assert BelgeIcerik.objects.get().deneme == 3                      # 3'ten sonra yeniden işlenmez (para yok)


# ---------- Ö1: kart yeniden denemesi ----------
def test_kart_yeniden_denemesi_tetikleyene_yazilir_ve_a_beklemez(client, monkeypatch, bellek_kuyruk,
                                                                 django_capture_on_commit_callbacks):
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: (kullanim.kaydet("kart", "m", None), "limit doldu")[1])
    a = kayit_ol(client, "a@x.com")
    bid = _yukle(client, a).json()["id"]
    isleme.belge_isle(BelgeIcerik.objects.get().id)
    assert BelgeIcerik.objects.get().kart_hatasi
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: (kullanim.kaydet("kart", "m", None), belge.update(kart={"x": 1}))[0])
    b = kayit_ol(client, "b@x.com")
    with django_capture_on_commit_callbacks(execute=True):
        _yukle(client, b)                                             # B'nin yüklemesi kartı yeniden dener
    assert BelgeIcerik.objects.get().durum == "hazir"                 # A'nın sohbeti 409 almaz
    sid = api(client, "post", "/sohbetler", a).json()["id"]
    api(client, "patch", f"/sohbetler/{sid}", a, belge=bid)
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: dict(SONUC))
    assert api(client, "post", f"/sohbetler/{sid}/mesajlar", a, metin="soru").status_code == 202
    for j in list(bellek_kuyruk.jobs.values()):
        if j["task_name"] == "belge_isi" and j["status"] == "todo":
            isleme.belge_isle(j["args"]["icerik_id"], j["args"].get("kullanici_id"))
            j["status"] = "succeeded"
    assert BelgeIcerik.objects.get().kayit["kart"] == {"x": 1}
    assert sorted(Kullanim.objects.values_list("kullanici__email", flat=True)) == ["a@x.com", "b@x.com"]


# ---------- Ö4: büyük docx ----------
def test_acilinca_buyuk_docx_reddedilir(client):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"<w:t>" + b"a" * (25 * 1024 * 1024) + b"</w:t>")
    assert _yukle(client, kayit_ol(client, "a@x.com"), tampon.getvalue(), "b.docx").status_code == 422


def test_cok_uzun_metin_hata(client, monkeypatch, bellek_kuyruk):
    gercek = rag.belge_hazirla

    def uzun(*x, **k):
        b = gercek(*x, **k)
        b["metin"] = "a" * 3_000_001
        return b
    monkeypatch.setattr(rag, "belge_hazirla", uzun)
    monkeypatch.setattr(ajan, "kart_hazirla", lambda belge: pytest.fail("kart çağrıldı"))
    _yukle(client, kayit_ol(client, "a@x.com"))
    isleme.belge_isle(BelgeIcerik.objects.get().id)
    assert BelgeIcerik.objects.get().durum == "hata"


# ---------- Ö5: geçmiş app.py gibi hata cevaplarını da içerir ----------
def test_gecmis_hata_cevabi_dahil(client, monkeypatch):
    token, mid = _soru_hazirla(client, monkeypatch, lambda *x, **k: {**SONUC, "cevap": "Kullanım limiti doldu.", "hata": "X"})
    kopru.soru_isle(mid)
    s = Mesaj.objects.get(id=mid).sohbet
    assert [g["content"] for g in kopru.gecmis(s, haric=[])] == ["soru", "Kullanım limiti doldu."]


# ---------- inceleme 6: panelde izinsiz içerik ----------
def test_admin_izinsiz_baslik_iz_dosya_adi_gorunmez(client, monkeypatch):
    from django.contrib.auth.models import Permission
    u = get_user_model().objects.create_user(email="a@x.com", password=SIFRE)
    s = Sohbet.objects.create(kullanici=u, baslik="GİZLİBAŞLIK")
    m = Mesaj.objects.create(sohbet=s, rol="assistant", iz={"araclar": [["x", {"firma": "GizliFirma"}]], "model": "m"})
    ic = BelgeIcerik.objects.create(sha256="z" * 64, boyut=1, uzanti=".pdf", durum="hazir")
    BelgeYukleme.objects.create(kullanici=u, icerik=ic, ad="GİZLİDOSYA.pdf")
    p = get_user_model().objects.create_user(email="p@x.com", password=SIFRE, is_staff=True)
    p.user_permissions.add(*Permission.objects.filter(codename__in=["view_sohbet", "view_mesaj", "view_belgeyukleme"]))
    client.force_login(p)
    sayfalar = [f"/yonetim/sohbet/sohbet/{s.id}/change/", f"/yonetim/sohbet/mesaj/{m.id}/change/",
                "/yonetim/sohbet/mesaj/", "/yonetim/belgeler/belgeyukleme/"]
    for yol in sayfalar:
        icerik = client.get(yol).content.decode()
        assert "GİZLİBAŞLIK" not in icerik and "GizliFirma" not in icerik and "GİZLİDOSYA" not in icerik, yol


# ---------- inceleme 4: proxy arkasında IP ----------
def test_uretim_guvenilir_proxy():
    ortam = {**os.environ, "DJANGO_SETTINGS_MODULE": "ayarlar.uretim", "DJANGO_SECRET_KEY": "x" * 60,
             "DJANGO_ALLOWED_HOSTS": "a", "PYTHONIOENCODING": "utf-8"}
    kod = "import django;django.setup();from django.conf import settings;print(settings.ALLAUTH_TRUSTED_PROXY_COUNT)"
    sunucu = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-c", f"import sys,os;sys.path[:0]=[{sunucu!r},{os.path.dirname(sunucu)!r}];{kod}"],
                       capture_output=True, text=True, env=ortam, encoding="utf-8")
    assert r.stdout.strip() == "1", r.stderr[-500:]


# ---------- küçük 500'ler ve girdi kenarları ----------
def test_nul_girdiler_500_vermez(client, monkeypatch):
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: dict(SONUC))
    t = kayit_ol(client, "a@x.com")
    assert api(client, "patch", "/ben", t, ad="a\x00b").status_code == 200
    r = api(client, "post", "/sohbetler", t, baslik="b\x00c")
    assert r.status_code == 201 and r.json()["baslik"] == "bc"
    with kuyruk.replace_connector(InMemoryConnector()):
        assert api(client, "post", f"/sohbetler/{r.json()['id']}/mesajlar", t, metin="so\x00ru").status_code == 202
    assert Mesaj.objects.get(rol="user").metin == "soru"


def test_uzun_ad_kesilir(client):
    t = kayit_ol(client, "a@x.com")
    r = api(client, "patch", "/ben", t, ad="a" * 180, firma_adi="f" * 250)
    assert r.status_code == 200 and len(r.json()["ad"]) == 150 and len(r.json()["firma_adi"]) == 200


def test_dev_sayfa_numarasi(client):
    t = kayit_ol(client, "a@x.com")
    assert api(client, "get", "/sohbetler?sayfa=100000000000000000000", t).status_code in (200, 422)


def test_ay_9999(client):
    t = kayit_ol(client, "a@x.com")
    assert api(client, "get", "/kullanim?ay=9999-12", t).status_code == 422


def test_gorunmez_soru_422(client):
    t = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", t).json()["id"]
    assert api(client, "post", f"/sohbetler/{sid}/mesajlar", t, metin="​  ﻿").status_code == 422


def test_bos_secim_422(client):
    t = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", t).json()["id"]
    assert api(client, "post", f"/sohbetler/{sid}/secim", t, anahtar="", ad="   ").status_code == 422


def test_sifir_sayfa_pdf_422(client):
    from pypdf import PdfWriter
    tampon = io.BytesIO()
    PdfWriter().write(tampon)
    assert _yukle(client, kayit_ol(client, "a@x.com"), tampon.getvalue(), "bos.pdf").status_code == 422


def test_sonra_ayni_zaman_kacirmaz(client):
    t = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", t).json()["id"]
    m1 = Mesaj.objects.create(sohbet_id=sid, rol="user", metin="s")
    m2 = Mesaj.objects.create(sohbet_id=sid, rol="assistant", metin="c")
    Mesaj.objects.filter(id=m2.id).update(olusturma=m1.olusturma)     # aynı mikro saniye
    ilk = api(client, "get", f"/sohbetler/{sid}/mesajlar", t).json()["mesajlar"]
    sonra = api(client, "get", f"/sohbetler/{sid}/mesajlar?sonra={ilk[0]['id']}", t).json()["mesajlar"]
    assert [x["id"] for x in ilk[1:]] == [x["id"] for x in sonra]


def test_cevap_her_zaman_sorudan_sonra_siralanir(client, monkeypatch):
    """Yoklama ?sonra=<soru> ile yapılır: cevap aynı mikro saniyede oluşsa bile sırada sorudan SONRA gelmeli."""
    from datetime import datetime, timezone as tz
    an = [datetime(2026, 12, 2, 10, 0, tzinfo=tz.utc)]
    monkeypatch.setattr("django.utils.timezone.now", lambda: an[0])   # bir turdaki iki kayıt aynı an
    t = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", t).json()["id"]
    for i in range(5):                                                # rastgele UUID sırası her seferinde farklı
        an[0] = an[0] + timedelta(seconds=1)                          # saat turdan tura ilerler
        with kuyruk.replace_connector(InMemoryConnector()):
            r = api(client, "post", f"/sohbetler/{sid}/mesajlar", t, metin="soru").json()
        sonra = api(client, "get", f"/sohbetler/{sid}/mesajlar?sonra={r['kullanici_mesaji']['id']}", t).json()["mesajlar"]
        assert [x["id"] for x in sonra] == [r["asistan_mesaji"]["id"]]
        Mesaj.objects.filter(id=r["asistan_mesaji"]["id"]).update(durum="tamam")
