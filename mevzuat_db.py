"""Mevzuat için PostgreSQL bağlantısı ve şema (pgvector + Türkçe metin araması).
Veritabanı: Docker konteyneri `ihale-pg` (127.0.0.1:5433), bağlantı .env PG_URL. Şema kurulumu tekrar çalıştırılabilir."""
import os                                                           # bağlantı adresi
import time                                                         # veritabanı açılırken kısa bekleme

import psycopg                                                      # PostgreSQL sürücüsü
from dotenv import load_dotenv                                      # .env (PG_URL)
from pgvector.psycopg import register_vector                        # vektör sütununu Python listesi/numpy olarak oku-yaz

EMBED_BOYUT = 1536                                                  # text-embedding-3-small vektör boyu

SEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS mevzuat_belge (
    id           TEXT PRIMARY KEY,          -- KİK DokumanID ya da "kanun_4734"
    baslik       TEXT NOT NULL,             -- SÜRÜM ZİNCİRİ anahtarı: KİK başlığı (ekte: başlık | ek adı)
    kik_id       TEXT,                      -- KİK DokumanID (aynı zincirin her sürümünde farklı)
    ad           TEXT NOT NULL,             -- belgenin adı (sürüm bilgisiyle)
    tur          TEXT NOT NULL,             -- kanun / yonetmelik / teblig / esas / karar / ek
    is_turu      TEXT NOT NULL,             -- mal / hizmet / yapim / danismanlik / ortak
    yururluk_bas DATE,                      -- bu metnin yürürlüğe girdiği gün
    yururluk_son DATE,                      -- sonraki sürümün başladığı gün (güncel sürümde NULL)
    rg_tarih     DATE,                      -- Resmî Gazete tarihi
    rg_sayi      TEXT,                      -- Resmî Gazete sayısı
    guncel       BOOLEAN NOT NULL,          -- bugün yürürlükte olan sürüm mü
    kaynak_url   TEXT NOT NULL,             -- KİK indirme adresi (kullanıcı aslına bakabilsin)
    dosya        TEXT NOT NULL              -- metnin alındığı dosya adı
);

CREATE TABLE IF NOT EXISTS mevzuat_parca (
    id        BIGSERIAL PRIMARY KEY,
    belge_id  TEXT NOT NULL REFERENCES mevzuat_belge(id) ON DELETE CASCADE,
    sira      INTEGER NOT NULL,             -- belgedeki sırası (yan parçaları bulmak için)
    madde     TEXT NOT NULL,                -- "38", "Geçici 5", Genel Tebliğde "38.1.2"; madde yoksa ""
    fikra     TEXT NOT NULL DEFAULT '',     -- "(2)" gibi; madde bölünmediyse ""
    bolum     TEXT NOT NULL DEFAULT '',     -- madde başlığı / bölüm adı
    metin     TEXT NOT NULL,                -- parçanın metni (başında belge adı + madde başlığı)
    arama     TSVECTOR GENERATED ALWAYS AS (to_tsvector('turkish', metin)) STORED,   -- Türkçe kelime araması
    embedding VECTOR({EMBED_BOYUT}),         -- anlam araması (yükleme sonrası dolar)
    atiflar   TEXT[] NOT NULL DEFAULT '{{}}',   -- "4734:38", "@:63" (aynı belge) gibi çözülmüş atıflar
    UNIQUE (belge_id, sira)
);

ALTER TABLE mevzuat_belge ADD COLUMN IF NOT EXISTS kik_id TEXT;   -- eski kurulumlar için
CREATE INDEX IF NOT EXISTS ix_belge_zincir    ON mevzuat_belge (baslik, yururluk_bas);
CREATE INDEX IF NOT EXISTS ix_parca_embedding ON mevzuat_parca USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS ix_parca_arama     ON mevzuat_parca USING gin (arama);
CREATE INDEX IF NOT EXISTS ix_parca_madde     ON mevzuat_parca (belge_id, madde);
CREATE INDEX IF NOT EXISTS ix_belge_suzgec    ON mevzuat_belge (is_turu, yururluk_bas, yururluk_son);
"""


def baglan(deneme=20):
    """Veritabanına bağlanır (autocommit, vektör türü tanıtılmış). Konteyner yeni açıldıysa birkaç saniye bekler."""
    load_dotenv(".env")                                             # stdin/betik farkı olmasın: yol açık
    url = os.getenv("PG_URL")
    if not url:
        raise RuntimeError("PG_URL .env'de yok (PostgreSQL bağlantı adresi).")
    for i in range(deneme):
        try:
            db = psycopg.connect(url, autocommit=True)
            break
        except psycopg.OperationalError:
            if i == deneme - 1:
                raise RuntimeError("PostgreSQL'e bağlanılamadı: Docker Desktop ve `ihale-pg` konteyneri açık mı?")
            time.sleep(1.5)
    db.execute("CREATE EXTENSION IF NOT EXISTS vector")             # register_vector için eklenti önce olmalı
    register_vector(db)
    return db


def sema_kur(db):
    """Tabloları ve dizinleri kurar (zaten varsa dokunmaz)."""
    db.execute(SEMA)
