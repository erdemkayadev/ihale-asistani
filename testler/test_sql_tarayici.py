"""Statik SQL tarayıcısı (sinsi fark avcısı K1): SQLite ile PostgreSQL'de sessizce farklı sonuç verebilecek SQL kalıpları."""
import json
from pathlib import Path

import pytest

import sql_tarayici

KOK = Path(__file__).resolve().parent.parent


def _kurallar(tmp_path, kod):
    """Kodu geçici dosyaya yazar, tarar; bulunan kural adlarını döner."""
    dosya = tmp_path / "ornek.py"
    dosya.write_text("import veri\n" + kod + "\n", encoding="utf-8")
    return sorted(i.kural for i in sql_tarayici.tara([str(dosya)]))


@pytest.mark.parametrize("kod, beklenen", [
    ('veri.sorgu("SELECT ikn FROM sonuclar WHERE tur = ?")', ["siralama_yok"]),
    ('veri.sorgu("SELECT ikn FROM sonuclar WHERE tur = ? /* sira: kume */")', []),
    ('veri.sorgu("SELECT COUNT(*) FROM sonuclar WHERE tur = ?")', []),                  # tek satır toplama
    ('veri.sorgu("SELECT MAX(bulten_tarihi) FROM islenen_dosyalar")', []),
    ('veri.sorgu("SELECT tur, COUNT(*) FROM sonuclar GROUP BY tur")', ["siralama_yok"]),   # çok satır
    ('veri.sorgu("SELECT ikn FROM sonuclar ORDER BY bulten_tarihi DESC")', ["pk_esitlik_yok"]),
    ('veri.sorgu("SELECT ikn FROM sonuclar ORDER BY bulten_tarihi DESC, tur, ilan_turu, sira")', []),
    ('veri.sorgu("SELECT ikn FROM sonuclar ORDER BY sozlesme_bedeli DESC, bulten_tarihi, tur, ilan_turu, sira")',
     ["nulls_yok"]),
    ('veri.sorgu("SELECT ikn FROM sonuclar ORDER BY sozlesme_bedeli DESC NULLS LAST, bulten_tarihi, tur, ilan_turu, sira")',
     []),
    ('veri.sorgu("SELECT a / b FROM t /* sira: kume */")', ["bolme"]),
    ('veri.sorgu("SELECT a / NULLIF(b, 0) FROM t /* sira: kume */")', []),
    ('veri.sorgu("SELECT a / b FROM t WHERE b > 0 /* sira: kume */")', []),
    ('veri.sorgu("SELECT ikn FROM t WHERE konu LIKE \'A%\' /* sira: kume */")', ["like_buyuk", "yuzde_soru"]),
    ('veri.sorgu("SELECT ikn FROM t WHERE konu = \'ne?\' /* sira: kume */")', ["yuzde_soru"]),
    ('veri.sorgu("SELECT tr_kucuk(idare) FROM t /* sira: kume */")', ["sqlite_fonk"]),
    ('veri.sorgu("SELECT k FROM (SELECT 1 AS k) WHERE k = 1 /* sira: kume */")', ["takma_adsiz_alt_sorgu"]),
    ('veri.sorgu("SELECT k FROM (SELECT 1 AS k) AS t WHERE k = 1 /* sira: kume */")', []),
    ('veri.sorgu("SELECT SUM(x IS NULL) FROM t /* sira: kume */")', ["bool_toplam"]),
    ('veri.sorgu("SELECT SUM(CASE WHEN x IS NULL THEN 1 ELSE 0 END) FROM t /* sira: kume */")', []),
    ('alan = "ikn"\nveri.sorgu(f"SELECT {alan} FROM t ORDER BY a, tur, ilan_turu, sira")', ["nulls_yok", "pk_esitlik_yok"]),   # bulten_tarihi eksik: tekil değil
    ('alan = "ikn"\nveri.sorgu("SELECT " + alan + " FROM t /* sira: kume */")', []),        # birleştirme çözülür
    ('db.execute("SELECT ikn FROM t")', ["siralama_yok"]),                                   # execute de taranır
    ('kosul = ["arama_metni(konu) LIKE ?"]', ["sqlite_fonk"]),                              # SQL parçası sabiti
    ('veri.sorgu("SELECT SUM(sozlesme_bedeli) FROM sonuclar")', ["real_toplam"]),           # ondalık toplam: kaynağa göre farklı
    ('veri.sorgu("SELECT AVG(yaklasik_maliyet) FROM sonuclar")', ["real_toplam"]),
    ('veri.sorgu("SELECT SUM(teklif_sayisi) FROM sonuclar")', []),                          # tamsayı toplamı kesin
    ('veri.sorgu("SELECT il, COUNT(*) FROM t GROUP BY il ORDER BY COUNT(*) DESC, il NULLS FIRST /* sira: tekil */")', []),
    ('veri.sorgu("SELECT il, COUNT(*) FROM t GROUP BY il ORDER BY COUNT(*) DESC, il /* sira: tekil */")', ["nulls_yok"]),
])
def test_kurallar(tmp_path, kod, beklenen):
    assert _kurallar(tmp_path, kod) == beklenen


def test_ihlal_dosya_satir(tmp_path):
    dosya = tmp_path / "x.py"
    dosya.write_text('import veri\n\n\nveri.sorgu("SELECT ikn FROM t")\n', encoding="utf-8")
    ihlal = sql_tarayici.tara([str(dosya)])[0]
    assert (Path(ihlal.dosya).name, ihlal.satir, ihlal.kural) == ("x.py", 4, "siralama_yok")


def test_projede_yeni_ihlal_yok():
    """Bugünkü ihlaller tabanda; taban dışı YENİ ihlal yok (Task 2-3 tabanı boşaltır, sonunda taban boş olmalı)."""
    taban = json.loads((KOK / "testler" / "sql_ihlal_taban.json").read_text(encoding="utf-8"))
    simdiki = [sql_tarayici.anahtar(i) for i in sql_tarayici.tara(sql_tarayici.proje_dosyalari(KOK))]
    yeni = [a for a in simdiki if a not in taban]
    assert yeni == [], "\n".join(map(str, yeni))


def test_kapsam_sadece_bulten_veri_katmani():
    """Sadece `veri` modülünü kullanan dosyalar (bülten SQL'i) taranır; mevzuat dosyaları zaten PostgreSQL."""
    adlar = {Path(p).name for p in sql_tarayici.proje_dosyalari(KOK)}
    assert {"araclar.py", "firma.py", "veri.py", "kalite.py", "bulten_ozet.py", "denetim.py"} <= adlar
    assert not adlar & {"mevzuat_yukle.py", "mevzuat_db.py", "kurallar.py", "sinir.py", "esik.py", "sql_tarayici.py"}


def test_yerel_degisken_cozulur(tmp_path):
    """SQL önce yerel değişkene atanıp sonra çağrılırsa da taranır (araclar._sonuclari_getir kalıbı)."""
    kod = ('def f(kosul):\n'
           '    sql = (f"SELECT ikn FROM sonuclar WHERE {kosul} "\n'
           '           f"ORDER BY bulten_tarihi DESC")\n'
           '    return veri.sorgu(sql, [])\n')
    assert _kurallar(tmp_path, kod) == ["pk_esitlik_yok"]


def test_yerel_degisken_birden_cok_atama(tmp_path):
    kod = ('def f(x):\n'
           '    sql = "SELECT ikn FROM t /* sira: kume */"\n'
           '    if x:\n'
           '        sql = "SELECT ikn FROM t"\n'
           '    return veri.sorgu(sql)\n')
    assert _kurallar(tmp_path, kod) == ["siralama_yok"]                # her atama ayrı yorum


def test_sozluk_fstring_ve_kosullu_ifade(tmp_path):
    """SIRALAMA gibi f-string değerli sözlük ve `x if k else ""` ifadesi çözülür; her olası yorum ayrı taranır."""
    kod = ('EK = "NULLS LAST"\n'
           'SIRA = {"yeni": "bulten_tarihi DESC, tur, ilan_turu, sira", "bedel": f"bedel DESC {EK}"}\n'
           'def f(s, n):\n'
           '    sql = f"SELECT ikn FROM t ORDER BY {SIRA[s]}" + (f" LIMIT {n}" if n else "")\n'
           '    return veri.sorgu(sql)\n')
    assert _kurallar(tmp_path, kod) == ["pk_esitlik_yok"]               # "bedel" dalı PK ile bitmiyor


def test_sarmalayici_icindeki_sql(tmp_path):
    """SQL'i ikinci argüman olarak alan sarmalayıcılar da taranır (denetim.satirlar(db, sql) kalıbı)."""
    assert _kurallar(tmp_path, 'satirlar(db, "SELECT ikn FROM t")') == ["siralama_yok"]
    assert _kurallar(tmp_path, 'print("SELECT kelimesi geçen düz metin", 1)') == []      # SQL değil: SELECT ile başlamıyor


def test_denetim_sqlite_baglantisi_kullanmaz():
    metin = (KOK / "denetim.py").read_text(encoding="utf-8")
    assert "veri.baglan(" not in metin and "db.execute(" not in metin
