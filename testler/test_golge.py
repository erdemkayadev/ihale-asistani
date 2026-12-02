"""Gölge okuma (K5) ve çift yazım: PostgreSQL cevap verir, aynı sorgu arka planda SQLite'ta koşar, fark kaydedilir;
kullanıcı gölgeyi asla beklemez. Model yok."""
import sqlite3
import time

import psycopg
import pytest

import veri
from testler.test_veri_pg import BILGI, KAYITLAR


@pytest.fixture
def golge(iki_kaynak, pg_test_adresi, monkeypatch):
    """İki kaynakta aynı veri; gölge açık; her testte fark tablosu boş."""
    for kaynak in ("sqlite", "postgres"):
        iki_kaynak(kaynak)
        veri.dosyayi_yaz("d.pdf", "sonuclar", KAYITLAR, BILGI)
    with psycopg.connect(pg_test_adresi, autocommit=True) as c:
        c.execute("TRUNCATE bulten.golge_farklar")
    iki_kaynak("postgres")
    monkeypatch.setattr(veri, "GOLGE", True)
    monkeypatch.setattr(veri, "CIFT_YAZIM", True)                     # gölge sadece çift yazımla anlamlı (SQLite güncel)
    veri.golge_sayac.clear()
    yield pg_test_adresi
    veri.golge_bekle()


def _farklar(adres):
    with psycopg.connect(adres) as c:
        return c.execute("SELECT sql, pg_ozet, sqlite_ozet FROM bulten.golge_farklar ORDER BY id").fetchall()


def test_golge_ayni_kayit_yok(golge):
    sonuc = veri.sorgu(f"SELECT ikn, sozlesme_bedeli FROM sonuclar ORDER BY {veri.PK}")
    veri.golge_bekle()
    assert len(sonuc) == 5 and _farklar(golge) == [] and veri.golge_sayac["karsilastirilan"] == 1


def test_golge_fark_kaydedilir(golge):
    with sqlite3.connect(veri.DB_YOLU) as db:
        db.execute("UPDATE sonuclar SET sozlesme_bedeli = 1 WHERE sira = 1")   # SQLite tarafı farklı
    veri.sorgu(f"SELECT ikn, sozlesme_bedeli FROM sonuclar ORDER BY {veri.PK}")
    veri.golge_bekle()
    farklar = _farklar(golge)
    assert len(farklar) == 1 and "sozlesme_bedeli" in farklar[0][0] and veri.golge_sayac["fark"] == 1


def test_golge_ifadeleri_sqlite_karsiligiyla(golge):
    """PostgreSQL'e özgü sütun (konu_arama) gölgede SQLite ifadesine (arama_metni(konu)) çevrilir; sahte fark yok."""
    veri.sorgu(f"SELECT ikn FROM sonuclar WHERE {veri.ARAMA('konu')} LIKE ? ORDER BY {veri.PK}", ["% perde%"])
    veri.golge_bekle()
    assert _farklar(golge) == [] and veri.golge_sayac["karsilastirilan"] == 1


def test_golge_yavas_sqlite_beklemez(golge, monkeypatch):
    asil = veri._sqlite_golge_sorgu

    def yavas(*a, **k):
        time.sleep(3)
        return asil(*a, **k)
    monkeypatch.setattr(veri, "_sqlite_golge_sorgu", yavas)
    monkeypatch.setattr(veri, "GOLGE_ZAMAN_ASIMI", 1)
    bas = time.perf_counter()
    veri.sorgu(f"SELECT ikn FROM sonuclar ORDER BY {veri.PK}")
    assert time.perf_counter() - bas < 1                              # kullanıcı beklemedi
    veri.golge_bekle()
    assert _farklar(golge) == [] and veri.golge_sayac["atlanan"] == 1   # zaman aşımı fark sayılmaz


def test_cift_yazim_iki_kaynaga(iki_kaynak, monkeypatch):
    iki_kaynak("postgres")
    monkeypatch.setattr(veri, "CIFT_YAZIM", True)
    veri.dosyayi_yaz("c.pdf", "sonuclar", KAYITLAR[:2], BILGI)
    assert veri.sorgu("SELECT COUNT(*) FROM sonuclar")[0][0] == 2
    with sqlite3.connect(veri.DB_YOLU) as db:
        assert db.execute("SELECT COUNT(*) FROM sonuclar").fetchone()[0] == 2
        assert db.execute("SELECT kayit FROM islenen_dosyalar WHERE dosya = 'c.pdf'").fetchone()[0] == 2


def test_cift_yazim_sqlite_hatasi_pg_geri_alir(iki_kaynak, monkeypatch):
    iki_kaynak("postgres")
    monkeypatch.setattr(veri, "CIFT_YAZIM", True)

    def patla(*a, **k):
        raise sqlite3.OperationalError("disk dolu")
    monkeypatch.setattr(veri, "_sqlite_dosyayi_yaz", patla)
    with pytest.raises(sqlite3.OperationalError):
        veri.dosyayi_yaz("c.pdf", "sonuclar", KAYITLAR[:2], BILGI)
    assert veri.sorgu("SELECT COUNT(*) FROM sonuclar")[0][0] == 0 and not veri.islenmis_mi("c.pdf")


def test_varsayilan_kaynak_postgres(monkeypatch):
    import importlib
    monkeypatch.delenv("VERI_KAYNAGI", raising=False)
    yeni = importlib.reload(veri)
    try:
        assert yeni.KAYNAK == "postgres"
    finally:
        yeni.kaynak_sec("sqlite")


def test_sozluk_sorgu(iki_kaynak):
    for kaynak in ("sqlite", "postgres"):
        iki_kaynak(kaynak)
        veri.dosyayi_yaz("d.pdf", "sonuclar", KAYITLAR[:1], BILGI)
        assert veri.sozluk_sorgu(f"SELECT ikn, konu FROM sonuclar ORDER BY {veri.PK}") == [
            {"ikn": "2026/1", "konu": "Perde-Alımı (Stor)"}]


def test_env_anahtarlari_ice_aktarma_sirasindan_bagimsiz():
    """ajan.py veri'yi load_dotenv()'den ÖNCE içe aktarıyor: veri.py .env'i kendisi yüklemezse gölge/kaynak anahtarları
    uygulamada hiç okunmaz (gölge dönemi boşa geçer)."""
    import os
    import subprocess
    import sys
    kod = ("import ajan, veri; from dotenv import dotenv_values; d = dotenv_values('.env'); "
           "print(veri.GOLGE == (d.get('VERI_GOLGE') == '1'), veri.CIFT_YAZIM == (d.get('VERI_CIFT_YAZIM') == '1'))")
    ortam = {k: v for k, v in os.environ.items() if k not in ("VERI_GOLGE", "VERI_CIFT_YAZIM", "VERI_KAYNAGI")}
    r = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True, encoding="utf-8",
                       env={**ortam, "PYTHONIOENCODING": "utf-8"})
    assert r.stdout.strip() == "True True", r.stdout + r.stderr[-300:]
