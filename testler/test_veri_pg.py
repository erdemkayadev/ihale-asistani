"""veri.py PostgreSQL yolu: aynı kayıtlar iki kaynakta aynı sorgu sonuçlarını verir (NULL, Türkçe, sıra, tip). Model yok."""
import pytest

import veri

ORTAK = {"tur": "Mal", "ilan_turu": "İHALE SONUÇLARININ İLANLARI"}


def _sonuc(sira, **k):
    """Bir sonuç kaydı (eksik alanlar NULL)."""
    kayit = {"bulten_tarihi": "2026-11-27", "sira": sira, "ikn": f"2026/{sira}", **ORTAK}
    kayit.update(k)
    return kayit


KAYITLAR = [
    _sonuc(1, idare="İZMİR İL SAĞLIK MÜDÜRLÜĞÜ", konu="Perde-Alımı (Stor)", usul="Açık İhale", yuklenici="Işık Ltd.",
           yaklasik_maliyet=1000.5, sozlesme_bedeli=900.25, teklif_sayisi=3, kisimli=0, para_birimi="TRY"),
    _sonuc(2, idare="ISPARTA BELEDİYESİ", konu="perdeler", usul="Pazarlık (MD 21 B)", yuklenici="ıslak A.Ş.",
           yaklasik_maliyet=None, sozlesme_bedeli=0.1 + 0.2, teklif_sayisi=None, kisimli=1),
    _sonuc(3, idare=None, konu="görüntüleme cihazı", usul="Açık İhale", yuklenici=None, sozlesme_bedeli=1e15),
    _sonuc(4, bulten_tarihi="2026-10-31", idare="Ankara Büyükşehir", konu="ET ALIMI", usul="açık ihale",
           yuklenici="Çağrı Gıda", sozlesme_bedeli=5.0, para_birimi="USD"),
    _sonuc(5, bulten_tarihi="2026-10-31", idare="ankara büyükşehir", konu="Su ve et", usul="Açık İhale",
           yuklenici="çağrı gıda", sozlesme_bedeli=5.0),
]
BILGI = {"bulten_tarihi": "2026-11-27", "tur": "Mal", "sonuc": True}
SORGULAR = [                                                          # araçlardaki kalıpların küçük örnekleri
    (f"SELECT ikn FROM sonuclar WHERE {{a}} LIKE ? ORDER BY {veri.PK}", ("konu", "% perde%")),
    (f"SELECT ikn FROM sonuclar WHERE {{a}} LIKE ? ORDER BY {veri.PK}", ("konu", "% et%")),
    (f"SELECT ikn FROM sonuclar WHERE {{k}} LIKE ? ORDER BY {veri.PK}", ("usul", "açık%")),
    (f"SELECT ikn, sozlesme_bedeli FROM sonuclar ORDER BY sozlesme_bedeli DESC NULLS LAST, {veri.PK}", None),
    (f"SELECT ikn, yaklasik_maliyet FROM sonuclar ORDER BY yaklasik_maliyet NULLS FIRST, {veri.PK}", None),
    (f"SELECT {{k}}, COUNT(*) FROM sonuclar WHERE idare IS NOT NULL GROUP BY 1 ORDER BY 1 /* sira: tekil */", ("idare", None)),
    ("SELECT substr(bulten_tarihi, 1, 7) AS ay, COUNT(*) FROM sonuclar GROUP BY ay ORDER BY ay /* sira: tekil */", None),
    ("SELECT SUM(teklif_sayisi), COUNT(DISTINCT yuklenici), MAX(idare), MIN(konu) FROM sonuclar", None),
    (f"SELECT ikn FROM sonuclar WHERE {{a}} LIKE ? ORDER BY {veri.PK}", ("yuklenici", "% ı%")),   # Türkçe ı
]


def _calistir(sql, arg):
    """Şablonu o kaynağın ifadeleriyle doldurup çalıştırır."""
    if arg is None:
        return veri.sorgu(sql)
    sutun, desen = arg
    metin = sql.replace("{a}", veri.ARAMA(sutun)).replace("{k}", veri.KUCUK(sutun))
    return veri.sorgu(metin, [desen] if desen is not None else [])


def test_yer_tutucu():
    assert veri._pg_sql("SELECT a FROM t WHERE b = ? AND c IN (?, ?)") == "SELECT a FROM t WHERE b = %s AND c IN (%s, %s)"


def test_turet():
    k = veri.turet("sonuclar", {"idare": "İZMİR İL SAĞLIK", "konu": "Perde-Alımı", "usul": None, "yuklenici": "Işık"})
    assert k["idare_arama"] == " izmir il sağlık" and k["idare_kucuk"] == "izmir il sağlık"
    assert k["konu_arama"] == " perde alımı" and k["usul_kucuk"] is None and k["yuklenici_arama"] == " ışık"
    assert "yuklenici_arama" not in veri.turet("ilanlar", {"idare": "x", "konu": "y", "usul": "z"})


def test_ifadeler_kaynaga_gore(iki_kaynak):
    iki_kaynak("postgres")
    assert veri.ARAMA("konu") == "konu_arama" and veri.KUCUK("idare") == "idare_kucuk"
    iki_kaynak("sqlite")
    assert veri.ARAMA("konu") == "arama_metni(konu)"


def test_iki_kaynak_ayni_satirlar(iki_kaynak):
    sonuclar = {}
    for kaynak in ("sqlite", "postgres"):
        iki_kaynak(kaynak)
        veri.dosyayi_yaz("BULTEN_27112026_MAL_SONUC.pdf", "sonuclar", KAYITLAR, BILGI)
        sonuclar[kaynak] = [repr(_calistir(sql, arg)) for sql, arg in SORGULAR]
    for i, (s, p) in enumerate(zip(sonuclar["sqlite"], sonuclar["postgres"])):
        assert s == p, f"sorgu {i}: {SORGULAR[i][0][:70]}\nsqlite={s}\npg={p}"


def test_tipler_ayni(iki_kaynak):
    """Değer tipleri: int, float, str, None — Decimal ya da başka tip yok."""
    for kaynak in ("sqlite", "postgres"):
        iki_kaynak(kaynak)
        veri.dosyayi_yaz("BULTEN_27112026_MAL_SONUC.pdf", "sonuclar", KAYITLAR, BILGI)
        satir = veri.sorgu("SELECT sira, sozlesme_bedeli, konu, yaklasik_maliyet FROM sonuclar WHERE sira = 2 /* sira: kume */")[0]
        assert [type(x).__name__ for x in satir] == ["int", "float", "str", "NoneType"], kaynak
        assert satir[1] == 0.1 + 0.2                                  # kayan noktanın son biti korunur


def test_cakisma_gunceller(iki_kaynak):
    iki_kaynak("postgres")
    veri.dosyayi_yaz("d.pdf", "sonuclar", KAYITLAR[:1], BILGI)
    veri.dosyayi_yaz("d.pdf", "sonuclar", [{**KAYITLAR[0], "konu": "Yeni Konu"}], BILGI)
    assert veri.sorgu("SELECT konu, konu_arama FROM sonuclar /* sira: kume */") == [("Yeni Konu", " yeni konu")]


def test_dosyayi_yaz_tek_islem_pg(iki_kaynak):
    iki_kaynak("postgres")
    with pytest.raises(Exception):
        veri.dosyayi_yaz("d.pdf", "sonuclar", [KAYITLAR[0], {**KAYITLAR[1], "ikn": None}], BILGI)
    assert veri.sorgu("SELECT COUNT(*) FROM sonuclar")[0][0] == 0 and not veri.islenmis_mi("d.pdf")


def test_islenmis_mi_pg(iki_kaynak):
    iki_kaynak("postgres")
    assert not veri.islenmis_mi("x.pdf")
    veri.dosyayi_yaz("x.pdf", "sonuclar", KAYITLAR[:2], BILGI)
    assert veri.islenmis_mi("x.pdf")
    assert veri.sorgu("SELECT kayit FROM islenen_dosyalar WHERE dosya = ? /* sira: kume */", ["x.pdf"]) == [(2,)]


def test_havuz_az_baglanti(iki_kaynak):
    iki_kaynak("postgres")
    for _ in range(100):
        veri.sorgu("SELECT 1 /* sira: kume */")
    assert veri._havuz().get_stats()["pool_size"] <= 4


def test_betik_kapanisinda_havuz_kapanir(pg_test_adresi):
    """Komut satırı betiği PostgreSQL kullanıp çıkınca havuz temiz kapanır: bekleme ve 'couldn't stop thread' uyarısı yok."""
    import os
    import subprocess
    import sys
    import time
    kod = "import veri; veri.kaynak_sec('postgres'); veri.sorgu('SELECT 1 /* sira: kume */')"
    bas = time.perf_counter()
    r = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "VERI_PG_ADRESI": pg_test_adresi, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr[-500:]
    assert "couldn't stop thread" not in r.stderr
    assert time.perf_counter() - bas < 4
