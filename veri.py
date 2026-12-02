"""Veritabanı katmanı: projedeki TÜM SQL bu dosyada.
İleride SQLite'tan PostgreSQL'e geçerken sadece bu dosya değişecek."""
import os                                                           # kaynak seçimi ve PostgreSQL adresi .env'den
import re                                                           # arama metnindeki noktalamayı temizlemek için
import sqlite3                                                      # SQLite kaynağı (geçiş süresince ve yedek)
from decimal import Decimal                                         # PostgreSQL numeric sonuçları
from pathlib import Path                                            # şema dosyasının yeri

DB_YOLU = "ihaleler.db"
KAYNAK = os.getenv("VERI_KAYNAGI", "sqlite")                        # "sqlite" | "postgres" (kanıt testi geçince postgres)
TURETILMIS = {                                                      # PostgreSQL'de önceden hesaplanan sütunlar: ad -> (kaynak, fonksiyon)
    "ilanlar": {"idare_arama": ("idare", "arama"), "konu_arama": ("konu", "arama"),
                "idare_kucuk": ("idare", "kucuk"), "usul_kucuk": ("usul", "kucuk")},
    "sonuclar": {"idare_arama": ("idare", "arama"), "konu_arama": ("konu", "arama"),
                 "yuklenici_arama": ("yuklenici", "arama"), "idare_kucuk": ("idare", "kucuk"),
                 "usul_kucuk": ("usul", "kucuk")},
}

# Tablolar ve veri tipleri. TEXT tarihler ISO biçiminde: "2026-11-27" / "2026-12-22 10:00" (sıralanabilir).
SEMA = """
CREATE TABLE IF NOT EXISTS ilanlar (
    bulten_tarihi   TEXT    NOT NULL,   -- bültenin yayın günü
    tur             TEXT    NOT NULL,   -- Mal / Hizmet / Yapım / Danışmanlık
    ilan_turu       TEXT    NOT NULL,   -- İHALE İLANLARI, İHALE İPTAL İLANLARI ...
    sira            INTEGER NOT NULL,   -- bülten içindeki sıra no
    ikn             TEXT    NOT NULL,   -- ihale kayıt numarası
    idare           TEXT,
    il              TEXT,
    konu            TEXT,
    ihale_tarihi    TEXT,               -- "2026-12-22 10:00"
    usul            TEXT,
    gecici_teminat  INTEGER,            -- yüzde
    gecerlilik_gun  INTEGER,
    PRIMARY KEY (bulten_tarihi, tur, ilan_turu, sira)
);
CREATE TABLE IF NOT EXISTS sonuclar (
    bulten_tarihi    TEXT    NOT NULL,
    tur              TEXT    NOT NULL,
    ilan_turu        TEXT    NOT NULL,
    sira             INTEGER NOT NULL,
    ikn              TEXT    NOT NULL,
    idare            TEXT,
    konu             TEXT,
    ihale_tarihi     TEXT,              -- "2026-10-14"
    usul             TEXT,
    yaklasik_maliyet REAL,
    kisimli          INTEGER,           -- 1: kısımlı ihale, bedel/yaklaşık oranı anlamsız
    dokuman_indiren  INTEGER,
    teklif_sayisi    INTEGER,
    gecerli_teklif   INTEGER,
    sozlesme_bedeli  REAL,
    para_birimi      TEXT,
    sozlesme_tarihi  TEXT,
    yuklenici        TEXT,
    kisim_yaklasik   REAL,              -- "Sözleşmeye Esas Kısımlarının Yaklaşık Maliyeti" (kısımlı ihalede)
    PRIMARY KEY (bulten_tarihi, tur, ilan_turu, sira)
);
CREATE TABLE IF NOT EXISTS islenen_dosyalar (
    dosya          TEXT PRIMARY KEY,
    bulten_tarihi  TEXT,
    tur            TEXT,
    sonuc          INTEGER,
    kayit          INTEGER
);
CREATE INDEX IF NOT EXISTS ix_ilan_il     ON ilanlar (il);              -- "Ankara'daki ihaleler" hızlı gelsin
CREATE INDEX IF NOT EXISTS ix_ilan_ikn    ON ilanlar (ikn);
CREATE INDEX IF NOT EXISTS ix_sonuc_ikn   ON sonuclar (ikn);
CREATE INDEX IF NOT EXISTS ix_sonuc_firma ON sonuclar (yuklenici);      -- "şu firma neler kazandı" hızlı gelsin
"""
# Sonradan eklenen sütunlar. Eski veritabanında yoksa baglan() otomatik ekler (veri silinmez).
# Yeni sütun eklerken hem SEMA'ya hem buraya yaz.
EK_SUTUNLAR = {
    "sonuclar": {"kisim_yaklasik": "REAL"},
}
ANAHTAR = ["bulten_tarihi", "tur", "ilan_turu", "sira"]             # bir kaydı benzersiz yapan alanlar
ALANLAR = {
    "ilanlar": ANAHTAR + ["ikn", "idare", "il", "konu", "ihale_tarihi", "usul", "gecici_teminat", "gecerlilik_gun"],
    "sonuclar": ANAHTAR + ["ikn", "idare", "konu", "ihale_tarihi", "usul", "yaklasik_maliyet", "kisimli",
                           "dokuman_indiren", "teklif_sayisi", "gecerli_teklif", "sozlesme_bedeli", "para_birimi",
                           "sozlesme_tarihi", "yuklenici", "kisim_yaklasik"],
}


def _sutunlari_tamamla(db):
    """Eski veritabanında eksik olan sütunları ekler (küçük bir 'migration')."""
    for tablo, sutunlar in EK_SUTUNLAR.items():
        var = {s[1] for s in db.execute(f"PRAGMA table_info({tablo})")}   # tablodaki mevcut sütun adları
        for ad, tip in sutunlar.items():
            if ad not in var:
                db.execute(f"ALTER TABLE {tablo} ADD COLUMN {ad} {tip}")  # eski kayıtlarda bu sütun boş (NULL) kalır


def tr_kucuk(metin):
    """Türkçe küçük harf: 'PERDE' -> 'perde', 'İZMİR' -> 'izmir', 'ISPARTA' -> 'ısparta'.
    SQLite'ın lower() fonksiyonu Türkçe İ/I harflerini bilmez, bu yüzden kendimiz yazıyoruz."""
    if metin is None:
        return None
    return metin.replace("I", "ı").replace("İ", "i").lower()


def arama_metni(metin):
    """Kelime başına göre arama için: '(Stor) Perde-Alımı' -> ' stor perde alımı'.
    Noktalama boşluğa döner, başa boşluk eklenir; böylece LIKE '% tül%' sadece 'tül' ile BAŞLAYAN kelimeyi bulur
    ('görüntüleme' içindeki 'tül'ü değil)."""
    if metin is None:
        return None
    return " " + re.sub(r"[^0-9a-zçğıöşüâîû]+", " ", tr_kucuk(metin))


PK = "bulten_tarihi, tur, ilan_turu, sira"                           # birincil anahtar: her ORDER BY bununla biter (kesin sıra)


def ARAMA(sutun):
    """Kelime başı arama ifadesi: SQLite'ta arama_metni(x); PostgreSQL'de önceden hesaplanmış x_arama sütunu."""
    return f"{sutun}_arama" if KAYNAK == "postgres" else f"arama_metni({sutun})"


def KUCUK(sutun):
    """Türkçe küçük harf ifadesi: SQLite'ta tr_kucuk(x); PostgreSQL'de x_kucuk sütunu."""
    return f"{sutun}_kucuk" if KAYNAK == "postgres" else f"tr_kucuk({sutun})"


def turet(tablo, kayit):
    """Kayda PostgreSQL'in türetilmiş sütunlarını ekler (AYNI Python fonksiyonlarıyla: iki kaynakta birebir aynı sonuç)."""
    yeni = dict(kayit)
    for ad, (kaynak, fonk) in TURETILMIS[tablo].items():
        deger = kayit.get(kaynak)
        yeni[ad] = arama_metni(deger) if fonk == "arama" else tr_kucuk(deger)
    return yeni


# ---------- PostgreSQL ----------
_havuz_nesnesi = None                                               # süreç başına bağlantı havuzu


def pg_adresi():
    """PostgreSQL adresi: VERI_PG_ADRESI (testler) > API_VERITABANI_URL > PG_URL sunucusunda ihale_api (Django ile aynı)."""
    from dotenv import load_dotenv                                  # .env (zaten yüklüyse ezmez)
    load_dotenv(".env")
    for ad in ("VERI_PG_ADRESI", "API_VERITABANI_URL"):
        if os.getenv(ad):
            return os.environ[ad]
    return os.environ["PG_URL"].rsplit("/", 1)[0] + "/ihale_api"


def _havuz():
    """Bağlantı havuzu (en çok 4 bağlantı, search_path=bulten). İlk kullanımda açılır."""
    global _havuz_nesnesi
    if _havuz_nesnesi is None:
        from psycopg_pool import ConnectionPool                     # sadece PostgreSQL kullanılınca gerekir

        def hazirla(baglanti):                                      # her yeni bağlantıda bülten şeması
            baglanti.execute("SET search_path TO bulten")
            baglanti.commit()
        _havuz_nesnesi = ConnectionPool(pg_adresi(), min_size=1, max_size=4, configure=hazirla, open=True)
    return _havuz_nesnesi


def kaynak_sec(ad):
    """Kaynağı değiştirir ("sqlite" | "postgres" | "kapali") ve havuzu kapatır (testler ve kanıt testi için)."""
    global KAYNAK, _havuz_nesnesi
    if _havuz_nesnesi is not None:
        _havuz_nesnesi.close()
        _havuz_nesnesi = None
    KAYNAK = ad


def _pg_sql(sql):
    """SQLite yer tutucusu (?) -> psycopg (%s). SQL metninde düz % ve dizgi içi ? yok (sql_tarayici kuralı)."""
    return sql.replace("?", "%s")


def _sqlite_tipi(deger):
    """PostgreSQL'in numeric sonucunu (SUM(bigint), AVG) SQLite'ın vereceği tipe çevirir: tam sayıysa int, değilse float.
    Sinsi fark: SUM(teklif_sayisi) SQLite'ta 3, PostgreSQL'de Decimal('3')."""
    if isinstance(deger, Decimal):
        return int(deger) if deger == deger.to_integral_value() else float(deger)
    return deger


def pg_sema_kur(adres=None):
    """bulten şemasını kurar (tekrar çalıştırılabilir)."""
    import psycopg
    metin = (Path(__file__).resolve().parent / "veri_pg_sema.sql").read_text(encoding="utf-8")
    with psycopg.connect(adres or pg_adresi(), autocommit=True) as c:
        c.execute(metin)


def _kontrol():
    """Kapalı kaynak: API testlerinde bülten veritabanına yanlışlıkla bağlanılmasın."""
    if KAYNAK not in ("sqlite", "postgres"):
        raise RuntimeError(f"Bülten veritabanı kaynağı kapalı ({KAYNAK}).")


def baglan():
    """Veritabanına bağlanır; tablolar yoksa kurar, eksik sütunları ekler."""
    db = sqlite3.connect(DB_YOLU)
    db.executescript(SEMA)
    _sutunlari_tamamla(db)
    db.create_function("tr_kucuk", 1, tr_kucuk, deterministic=True)   # SQL içinde tr_kucuk(konu) diye kullanılabilsin
    db.create_function("arama_metni", 1, arama_metni, deterministic=True)   # kelime başına göre konu araması
    return db


def _yazma_sql(tablo):
    """INSERT ... ON CONFLICT DO UPDATE (iki kaynakta aynı). PostgreSQL'de türetilmiş sütunlar da yazılır."""
    alanlar = ALANLAR[tablo] + (list(TURETILMIS[tablo]) if KAYNAK == "postgres" else [])
    guncelle = ", ".join(f"{a} = excluded.{a}" for a in alanlar if a not in ANAHTAR)
    sql = (f"INSERT INTO {tablo} ({', '.join(alanlar)}) VALUES ({', '.join('?' * len(alanlar))}) "
           f"ON CONFLICT ({', '.join(ANAHTAR)}) DO UPDATE SET {guncelle}")
    return alanlar, sql


def _satirlar(tablo, alanlar, kayitlar):
    """Kayıtları yazılacak satır listesine çevirir (PostgreSQL'de türetilmişlerle)."""
    if KAYNAK == "postgres":
        kayitlar = [turet(tablo, k) for k in kayitlar]
    return [[k.get(a) for a in alanlar] for k in kayitlar]


ISARET_SQL = ("INSERT INTO islenen_dosyalar (dosya, bulten_tarihi, tur, sonuc, kayit) VALUES (?, ?, ?, ?, ?) "
              "ON CONFLICT (dosya) DO UPDATE SET kayit = excluded.kayit")


def kayitlari_yaz(tablo, kayitlar):
    """Kayıtları yazar. Aynı kayıt zaten varsa günceller (çoğalmaz). Tek işlem: hata olursa hiçbiri yazılmaz."""
    _kontrol()
    alanlar, sql = _yazma_sql(tablo)
    satirlar = _satirlar(tablo, alanlar, kayitlar)
    if KAYNAK == "postgres":
        with _havuz().connection() as c, c.transaction(), c.cursor() as k:
            k.executemany(_pg_sql(sql), satirlar)
        return
    with baglan() as db:                                            # "with": hata olursa yarım kayıt bırakmaz
        db.executemany(sql, satirlar)


def dosyayi_yaz(dosya, tablo, kayitlar, bilgi):
    """Bir bülten PDF'inin kayıtlarını VE 'işlendi' işaretini TEK işlemde yazar: biri başarısızsa hiçbiri yazılmaz
    (yarım dosya kalmaz; sonraki çalıştırmada dosya yeniden okunur). bilgi: {bulten_tarihi, tur, sonuc}."""
    _kontrol()
    alanlar, sql = _yazma_sql(tablo)
    satirlar = _satirlar(tablo, alanlar, kayitlar)
    isaret = (dosya, bilgi["bulten_tarihi"], bilgi["tur"], int(bilgi["sonuc"]), len(kayitlar))
    if KAYNAK == "postgres":
        with _havuz().connection() as c, c.transaction(), c.cursor() as k:   # tek işlem: hata olursa ikisi de geri alınır
            k.executemany(_pg_sql(sql), satirlar)
            k.execute(_pg_sql(ISARET_SQL), isaret)
        return
    with baglan() as db:                                            # "with": hata olursa ikisi de geri alınır
        db.executemany(sql, satirlar)
        db.execute(ISARET_SQL, isaret)


def islenmis_mi(dosya):
    """Bu PDF daha önce okundu mu?"""
    return bool(sorgu("SELECT 1 FROM islenen_dosyalar WHERE dosya = ? /* sira: kume */", (dosya,)))   # anahtarla tek satır


def islendi_isaretle(dosya, bulten_tarihi, tur, sonuc, kayit):
    """PDF'in okunduğunu kaydeder; bir sonraki çalıştırmada atlanır."""
    _kontrol()
    isaret = (dosya, bulten_tarihi, tur, int(sonuc), kayit)
    if KAYNAK == "postgres":
        with _havuz().connection() as c:
            c.execute(_pg_sql(ISARET_SQL), isaret)
        return
    with baglan() as db:
        db.execute(ISARET_SQL, isaret)


def sorgu(sql, parametreler=()):
    """Okuma sorgusu çalıştırır, satırları tuple listesi olarak döndürür. SQL tek biçimde (? yer tutucu) yazılır."""
    _kontrol()
    if KAYNAK == "postgres":
        with _havuz().connection() as c:
            return [tuple(_sqlite_tipi(v) for v in s) for s in c.execute(_pg_sql(sql), list(parametreler)).fetchall()]
    with baglan() as db:
        return db.execute(sql, parametreler).fetchall()