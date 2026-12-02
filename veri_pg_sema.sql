-- Bülten verisi PostgreSQL şeması (ihale_api veritabanı, bulten şeması). Tekrar çalıştırılabilir.
-- Tip eşlemesi KAYIPSIZ: TEXT -> text COLLATE "C" (bayt sırası = SQLite), INTEGER -> bigint, REAL -> double precision.
-- *_arama / *_kucuk: veri.py'deki AYNI Python fonksiyonlarıyla (arama_metni, tr_kucuk) yazılırken doldurulur.
CREATE EXTENSION IF NOT EXISTS pg_trgm;                                -- LIKE '% kelime%' araması için trigram indeksi
CREATE SCHEMA IF NOT EXISTS bulten;

CREATE TABLE IF NOT EXISTS bulten.ilanlar (
    bulten_tarihi   text COLLATE "C" NOT NULL,
    tur             text COLLATE "C" NOT NULL,
    ilan_turu       text COLLATE "C" NOT NULL,
    sira            bigint           NOT NULL,
    ikn             text COLLATE "C" NOT NULL,
    idare           text COLLATE "C",
    il              text COLLATE "C",
    konu            text COLLATE "C",
    ihale_tarihi    text COLLATE "C",
    usul            text COLLATE "C",
    gecici_teminat  bigint,
    gecerlilik_gun  bigint,
    idare_arama     text COLLATE "C",                                   -- arama_metni(idare)
    konu_arama      text COLLATE "C",                                   -- arama_metni(konu)
    idare_kucuk     text COLLATE "C",                                   -- tr_kucuk(idare)
    usul_kucuk      text COLLATE "C",                                   -- tr_kucuk(usul)
    PRIMARY KEY (bulten_tarihi, tur, ilan_turu, sira)
);

CREATE TABLE IF NOT EXISTS bulten.sonuclar (
    bulten_tarihi    text COLLATE "C" NOT NULL,
    tur              text COLLATE "C" NOT NULL,
    ilan_turu        text COLLATE "C" NOT NULL,
    sira             bigint           NOT NULL,
    ikn              text COLLATE "C" NOT NULL,
    idare            text COLLATE "C",
    konu             text COLLATE "C",
    ihale_tarihi     text COLLATE "C",
    usul             text COLLATE "C",
    yaklasik_maliyet double precision,
    kisimli          bigint,
    dokuman_indiren  bigint,
    teklif_sayisi    bigint,
    gecerli_teklif   bigint,
    sozlesme_bedeli  double precision,
    para_birimi      text COLLATE "C",
    sozlesme_tarihi  text COLLATE "C",
    yuklenici        text COLLATE "C",
    kisim_yaklasik   double precision,
    idare_arama      text COLLATE "C",
    konu_arama       text COLLATE "C",
    yuklenici_arama  text COLLATE "C",
    idare_kucuk      text COLLATE "C",
    usul_kucuk       text COLLATE "C",
    PRIMARY KEY (bulten_tarihi, tur, ilan_turu, sira)
);

CREATE TABLE IF NOT EXISTS bulten.islenen_dosyalar (
    dosya          text COLLATE "C" PRIMARY KEY,
    bulten_tarihi  text COLLATE "C",
    tur            text COLLATE "C",
    sonuc          bigint,
    kayit          bigint
);

-- SQLite'taki indeksler + sık süzgeçler
CREATE INDEX IF NOT EXISTS ix_ilan_il          ON bulten.ilanlar (il);
CREATE INDEX IF NOT EXISTS ix_ilan_ikn         ON bulten.ilanlar (ikn);
CREATE INDEX IF NOT EXISTS ix_ilan_tur_ihale   ON bulten.ilanlar (ilan_turu, ihale_tarihi);
CREATE INDEX IF NOT EXISTS ix_ilan_idare_kucuk ON bulten.ilanlar (idare_kucuk);
CREATE INDEX IF NOT EXISTS ix_sonuc_ikn        ON bulten.sonuclar (ikn);
CREATE INDEX IF NOT EXISTS ix_sonuc_firma      ON bulten.sonuclar (yuklenici);
CREATE INDEX IF NOT EXISTS ix_sonuc_tur_bulten ON bulten.sonuclar (ilan_turu, bulten_tarihi);
CREATE INDEX IF NOT EXISTS ix_sonuc_idare_kucuk ON bulten.sonuclar (idare_kucuk);
-- Türkçe kelime başı araması (LIKE '% x%'): trigram
CREATE INDEX IF NOT EXISTS ix_ilan_konu_trgm   ON bulten.ilanlar  USING gin (konu_arama gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_ilan_idare_trgm  ON bulten.ilanlar  USING gin (idare_arama gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_sonuc_konu_trgm  ON bulten.sonuclar USING gin (konu_arama gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_sonuc_idare_trgm ON bulten.sonuclar USING gin (idare_arama gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_sonuc_firma_trgm ON bulten.sonuclar USING gin (yuklenici_arama gin_trgm_ops);

-- Gölge okuma (geçiş dönemi, 2 hafta): PostgreSQL ile SQLite'ın farklı sonuç verdiği sorgular
CREATE TABLE IF NOT EXISTS bulten.golge_farklar (
    id           bigserial PRIMARY KEY,
    zaman        timestamptz NOT NULL DEFAULT now(),
    sql          text NOT NULL,
    parametreler text,
    pg_ozet      text,
    sqlite_ozet  text
);

-- Gölge sayaçları (gün başına): kapanış ölçütü bunlardan hesaplanır (veri.golge_durumu)
CREATE TABLE IF NOT EXISTS bulten.golge_sayac (
    gun   date NOT NULL DEFAULT current_date,
    ad    text NOT NULL,                                                 -- karsilastirilan / fark / atlanan / hata / kuyruk_dolu
    adet  bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (gun, ad)
);
