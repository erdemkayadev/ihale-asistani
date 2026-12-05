"""Mevzuatı PostgreSQL'e yükler ve dizinler (embedding). ÜCRETLİ: sadece embedding (text-embedding-3-small);
kapsam A ~1,15 M token, ~$0,023. Tekrar çalıştırılabilir: yüklü belge/parça tekrar yazılmaz, embedding'i olan parça
tekrar gönderilmez (para iki kez ödenmez).
Kullanım: python mevzuat_yukle.py [--sinir 2] [--sadece-metin]
  --sinir N       : sadece ilk N belge (deneme)
  --sadece-metin  : belge ve parçaları yazar, embedding İSTEMEZ (ücretsiz)"""
import argparse                                                     # komut satırı
import json                                                         # katalog
import os                                                           # model adı
import time                                                         # hata sonrası bekleme
from datetime import date, timedelta                                           # kapsam A: bugün yürürlükte olanlar

import openai                                                       # embedding
from dotenv import load_dotenv                                      # .env

import mevzuat_db                                                   # bağlantı ve şema
import mevzuat_hazirla as mh                                        # seçim ve parçalama

load_dotenv(".env")
GRUP = 100                                                          # bir istekte kaç parça
FIYAT = 0.02                                                        # text-embedding-3-small liste fiyatı, $ / 1M token (OpenAI sayfasından doğrulanmalı)


def _tarih(metin):
    """'22.01.2002' -> date; boşsa None."""
    try:
        g, a, y = (int(x) for x in (metin or "").split("."))
        return date(y, a, g)
    except ValueError:
        return None


def eski_surumleri_kapat(db, d):
    """Yerel belgenin (R kararı) aynı zincirdeki ÖNCEKİ yıllarını kapatır: guncel = FALSE, yururluk_son = yeni başlangıç - 1 gün."""
    db.execute("""UPDATE mevzuat_belge SET guncel = FALSE, yururluk_son = %s
                  WHERE baslik = %s AND id <> %s AND guncel""",
               (d["yururluk"] - timedelta(days=1), d["zincir"], d["id"]))


def belgeleri_yaz(db, sinir=None):
    """Kapsam A belgelerini ve parçalarını yazar (varsa dokunmaz). Döner: (yeni belge, yeni parça)."""
    katalog = json.load(open("belgeler/mevzuat/katalog.json", encoding="utf-8"))
    dokler = [d for b in mh.guncel_belgeler(katalog) for d in mh.dokumanlar(b)]
    yerel = mh.yerel_belgeler()                                     # elle konan R katsayısı kararı
    yerel_idler = {d["id"] for d in yerel}                          # eski yıl kapatması sadece bunlara
    dokler += yerel + mh.ekap_notlari() + mh.teknoloji_listesi() + mh.gerekce_belgeleri()   # + notlar, liste, gerekçeler
    yeni_b = yeni_p = 0
    for d in dokler[:sinir] if sinir else dokler:
        parcalar = mh.parcala(d["metin"], d)
        eski = db.execute("SELECT madde, fikra, bolum, metin, embedding FROM mevzuat_parca WHERE belge_id = %s ORDER BY sira",
                          (d["id"],)).fetchall()
        if eski and [tuple(r[:4]) for r in eski] == [(x["madde"], x["fikra"], x["bolum"], x["metin"]) for x in parcalar]:
            db.execute("UPDATE mevzuat_belge SET baslik = %s, kik_id = %s, ad = %s WHERE id = %s",   # zincir ve ekran adı güncel
                       (d["zincir"], d["ust_id"], d["ad"], d["id"]))
            if d["id"] in yerel_idler:
                eski_surumleri_kapat(db, d)                         # önceki çalışma yarıda kaldıysa tamamla
            continue                                                # parçalar değişmemiş: dokunma
        vektor = {r[3]: r[4] for r in eski if r[4] is not None}     # metni aynı kalan parçanın vektörü korunur (iki kez ödeme yok)
        with db.transaction():                                      # belge ve parçaları ya hep birlikte ya hiç
            db.execute("DELETE FROM mevzuat_belge WHERE id = %s", (d["id"],))   # parçalar da silinir (ON DELETE CASCADE)
            db.execute("""INSERT INTO mevzuat_belge (id, baslik, kik_id, ad, tur, is_turu, yururluk_bas, yururluk_son,
                          rg_tarih, rg_sayi, guncel, kaynak_url, dosya)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, %s, %s, TRUE, %s, %s)""",
                       (d["id"], d["zincir"], d["ust_id"], d["ad"], d["tur"], d["is_turu"], d["yururluk"], _tarih(d["rg_tarih"]),
                        d["rg_sayi"], d["kaynak_url"], d["dosya"]))
            with db.cursor() as c:
                c.executemany("""INSERT INTO mevzuat_parca (belge_id, sira, madde, fikra, bolum, metin, atiflar, embedding)
                                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                              [(d["id"], i, x["madde"], x["fikra"], x["bolum"], x["metin"], x["atiflar"],
                                vektor.get(x["metin"])) for i, x in enumerate(parcalar)])
            if d["id"] in yerel_idler:
                eski_surumleri_kapat(db, d)                         # aynı işlemde: iki yıl birden güncel kalmaz
        yeni_b += 1
        yeni_p += sum(1 for x in parcalar if x["metin"] not in vektor)
    return yeni_b, yeni_p


def dizinle(db, en_cok=None):
    """Embedding'i olmayan parçaları gruplar hâlinde vektöre çevirir (en_cok: deneme sınırı). Döner: (parça, token)."""
    istemci = openai.OpenAI()
    model = os.getenv("EMBED_MODEL")
    toplam_p = toplam_t = 0
    while en_cok is None or toplam_p < en_cok:
        grup = GRUP if en_cok is None else min(GRUP, en_cok - toplam_p)
        satirlar = db.execute("SELECT id, metin FROM mevzuat_parca WHERE embedding IS NULL ORDER BY id LIMIT %s",
                              (grup,)).fetchall()
        if not satirlar:
            break
        for deneme in range(4):
            try:
                cevap = istemci.embeddings.create(model=model, input=[m for _, m in satirlar])
                break
            except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError) as hata:
                if deneme == 3:
                    raise
                print(f"  geçici hata ({type(hata).__name__}), bekleniyor...", flush=True)
                time.sleep(5 * (deneme + 1))
        vektorler = [v.embedding for v in cevap.data]
        if len(vektorler[0]) != mevzuat_db.EMBED_BOYUT:             # model değişirse tablo boyu uymaz: dur
            raise RuntimeError(f"Vektör boyu {len(vektorler[0])}, tablo {mevzuat_db.EMBED_BOYUT} bekliyor.")
        with db.cursor() as c:
            c.executemany("UPDATE mevzuat_parca SET embedding = %s WHERE id = %s",
                          [(v, i) for (i, _), v in zip(satirlar, vektorler)])
        toplam_p += len(satirlar)
        toplam_t += cevap.usage.total_tokens
        print(f"  {toplam_p} parça dizinlendi, {toplam_t} token (~${toplam_t / 1e6 * FIYAT:.4f})", flush=True)
    return toplam_p, toplam_t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sinir", type=int, help="deneme: sadece ilk N belge")
    ap.add_argument("--parca", type=int, help="deneme: en çok N parça dizinle")
    ap.add_argument("--sadece-metin", action="store_true", help="embedding isteme (ücretsiz)")
    a = ap.parse_args()
    db = mevzuat_db.baglan()
    mevzuat_db.sema_kur(db)
    yb, yp = belgeleri_yaz(db, a.sinir)
    print(f"Yazılan: {yb} yeni ya da değişen belge, {yp} vektörü yeniden hesaplanacak parça.")
    if not a.sadece_metin:
        p, t = dizinle(db, a.parca)
        print(f"Dizinlenen: {p} parça, {t} token, tahmini ${t / 1e6 * FIYAT:.4f}")
    b, pt, e = db.execute("SELECT (SELECT count(*) FROM mevzuat_belge), count(*), count(embedding) FROM mevzuat_parca").fetchone()
    print(f"Veritabanında: {b} belge, {pt} parça, {e} parçanın embedding'i var.")


if __name__ == "__main__":
    main()
