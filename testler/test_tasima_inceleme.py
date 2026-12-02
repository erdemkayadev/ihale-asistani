"""Taşıma dalı alt ajan bulguları (2026-12-02): her biri önce başarısız test, sonra düzeltme. Model yok."""
import threading
import time
import unicodedata
from decimal import Decimal

import psycopg
import pytest

import araclar
import sql_tarayici
import veri
from testler.test_veri_pg import BILGI, KAYITLAR


def _iki(fonk, **k):
    """Gerçek veride iki kaynakta çalıştırır (çökmeden); döner (sqlite, postgres)."""
    import fark_avi
    fark_avi.hazirla()
    return fark_avi.iki_kaynakta(fonk, **k)


@pytest.fixture
def gercek_veri():
    try:
        veri.kaynak_sec("postgres")
        veri.sorgu("SELECT 1 FROM sonuclar LIMIT 1 /* sira: kume */")
    except Exception:
        pytest.skip("ihale_api.bulten yok")


# ---------- 1. kelimesi kalmayan girdi ----------
@pytest.mark.parametrize("konu", ["/", "%", "_", " ", "\t", ",", "​", "*"])
def test_bos_kelime_konu_coKmez(gercek_veri, konu):
    a, b = _iki(araclar.sonuc_istatistigi, konu=konu)
    assert a == b and "__hata__" not in a and '"hata"' in a          # çökme yok; sade hata mesajı


@pytest.mark.parametrize("alan", ["idare", "yuklenici"])
def test_bos_kelime_idare_yuklenici(gercek_veri, alan):
    a, b = _iki(araclar.sonuc_listesi, **{alan: "%"})
    assert a == b and "__hata__" not in a


def test_bos_haric_yok_sayilir(gercek_veri):
    a, b = _iki(araclar.sonuc_istatistigi, konu="temizlik", haric="/")
    c, _ = _iki(araclar.sonuc_istatistigi, konu="temizlik")
    assert a == b == c                                                # boş hariç: süzgeç yok


# ---------- 2. tarih parametresi ----------
@pytest.mark.parametrize("deger", [2025, 2025.5, True, ["2025-01-01"], "2025-01-01\x00", "abc", "2025-13-45x"])
def test_gecersiz_tarih_reddedilir(gercek_veri, deger):
    a, b = _iki(araclar.sonuc_listesi, baslangic=deger)
    assert a == b and "__hata__" not in a and "Geçersiz tarih" in a


@pytest.mark.parametrize("deger", ["2025", "2025-01", "2025-01-01"])
def test_gecerli_tarih_kabul(gercek_veri, deger):
    a, b = _iki(araclar.sonuc_listesi, baslangic=deger)
    assert a == b and "Geçersiz tarih" not in a and "__hata__" not in a


# ---------- 3. aşırı uzun girdi ----------
def test_uzun_konu_iki_kaynakta_ayni(gercek_veri):
    a, b = _iki(araclar.sonuc_listesi, konu="a" * 60_000)
    assert a == b and "__hata__" not in a


def test_cok_kelime_iki_kaynakta_ayni(gercek_veri):
    a, b = _iki(araclar.sonuc_istatistigi, konu=",".join(["temizlik"] * 1200))
    assert a == b and "__hata__" not in a


# ---------- 4. NFD ----------
def test_nfd_nfc_ayni_sonuc(gercek_veri):
    nfc, _ = _iki(araclar.sonuc_listesi, konu="ilaç")
    nfd, _ = _iki(araclar.sonuc_listesi, konu=unicodedata.normalize("NFD", "ilaç"))
    assert nfc == nfd


def test_nfd_il():
    assert araclar._il_bul(unicodedata.normalize("NFD", "İstanbul")) == "İstanbul"


# ---------- 5-7. gölge ----------
@pytest.fixture
def golge(iki_kaynak, pg_test_adresi, monkeypatch):
    iki_kaynak("sqlite")
    veri.dosyayi_yaz("d.pdf", "sonuclar", list(reversed(KAYITLAR)), BILGI)   # SQLite'a ters sırayla: fiziksel sıra farklı
    iki_kaynak("postgres")
    veri.dosyayi_yaz("d.pdf", "sonuclar", KAYITLAR, BILGI)
    with psycopg.connect(pg_test_adresi, autocommit=True) as c:
        c.execute("TRUNCATE bulten.golge_farklar, bulten.golge_sayac")
    monkeypatch.setattr(veri, "GOLGE", True)
    monkeypatch.setattr(veri, "CIFT_YAZIM", True)
    veri.golge_sayac.clear()
    yield pg_test_adresi
    veri.golge_bekle()


def _fark_sayisi(adres):
    with psycopg.connect(adres) as c:
        return c.execute("SELECT COUNT(*) FROM bulten.golge_farklar").fetchone()[0]


def test_golge_kume_sirasiz_sahte_fark_yok(golge):
    veri.sorgu("SELECT ikn FROM sonuclar WHERE tur = ? /* sira: kume */", ["Mal"])
    veri.golge_bekle()
    assert _fark_sayisi(golge) == 0 and veri.golge_sayac["karsilastirilan"] == 1


def test_golge_kume_gercek_fark_yakalanir(golge):
    import sqlite3
    with sqlite3.connect(veri.DB_YOLU) as db:
        db.execute("DELETE FROM sonuclar WHERE sira = 3")
    veri.sorgu("SELECT ikn FROM sonuclar WHERE tur = ? /* sira: kume */", ["Mal"])
    veri.golge_bekle()
    assert _fark_sayisi(golge) == 1


def test_golge_gecersiz_sql_hata_sayilir(golge):
    veri.sorgu("SELECT COUNT(*)::bigint FROM sonuclar")              # SQLite'ta geçersiz söz dizimi
    veri.golge_bekle()
    assert veri.golge_sayac["hata"] == 1 and veri.golge_sayac["atlanan"] == 0


def test_golge_cift_yazimsiz_karsilastirmaz(golge, monkeypatch):
    monkeypatch.setattr(veri, "CIFT_YAZIM", False)                    # SQLite eskir: karşılaştırma anlamsız
    veri.sorgu(f"SELECT ikn FROM sonuclar ORDER BY {veri.PK}")
    veri.golge_bekle()
    assert veri.golge_sayac["karsilastirilan"] == 0 and _fark_sayisi(golge) == 0


def test_golge_kuyruk_sinirli(golge, monkeypatch):
    asil = veri._sqlite_golge_sorgu

    def yavas(*a, **k):
        time.sleep(0.3)
        return asil(*a, **k)
    monkeypatch.setattr(veri, "_sqlite_golge_sorgu", yavas)
    for _ in range(60):
        veri.sorgu(f"SELECT ikn FROM sonuclar ORDER BY {veri.PK}")
    assert len(veri._golge_isler) <= veri.GOLGE_KUYRUK
    veri.golge_bekle()
    assert veri.golge_sayac["kuyruk_dolu"] > 0


def test_golge_takma_ad_cevirisi():
    assert veri._sqlite_karsiligi("SELECT s.ikn FROM sonuclar s WHERE s.konu_arama LIKE ?") == \
        "SELECT s.ikn FROM sonuclar s WHERE arama_metni(s.konu) LIKE ?"
    assert veri._sqlite_karsiligi("WHERE idare_kucuk = ?") == "WHERE tr_kucuk(idare) = ?"


def test_golge_sayac_kaydedilir_ve_kapanis_olcutu(golge):
    for _ in range(3):
        veri.sorgu(f"SELECT ikn FROM sonuclar ORDER BY {veri.PK}")
    veri.golge_bekle()
    veri.golge_kaydet()
    with psycopg.connect(golge) as c:
        toplam = dict(c.execute("SELECT ad, SUM(adet)::bigint FROM bulten.golge_sayac GROUP BY ad").fetchall())
    assert toplam.get("karsilastirilan") == 3
    durum = veri.golge_durumu()
    assert durum["karsilastirilan"] == 3 and durum["fark"] == 0
    assert durum["kapanabilir"] is False                              # en az GOLGE_EN_AZ karşılaştırma gerekir


def test_golge_bekle_hata_firlatmaz(golge, monkeypatch):
    def patla(*a, **k):
        raise RuntimeError("yazılamadı")
    monkeypatch.setattr(veri, "_golge_karsilastir", patla)
    veri.sorgu(f"SELECT ikn FROM sonuclar ORDER BY {veri.PK}")
    veri.golge_bekle()                                                # fırlatmaz (atexit'te havuz kapanabilsin)


# ---------- 8-9. kesinti, havuz, tip ----------
def test_ulasilamayan_veritabani_hizli_hata(monkeypatch):
    monkeypatch.setenv("VERI_PG_ADRESI", "postgresql://x:y@127.0.0.1:1/yok")
    veri.kaynak_sec("postgres")
    bas = time.perf_counter()
    with pytest.raises(Exception):
        veri.sorgu("SELECT 1 /* sira: kume */")
    assert time.perf_counter() - bas < 8
    veri.kaynak_sec("sqlite")


def test_havuz_tek_nesne_eszamanli(pg_test_adresi, monkeypatch):
    monkeypatch.setenv("VERI_PG_ADRESI", pg_test_adresi)
    veri.kaynak_sec("postgres")
    sonuc = []
    iplikler = [threading.Thread(target=lambda: sonuc.append(id(veri._havuz()))) for _ in range(8)]
    [t.start() for t in iplikler]
    [t.join() for t in iplikler]
    assert len(set(sonuc)) == 1
    veri.kaynak_sec("sqlite")


def test_avg_tipi():
    assert veri._sqlite_tipi(Decimal("4.0000000000000000")) == 4.0
    assert isinstance(veri._sqlite_tipi(Decimal("4.0000000000000000")), float)   # AVG: SQLite float
    assert isinstance(veri._sqlite_tipi(Decimal("3")), int)                         # SUM(bigint): SQLite int


# ---------- 10. tarayıcı ----------
def test_tarayici_anahtar_kelime_arguman(tmp_path):
    d = tmp_path / "x.py"
    d.write_text('import veri\nveri.sorgu(sql="SELECT ikn FROM t")\n', encoding="utf-8")
    assert [i.kural for i in sql_tarayici.tara([str(d)])] == ["siralama_yok"]


def test_tarayici_eksik_birincil_anahtar(tmp_path):
    d = tmp_path / "x.py"
    d.write_text('import veri\nveri.sorgu("SELECT ikn FROM t ORDER BY bulten_tarihi, sira")\n', encoding="utf-8")
    assert [i.kural for i in sql_tarayici.tara([str(d)])] == ["pk_esitlik_yok"]   # tur, ilan_turu eksik
