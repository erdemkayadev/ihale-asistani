"""Taşıma betiği (K2): SQLite -> PostgreSQL kayıpsız; doğrulama en küçük bozulmayı (1 bit, NULL<->'', eksik satır) yakalar."""
import math
import sqlite3

import psycopg
import pytest

import bulten_tasi
import veri
from testler.test_veri_pg import BILGI, KAYITLAR

ILANLAR = [{"bulten_tarihi": "2026-11-27", "tur": "Hizmet", "ilan_turu": "İHALE İLANLARI", "sira": i, "ikn": f"2026/9{i}",
            "idare": "İL SAĞLIK" if i % 2 else None, "il": "İzmir", "konu": "Temizlik Hizmeti", "ihale_tarihi": "2026-12-22 10:00",
            "usul": "Açık", "gecici_teminat": 3, "gecerlilik_gun": 60} for i in range(1, 8)]


@pytest.fixture
def kaynak(pg_test_adresi, tmp_path, monkeypatch):
    """Küçük SQLite kaynağı (NULL, Türkçe, 1e15, 0.1+0.2) + boş PostgreSQL hedef."""
    yol = tmp_path / "kaynak.db"
    monkeypatch.setattr(veri, "DB_YOLU", str(yol))
    veri.kaynak_sec("sqlite")
    veri.dosyayi_yaz("BULTEN_27112026_MAL_SONUC.pdf", "sonuclar", KAYITLAR, BILGI)
    veri.dosyayi_yaz("BULTEN_27112026_HIZMET.pdf", "ilanlar", ILANLAR, {**BILGI, "tur": "Hizmet", "sonuc": False})
    with psycopg.connect(pg_test_adresi, autocommit=True) as c:
        c.execute("TRUNCATE bulten.ilanlar, bulten.sonuclar, bulten.islenen_dosyalar")
    return str(yol), pg_test_adresi


def _pg(adres, sql, *p):
    with psycopg.connect(adres, autocommit=True) as c:
        c.execute(sql, p)


def test_tasi_dogrula_tamam(kaynak):
    yol, adres = kaynak
    rapor = bulten_tasi.tasi(yol, adres)
    assert rapor.tamam, rapor.farklar
    assert rapor.satirlar == {"ilanlar": 7, "sonuclar": 5, "islenen_dosyalar": 2}
    assert bulten_tasi.dogrula(yol, adres).tamam


def test_eksik_satir_yakalanir(kaynak):
    yol, adres = kaynak
    bulten_tasi.tasi(yol, adres)
    _pg(adres, "DELETE FROM bulten.ilanlar WHERE sira = 3")
    rapor = bulten_tasi.dogrula(yol, adres)
    assert not rapor.tamam and any("ilanlar" in f and "satır" in f for f in rapor.farklar)


def test_degismis_hucre_bir_bit_yakalanir(kaynak):
    yol, adres = kaynak
    bulten_tasi.tasi(yol, adres)
    _pg(adres, "UPDATE bulten.sonuclar SET sozlesme_bedeli = %s WHERE sira = 2", math.nextafter(0.1 + 0.2, 1))
    rapor = bulten_tasi.dogrula(yol, adres)
    assert not rapor.tamam and any("sozlesme_bedeli" in f for f in rapor.farklar)


def test_null_bos_metin_ayri(kaynak):
    yol, adres = kaynak
    bulten_tasi.tasi(yol, adres)
    _pg(adres, "UPDATE bulten.ilanlar SET idare = '' WHERE sira = 2")       # NULL -> ''
    assert not bulten_tasi.dogrula(yol, adres).tamam


def test_turetilmis_bozuk_yakalanir(kaynak):
    yol, adres = kaynak
    bulten_tasi.tasi(yol, adres)
    _pg(adres, "UPDATE bulten.sonuclar SET konu_arama = ' bozuk' WHERE sira = 1")
    rapor = bulten_tasi.dogrula(yol, adres)
    assert not rapor.tamam and any("konu_arama" in f for f in rapor.farklar)


def test_dolu_hedef_yeniden_yoksa_durur(kaynak):
    yol, adres = kaynak
    bulten_tasi.tasi(yol, adres)
    with pytest.raises(bulten_tasi.TasimaHatasi):
        bulten_tasi.tasi(yol, adres)
    assert bulten_tasi.tasi(yol, adres, yeniden=True).tamam


def test_dogrulama_tutmazsa_geri_alinir(kaynak, monkeypatch):
    yol, adres = kaynak
    monkeypatch.setattr(bulten_tasi, "_dogrula_baglanti", lambda *a, **k: ["yapay fark"])
    rapor = bulten_tasi.tasi(yol, adres)
    assert not rapor.tamam
    with psycopg.connect(adres) as c:
        assert c.execute("SELECT COUNT(*) FROM bulten.sonuclar").fetchone()[0] == 0   # hiçbir şey kalmadı


def test_bozuk_sqlite_durur(kaynak, tmp_path):
    yol, adres = kaynak
    bozuk = tmp_path / "bozuk.db"
    bozuk.write_bytes(b"SQLite format 3\x00" + b"\x00" * 200)            # başlık var, içi bozuk
    with pytest.raises((bulten_tasi.TasimaHatasi, sqlite3.DatabaseError)):
        bulten_tasi.tasi(str(bozuk), adres)
