"""Kesin davranış (Görev 2): sonuca etki eden her sıra kesin, firmanın il/tür eşitliği açık kuralla, SQLite'a özgü
fonksiyonlar veri.ARAMA/KUCUK ile soyut, bir PDF'in kayıtları + işareti tek işlemde. Model yok."""
import json
import sqlite3
from collections import Counter
from pathlib import Path

import pytest

import firma
import sql_tarayici
import veri

KOK = Path(__file__).resolve().parent.parent
ESKI_KURALLAR = {"siralama_yok", "pk_esitlik_yok", "nulls_yok", "sqlite_fonk", "bool_toplam", "takma_adsiz_alt_sorgu",
                 "bolme", "yuzde_soru", "like_buyuk"}


def test_en_cok_sayi_buyuk_kazanir():
    assert firma._en_cok(Counter({"Ankara": 3, "İzmir": 2}), {"Ankara": "2025-01-01", "İzmir": "2026-01-01"}) == "Ankara"


def test_en_cok_esitlikte_en_son_sozlesme():
    assert firma._en_cok(Counter({"Ankara": 2, "İzmir": 2}), {"Ankara": "2026-01-02", "İzmir": "2026-03-01"}) == "İzmir"


def test_en_cok_tarih_de_esitse_ad_sirasi():
    assert firma._en_cok(Counter({"İzmir": 2, "Ankara": 2}), {"Ankara": "2026-01-02", "İzmir": "2026-01-02"}) == "Ankara"


def test_en_cok_tarihsiz_en_sona():
    assert firma._en_cok(Counter({"Ankara": 2, "İzmir": 2}), {"İzmir": "2026-01-02"}) == "İzmir"   # tarihi olan önce


def test_en_cok_bos():
    assert firma._en_cok(Counter(), {}) is None


def test_ifade_yardimcilari_sqlite():
    veri.kaynak_sec("sqlite")                                         # SQLite ifadeleri (PostgreSQL'dekiler test_veri_pg'de)
    assert veri.ARAMA("konu") == "arama_metni(konu)" and veri.KUCUK("idare") == "tr_kucuk(idare)"
    assert veri.PK == "bulten_tarihi, tur, ilan_turu, sira"


def test_tarayici_taban_bos():
    """Görev 1 tabanındaki bülten ihlallerinin hepsi düzeltildi; tarayıcı hiçbir ihlal bulmuyor."""
    simdiki = sql_tarayici.tara(sql_tarayici.proje_dosyalari(KOK))
    assert [sql_tarayici.anahtar(i) for i in simdiki if i.kural in ESKI_KURALLAR] == []
    assert json.loads((KOK / "testler" / "sql_ihlal_taban.json").read_text(encoding="utf-8")) == []


def _kayit(sira, ikn="2026/1"):
    return {"bulten_tarihi": "2026-11-27", "tur": "Mal", "ilan_turu": "İHALE İLANLARI", "sira": sira, "ikn": ikn,
            "idare": "X", "il": "Ankara", "konu": "k", "ihale_tarihi": "2026-12-01 10:00", "usul": "Açık",
            "gecici_teminat": 3, "gecerlilik_gun": 60}


def test_dosyayi_yaz_tek_islem(tmp_path, monkeypatch):
    """Kayıtlardan biri hatalıysa ne kayıtlar ne 'işlendi' işareti yazılır (yarım dosya kalmaz)."""
    monkeypatch.setattr(veri, "DB_YOLU", str(tmp_path / "deneme.db"))
    veri.kaynak_sec("sqlite")                                         # geçici SQLite dosyasına yazılır (gerçek veriye değil)
    bilgi = {"bulten_tarihi": "2026-11-27", "tur": "Mal", "sonuc": False}
    with pytest.raises(sqlite3.IntegrityError):
        veri.dosyayi_yaz("BULTEN_27112026_MAL.pdf", "ilanlar", [_kayit(1), _kayit(2, ikn=None)], bilgi)
    assert veri.sorgu("SELECT COUNT(*) FROM ilanlar")[0][0] == 0
    assert not veri.islenmis_mi("BULTEN_27112026_MAL.pdf")
    veri.dosyayi_yaz("BULTEN_27112026_MAL.pdf", "ilanlar", [_kayit(1), _kayit(2)], bilgi)
    assert veri.sorgu("SELECT COUNT(*) FROM ilanlar")[0][0] == 2 and veri.islenmis_mi("BULTEN_27112026_MAL.pdf")


def test_kalite_ve_ozet_calisir():
    """kalite.py ve bulten_ozet.py hatasız çalışır (SQL'leri PostgreSQL uyumlu yazıldı)."""
    import runpy
    import contextlib
    import io
    for ad in ("kalite.py", "bulten_ozet.py"):
        with contextlib.redirect_stdout(io.StringIO()) as cikti:
            runpy.run_path(str(KOK / ad), run_name="__main__")
        assert len(cikti.getvalue()) > 100, ad
