"""Çekirdek testleri için PostgreSQL test veritabanı (ihale_veri_test): oturum başında kurulur, sonunda silinir.
Gerçek veritabanlarına (ihale, ihale_api) dokunulmaz. PostgreSQL yoksa bu fixture'ı kullanan testler atlanır."""
import os

import pytest

TEST_VT = "ihale_veri_test"                                           # sadece testlerin kullandığı veritabanı


def _sunucu_adresi():
    """PG_URL'deki sunucu (veritabanı adı hariç)."""
    from dotenv import load_dotenv                                    # .env'den PG_URL
    load_dotenv(".env")
    pg = os.getenv("PG_URL")
    return pg.rsplit("/", 1)[0] if pg else None


@pytest.fixture(scope="session")
def pg_test_adresi():
    """Test veritabanını sıfırdan kurar (şema dahil), adresini döner; oturum sonunda siler."""
    import psycopg
    sunucu = _sunucu_adresi()
    if not sunucu:
        pytest.skip("PG_URL yok")
    try:
        with psycopg.connect(sunucu + "/postgres", autocommit=True, connect_timeout=3) as c:
            c.execute(f"DROP DATABASE IF EXISTS {TEST_VT} WITH (FORCE)")
            c.execute(f"CREATE DATABASE {TEST_VT}")
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL (Docker ihale-pg) açık değil")
    adres = f"{sunucu}/{TEST_VT}"
    import veri
    veri.pg_sema_kur(adres)
    yield adres
    veri.kaynak_sec("sqlite")                                         # havuzu kapat (veritabanı silinebilsin)
    with psycopg.connect(sunucu + "/postgres", autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {TEST_VT} WITH (FORCE)")


@pytest.fixture
def iki_kaynak(pg_test_adresi, tmp_path, monkeypatch):
    """Boş SQLite dosyası + boş PostgreSQL tabloları. Döner: kaynak değiştirici fonksiyon `kullan("sqlite"|"postgres")`."""
    import psycopg
    import veri
    monkeypatch.setattr(veri, "DB_YOLU", str(tmp_path / "test.db"))
    monkeypatch.setenv("VERI_PG_ADRESI", pg_test_adresi)
    with psycopg.connect(pg_test_adresi, autocommit=True) as c:
        c.execute("TRUNCATE bulten.ilanlar, bulten.sonuclar, bulten.islenen_dosyalar")
    yield veri.kaynak_sec
    veri.kaynak_sec("sqlite")


@pytest.fixture(autouse=True)
def _kaynak_geri_al():
    """Her test sonunda veri kaynağı ve bayraklar testten önceki hâline döner (testler birbirini etkilemesin)."""
    import veri
    onceki = (veri.KAYNAK, veri.GOLGE, veri.CIFT_YAZIM)
    veri.GOLGE = veri.CIFT_YAZIM = False                              # testler gerçek gölge istatistiğine karışmasın (isteyen açar)
    yield
    veri.golge_bekle()
    if veri.KAYNAK != onceki[0]:
        veri.kaynak_sec(onceki[0])
    veri.GOLGE, veri.CIFT_YAZIM = onceki[1], onceki[2]
