"""Doğrudan Temin Tebliği: tablo hücresindeki iç tablo okunuyor mu, uzun madde başlığı alınıyor mu? ($0)
KİK Word dosyası (belgeler/mevzuat/dosya, git dışı) yoksa atlanır."""
import io                                                           # bellekte Word dosyası
from pathlib import Path                                            # dosya yolu

import pytest                                                       # atlama
from docx import Document                                           # deneme belgesi üretmek için

import mevzuat_hazirla as mh                                        # parçalayıcı
import mevzuat_indir                                                # Word metin çıkarıcı

DOSYA = Path("belgeler/mevzuat/dosya/1454.docx")                    # tebliğin KİK'ten indirilen hâli


def test_hucre_icindeki_tablo_okunur():
    belge = Document()                                              # dış tablo, tek hücresinde iç tablo
    dis = belge.add_table(rows=1, cols=1)
    hucre = dis.cell(0, 0)
    hucre.paragraphs[0].text = "Üst paragraf"
    ic = hucre.add_table(rows=1, cols=2)
    ic.cell(0, 0).text, ic.cell(0, 1).text = "MADDE 1- iç metin", "ikinci hücre"
    bayt = io.BytesIO(); belge.save(bayt)
    metin = mevzuat_indir._metin(bayt.getvalue(), ".docx")
    assert "Üst paragraf" in metin and "MADDE 1- iç metin | ikinci hücre" in metin   # iç tablo kaybolmaz


def test_ic_tablosuz_hucre_eskisi_gibi():
    belge = Document()                                              # düz tablo: çıktı biçimi değişmemeli
    t = belge.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "a", "b"
    bayt = io.BytesIO(); belge.save(bayt)
    assert mevzuat_indir._metin(bayt.getvalue(), ".docx").strip() == "a | b"


@pytest.mark.skipif(not DOSYA.exists(), reason="tebliğ dosyası yok")
def test_teblig_tum_maddeler_ve_uzun_baslik():
    metin = mevzuat_indir._metin(DOSYA.read_bytes(), ".docx")
    assert len(metin) > 15000                                       # eskiden sadece kapak tablosu (683 karakter)
    import json                                                     # katalog
    katalog = json.load(open("belgeler/mevzuat/katalog.json", encoding="utf-8"))
    belge = next(b for b in mh.guncel_belgeler(katalog) if b["id"] == "1454")   # kapsamda, güncel sürüm
    d = mh.dokumanlar(belge)[0]                                     # yükleyicinin kullandığı yol
    assert len(d["metin"]) > 15000 and "MADDE 23" in d["metin"]    # diskteki metin de iç tabloyla okunmuş
    parcalar = mh.parcala(d["metin"], d)
    maddeler = {p["madde"] for p in parcalar}
    assert {str(i) for i in range(1, 24)} <= maddeler               # 23 madde
    m14 = next(p for p in parcalar if p["madde"] == "14")
    assert m14["bolum"].startswith("Parasal limitler kapsamında yapılacak alımlar")   # 108 karakterlik başlık
    m13 = "\n".join(p["metin"] for p in parcalar if p["madde"] == "13")
    assert "Parasal limitler kapsamında" not in m13                 # başlık önceki maddeye yapışmaz


def test_madde_satiri_baslik_sayilmaz():
    metin = ("Giriş metni\nBirinci\nMADDE 1- (1) Bu madde yeterince uzun bir gövde metnine sahiptir ve okunur.\n"
             "GEÇİCİ MADDE 2- (Mülga madde: 1/1/2020-12345 R.G./1. md.)\n"
             "MADDE 3- (1) Bu madde de yeterince uzun bir gövde metnine sahiptir ve okunur.\n"
             "Dördüncü\nMADDE 4- (1) Bu madde de yeterince uzun bir gövde metnine sahiptir ve okunur.\n")
    bolumler = {x["no"]: x["baslik"] for x in mh._maddeler(metin) if x["no"]}   # madde no -> başlık
    assert bolumler[4] == "Dördüncü"                                # normal başlık hâlâ alınıyor
    assert not bolumler.get(3, "").upper().startswith("GEÇİCİ MADDE")


def test_dogrudan_temin_sorusunda_teblig_gelir():
    import mevzuat, mevzuat_db                                      # arama
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    eski = mevzuat._vektor
    mevzuat._vektor = lambda metin: [1.0] + [0.0] * 1535            # OpenAI yok
    try:
        for soru in ["doğrudan teminde hangi belgeler istenebilir", "dogrudan temin duyurusu kac gun yayinda kalir"]:
            sonuc = mevzuat.ara(soru, k=8, db=db)
            assert any(x["belge_id"] == "1454__0" for x in sonuc[:4]), soru   # tebliğ ilk sıralarda
        assert not any(x["belge_id"] == "1454__0" for x in mevzuat.ara("kesin teminat oranı", k=8, db=db))
    finally:
        mevzuat._vektor = eski


def test_baslik_eslesmesi_turkce_karaktersiz():
    from datetime import date
    import mevzuat, mevzuat_db                                      # başlık eşleşmesi
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    param = {"turler": mevzuat.TURLER, "tarih": date.today(), "gerekce": False}
    for soru in ["doğrudan temin neden var", "dogrudan temin neden var", "DOGRUDAN TEMIN nedir"]:
        assert ("kanun_4734__0", "22") in [(x["belge_id"], x["madde"]) for x in mevzuat._baslik_eslesen(db, soru, param)], soru


def test_teblig_basligi_ihale_sorusuna_karismaz():
    from datetime import date
    import mevzuat, mevzuat_db                                      # başlık eşleşmesi
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    param = {"turler": mevzuat.TURLER, "tarih": date.today(), "gerekce": False}
    for soru in ["teklif mektubunda istenen bilgiler nelerdir", "açık ihalede tekliflerin istenmesi",
                 "yasaklama kararı olan firma alımlara katılabilir mi", "ihale dokümanı diğer hususlar"]:
        assert not [x for x in mevzuat._baslik_eslesen(db, soru, param) if x["belge_id"] == "1454__0"], soru
    soru = "doğrudan teminde tekliflerin istenmesi"                 # doğrudan temin sorusunda tebliğ başlığı gelir
    assert any(x["belge_id"] == "1454__0" for x in mevzuat._baslik_eslesen(db, soru, param))
    for yazim in ["doğrudan  temin limiti", "doğrudan-temin", "dogrudantemin nedir"]:   # yazım çeşitleri
        assert mevzuat.DT_SORUSU.search(mevzuat.kurallar.sade(yazim)), yazim


def _cevapla(soru, monkeypatch):
    from datetime import date
    import mevzuat, mevzuat_db                                      # yönlendirme
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None,
                                                                 "dayanaklar": [], "eksik_bilgi": None})
    return mevzuat.mevzuat_cevapla(soru, bugun=date(2026, 12, 5), db=db, kullanici_metni=soru, kullanici_metinleri=[soru])


def test_dogrudan_teminde_ihale_kurali_hesaplanmaz(monkeypatch):
    for soru in ["doğrudan teminde geçici teminat ne kadar", "dt ile alımda kesin teminat yüzde kaç",
                 "22/d kapsamında 300 bin TL alım yapıyoruz kesin teminat ne kadar",
                 "doğrudan temin sonucu 01.12.2026 bildirildi şikayet son gün ne",
                 "doğrudan teminde sözleşmeye davet edildik kaç gün içinde imzalamalıyız",
                 "doğrudan temin limitini aşmamak için alımı ikiye bölebilir miyiz",
                 "dogrudan temin limiti asilirsa ne olur ihale mi gerekir"]:
        c = _cevapla(soru, monkeypatch)                            # ihale kuralı (teminat %3/%6, şikayet, davet) hesaplanmaz
        assert not c.get("kural") and "%3" not in c["cevap"] and "%6" not in c["cevap"], (soru, c["cevap"][:120])
    for soru in ["doğrudan teminde fiyat farkı verilir mi", "doğrudan teminde iş deneyim belgesi istenir mi"]:
        assert not _cevapla(soru, monkeypatch).get("soru_sor"), soru   # iş türü sorulmaz (tebliğ türden bağımsız)
    c = _cevapla("büyükşehirde doğrudan temin limiti ne kadar", monkeypatch)
    assert c.get("kural") and "1.021.827" in c["cevap"]             # tutar sorusu kuralda kalır


def test_teblig_madde_numarasiyla_ve_kisa_yazimla():
    import mevzuat, mevzuat_db                                      # arama
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    eski = mevzuat._vektor
    mevzuat._vektor = lambda metin: [1.0] + [0.0] * 1535            # OpenAI yok
    try:
        sonuc = mevzuat.ara("doğrudan temin tebliği madde 14 ne diyor", k=8, db=db)
        assert (sonuc[0]["belge_id"], sonuc[0]["madde"]) == ("1454__0", "14")
        assert any(x["belge_id"] == "1454__0" for x in mevzuat.ara("DT ile alımda sözleşme şart mı", k=8, db=db))
        assert any(x["belge_id"] == "1454__0" for x in mevzuat.ara("22/d alımlarında yasaklı kontrolü", k=8, db=db))
        assert not mevzuat.dt_sorusu_mu("madde 22 de ne yazıyor") and not mevzuat.dt_sorusu_mu("doğrudan teminat")
    finally:
        mevzuat._vektor = eski
