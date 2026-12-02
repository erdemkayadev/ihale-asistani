"""Bülten verisini SQLite'tan (ihaleler.db) PostgreSQL'e (ihale_api.bulten) taşır ve HÜCRE HÜCRE doğrular (sinsi fark
avcısı K2). Model yok, $0. Kaynak salt okunur açılır. Kopyalama + doğrulama TEK işlemde: bir fark bile varsa hiçbir şey
yazılmaz (geri alınır).
Kullanım: python bulten_tasi.py            -> yedek alır, taşır, doğrular, raporu bulten_tasi_rapor.txt'ye yazar
          python bulten_tasi.py --yeniden  -> hedef doluysa silip yeniden taşır
          python bulten_tasi.py --dogrula  -> sadece karşılaştırır (taşıma yok)"""
import math                                                           # hassas toplam (fsum)
import shutil                                                         # yedek kopya
import sqlite3                                                        # kaynak
import sys                                                            # komut satırı
from dataclasses import dataclass, field                              # rapor
from datetime import date                                             # yedek dosya adı
from itertools import zip_longest                                     # iki tarafı satır satır gezmek
from pathlib import Path                                              # yollar

import psycopg                                                        # hedef

import veri                                                           # şema, alanlar, türetilmiş sütunlar

ISLENEN = ["dosya", "bulten_tarihi", "tur", "sonuc", "kayit"]         # islenen_dosyalar sütunları
TABLOLAR = {                                                          # tablo -> (sütunlar, sıralama anahtarı)
    "ilanlar": (veri.ALANLAR["ilanlar"], veri.PK),
    "sonuclar": (veri.ALANLAR["sonuclar"], veri.PK),
    "islenen_dosyalar": (ISLENEN, "dosya"),
}
EN_COK_FARK = 50                                                      # raporda en çok kaç fark ayrıntısı
SAYISAL = {"sira", "gecici_teminat", "gecerlilik_gun", "yaklasik_maliyet", "kisimli", "dokuman_indiren", "teklif_sayisi",
           "gecerli_teklif", "sozlesme_bedeli", "kisim_yaklasik", "sonuc", "kayit"}


class TasimaHatasi(Exception):
    """Taşıma başlamadan durdu (bozuk kaynak, dolu hedef)."""


@dataclass
class Rapor:
    tamam: bool                                                       # doğrulama tuttu mu
    satirlar: dict = field(default_factory=dict)                      # tablo -> satır sayısı
    farklar: list = field(default_factory=list)                       # fark açıklamaları (en çok EN_COK_FARK)
    ozet: dict = field(default_factory=dict)                          # tablo -> sütun -> (NULL sayısı, min, max, fsum)


def _kaynak_ac(yol):
    """SQLite'ı SALT OKUNUR açar ve bütünlüğünü denetler."""
    if not Path(yol).exists():
        raise TasimaHatasi(f"Kaynak yok: {yol}")
    src = sqlite3.connect(Path(yol).resolve().as_uri() + "?mode=ro", uri=True)
    durum = src.execute("PRAGMA integrity_check").fetchone()[0]
    if durum != "ok":
        src.close()
        raise TasimaHatasi(f"SQLite bütünlük denetimi başarısız: {durum}")
    return src


def _kaynak_satirlari(src, tablo):
    """Kaynak satırları birincil anahtar sırasıyla (COLLATE "C" ile aynı bayt sırası)."""
    sutunlar, sira = TABLOLAR[tablo]
    return src.execute(f"SELECT {', '.join(sutunlar)} FROM {tablo} ORDER BY {sira}")


def _hedef_satirlari(pg, tablo):
    """Hedef satırları (türetilmişler dahil) aynı sırayla; sunucu tarafı imleçle (bellek şişmesin)."""
    sutunlar, sira = TABLOLAR[tablo]
    ek = list(veri.TURETILMIS.get(tablo, {}))
    imlec = pg.cursor(name=f"dogrula_{tablo}")                        # sunucu tarafı imleç: satırlar parça parça gelir
    imlec.itersize = 5000
    imlec.execute(f"SELECT {', '.join(sutunlar + ek)} FROM bulten.{tablo} ORDER BY {sira}")
    return imlec


def _dogrula_baglanti(src, pg):
    """İki tarafı HÜCRE HÜCRE karşılaştırır (repr düzeyi: NULL/''/0 ayrı, kayan noktanın son biti, Türkçe karakter);
    türetilmiş sütunları yeniden hesaplar; satır sayısı ve sütun özetleri. Döner: fark listesi (boşsa tamam)."""
    farklar = []
    for tablo, (sutunlar, _) in TABLOLAR.items():
        ek = list(veri.TURETILMIS.get(tablo, {}))
        n_kaynak = n_hedef = 0
        for s_kaynak, s_hedef in zip_longest(_kaynak_satirlari(src, tablo), _hedef_satirlari(pg, tablo)):
            n_kaynak += s_kaynak is not None
            n_hedef += s_hedef is not None
            if s_kaynak is None or s_hedef is None:
                continue                                              # sayı farkı aşağıda raporlanır
            temel = s_hedef[:len(sutunlar)]
            for ad, a, b in zip(sutunlar, s_kaynak, temel):
                if repr(a) != repr(b) or type(a) is not type(b):
                    farklar.append(f"{tablo}.{ad} anahtar={s_kaynak[:4]}: sqlite={a!r} pg={b!r}")
            if ek:                                                    # türetilmiş: aynı Python fonksiyonuyla yeniden
                beklenen = veri.turet(tablo, dict(zip(sutunlar, s_kaynak)))
                for ad, deger in zip(ek, s_hedef[len(sutunlar):]):
                    if beklenen[ad] != deger:
                        farklar.append(f"{tablo}.{ad} anahtar={s_kaynak[:4]}: beklenen={beklenen[ad]!r} pg={deger!r}")
            if len(farklar) >= EN_COK_FARK:
                return farklar
        if n_kaynak != n_hedef:
            farklar.append(f"{tablo}: satır sayısı farklı (sqlite {n_kaynak}, pg {n_hedef})")
    return farklar


def _ozet(src, pg):
    """Sütun başına (NULL sayısı, min, max, fsum) iki taraftan; karşılaştırma için."""
    ozet = {}
    for tablo, (sutunlar, _) in TABLOLAR.items():
        for ad in sutunlar:
            if ad not in SAYISAL:
                continue
            a = [r[0] for r in src.execute(f"SELECT {ad} FROM {tablo}")]
            b = [r[0] for r in pg.execute(f"SELECT {ad} FROM bulten.{tablo}")]
            hesap = lambda d: (sum(v is None for v in d), min((v for v in d if v is not None), default=None),
                               max((v for v in d if v is not None), default=None), math.fsum(v for v in d if v is not None))
            ozet[f"{tablo}.{ad}"] = (hesap(a), hesap(b))
    return ozet


def _sayilar(pg):
    return {t: pg.execute(f"SELECT COUNT(*) FROM bulten.{t}").fetchone()[0] for t in TABLOLAR}


def tasi(sqlite_yolu, pg_adresi, yeniden=False):
    """Taşır ve aynı işlem içinde doğrular. Fark varsa geri alır. Döner: Rapor."""
    src = _kaynak_ac(sqlite_yolu)
    veri.pg_sema_kur(pg_adresi)
    try:
        with psycopg.connect(pg_adresi) as pg:                        # tek işlem: commit sadece doğrulama tutarsa
            dolu = {t: n for t, n in _sayilar(pg).items() if n}
            if dolu and not yeniden:
                raise TasimaHatasi(f"Hedef dolu: {dolu}. Yeniden taşımak için --yeniden.")
            if dolu:
                pg.execute("TRUNCATE bulten.ilanlar, bulten.sonuclar, bulten.islenen_dosyalar")
            for tablo, (sutunlar, _) in TABLOLAR.items():
                ek = list(veri.TURETILMIS.get(tablo, {}))
                with pg.cursor().copy(f"COPY bulten.{tablo} ({', '.join(sutunlar + ek)}) FROM STDIN") as kopya:
                    for satir in _kaynak_satirlari(src, tablo):
                        if ek:
                            tur = veri.turet(tablo, dict(zip(sutunlar, satir)))
                            satir = tuple(satir) + tuple(tur[a] for a in ek)
                        kopya.write_row(satir)
            farklar = _dogrula_baglanti(src, pg)
            satirlar = _sayilar(pg)
            if farklar:
                pg.rollback()                                         # tek fark bile varsa HİÇBİR şey kalmaz
                return Rapor(False, satirlar, farklar)
            ozet = _ozet(src, pg)
            ozet_farki = [f"{k}: sqlite={a} pg={b}" for k, (a, b) in ozet.items() if a != b]
            if ozet_farki:
                pg.rollback()
                return Rapor(False, satirlar, ozet_farki, ozet)
            pg.commit()
            return Rapor(True, satirlar, [], ozet)
    finally:
        src.close()


def dogrula(sqlite_yolu, pg_adresi):
    """Taşıma yapmadan iki tarafı karşılaştırır."""
    src = _kaynak_ac(sqlite_yolu)
    try:
        with psycopg.connect(pg_adresi) as pg:
            farklar = _dogrula_baglanti(src, pg)
            return Rapor(not farklar, _sayilar(pg), farklar)
    finally:
        src.close()


def _yaz(rapor, baslik):
    """Raporu ekrana ve bulten_tasi_rapor.txt'ye yazar."""
    satirlar = [baslik, f"SONUÇ: {'TAMAM' if rapor.tamam else 'BAŞARISIZ'}", f"satır sayıları (pg): {rapor.satirlar}"]
    satirlar += [f"  {k}: NULL/min/max/fsum sqlite={a} pg={b}" for k, (a, b) in rapor.ozet.items()]
    satirlar += [f"FARK: {f}" for f in rapor.farklar]
    metin = "\n".join(satirlar)
    print(metin)
    Path("bulten_tasi_rapor.txt").write_text(metin + "\n", encoding="utf-8")


if __name__ == "__main__":
    adres = veri.pg_adresi()
    if "--dogrula" in sys.argv:
        rapor = dogrula(veri.DB_YOLU, adres)
        _yaz(rapor, "Bülten doğrulama (taşıma yok)")
    else:
        yedek = Path(f"ihaleler_yedek_{date.today():%Y%m%d}.db")
        if not yedek.exists():
            shutil.copy2(veri.DB_YOLU, yedek)                         # proje kuralı: değiştirmeden önce yedek
        print(f"yedek: {yedek}")
        rapor = tasi(veri.DB_YOLU, adres, yeniden="--yeniden" in sys.argv)
        _yaz(rapor, "Bülten taşıma (SQLite -> PostgreSQL)")
    sys.exit(0 if rapor.tamam else 1)
