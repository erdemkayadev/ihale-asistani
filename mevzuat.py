"""Mevzuat soru-cevabı: arama (iş türü + tarih süzgeci, vektör + Türkçe kelime araması, madde no, atıf takibi) ve
cevap (model alıntı + sonuç yazar; alıntıyı, etiketi, tarihi ve sonucu KOD doğrular). Veri: PostgreSQL (mevzuat_db)."""
import os                                                           # model adları
import re                                                           # iş türü, tarih, madde no kalıpları
from datetime import date                                           # yürürlük süzgeci

import openai                                                       # sorgu embedding'i
from dotenv import load_dotenv                                      # .env

import mevzuat_db                                                   # bağlantı
import rag                                                          # Türkçe küçük harf, alıntı karşılaştırma biçimi

load_dotenv(".env")
EN_COK = 8                                                          # modele giden en çok parça (maliyet sınırı)
ADAY = 20                                                           # vektör ve kelime aramasından alınan aday sayısı
RRF_K = 60                                                          # sıra birleştirme sabiti (reciprocal rank fusion)
TURLER = ["mal", "hizmet", "yapim", "danismanlik", "ortak"]

TUR_KALIP = {                                                       # soruda iş türü (danışmanlık hizmet -> danışmanlık)
    "danismanlik": re.compile(r"danışmanlık"),
    "yapim": re.compile(r"yapım|inşaat"),
    "hizmet": re.compile(r"(?<!danışmanlık )hizmet al|hizmet ihale|\bhizmet\b(?! alımı ihalelerinde uygulanacak)"),
    "mal": re.compile(r"\bmal\b|mal alım"),
}
TURE_OZGU = re.compile(r"iş deneyim|benzer iş|yaklaşık maliyet|sınır değer|aşırı düşük|tip (idari )?şartname|"
                       r"tip sözleşme|fiyat farkı|muayene|kabul|ihale dokümanı|yeterlik|teklif mektubu|standart form",
                       re.IGNORECASE)                               # kuralı iş türüne göre değişen konular
TARIH_TAM = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")    # 15.03.2024 / 15/03/2024
TARIH_YIL = re.compile(r"\b((?:19|20)\d{2})(?:\s*yılı|\s*'?\s*(?:de|da|te|ta|deki|daki|teki|taki|nde|nda)\b)", re.IGNORECASE)
MADDE_NO = re.compile(r"(?:madde\s*(\d+)|(\d+)\s*(?:\.|'?\s*(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü))?\s*madde)",
                      re.IGNORECASE)
KANUN_NO = re.compile(r"\b(4734|4735)\b")
PARASAL = re.compile(r"limit|eşik değer|parasal|kaç tl|kaç lira|ne kadar|tutar[ıi]|üst sınır|alt sınır",
                     re.IGNORECASE)                                 # tutar sorusu: kanundaki rakamlar her yıl güncellenir
ESIK_BASLIGI = "Eşik Değerler ve Parasal Limitler Tebliği"         # güncel tutarların kaynağı
KELIME = re.compile(r"[0-9a-zçğıöşüâîû]{3,}")                         # kelime araması için anlamlı kelimeler

_istemci = None


def _openai():
    """OpenAI istemcisi (bir kez)."""
    global _istemci
    if _istemci is None:
        _istemci = openai.OpenAI()
    return _istemci


def is_turu_bul(metin):
    """Metinde TEK bir iş türü geçiyorsa onu döndürür; hiç ya da birden çok geçiyorsa None (soru sorulur/ortak arama)."""
    k = rag._kucuk(metin)
    bulunan = [t for t, kalip in TUR_KALIP.items() if kalip.search(k)]
    if "danismanlik" in bulunan and "hizmet" in bulunan and not re.search(r"(?<!danışmanlık )hizmet al", k):
        bulunan.remove("hizmet")                                    # "danışmanlık hizmet alımı" tek tür
    return bulunan[0] if len(bulunan) == 1 else None


def tarih_bul(metin, bugun=None):
    """Sorudaki tarih: '15.03.2024' -> o gün; '2023'teki' / '2023 yılı' -> 31.12.2023; yoksa bugün.
    4734/4735 gibi kanun numaraları yıl sayılmaz (yıl kalıbı 19xx/20xx + ek ister)."""
    bugun = bugun or date.today()
    m = TARIH_TAM.search(metin)
    if m:
        try:
            return min(date(int(m.group(3)), int(m.group(2)), int(m.group(1))), bugun)
        except ValueError:
            pass
    m = TARIH_YIL.search(metin)
    if m and int(m.group(1)) <= bugun.year:
        return min(date(int(m.group(1)), 12, 31), bugun)
    return bugun


def _vektor(metin):
    """Sorunun embedding'i (soru başına binde bir sentin altında)."""
    return _openai().embeddings.create(model=os.getenv("EMBED_MODEL"), input=[metin]).data[0].embedding


SECIM = """SELECT p.id, p.belge_id, b.ad, p.madde, p.fikra, p.bolum, p.metin, p.atiflar, b.is_turu, b.tur,
                  b.yururluk_bas, b.rg_tarih, b.rg_sayi, b.kaynak_url, p.sira
           FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id"""
SUZGEC = "b.is_turu = ANY(%(turler)s) AND b.yururluk_bas <= %(tarih)s AND (b.yururluk_son IS NULL OR b.yururluk_son > %(tarih)s)"
ALANLAR = ["id", "belge_id", "ad", "madde", "fikra", "bolum", "metin", "atiflar", "is_turu", "tur", "yururluk_bas",
           "rg_tarih", "rg_sayi", "kaynak_url", "sira"]


def _satirlar(db, sql, param):
    """Sorgu sonucu sözlük listesi."""
    return [dict(zip(ALANLAR, r)) for r in db.execute(sql, param).fetchall()]


def ara(soru, is_turu=None, tarih=None, k=EN_COK, db=None):
    """Soruya en uygun en çok k parça. Süzgeç: iş türü (verildiyse o + ortak) ve tarih (o gün yürürlükteki metin).
    Sıra: sorudaki madde numarası (doğrudan) > vektör + kelime aramasının birleşimi > ilk sonuçların atıfları."""
    db = db or mevzuat_db.baglan()
    param = {"turler": [is_turu, "ortak"] if is_turu else TURLER, "tarih": tarih or date.today()}
    dogrudan = []
    for m in MADDE_NO.finditer(soru):                               # "10. madde", "madde 38"
        no = m.group(1) or m.group(2)
        kanun = KANUN_NO.search(soru)
        ek = " AND b.id = %(kanun)s" if kanun else ""
        dogrudan += _satirlar(db, f"{SECIM} WHERE {SUZGEC} AND p.madde = %(no)s{ek} ORDER BY b.tur = 'ek', p.sira LIMIT 2",
                              {**param, "no": no, "kanun": f"kanun_{kanun.group(1)}__0" if kanun else None})
    if PARASAL.search(rag._kucuk(soru)):                            # tutar sorusu: güncel Eşik Değerler Tebliği'nin
        dogrudan += _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.ad LIKE %(esik)s AND p.madde = '3'
                                     ORDER BY p.sira""", {**param, "esik": ESIK_BASLIGI + "%"})   # tutar maddesi her zaman
    vektor = _satirlar(db, f"{SECIM} WHERE {SUZGEC} ORDER BY p.embedding <=> %(v)s::vector LIMIT {ADAY}",
                       {**param, "v": _vektor(soru)})
    kelimeler = sorted(set(KELIME.findall(rag._kucuk(soru))))
    kelime = _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND p.arama @@ to_tsquery('turkish', %(q)s)
                              ORDER BY ts_rank_cd(p.arama, to_tsquery('turkish', %(q)s)) DESC LIMIT {ADAY}""",
                       {**param, "q": " | ".join(kelimeler)}) if kelimeler else []
    puan, satir = {}, {}
    for liste in (vektor, kelime):                                  # iki sıralamayı birleştir
        for sira, s in enumerate(liste):
            puan[s["id"]] = puan.get(s["id"], 0) + 1 / (RRF_K + sira + 1)
            satir[s["id"]] = s
    sonuc = []
    for s in dogrudan + sorted(satir.values(), key=lambda s: -puan[s["id"]]):
        if s["id"] not in {x["id"] for x in sonuc}:
            sonuc.append(s)
    ilk = sonuc[:max(1, k - 2)]                                     # 2 yer atıflara ayrılır
    for s in list(ilk):                                             # atıf takibi (bir kademe)
        for a in s["atiflar"][:2]:
            kaynak, no = a.split(":")
            belge = s["belge_id"] if kaynak == "@" else f"kanun_{kaynak}__0"
            for e in _satirlar(db, f"{SECIM} WHERE {SUZGEC} AND p.belge_id = %(b)s AND p.madde = %(no)s ORDER BY p.sira LIMIT 1",
                               {**param, "b": belge, "no": no}):
                if e["id"] not in {x["id"] for x in ilk} and len(ilk) < k:
                    ilk.append(e)
    for s in sonuc:                                                 # atıf yer bırakmadıysa kalanı aramadan doldur
        if len(ilk) >= k:
            break
        if s["id"] not in {x["id"] for x in ilk}:
            ilk.append(s)
    return ilk[:k]
