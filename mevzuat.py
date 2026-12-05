"""Mevzuat soru-cevabı: arama (iş türü + tarih süzgeci, vektör + Türkçe kelime araması, madde no, atıf takibi) ve
cevap (model alıntı + sonuç yazar; alıntıyı, etiketi, tarihi ve sonucu KOD doğrular). Veri: PostgreSQL (mevzuat_db)."""
import os                                                           # model adları
import re                                                           # iş türü, tarih, madde no kalıpları
from datetime import date                                           # yürürlük süzgeci
from decimal import Decimal                                         # sınır değer: eşik yarısı kesin karşılaştırma

import openai                                                       # sorgu embedding'i
from dotenv import load_dotenv                                      # .env

import mevzuat_db                                                   # bağlantı
import kullanim                                                     # model çağrısı token sayacı (API maliyet kaydı)
import kurallar                                                     # kural motoru (kritik sorularda sonucu kod verir)
import esik                                                         # eşik değer / parasal limit (tebliğden okunur)
import sureler                                                      # süre hesapları (şikayet, itirazen, davet, açıklama)
import sinir                                                        # sınır değer (aşırı düşük teklif) hesabı ve girdileri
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
TUR_IPUCU = re.compile(r"temizlik|özel güvenlik|güvenlik hizmet|yemek hizmet|yemek ihale|catering|personel çalıştır")   # hizmet
TUR_KALIP_SADE = {t: re.compile(kurallar.sade(k.pattern)) for t, k in TUR_KALIP.items()}   # Türkçe harfsiz eşleşme
TURE_OZGU_SADE = re.compile(kurallar.sade(TURE_OZGU.pattern))
TUR_IPUCU_SADE = re.compile(kurallar.sade(TUR_IPUCU.pattern))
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
    k = kurallar.sade(metin)                                       # karaktersiz yazım da ("yapim isi") bulunur
    bulunan = [t for t, kalip in TUR_KALIP_SADE.items() if kalip.search(k)]
    if "danismanlik" in bulunan and "hizmet" in bulunan and not re.search(r"(?<!danismanlik )hizmet al", k):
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
    yanit = _openai().embeddings.create(model=os.getenv("EMBED_MODEL"), input=[metin])
    kullanim.kaydet("mevzuat_vektor", os.getenv("EMBED_MODEL"), getattr(yanit, "usage", None))   # token sayısı
    return yanit.data[0].embedding


SECIM = """SELECT p.id, p.belge_id, b.ad, p.madde, p.fikra, p.bolum, p.metin, p.atiflar, b.is_turu, b.tur,
                  b.yururluk_bas, b.rg_tarih, b.rg_sayi, b.kaynak_url, p.sira, b.guncel
           FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id"""
SUZGEC = ("b.is_turu = ANY(%(turler)s) AND b.yururluk_bas <= %(tarih)s AND (b.yururluk_son IS NULL OR b.yururluk_son > %(tarih)s)"
          " AND (b.tur <> 'gerekce' OR %(gerekce)s)")              # kanun gerekçeleri sadece "neden" sorusunda
ALANLAR = ["id", "belge_id", "ad", "madde", "fikra", "bolum", "metin", "atiflar", "is_turu", "tur", "yururluk_bas",
           "rg_tarih", "rg_sayi", "kaynak_url", "sira", "guncel"]


def _satirlar(db, sql, param):
    """Sorgu sonucu sözlük listesi."""
    return [dict(zip(ALANLAR, r)) for r in db.execute(sql, param).fetchall()]


BASLIK_SIRASI = {"kanun": 0, "yonetmelik": 1, "teblig": 2, "esas": 3, "karar": 4}   # başlık eşleşmesinde öncelik


BASLIK_DOLGU = {"gösteren", "ilişkin", "dair", "hakkında", "olan", "ile", "veya", "için", "gibi", "yapılacak",
                "yapılması", "edilecek", "belirlenmesi"}             # başlıkta anlam taşımayan kelimeler ("İş deneyimini GÖSTEREN belgeler")


def _kok(kelime):
    """Kaba Türkçe kök: ilk 5 harf ('teminatı' ~ 'teminat', 'oranı' ~ 'oran')."""
    return kelime[:5]


DT_SORUSU = re.compile(r"\bdogrudan[\s-]*temin(?!at)")           # sade metinde ("doğrudan teminat" değil; "doğrudan-temin")
DT_KISA = re.compile(r"\bdt\b|\b22\s*[/.-]?\s*d\b")                 # "DT", "22/d" yazımı (sade metinde)
DT_ESIK_DISI = re.compile(r"\bbol|parca|kisim|\basil|\basar|\basma|ihale mi|ihale gerek|ne olur")   # bölme/aşma sorusu:
#                                                                     limit tablosu değil tebliğ (14/3, 14/4) cevaplar


def dt_sorusu_mu(metin):
    """Mesaj doğrudan temin sorusu mu ("doğrudan temin", "DT", "22/d")? Kanun 22: ilan ve teminat yok, ihale değil."""
    s = kurallar.sade(rag._kucuk(metin or ""))
    return bool(DT_SORUSU.search(s) or DT_KISA.search(s))


DT_TEBLIG = "Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ"   # mevzuat_belge.baslik (sürüm zinciri)
LISTE_SORUSU = re.compile(r"\byerli\b.{0,60}?avantaj|fiyat avantaj|yuksek teknoloji|teknolojili sanayi|"
                          r"teknoloji listesi|\bcpv\b")             # sade metinde: teknoloji listesi sorusu
CPV_NOKTALI = re.compile(r"\b(\d{2})\.(\d{2})\.(\d{2})\.(\d{2})\b")   # "48.82.00.00" yazımı
CPV_NO = re.compile(r"\b(\d{7,8})\b")                               # CPV kodu (Excel'de baştaki 0 düşmüş olabilir)
LISTE_DOLGU = ("yerli", "teklif", "eden", "fiyat", "avantaj", "zorunlu", "yuzde", "liste", "teknoloj", "yuksek", "orta",
               "sanayi", "urun", "alim", "aliyor", "alaca", "verme", "veril", "kodlu", "cpv", "ihale", "nedir", "hangi",
               "icin", "gerek", "uygula", "lazim", "acaba", "midir", "mudur", "kapsam", "dahil", "girer", "gecer", "olan",
               "olarak", "saglan", "mecbur", "uyarin", "kanun", "belge", "deneyim", "nere", "alin",
               "isten", "nasil", "kac")                             # sade önekler
MAL_KELIMESI = {"mal", "mali", "malin", "malina", "malini", "mallar", "mallari", "var", "mi", "mu", "ve", "ile", "bu",
                "orta", "madde", "maddesi", "durum", "durumu", "esya", "esyasi", "bilgi", "bilgisi", "bilgiyi"}   # tam kelime (önek değil: "ortam" kalsın)
LISTE_EN_COK = 3                                                    # bir cevapta en çok liste parçası (kanun yer bulsun)
_LISTE = {}                                                         # süreç önbelleği: (tarih, iş türleri) -> liste parçaları


def _benzer(a, b):
    """Türkçe harfsiz iki kelime aynı kökten mi: ortak önek >= max(4, kısa kelime - 3) ('makinesi' ~ 'makineleri')."""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= max(4, min(len(a), len(b)) - 3)


def liste_sorusu_mu(soru):
    """Yerli malı fiyat avantajı / yüksek teknoloji listesi / CPV sorusu mu (sade metinde)?"""
    return bool(LISTE_SORUSU.search(kurallar.sade(rag._kucuk(soru or ""))))


def _liste_eslesen(db, soru, param, en_cok=2):
    """Teknoloji listesi sorusunda listeden doğrudan parça. Döner: (CPV kodunun geçtiği parçalar, ürün kelimeleri en çok
    eşleşen satırların parçaları + Kanun 63 dayanağı). Liste sorusu değilse ([], [])."""
    s = CPV_NOKTALI.sub(r"\1\2\3\4", kurallar.sade(rag._kucuk(soru)))   # Türkçe harfsiz ("sivisi" = "sıvısı"); 48.82.00.00 -> 48820000
    if not LISTE_SORUSU.search(s):
        return [], []
    anahtar = (param["tarih"], tuple(param["turler"]))
    if anahtar not in _LISTE:                                       # 86 parça, süreç boyunca bir kez okunur
        _LISTE[anahtar] = _satirlar(db, f"{SECIM} WHERE {SUZGEC} AND b.tur = 'liste' ORDER BY p.sira", param)
    parcalar = _LISTE[anahtar]
    dayanak = _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.tur = 'kanun' AND b.ad LIKE '4734%%' AND p.madde = '63'
                               AND p.metin LIKE %(t)s ORDER BY p.sira LIMIT 1""", {**param, "t": "%teknolojili sanayi%"})
    if not parcalar:                                                # liste yüklü değil: sadece kanun dayanağı
        return [], dayanak
    kodlu = []
    for kod in CPV_NO.findall(s):                                   # "48820000", "9211600"
        kodlu += [p for p in parcalar if f"CPV {kod.zfill(8)} – " in p["metin"] and p not in kodlu][:1]
    bulunan = list(kodlu)
    kelimeler = [k for k in re.findall(r"[a-z]{3,}", s)
                 if k not in MAL_KELIMESI and not any(k.startswith(d) for d in LISTE_DOLGU)]   # ürün kelimeleri
    if kelimeler:
        puanli = []                                                 # (satırdaki eşleşen kelime sayısı, parça sırası)
        for i, p in enumerate(parcalar):
            for satir in p["metin"].split("\n")[1:]:                # ilk satır başlık
                ad = re.findall(r"[a-z]{3,}", kurallar.sade(rag._kucuk(satir.split(" – ", 2)[-1])))   # kalem adı
                puan = sum(1 for k in kelimeler if any(_benzer(k, a) for a in ad))
                if puan:
                    puanli.append((-puan, i))
        for _, i in sorted(puanli):                                 # en çok kelime eşleşen satırın parçası önce
            if len(bulunan) >= en_cok + 1:
                break
            if parcalar[i] not in bulunan:
                bulunan.append(parcalar[i])
    bulunan = bulunan[:en_cok + 1]
    return bulunan[:len(kodlu)], bulunan[len(kodlu):] + dayanak     # Kanun 63 (%15 zorunluluğu) her liste sorusunda


def _baslik_eslesen(db, soru, param, en_cok=2):
    """Soru, en az iki kelimelik bir MADDE BAŞLIĞINI tamamen kapsıyorsa o maddenin ilk parçası (ekler hariç; önce kanun,
    sonra yönetmelik, tebliğ). Mevzuatta başlık en güçlü işarettir; kelime/anlam aramasında asıl kural boğulmasın."""
    sorudaki = {_kok(kurallar.sade(k)) for k in KELIME.findall(rag._kucuk(soru))}   # Türkçe harfsiz: "dogrudan" ~ "doğrudan"
    dt = "" if dt_sorusu_mu(soru) else " AND b.baslik <> %(dt)s"   # tebliğin genel
    # başlıkları ("Tekliflerin istenmesi", "Diğer hususlar") sadece doğrudan temin sorusunda: ihale sorusuna karışmasın
    adaylar = _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.tur <> 'ek' AND p.bolum <> '' AND length(p.bolum) <= 60{dt}
                                ORDER BY p.sira""", {**param, "dt": DT_TEBLIG})
    uyan, gorulen = [], set()
    for s in adaylar:
        kelimeler = [k for k in KELIME.findall(rag._kucuk(s["bolum"])) if k not in BASLIK_DOLGU]   # anlam taşıyan kelimeler
        anahtar = (s["belge_id"], s["madde"])
        if len(kelimeler) >= 2 and anahtar not in gorulen and all(_kok(kurallar.sade(k)) in sorudaki for k in kelimeler):
            gorulen.add(anahtar)
            uyan.append(s)                                          # SIRA'ya göre geldiği için maddenin ilk parçası
    uyan.sort(key=lambda s: (BASLIK_SIRASI.get(s["tur"], 9), s["is_turu"] == "ortak"))
    return uyan[:en_cok]


def _gerekce_ekle(db, sonuc, param, en_cok=3):
    """İlk sıralardaki 4734/4735 maddelerinin gerekçe parçasını hemen arkalarına ekler (en çok `en_cok` madde)."""
    yeni, sayi = [], 0
    for i, s in enumerate(sonuc):
        yeni.append(s)
        kanun = re.match(r"kanun_(4734|4735)__", s["belge_id"])
        if i < 5 and s["tur"] == "kanun" and kanun and s["madde"] and sayi < en_cok:
            g = _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.id = %(g)s AND p.madde = %(m)s ORDER BY p.sira LIMIT 1""",
                          {**param, "g": f"gerekce_{kanun.group(1)}", "m": s["madde"]})
            yeni += g
            sayi += bool(g)
    tekil = []
    for s in yeni:                                                  # aynı parça iki kez olmasın (ilk yer korunur)
        if s["id"] not in {x["id"] for x in tekil}:
            tekil.append(s)
    return tekil


def ara(soru, is_turu=None, tarih=None, k=EN_COK, db=None):
    """Soruya en uygun en çok k parça. Süzgeç: iş türü (verildiyse o + ortak) ve tarih (o gün yürürlükteki metin).
    Sıra: sorudaki madde numarası (doğrudan) > vektör + kelime aramasının birleşimi > ilk sonuçların atıfları."""
    db = db or mevzuat_db.baglan()
    param = {"turler": [is_turu, "ortak"] if is_turu else TURLER, "tarih": tarih or date.today(),
             "gerekce": gerekce_sorusu_mu(soru)}                 # "neden / gerekçesi / amacı ne" sorusu mu
    dogrudan = []
    for m in MADDE_NO.finditer(soru):                               # "10. madde", "madde 38"
        no = m.group(1) or m.group(2)
        kanun = KANUN_NO.search(soru)
        ek = " AND b.id = %(kanun)s" if kanun else ""
        if not kanun and dt_sorusu_mu(soru) and "tebli" in kurallar.sade(rag._kucuk(soru)):   # "doğrudan temin tebliği madde 14"
            ek = " AND b.baslik = %(dt)s"
        dogrudan += _satirlar(db, f"{SECIM} WHERE {SUZGEC} AND p.madde = %(no)s{ek} ORDER BY b.tur = 'ek', p.sira LIMIT 2",
                              {**param, "no": no, "kanun": f"kanun_{kanun.group(1)}__0" if kanun else None, "dt": DT_TEBLIG})
    dogrudan += _baslik_eslesen(db, soru, param)                    # "kesin teminat oranı" -> "Madde 43 - Kesin teminat"
    kodlu, urun = _liste_eslesen(db, soru, param)                   # teknoloji listesi: sorulan CPV en başa,
    dogrudan = kodlu + dogrudan + urun                              # ürün adı eşleşmesi asıl maddelerden sonra
    if PARASAL.search(rag._kucuk(soru)):                            # tutar sorusu: güncel Eşik Değerler Tebliği'nin
        dogrudan += _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.ad LIKE %(esik)s AND p.madde = '3'
                                     ORDER BY p.sira""", {**param, "esik": ESIK_BASLIGI + "%"})   # tutar maddesi her zaman
    v = _vektor(soru)                                               # soru vektörü bir kez (aşağıda iki aramada)
    if dt_sorusu_mu(soru):                                          # doğrudan temin sorusu: kendi tebliğinin en yakın
        dogrudan += _satirlar(db, f"""{SECIM} WHERE {SUZGEC} AND b.baslik = %(dt)s
                                     AND p.bolum NOT IN ('Giriş', 'Yürürlük', 'Yürütme', 'Amaç ve kapsam', 'Dayanak')
                                     ORDER BY p.embedding <=> %(v)s::vector LIMIT 2""", {**param, "dt": DT_TEBLIG, "v": v})
        # 2 parçası (ihale yönetmelikleri araya girip ihale kuralı doğrudan temine uygulanıyor sanılmasın)
    vektor = _satirlar(db, f"{SECIM} WHERE {SUZGEC} ORDER BY p.embedding <=> %(v)s::vector LIMIT {ADAY}",
                       {**param, "v": v})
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
        if s["id"] not in {x["id"] for x in sonuc} and \
                (s["tur"] != "liste" or sum(x["tur"] == "liste" for x in sonuc) < LISTE_EN_COK):   # liste taşmasın
            sonuc.append(s)
    if param["gerekce"]:                                            # "neden" sorusu: üstteki kanun maddelerinin gerekçesi
        sonuc = _gerekce_ekle(db, sonuc, param)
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


# ---------- cevap: model alıntı + sonuç yazar; KOD doğrular ----------

_json_iste = rag._json_iste                                         # testte sahte modelle değiştirilebilsin

TALIMAT = """Türkiye kamu ihale mevzuatı sorularını SADECE aşağıda verilen mevzuat parçalarına dayanarak cevaplıyorsun.
Kullanıcılar ihaleye giren firmalar; sade Türkçe yaz.
KURALLAR:
1. Sadece verilen parçalardaki bilgiyi kullan. Parçalarda yoksa bulundu=false, dayanaklar boş.
2. dayanaklar: cevabı destekleyen her parça için parca_no ve o parçadan HARFİ HARFİNE kopyalanmış bir alıntı
   (en az bir tam cümle; kelime değiştirme, özetleme, birleştirme yok).
3. cevap: 2-4 cümle açıklama. Oran, süre ve tutarları alıntıdaki gibi RAKAMLA yaz ("% 3", "10 gün", "800.366 TL";
   "yüzde üç" diye yazıya çevirme). Sadece alıntıladığın metindeki sayıları kullan; madde numarası ya da belge adı yazma
   (etiketleri program koyar). "Yönetmeliğe göre" gibi genel ifadeler kullanabilirsin. Kullanıcının durumunu
   belirleyen sınırı (süre, oran, tutar: "son 5 yıl", "% 3") cevap cümlesinde açıkça yaz; sadece alıntıya bırakma.
4. sonuc: kullanıcı kendi durumunu sorduysa ("uygun mu", "geçerli mi", "yeterli mi") ve sonuç SADECE alıntılardan
   doğrudan çıkıyorsa tek cümlelik sonuç; çıkmıyorsa ya da kullanıcı durum sormadıysa null.
5. ÖNCE kuralı ve kullanıcının verdiği bilgilerle çıkan sonucu yaz (gerekirse koşullu: "belgenizdeki işin kesin kabulü
   son 5 yıl içinde değilse kullanılamaz"). eksik_bilgi: sadece cevap için ZORUNLU olan ve kullanıcının bilebileceği
   bir bilgi soruda yoksa (iş türü, belge türü, tutar, kabul tarihi) onu soran tek bir soru; aksi hâlde null.
   eksik_bilgi varsa sonuc null olmalı ama cevap alanına kuralı yine yaz. Kullanıcıdan mevzuat metni ya da belge
   İSTEME; metnin hangi tarihe ait olduğu ve eski sürüm uyarısı programın işidir, sen elindeki metinle cevapla.
6. Tutarlar (limit, eşik, parasal sınır) her yıl Eşik Değerler ve Parasal Limitler Tebliği ile güncellenir: tutar
   sorusunda o tebliğdeki rakamı esas al; kanundaki eski rakamı güncel diye verme. Tebliğ tutarları "4734 sayılı
   Kanunun 22 nci maddesinin birinci fıkrasının (d) bendinde belirtilen …" diye yazar: bu, o bendin GÜNCEL tutarıdır.
   Kullanıcıların kısaltmaları: "22/d" = 22 nci maddenin (d) bendi, "21/b" = 21 inci maddenin (b) bendi.
7. Hukuki tavsiye verme; kesin hüküm yerine "mevzuata göre ... görünüyor" de.
8. Kullanıcıya "parça", "verilen metin", "numara" gibi iç ifadeler yazma; "mevzuata göre", "yönetmeliğe göre" de."""

CEVAP_SEMASI = {"type": "object", "additionalProperties": False,
                "required": ["bulundu", "cevap", "sonuc", "dayanaklar", "eksik_bilgi"],
                "properties": {
                    "bulundu": {"type": "boolean"},
                    "cevap": {"type": "string"},
                    "sonuc": {"type": ["string", "null"]},
                    "dayanaklar": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                   "required": ["parca_no", "alinti"],
                                   "properties": {"parca_no": {"type": "integer"}, "alinti": {"type": "string"}}}},
                    "eksik_bilgi": {"type": ["string", "null"]}}}

BULUNAMADI = "Bu sorunun cevabını yüklü mevzuatta bulamadım."
TUR_SORUSU = ("Bu konudaki kurallar iş türüne göre değişiyor. Mal alımı, hizmet alımı, yapım işi ya da danışmanlık "
              "hizmet alımı için mi soruyorsunuz?")
SON_NOT = ("Kurul kararlarına bakılmadı. Bu bilgi karar desteğidir; önemli kararlarda EKAP'tan ve bir uzmandan "
           "doğrulayın.")
SAYI = re.compile(r"\d+(?:[.,]\d+)*")

IC_TERIM_M = re.compile(r"(?<!yedek )\bparça(?:lar|ları|larda|lara|larında|da|ya|nın)?\b|verilen (?:mevzuat )?metin",
                        re.IGNORECASE)                              # kullanıcıya görünmemesi gereken iç ifadeler ("yedek parça" hariç)
CUMLE = re.compile(r"(?<=[.!?])\s+")                                # cümle sınırı


BELGE_ISTEGI = re.compile(r"metn|mevzuat|belge(yi|leri)? (paylaş|gönder|yükle)|paylaş|yürürlükte olan", re.IGNORECASE)


def _eksik_bilgi_suz(sonuc):
    """Model kullanıcıdan MEVZUAT METNİ / belge isterse ("o tarihteki metni paylaşır mısınız") bu soru yok sayılır:
    tarih/sürüm konusu programın işi (eski sürüm uyarısını kod ekler). Kullanıcının durumuna dair sorular kalır."""
    if sonuc.get("eksik_bilgi") and BELGE_ISTEGI.search(sonuc["eksik_bilgi"]):
        sonuc["eksik_bilgi"] = None
    return sonuc


def ic_terim_temizle(metin):
    """İç terim ('verilen parçalar') geçen CÜMLEYİ siler (talimata rağmen model yazarsa). Kalan cümleler korunur."""
    return " ".join(c for c in CUMLE.split((metin or "").strip()) if c and not IC_TERIM_M.search(c)).strip()


def _tarih_yazi(t):
    """date -> '09.05.2026'."""
    return t.strftime("%d.%m.%Y") if t else "?"


def _metin_turu(p):
    """Etiketteki metin bilgisi: güncel kanun -> 'güncel metin' (değişiklikler işlenmiş; 2002 ilk yayın tarihi yanıltır);
    güncel yönetmelik/tebliğ -> 'güncel metin, yürürlük 09.05.2026'; eski sürüm (B) -> '15.03.2023 tarihli metin'."""
    if p.get("tur") == "not":                                       # EKAP notu: mevzuat metni değil, derleme
        return f"KİK kılavuzlarından derleme, {_tarih_yazi(p['yururluk_bas'])}"
    if p.get("tur") == "gerekce":                                   # yasama gerekçesi: hüküm değil
        return "kanun gerekçesi"
    if p.get("tur") == "liste":                                     # teknoloji listesi: güncelliği teyitsiz, tarih açık
        return f"KİK listesi, dosya tarihi {_tarih_yazi(p['yururluk_bas'])}"
    if p.get("guncel") and p.get("tur") == "kanun":
        return "güncel metin"
    if p.get("guncel"):
        return f"güncel metin, yürürlük {_tarih_yazi(p['yururluk_bas'])}"
    return f"{_tarih_yazi(p['yururluk_bas'])} tarihli metin"


def etiket(p):
    """Kaynak etiketi (kod koyar): 'Mal Alımı İhaleleri Uygulama Yönetmeliği, Madde 38 (2) (güncel metin, yürürlük
    09.05.2026)'."""
    yer = f", Madde {p['madde']}" + (f" {p['fikra']}" if p["fikra"] else "") if p["madde"] else \
          (f", {p['bolum']}" if p["bolum"] else "")
    return f"{p['ad']}{yer} ({_metin_turu(p)})"


def _girdi(parcalar):
    """Modele giden parça listesi: numara, etiket, gövde."""
    return "\n\n".join(f"[{i}] {etiket(p)}\n{'-' * 20}\n{p['metin']}" for i, p in enumerate(parcalar, 1))


def _dogrula(dayanaklar, parcalar):
    """Alıntıları parçalarda birebir arar; model numarayı yanlış verse de alıntının GEÇTİĞİ parça bulunur.
    Döner: (geçerli [{parca, alinti}], geçersiz [alıntı])."""
    duz = [{"duz": rag._duz(p["metin"])} for p in parcalar]
    gecerli, gecersiz = [], []
    for d in dayanaklar:
        no = d.get("parca_no", 0)
        sira = [no - 1] + [i for i in range(len(parcalar)) if i != no - 1] if 0 < no <= len(parcalar) else range(len(parcalar))
        bulunan = next((i for i in sira if rag.alinti_belgede_mi(d.get("alinti", ""), duz[i])), None)
        if bulunan is None:
            gecersiz.append(d.get("alinti", ""))
        elif all(g["alinti"] != d["alinti"] for g in gecerli):
            gecerli.append({"parca": parcalar[bulunan], "alinti": d["alinti"]})
    return gecerli, gecersiz


BIRLER = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
ONLAR = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90}
SAYI_EKI = ("", "ü", "u", "ı", "i", "nü", "nu", "nı", "ni", "ünü", "unu", "ını", "ini", "ünden", "undan", "ından", "inden",
            "üncü", "uncu", "ıncı", "inci", "de", "da", "te", "ta", "lik", "lık", "lük", "luk")   # "üçünü", "beşinci"


def _sayi_kelimesi(k):
    """Kelime bir sayı kelimesi mi (eki dahil)? 'üçünü' -> 3, 'altında' -> None (yaygın kelime, sayı değil)."""
    k = k.split("'")[0].split("’")[0]
    if k.startswith("yüzde"):                                       # "yüzde" yüzde işaretidir, 100 değil ("yüzde on beş" = 15)
        return None
    for tablo in (ONLAR, BIRLER, {"yüz": 100, "bin": 1000}):
        for kok, deger in tablo.items():
            if k.startswith(kok) and k[len(kok):] in SAYI_EKI:
                return deger
    return None


def yaziyla_sayilar(metin):
    """Yazıyla yazılmış sayılar: 'son beş yıl' -> {5}, 'yüzde on beş' -> {15}, 'yüz yirmi gün' -> {120}."""
    sayilar, simdiki, son = set(), 0, None
    for k in re.findall(r"[a-zçğıöşüâîû'’]+", rag._kucuk(metin or "")):
        d = _sayi_kelimesi(k)
        if d is None:
            if son is not None:
                sayilar.add(simdiki)
            simdiki, son = 0, None
            continue
        if d in (100, 1000):
            simdiki = (simdiki or 1) * d                            # "üç yüz" = 300, "yüz" = 100
        else:
            simdiki += d                                            # "on beş" = 15, "yüz yirmi" = 120
        son = d
    if son is not None:
        sayilar.add(simdiki)
    return sayilar


def _dogrulanmayan_sayilar(metin, gecerli, soru):
    """Metindeki sayılardan alıntılarda ve soruda geçmeyenler (yıl, oran, tutar uydurmasın). Alıntıda yazıyla geçen
    sayı ('son beş yıl') rakamla yazılırsa ('5 yıl') doğrulanmış sayılır."""
    izinli = " ".join([soru] + [g["alinti"] for g in gecerli if g.get("parca", {}).get("tur") != "gerekce"])   # gerekçedeki eski
    # oran/tutar ("% 10" taslak oranı) bugünkü hüküm gibi gösterilmesin: sayı kaynağı sadece madde metni
    sade = lambda s: s.replace(".", "").replace(",", "")
    izin = {sade(x) for x in SAYI.findall(izinli)} | {str(x) for x in yaziyla_sayilar(izinli)}
    return [x for x in SAYI.findall(metin or "") if sade(x) not in izin]


def mevzuat_cevapla(soru, is_turu=None, tarih=None, bugun=None, db=None, kullanici_metni=None, kullanici_metinleri=None):
    """Mevzuat sorusunu cevaplar. kullanici_metni: kullanıcının kendi mesajı (iş türü / tarih ondan tespit edilir;
    soru modelin yeniden yazdığı hâl olabilir). Döner: {"bulundu", "cevap", "sonuc", "kaynaklar": [{"etiket", "alinti"}], "soru_sor"}.
    Korumalar (spec §4): iş türü belirsizse modelsiz soru; alıntı birebir doğrulama + bir kez düzelttirme; etiketi ve
    tarihi kod koyar; sonuç/cevaptaki sayılar alıntıda olmalı; eksik bilgide önce soru; eski tarih notu; son not."""
    bugun = bugun or date.today()
    tespit = kullanici_metni or soru                                # iş türü / tarih KULLANICININ metninden (model eklemesin)
    is_turu = is_turu or is_turu_bul(tespit)
    tarih = tarih or tarih_bul(tespit, bugun)
    bos = {"bulundu": False, "cevap": "", "sonuc": None, "kaynaklar": [], "soru_sor": None}
    metinler = kullanici_metinleri or [tespit]                     # kullanıcının KENDİ mesajları (önce şimdiki)
    tur_notu = None
    simdiki_tur = is_turu_bul(metinler[0])                          # şimdiki mesajın kendi iş türü (geçmişten önce)
    ipucu = TUR_IPUCU_SADE.search(kurallar.sade(metinler[0])) if not simdiki_tur else None
    if not simdiki_tur and not ipucu and len(metinler) > 1:
        for m in reversed(teminat_takip_kaynagi(metinler)[:-1]):    # teminat takip cevabı: tür önceki sorulardan
            simdiki_tur = is_turu_bul(m)
            ipucu = TUR_IPUCU_SADE.search(kurallar.sade(m)) if not simdiki_tur else None
            if simdiki_tur or ipucu:
                break
    if simdiki_tur:
        is_turu = simdiki_tur                                       # model geçmişten başka tür verse bile mesaj esas
    elif ipucu:                                                     # temizlik ihalesi = hizmet alımı (yaygın, açık)
        is_turu = "hizmet"
        tur_notu = f"'{ipucu.group(0)}' işi hizmet alımı olarak değerlendirildi."
    simdi_k = rag._kucuk(metinler[0])                               # sadece şimdiki mesaj (önceki sorularla karışmasın)
    yapimla = is_turu_bul(metinler[0]) is None and "danışmanlık" in simdi_k and "yapım" in simdi_k
    if yapimla:
        is_turu = "danismanlik"                                     # "yapımla ilgili danışmanlık" tek tür
    if is_turu is None and TURE_OZGU_SADE.search(kurallar.sade(tespit)) and not teminat_takip_mi(metinler) \
            and not teminat_turleri(metinler[0]) and not sure_sorusu(metinler, bugun)[0] and not esik_sorusu(metinler, bugun)[0] \
            and not sinir_sorusu(metinler, bugun)[0] and not dt_sorusu_mu(metinler[0]):   # tebliğ türden bağımsız
        # kural türe göre değişiyor: model çağrılmadan sor (teminat/süre/eşik/sınır değer soruları iş türünü kendi sorar)
        return {**bos, "cevap": TUR_SORUSU, "soru_sor": TUR_SORUSU}
    db = db or mevzuat_db.baglan()
    dt = dt_sorusu_mu(metinler[0])                                  # doğrudan temin: ihale kuralları (teminat, şikayet ve
    # davet süresi, iş deneyimi, sınır değer) HESAPLANMAZ; sadece 22/d tutar sınırı kuralda, gerisi tebliğden model yolu
    kural = None if dt else kural_cevabi(soru, is_turu, metinler, bugun, db, yapimla, tur_notu)   # kritik soru: sonucu KOD verir
    if not (kural and kural.get("cevap")):
        adaylar = []                                                # aynı mesajda birden çok konu: hepsi cevaplanır
        if not dt and not sureler.gecmis_yil_mi(metinler[0], bugun):   # "2023'te oran neydi": eski metin yok, uyarılı model yolu
            adaylar.append(teminat_cevabi(is_turu, metinler, bugun, db, tur_notu))
        if not dt:
            adaylar.append(sure_cevabi(metinler, bugun, db))        # süreler (geçmiş tam tarih olağan: bildirim geçen hafta)
        if not (dt and DT_ESIK_DISI.search(kurallar.sade(rag._kucuk(metinler[0]))) and not kurallar.tutarlari_bul(metinler[0])[0]):
            adaylar.append(esik_cevabi(is_turu, metinler, bugun, db))   # eşik değerler / parasal limitler (tebliğden okunur)
        if not dt:
            adaylar.append(sinir_cevabi(is_turu, metinler, bugun, db))  # sınır değer (formül tebliğden, R karardan)
        cevapli = [a for a in adaylar if a and a.get("cevap")]
        if cevapli:
            kural = _birlestir(cevapli)
            notlar = [a["kural_notu"] for a in adaylar if a and a.get("kural_notu")]
            if notlar:                                              # bir konu cevaplandı, diğerinin kuralı kapalı: söylenir
                kural["cevap"] = kural["cevap"] + "\n\n" + " ".join(dict.fromkeys(notlar))
        elif kural is None:
            kural = next((a for a in adaylar if a), None)           # devre dışı notu
    if kural and kural.get("cevap"):
        if gerekce_sorusu_mu(metinler[0]):                          # "neden %6": önce kuralın sonucu, gerekçe arkasına
            kural = _gerekce_ekle_cevaba(kural, _model_cevabi(soru, is_turu, tarih, bugun, db))
        return kural
    sonuc = _model_cevabi(soru, is_turu, tarih, bugun, db)
    if tur_notu:
        sonuc["cevap"] = tur_notu + "\n\n" + sonuc["cevap"]
    if kural and kural.get("kural_notu"):                           # kural devre dışı: kullanıcı bilsin
        sonuc["cevap"] = sonuc["cevap"] + "\n\n" + kural["kural_notu"]
    return sonuc


def _birlestir(cevaplar):
    """Birden çok kural cevabını tek cevapta toplar (son not bir kez, kaynaklar tekrarsız)."""
    if len(cevaplar) == 1:
        return cevaplar[0]
    govde = [c["cevap"].replace("\n\n" + SON_NOT, "").strip() for c in cevaplar]
    kaynaklar = []
    for c in cevaplar:
        kaynaklar += [k for k in c["kaynaklar"] if k not in kaynaklar]
    sorular = [c["soru_sor"] for c in cevaplar if c.get("soru_sor")]
    return {"bulundu": True, "cevap": "\n\n---\n\n".join(govde) + "\n\n" + SON_NOT, "sonuc": None,
            "kaynaklar": kaynaklar, "soru_sor": " ".join(sorular) or None, "kural": True}


GEREKCE_YONU = re.compile(r"\b(neden(?!\s+ol)|niye|nicin|gerekce(?:si|sini|leri\w*)?|mantig\w*)\b|\bamaci\s+(?:ne|nedir)\b"
                          r"|\bhangi nedenle\b|\bsebebi\s+(?:ne|nedir)\b")   # sade metinde ("gerekçeli karar", "neden olur",
#                                                                     "mücbir sebep", "amacıyla" gerekçe sorusu DEĞİL)


def gerekce_sorusu_mu(metin, bugun=None):
    """Mesaj bir 'neden / gerekçesi / amacı ne' sorusu mu? (Kural motoru yine önce çalışır; gerekçe arkasına eklenir.)"""
    return bool(GEREKCE_YONU.search(kurallar.sade(rag._kucuk(metin or ""))))


def _gerekce_ekle_cevaba(kural, model):
    """Kural cevabının arkasına modelin gerekçe açıklamasını ekler; model bir kanun gerekçesine dayanmadıysa kural aynen
    döner (modelin hüküm cevabı kuralı tekrar etmesin / onunla çelişmesin). SON_NOT bir kez, en sonda."""
    if not (model.get("bulundu") and any("kanun gerekçesi" in k["etiket"] for k in model["kaynaklar"])):
        return kural
    govde = kural["cevap"].replace("\n\n" + SON_NOT, "").replace(SON_NOT, "").strip()
    ek = model["cevap"].replace("\n\n" + SON_NOT, "").replace(SON_NOT, "").strip()
    kaynaklar = kural["kaynaklar"] + [k for k in model["kaynaklar"] if k not in kural["kaynaklar"]]
    return {**kural, "cevap": f"{govde}\n\n---\n\n**Gerekçe:** {ek}\n\n{SON_NOT}", "kaynaklar": kaynaklar}


GEREKCE_NOTU = ("Not: Kanun gerekçesi, maddenin kabul edildiği ya da değiştirildiği tarihteki yasama gerekçesidir; "
                "yorumda yol gösterir, bağlayıcı olan maddenin kendisidir. Madde sonradan değişmiş olabilir.")


LISTE_GENEL_NOTU = ("Not: Bir malın Orta ve Yüksek Teknolojili Sanayi Ürünleri Listesi'nde olup olmadığı, malın CPV "
                    "koduyla KİK sitesindeki güncel listeden kontrol edilmelidir.")


def liste_notu(parcalar, soru=""):
    """Teknoloji listesi parçası modele gittiyse kodun eklediği sabit not (model 'listede yok' derse de kullanıcı bilsin).
    Liste sorusunda ürün listede bulunamadıysa (parça yok) tarihsiz genel not."""
    liste = [p for p in parcalar if p.get("tur") == "liste"]
    if not liste:
        return LISTE_GENEL_NOTU if liste_sorusu_mu(soru) else ""
    return (f"Not: Orta ve Yüksek Teknolojili Sanayi Ürünleri Listesi'nin elimizdeki sürümü "
            f"{_tarih_yazi(liste[0]['yururluk_bas'])} tarihli dosyadır; güncel liste KİK sitesinden teyit edilmelidir. "
            "Bir malın burada bulunamaması listede olmadığı anlamına gelmeyebilir; kontrolü malın CPV koduyla yapın.")


def _model_cevabi(soru, is_turu, tarih, bugun, db):
    """Alıntılı model cevabı (kural yolu dışındaki sorular)."""
    bos = {"bulundu": False, "cevap": "", "sonuc": None, "kaynaklar": [], "soru_sor": None}
    notlar = []
    parcalar = ara(soru, is_turu, tarih, db=db)
    if tarih < bugun and (not parcalar or any(p["guncel"] for p in parcalar)):
        # Geçmiş tarih sorusu ama elimizde (o tarihe ait) eski sürüm yok ya da cevap GÜNCEL metne dayanacak:
        # güncel metin sonraki değişiklikleri de içerir, o tarihe aitmiş gibi sunulmaz -> güncel metin + açık uyarı.
        parcalar = ara(soru, is_turu, bugun, db=db)
        notlar.append(f"Sorduğunuz tarih ({_tarih_yazi(tarih)}) için o tarihte yürürlükte olan metin henüz yüklü değil; "
                      "aşağıdaki bilgi GÜNCEL metne göredir ve o tarihte kural farklı olabilir.")
    if not parcalar:
        return {**bos, "cevap": BULUNAMADI + " " + SON_NOT}
    lnot = [liste_notu(parcalar, soru)] if liste_notu(parcalar, soru) else []   # teknoloji listesi: güncellik + "bulunamadı ≠ yok"
    if any(p.get("tur") == "gerekce" for p in parcalar):            # gerekçe hüküm değildir
        lnot.append(GEREKCE_NOTU)
    gecmis_notu_ = ("\n\nNOT: Kullanıcı geçmiş bir tarihi soruyor ama elimizde sadece GÜNCEL metin var. Kuralı güncel "
                    "metne göre (şimdiki zamanla) anlat; 'o tarihte de böyleydi' ya da 'o tarihte geçerli oran …ydı' gibi "
                    "geçmişe dair hüküm verme (program kullanıcıya ayrıca uyarı gösteriyor).") if notlar else ""
    gerekce_notu_ = ("\n\nNOT: 'kanun gerekçesi' parçaları maddenin ilk kabul ya da değişiklik tarihindeki yasama "
                     "gerekçesidir; içlerindeki oran, tutar ve süreler bugün geçerli olmayabilir. Oran, tutar ve süreyi SADECE "
                     "madde metninden ver; gerekçeyi yalnızca 'neden' sorusunu açıklamak için kullan."
                     ) if any(p.get("tur") == "gerekce" for p in parcalar) else ""
    girdi = f"MEVZUAT PARÇALARI:\n{_girdi(parcalar)}{gecmis_notu_}{gerekce_notu_}\n\nSORU: {soru}"
    model = os.getenv("MODEL")
    sonuc = _eksik_bilgi_suz(_json_iste(TALIMAT, girdi, CEVAP_SEMASI, "mevzuat_cevabi", model=model))
    gecerli, gecersiz = _dogrula(sonuc["dayanaklar"], parcalar)
    supheli = _dogrulanmayan_sayilar(f"{sonuc['cevap']} {sonuc['sonuc'] or ''}", gecerli, soru)
    if (gecersiz or supheli) and not sonuc.get("eksik_bilgi"):      # bir kez düzelttir
        duzelt = girdi + "\n\nÖNCEKİ CEVABINDA SORUN VAR:"
        if gecersiz:
            duzelt += "\n- Şu alıntılar parçalarda birebir geçmiyor: " + " | ".join(gecersiz)
        if supheli:
            duzelt += "\n- Şu sayılar alıntıladığın metinde yok: " + ", ".join(supheli)
        duzelt += "\nAynı soruyu tekrar cevapla; alıntıları harfi harfine kopyala, sadece alıntılardaki sayıları kullan."
        sonuc = _eksik_bilgi_suz(_json_iste(TALIMAT, duzelt, CEVAP_SEMASI, "mevzuat_cevabi", model=model))
        gecerli, gecersiz = _dogrula(sonuc["dayanaklar"], parcalar)
        supheli = _dogrulanmayan_sayilar(f"{sonuc['cevap']} {sonuc['sonuc'] or ''}", gecerli, soru)
    if sonuc.get("eksik_bilgi"):                                    # sonuç verilmez; ama kural (doğrulanmışsa) ÖNCE yazılır
        aciklama = ic_terim_temizle(sonuc["cevap"]) if gecerli else ""
        if aciklama and _dogrulanmayan_sayilar(aciklama, gecerli, soru):
            aciklama = ""                                           # sayısı doğrulanamayan açıklama gösterilmez
        return {**bos, "cevap": "\n\n".join(x for x in (aciklama, sonuc["eksik_bilgi"], *lnot, SON_NOT if gecerli else "") if x),
                "soru_sor": sonuc["eksik_bilgi"],
                "kaynaklar": [{"etiket": etiket(g["parca"]), "alinti": g["alinti"]} for g in gecerli]}
    if not gecerli:                                                 # doğrulanmış dayanak yok: uydurma yerine "bulamadım"
        return {**bos, "cevap": " ".join([BULUNAMADI] + notlar + lnot + [SON_NOT])}
    sonuc["cevap"] = ic_terim_temizle(sonuc["cevap"]) or "İlgili mevzuat hükümleri aşağıda alıntılandı."
    sonuc["sonuc"] = (ic_terim_temizle(sonuc["sonuc"]) or None) if sonuc["sonuc"] else None   # iç terimli sonuç cümlesi atılır
    cevap_metni = sonuc["cevap"] if not _dogrulanmayan_sayilar(sonuc["cevap"], gecerli, soru) else \
        "İlgili mevzuat hükümleri aşağıda alıntılandı."              # sayısı doğrulanamayan açıklama gösterilmez
    sonuc_cumlesi = sonuc["sonuc"] if sonuc["sonuc"] and not _dogrulanmayan_sayilar(sonuc["sonuc"], gecerli, soru) else None
    parcalar_ = [cevap_metni] + ([f"**Sonuç:** {sonuc_cumlesi}"] if sonuc_cumlesi else [])
    parcalar_ += notlar + lnot + [SON_NOT]                          # metnin türü/tarihi her alıntının etiketinde (tekrar yok)
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": sonuc_cumlesi, "soru_sor": None,
            "kaynaklar": [{"etiket": etiket(g["parca"]), "alinti": g["alinti"]} for g in gecerli]}


# ---------- kural yolu: kritik sorularda sonucu kural motoru verir (kurallar.py) ----------

ISD_KONU = re.compile(r"iş deneyim|iş bitirme|iş durum belgesi")      # iş deneyimi zaman şartı sorusu
ISD_KONU_GUNLUK = re.compile(r"(?:işin|işinin|işimizin|işimin)\s+(?:iş\s+)?belge|bitirdiğ\w*\s+\w+\s+işin")   # "temizlik işinin belgesi"
ISD_DURUM = re.compile(r"geçerli|geçersiz|kullan|sayıl|geçer mi|olur mu|uygun mu|eski|kaç yıl|yeterli|koyabilir|"
                       r"girebilir|sunabilir|işe yarar|kabul edilme|kabul etme|reddedil")   # "neden kabul edilmedi" de durum sorusu
ISD_KAPSAM_DISI = re.compile(r"teknolojik ürün")                   # kendi geçerlilik kuralı var: bu hesap uygulanmaz
ISD_EK_KONU = {"iş ortaklığı": r"iş ortaklığı|ortak girişim|pilot ortak|konsorsiyum", "alt yüklenici": r"alt yüklenici",
               "tutar": r"tutar|güncelle|yüzde|oran", "benzer iş": r"benzer iş"}   # süre hesabı yapılır, bu kısım ayrıca
SONUC_YAZI = {"gecerli": "Süre şartını sağlıyor görünüyor.",
              "gecersiz": "Süre şartını sağlamıyor görünüyor; bu belge bu ihalede iş deneyimi olarak kullanılamaz.",
              "belirsiz": "Verilen bilgilerle kesin bir sonuç verilemiyor."}
KURAL_NOTU = ("Not: Bu konudaki hesap kuralı güncellenen mevzuata göre yeniden kontrol ediliyor; cevabı maddenin "
              "aslından doğrulayın.")
KURAL_KAPSAM = ("Bu sonuç yalnızca süre şartını kodla hesaplar; benzer iş, tutar ve diğer yeterlik şartları ayrıca "
                "değerlendirilir.")


def _kural_alintisi(kural_id, db):
    """Kuralın dayanağı: kanıt ifadesinin geçtiği satır, veritabanındaki metinden BİREBİR. Döner {etiket, alinti} ya da None."""
    k = kurallar.KURAL[kural_id]
    for ad, madde, fikra, metin, yururluk_bas, tur, guncel in kurallar.madde_parcalari(k, db):
        govde = metin.split("\n", 1)[1] if "\n" in metin else metin
        for satir in govde.split("\n"):
            if rag.alinti_belgede_mi(k["kanit"], {"duz": rag._duz(satir)}):
                p = {"ad": ad, "madde": madde, "fikra": fikra, "bolum": "", "guncel": guncel, "tur": tur,
                     "yururluk_bas": yururluk_bas}
                return {"etiket": etiket(p), "alinti": satir.strip()}
    return None


SURE_SORUSU = re.compile(r"kaç yıl|son kaç|geriye|eskiye|süresi|ne kadar süre|kaç senelik|kaç sene")   # zaman şartı genel sorusu


def _sure_bilgisi(is_turu, db):
    """Tarihsiz "iş deneyimi kaç yıl?" sorusu: kural tablosundaki açıklamalar + birebir alıntılar (sonucu kod yazar)."""
    idler = [f"isd_{is_turu}_sure"] + (["isd_danismanlik_yapim_sure"] if is_turu == "danismanlik" else []) \
        + [f"isd_{is_turu}_ara"]
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(i) for i in idler):
        return {"kural_notu": KURAL_NOTU}
    kaynaklar = [a for a in (_kural_alintisi(i, db) for i in idler) if a]
    if len(kaynaklar) < len(idler):
        return {"kural_notu": KURAL_NOTU}
    cumleler = [kurallar.KURAL[i]["aciklama"] for i in idler]
    cevap = "\n\n".join([" ".join(cumleler), "Belgenizin tarihini (ya da işin kabul tarihini) ve ihalenin ilan tarihini "
                         "yazarsanız belgenizin bu şartı sağlayıp sağlamadığını hesaplayabilirim.", SON_NOT])
    return {"bulundu": True, "cevap": cevap, "sonuc": None, "kaynaklar": kaynaklar, "soru_sor": None, "kural": True}


def kural_konusu_mu(metin):
    """Metin, kural motorunun cevaplayacağı türden mi (iş deneyimi + durum + tarih)? Şartname mesajı bunu yutmasın."""
    k = rag._kucuk(metin or "")
    if sureler.sure_turu(metin) and (kurallar.TARIH_TAM.search(k) or sureler.tarihleri_bul(metin)):  # süre + tarih
        return True
    if esik.esik_turu(metin) and kurallar.tutarlari_bul(metin)[0]:   # eşik/limit + tutar: hesap mümkün
        return True
    if sinir.sinir_turu(metin) == "hesap" and kurallar.tutarlari_bul(metin)[0] \
            and not SD_SARTNAME.search(kurallar.sade(metin)):       # sınır değer + tutar (şartname içeriği sorulmuyorsa)
        return True
    tem = teminat_turu(metin)                                       # teminat: hesap girdisi kullanıcının mesajındaysa
    if tem == "mektup" and kurallar.TARIH_TAM.search(k) and kurallar.GECERLILIK.search(kurallar.sade(metin)):
        return True
    if tem in ("gecici", "kesin") and kurallar.tutarlari_bul(metin)[0]:
        return True
    return bool((ISD_KONU.search(k) or ISD_KONU_GUNLUK.search(k)) and ISD_DURUM.search(k) and not ISD_KAPSAM_DISI.search(k)
                and (kurallar.YIL.search(k) or kurallar.TARIH_TAM.search(k)))


def kural_cevabi(soru, is_turu, metinler, bugun, db, yapimla_ilgili=False, tur_notu=None):
    """Soru kural motorunun konusuna girerse cevabı kod yazar. Konu dışı -> None; kural devre dışı -> {"kural_notu"}."""
    tum = rag._kucuk(" ".join([soru] + list(metinler)))
    if not is_turu or not (ISD_KONU.search(tum) or ISD_KONU_GUNLUK.search(tum)) \
            or not (ISD_DURUM.search(tum) or SURE_SORUSU.search(tum)) \
            or ISD_KAPSAM_DISI.search(tum):
        return None
    ek_konular = [ad for ad, kalip in ISD_EK_KONU.items() if re.search(kalip, tum)]
    t = kurallar.tarihleri_ayikla(metinler, bugun)                  # tarihler SADECE kullanıcının metninden
    if not {"belge", "kabul", "bitis"} & set(t):
        if SURE_SORUSU.search(tum) and not ek_konular:              # "kaç yıl?" genel sorusu: kural tablosundan (model yok)
            return _sure_bilgisi(is_turu, db)
        return None                                                 # süre dışı genel soru: alıntılı model cevabı
    r = kurallar.is_deneyimi_zaman(is_turu, belge=t.get("belge"), kabul=t.get("kabul"), ilan=t.get("ilan"),
                                   ihale=t.get("ihale"), bugun=bugun, yapimla_ilgili=yapimla_ilgili, bitis=t.get("bitis"))
    if tur_notu:
        r["varsayimlar"].insert(0, tur_notu)
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(kid) for kid in r["kurallar"]):            # dayanak metni değişmiş: kural cevap vermez
        return {"kural_notu": KURAL_NOTU}
    kaynaklar = [a for a in (_kural_alintisi(kid, db) for kid in r["kurallar"]) if a]
    if len(kaynaklar) < len(r["kurallar"]):                         # alıntı bulunamadı: güvenli tarafta kal
        return {"kural_notu": KURAL_NOTU}
    parcalar_ = [f"**Sonuç: {SONUC_YAZI[r['sonuc']]}**", r["gerekce"]]
    if r["varsayimlar"]:
        parcalar_.append("Varsayımlar: " + " ".join(r["varsayimlar"]))
    if r["soru"]:
        parcalar_.append(r["soru"])
    if ek_konular:                                                  # sorunun hesaplanmayan kısmı açıkça söylenir
        parcalar_.append(f"Sorunuzdaki {', '.join(ek_konular)} kısmı bu hesapta değerlendirilmedi; bu konudaki kuralı "
                         "ayrıca sorabilirsiniz.")
    parcalar_ += [KURAL_KAPSAM, SON_NOT]
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": SONUC_YAZI[r["sonuc"]], "kaynaklar": kaynaklar,
            "soru_sor": r["soru"], "kural": True}


# ---------- teminat kuralları: oran / tutar / mektup süresi sorusunda sonucu kod yazar ----------

TEM_KONU = re.compile(r"teminat")                                  # bu bölümdeki kalıplar sade (Türkçe harfsiz) yazımla
TEM_MEKTUP = re.compile(r"mektub")
TEM_MEKTUP_SURE = re.compile(r"sure|tarih|ne zaman|gecerlilik|kac gun|vade")
TEM_MIKTAR = re.compile(r"ne kadar|kac|oran|yuzde|hesapla|tutar|miktar|%|\btl\b|lira|milyon|\bbin\b|uzerinden|"
                        r"neye gore|neyin|hangi bedel")                # "teklif üzerinden mi alınır" de oran sorusudur
TEM_KAPSAM_DISI = re.compile(r"kabul edil|hangi deger|iade|geri al|gelir kayd|irat|nakit|devlet ic borclanma|tahvil|"
                             r"cozdur|kimden|muhatab|ek kesin|fiyat fark|alt yuklenici|is ortakligi|ortak girisim|"
                             r"konsorsiyum|kismi teklif|cerceve anlasma|yerli istekli|teknolojik|gecici kabul|kesin kabul|"
                             r"kalan teminat|ne kadar kalir|kac para kalir")
TEM_ISTISNA = re.compile(r"pazarlik|21\s*/?\s*\(?[bcf]\b|21 inci madde")
KISA_SINIR = re.compile(r"^\W*(?:evet\W+|hayir\W+)?(?:teklif\w*\s+)?(alt|ust|uzer)\w*\W*$")   # "üstündeyiz" tek başına
YANLIS_9 = re.compile(r"%\s*9|yuzde\s*9|yuzde dokuz|sinir deger")   # mal/danışmanlıkta olmayan kuralı varsayan soru
TEM_SURE_SORUSU = re.compile(r"kac (?:is )?gun|ne zaman|son gun|kac gunde|en gec")   # "kaç gün içinde vermeliyim"
TEM_OLCU = re.compile(r"ne kadar|oran|yuzde|%|hesapla|tutar|miktar")  # süre sorusunda bile miktar soruluyorsa
SIKAYET_KONU = re.compile(r"sikayet|itirazen")                      # şikayet süresi sorusu teminat değildir
GECICI = re.compile(r"gecici\s+teminat|\bgecici\b(?!\s+kabul)")      # "geçici kabul" teminat değil
KESIN = re.compile(r"kesin\s+teminat|\bkesin\b(?!\s+kabul)")        # "kesinleşen", "kesin kabul" değil
TAKIP_EN_COK = 12                                                   # takip cevabı kısa olur ("sınır değerin altındayız")
TEM_KAPSAM = ("Bu hesap yalnızca teminatın oranını/tutarını ya da süresini kodla hesaplar; teminat olarak kabul edilen "
              "değerler, mektubun biçimi ve ihale dokümanındaki özel hükümler ayrıca kontrol edilmelidir.")


def teminat_turleri(metin):
    """Şimdiki mesajdaki teminat hesabı soruları: ["gecici"], ["kesin"], ["gecici", "kesin"], ["mektup"] ya da []."""
    k = kurallar.sade(metin)
    if not TEM_KONU.search(k) or TEM_KAPSAM_DISI.search(k):
        return []
    tutar_var = bool(kurallar.tutarlari_bul(metin)[0])
    if SIKAYET_KONU.search(k) and not tutar_var:
        return []                                                   # "teminat mektubumuz reddedildi, şikayet son gün?"
    if TEM_MEKTUP.search(k) and TEM_MEKTUP_SURE.search(k) and (GECICI.search(k) or "teklif gecerlilik" in k) \
            and not KESIN.search(k):
        return ["mektup"]
    miktar = bool(TEM_MIKTAR.search(k))
    if TEM_SURE_SORUSU.search(k) and not tutar_var and not TEM_OLCU.search(k):
        miktar = False                                              # "kesin teminatı kaç gün içinde vermeliyim": süre
    if not (miktar or tutar_var):
        return []                                                   # "geçici teminat nedir?" gibi: alıntılı model cevabı
    return [t for t, kalip in (("gecici", GECICI), ("kesin", KESIN)) if kalip.search(k)]


def teminat_turu(metin):
    """İlk teminat sorusu türü ya da None (varlık kontrolü için)."""
    turler = teminat_turleri(metin)
    return turler[0] if turler else None


def _kisa_sinir(metin):
    """Takip cevabı sadece "altındayız" / "üstündeyiz" ise True / False; değilse None (soru sınır değeri sormuştu)."""
    m = KISA_SINIR.match(kurallar.sade(metin))
    return None if not m else m.group(1) == "alt"


def _takip_benzeri(metin):
    """Kısa, kendi sorusu olmayan, sadece bilgi veren mesaj mı ("altındayız", "hizmet alımı", "ym 2,4 milyon")?
    Soru işareti / soru kelimesi ya da başka bir konu (süre, eşik) varsa YENİ sorudur, takip değildir."""
    k = kurallar.sade(metin)
    if len(metin.split()) > TAKIP_EN_COK or ESIK_SORU.search(k) or teminat_turleri(metin) or sureler.sure_turu(metin) \
            or esik.esik_turu(metin):
        return False
    return bool(kurallar.teminat_bilgileri(metin) or is_turu_bul(metin) or _kisa_sinir(metin) is not None
                or TUR_IPUCU_SADE.search(k))


def teminat_takip_kaynagi(metinler):
    """Takip zinciri (en çok 3 kısa cevap) ve onu başlatan teminat sorusu, eskiden yeniye; yoksa []."""
    for j in range(1, min(len(metinler), 4)):
        if not _takip_benzeri(metinler[j - 1]):
            return []
        if teminat_turleri(metinler[j]):
            return list(reversed(metinler[:j + 1]))
    return []


def teminat_takip_mi(metinler):
    return bool(teminat_takip_kaynagi(metinler))


def teminat_cevabi(is_turu, metinler, bugun, db, tur_notu=None):
    """Teminat sorusunda cevabı kod yazar. Konu dışı -> None; kural devre dışı -> {"kural_notu"}."""
    turler = teminat_turleri(metinler[0])                           # konu şimdiki mesajdan
    kaynak_metin = [metinler[0]]
    if not turler:
        kaynak_metin = teminat_takip_kaynagi(metinler)              # takip: soru önceki mesajda, bilgiler sonrakilerde
        if not kaynak_metin:
            return None
        turler = teminat_turleri(kaynak_metin[0])
        for m in reversed(kaynak_metin):                            # iş türü: en yeni mesajdan
            if is_turu_bul(m):
                is_turu = is_turu_bul(m)
                break
    b = {}
    for i, m in enumerate(kaynak_metin):                            # tutar/tarih sadece kullanıcının kendi mesajlarından
        b.update(kurallar.teminat_bilgileri(m, bugun))
        if i and _kisa_sinir(m) is not None:
            b["sinir_alti"] = _kisa_sinir(m)                        # "üstündeyiz": önceki sorunun sınır değer sorusuna cevap
    istisna = any(TEM_ISTISNA.search(kurallar.sade(m)) for m in kaynak_metin)
    metinler_, sorular, idler, varsayimlar = [], [], [], []
    for tur in turler:
        r = kurallar.teminat_hesapla(tur, is_turu, b, istisna=istisna)
        if tur == "kesin" and is_turu in ("mal", "danismanlik") and any(YANLIS_9.search(kurallar.sade(m)) for m in kaynak_metin):
            r["metin"] += (f"\n\nDikkat: {kurallar.TUR_ADI[is_turu].lower()}nda sınır değere göre yaklaşık maliyetin %9 "
                           "kuralı yok; o kural hizmet alımı ve yapım işlerinde geçerli.")   # yanlış öncül açıkça düzeltilir
        metinler_.append(r["metin"])
        sorular += [r["soru"]] if r["soru"] and r["soru"] not in sorular else []
        idler += [x for x in r["kurallar"] if x not in idler]
        varsayimlar += [v for v in r["varsayimlar"] if v not in varsayimlar]
    if tur_notu:
        varsayimlar.insert(0, tur_notu)
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(kid) for kid in idler):                    # dayanak metni değişmiş: kural cevap vermez
        return {"kural_notu": KURAL_NOTU}
    kaynaklar = []
    for kid in idler:
        a = _kural_alintisi(kid, db)
        if not a:
            return {"kural_notu": KURAL_NOTU}                       # alıntı bulunamadı: güvenli tarafta kal
        if a not in kaynaklar:                                      # aynı satır (55/2'nin iki oranı) bir kez
            kaynaklar.append(a)
    soru = " ".join(sorular) or None
    parcalar_ = ["\n\n".join(metinler_)]
    if varsayimlar:
        parcalar_.append("Varsayımlar: " + " ".join(varsayimlar))
    if soru:
        parcalar_.append(soru)
    parcalar_ += [TEM_KAPSAM, SON_NOT]
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": None, "kaynaklar": kaynaklar,
            "soru_sor": soru, "kural": True}


# ---------- süreler: şikayet / itirazen / davet / bekleme / açıklama talebi (hesabı sureler.py yapar) ----------

SURE_KAPSAM = ("Bu hesap yalnızca süreyi kodla hesaplar. Süre, bildirimin size ulaştığı tarihe göre başlar (EKAP ve "
               "elektronik bildirimde bildirim tarihi tebliğ tarihidir); başvurunun şekil şartları ayrıca kontrol "
               "edilmelidir.")


def sure_sorusu(metinler, bugun):
    """Süre sorusu türü (şimdiki mesajdan ya da kısa takip cevabında önceki sorudan) ve metinler: (tur, kullanılan metinler).
    Takip sayılması için şimdiki mesaj kısa olmalı, tarih içermeli, kendi sorusu ya da başka konusu olmamalı."""
    if sureler.gecmis_yil_mi(metinler[0], bugun):
        return None, []
    tur = sureler.sure_turu(metinler[0])
    if tur:
        return tur, [metinler[0]]
    if len(metinler) > 1 and len(metinler[0].split()) <= TAKIP_EN_COK and sureler.tarihleri_bul(metinler[0], bugun):
        k = kurallar.sade(metinler[0])
        if not (ESIK_SORU.search(k) or teminat_turleri(metinler[0]) or esik.esik_turu(metinler[0])
                or sureler.KAPSAM_DISI.search(k)):
            onceki = sureler.sure_turu(metinler[1])                 # "04.12.2026" -> önceki "son gün ne?" sorusunun cevabı
            if onceki:
                return onceki, [metinler[1], metinler[0]]
    return None, []


def sure_cevabi(metinler, bugun, db):
    """Süre sorusunda cevabı kod yazar. Konu dışı -> None; kural devre dışı -> {"kural_notu"}."""
    tur, kullanilan = sure_sorusu(metinler, bugun)
    if not tur:
        return None
    t = {}
    for m in kullanilan:                                            # önce eski mesaj, şimdiki üstüne yazar
        t.update(sureler.tarihleri_bul(m, bugun))
    if len(kullanilan) > 1 and tur == "aciklama" and "tarih" in t and "ihale" not in t:
        t["ihale"] = t.pop("tarih")                                 # takip: "son teklif günü?" sorusuna verilen tarih
    r = sureler.sure_hesapla(tur, " ".join(kurallar.sade(m) for m in kullanilan), t, bugun)
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(kid) for kid in r["kurallar"]):
        return {"kural_notu": KURAL_NOTU}
    kaynaklar = []
    for kid in r["kurallar"]:
        a = _kural_alintisi(kid, db)
        if not a:
            return {"kural_notu": KURAL_NOTU}
        if a not in kaynaklar:
            kaynaklar.append(a)
    parcalar_ = [r["metin"]]
    if r["varsayimlar"]:
        parcalar_.append("Varsayımlar: " + " ".join(r["varsayimlar"]))
    if r["soru"]:
        parcalar_.append(r["soru"])
    parcalar_ += [SURE_KAPSAM, SON_NOT]
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": None, "kaynaklar": kaynaklar,
            "soru_sor": r["soru"], "kural": True}


# ---------- eşik değerler / parasal limitler: tutarlar tebliğden okunur (esik.py), cevabı kod yazar ----------

ESIK_SORU = re.compile(r"\?|nasil|nedir|neden|hangi|ne zaman")       # takip cevabında yeni soru işareti


def _esik_takip_benzeri(metin):
    """Kısa, sorusu olmayan, bilgi veren mesaj ("ym 25 milyon", "peki 50 milyon olursa", "belediye", "büyükşehir dışı")."""
    k = kurallar.sade(metin)
    if len(metin.split()) > TAKIP_EN_COK or ESIK_SORU.search(k) or esik.kapsam_disi(metin) or teminat_turleri(metin) \
            or sureler.sure_turu(metin) or esik.esik_turu(metin):
        return False
    return bool(kurallar.tutarlari_bul(metin)[0] or re.search(r"buyuksehir|belediye|bakanlik|\bkit\b|\d+\s*(?:yil|sene)", k)
                or is_turu_bul(metin))


def esik_sorusu(metinler, bugun):
    """(tür, kullanılan metinler eskiden yeniye). En çok 3 kısa takip cevabı önceki eşik sorusuyla birleşir; kendi sorusu
    olan ya da başka konuya (süre, iade…) geçen mesaj takip sayılmaz."""
    k0 = kurallar.sade(metinler[0])
    if sureler.gecmis_yil_mi(metinler[0], bugun) and "mezun" not in k0:
        return None, []                                             # "2025'te limit neydi": o yılın tebliği yüklü değil
    tur = esik.esik_turu(metinler[0])
    if tur:
        return tur, [metinler[0]]
    for j in range(1, min(len(metinler), 4)):
        if not _esik_takip_benzeri(metinler[j - 1]):
            return None, []
        onceki = esik.esik_turu(metinler[j])
        if onceki:
            return onceki, list(reversed(metinler[:j + 1]))
    return None, []


IL_YIL = re.compile(r"\b(20\d{2})\s*(?:yil\w*|'?\s*(?:de|da|te|ta|nde|nda)(?:ki)?\b)")   # "2027 yılında"


def _esik_alintisi(yazi, db):
    """Tebliğ Madde 3'te bu tutarın geçtiği satır, BİREBİR (etiketiyle)."""
    k = {"zincir": esik.TEBLIG, "madde": "3"}
    for ad, madde, fikra, metin, yururluk_bas, tur, guncel in kurallar.madde_parcalari(k, db):
        govde = metin.split("\n", 1)[1] if "\n" in metin else metin
        for satir in govde.split("\n"):
            if f"{yazi},-TL" in satir:
                p = {"ad": ad, "madde": madde, "fikra": fikra, "bolum": "", "guncel": guncel, "tur": tur,
                     "yururluk_bas": yururluk_bas}
                return {"etiket": etiket(p), "alinti": satir.strip()}
    return None


def esik_cevabi(is_turu, metinler, bugun, db):
    """Eşik/limit sorusunda cevabı kod yazar. Konu dışı -> None; tebliğ okunamaz / dönem bitti -> {"kural_notu"}."""
    tur, kullanilan = esik_sorusu(metinler, bugun)
    if not tur:
        return None
    d = esik.degerler(db, bugun)
    if "_hata" in d:
        return {"kural_notu": f"Not: Eşik değer ve parasal limit tutarları hesaplanamadı ({d['_hata']}). Yeni dönem "
                              "tutarlarını Kamu İhale Kurumu'nun güncel Eşik Değerler Tebliği'nden doğrulayın."}
    if tur != "muhendis":                                           # soruda geçen tarih / yıl bu dönemin dışındaysa rakam yok
        tarihler = [g for m in kullanilan for g in sureler.tarihleri_bul(m, bugun).values()]
        yillar = [int(y) for m in kullanilan for y in IL_YIL.findall(kurallar.sade(m))]
        once = [g for g in tarihler if g < d["_bas"]]
        sonra = [g for g in tarihler if g > d["_son"]] + [y for y in yillar if y > d["_bas"].year]
        if once or sonra:
            donem = f"{d['_bas']:%d.%m.%Y}–{d['_son']:%d.%m.%Y}"
            yazi = (f"Sorduğunuz tarih ({once[0]:%d.%m.%Y}) önceki döneme giriyor; o dönemin eşik değer ve parasal limit "
                    f"tutarları yüklü değil (yüklü tebliğ {donem} dönemi için).") if once else                    (f"Sorduğunuz dönem için tutarlar her yıl 1 Şubat'ta yeni tebliğle değişecek ve henüz yüklü değil "
                    f"(yüklü tebliğ {donem} dönemi için). Şu anki dönemin tutarlarını isterseniz tarihsiz sorabilirsiniz.")
            return {"bulundu": True, "cevap": yazi + "\n\n" + SON_NOT, "sonuc": None, "kaynaklar": [], "soru_sor": None,
                    "kural": True}
    b = {}
    for i, m in enumerate(kullanilan):
        bm = kurallar.teminat_bilgileri(m, bugun)
        if i and "tutar" in bm:                                     # takipte yeni etiketsiz tutar eskisinin yerine geçer
            for a in ("ym", "teklif", "tutar", "_cakisma"):
                b.pop(a, None)
        b.update(bm)
    if is_turu is None:
        for m in reversed(kullanilan):
            is_turu = is_turu_bul(m) or is_turu
    r = esik.esik_hesapla(tur, " ".join(kurallar.sade(m) for m in kullanilan), b, is_turu, d, bugun)
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(kid) for kid in r["kurallar"]):
        return {"kural_notu": KURAL_NOTU}
    kaynaklar = []
    for a in [_kural_alintisi(kid, db) for kid in r["kurallar"]] + [_esik_alintisi(d["_yazi"][k], db) for k in r["anahtarlar"]]:
        if not a:
            return {"kural_notu": KURAL_NOTU}
        if a not in kaynaklar:
            kaynaklar.append(a)
    donem = (f"Tutarlar {esik.TEBLIG}'ne göre {d['_bas']:%d.%m.%Y}–{d['_son']:%d.%m.%Y} dönemi içindir; her yıl 1 Şubat'ta "
             "yeni tebliğle güncellenir.")
    parcalar_ = [r["metin"]]
    if r["varsayimlar"]:
        parcalar_.append("Varsayımlar: " + " ".join(r["varsayimlar"]))
    if r["soru"]:
        parcalar_.append(r["soru"])
    parcalar_ += [donem, SON_NOT]
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": None, "kaynaklar": kaynaklar,
            "soru_sor": r["soru"], "kural": True}


# ---------- sınır değer (aşırı düşük teklif): hesap sinir.py'de (Decimal), cevabı kod yazar ----------

SINIR_KAPSAM = ("Bu hesap yalnızca sınır değeri ve tekliflerin ona göre yerini kodla hesaplar; tekliflerin geçerliliği ve "
                "aşırı düşük teklif açıklamasının içeriği ayrıca değerlendirilir.")
SD_TUR_SORUSU = ("Sınır değer iş türüne göre farklı hesaplanır. Yapım işi mi, hizmet alımı mı (ya da mal alımı / "
                 "danışmanlık mı)?")
SD_PERSONEL_SORUSU = ("Bu hizmet alımı personel çalıştırılmasına dayalı mı? Personele dayalıysa sınır değer kâr hariç "
                      "yaklaşık maliyettir; değilse tekliflerle formülden hesaplanır. Lütfen 'personele dayalı' ya da "
                      "'personele dayalı değil' diye yazın.")
SD_KAR_SORUSU = ("Personel çalıştırılmasına dayalı hizmette sınır değer kâr hariç yaklaşık maliyettir. Yazdığınız yaklaşık "
                 "maliyet kâr hariç mi? Kâr hariç tutarı 'kâr hariç ym …' diye yazar mısınız?")
SD_YM_SORUSU = "Yaklaşık maliyeti (ym) yazar mısınız? Sınır değer yaklaşık maliyete göre hesaplanır."
SD_HIZMET = re.compile(r"\bhizmet\w*")                              # "bakım onarım hizmeti", "Diğer Hizmetler"
SD_YUZDE = re.compile(r"sinir deger\w*\D{0,60}?(?:%|yuzde)\s*(\d+)|(?:%|yuzde)\s*(\d+)\D{0,40}?sinir deger")   # "%80'i değil mi"
SD_YUZDE_TEKLIF = re.compile(r"teklif\w*\D{0,30}(?:%|yuzde)|(?:%|yuzde)\s*\d+\W*\w*\s+(?:indirim|tenzilat)\w*")   # yüzde teklife ait
SD_SARTNAME = re.compile(r"(?:sartname|ilan|dokuman)\w*\s+(?:\w+\s+){0,3}(?:ne|kac|nasil)\b|"
                         r"(?:sartname|ilan|dokuman)\w*\s+(?:\w+\s+){0,4}yaz\w*")   # "şartnamede N kaç yazıyor": belge gerekir
SD_R_YAZILAN = re.compile(r"\br\s*(?:katsayi\w*|deger\w*)?\s*(?:=|:)?\s*(0[.,]\d{1,2})(?![\d.,])")   # "R 0,80"
YAPIM_FORMUL_BAS = date(2017, 1, 25)                                # spec §8.1: bundan önceki yapım ilanında rakam yok
KONUM_YAZI = {"alti": "sınır değerin ALTINDA", "ustu": "sınır değerin ÜSTÜNDE",   # kullanıcının teklifinin yeri
              "esit": "sınır değere eşit (altında sayılmaz)",
              "sinirda": "sınıra çok yakın — kesin sonuç için ihale komisyonunun hesabına bakın"}


def _ondalik(x):
    """Decimal('0.632') -> '0,632' (katsayılar)."""
    return str(x).replace(".", ",")


def _tl_liste(tutarlar):
    """[44000, 48000] -> '44.000,00 TL, 48.000,00 TL'."""
    return ", ".join(kurallar.tl(t) for t in tutarlar)


def _tutarsiz_kelime(metin):
    """Mesajdaki tutarlar çıkarılınca kalan kelime sayısı (liste mesajı uzun olabilir: "mesajın çoğu tutar")."""
    bulunan, k = kurallar.tutarlari_bul(metin)
    for b, s, _ in reversed(bulunan):                               # sondan başa: konumlar kaymasın
        k = k[:b] + " " + k[s:]                                     # tutarı sil
    return len(k.split())


def _sinir_turu_tam(metin):
    """sinir.sinir_turu + mal/danışmanlıkta "formul_yok" (sınır değer konusu soruluyorsa hesap yok)."""
    t = sinir.sinir_turu(metin)
    if is_turu_bul(metin) in ("mal", "danismanlik"):
        k = kurallar.sade(metin)
        konu = sinir.SD_KONU.search(k) and not sinir.SD_KAPSAM_DISI.search(k) and not sinir.TEMINAT.search(k)
        return "formul_yok" if (t or konu) else None
    return t


EVET_HAYIR = re.compile(r"^\W*(?:(evet)|hayir|yok|degil\w*|(?:personel\w*\s+)?dayali\s+degil\w*|(?:personel\w*\s+)?(dayali\w*))"
                        r"\W*$")                                    # çıplak evet / hayır: "personele dayalı mı?" sorusunun cevabı
                                                                    # (grup 1 ya da 2 doluysa "evet")


def _personel_cevabi_mi(kullanilan):
    """Zincirde "personele dayalı mı?" sorusuna verilmiş çıplak evet/hayır cevabı: True / False / None. Cevap ancak o
    soru SORULMUŞ olabilirse sayılır: önceki mesajlardan iş türü hizmet ve personel durumu bilinmiyor olmalı (kod soruları
    sırayla sorar: tür -> personel). Başka bir soruya verilmiş "evet" yanlışlıkla personel cevabı sayılmaz."""
    for i in range(1, len(kullanilan)):                             # eskiden yeniye: i. mesaj bir cevap mı?
        m = EVET_HAYIR.match(kurallar.sade(kullanilan[i]))
        if not m:
            continue
        onceki = kullanilan[:i]                                     # cevaptan önceki zincir
        once_k = " ".join(kurallar.sade(x) for x in onceki)
        if _sinir_is_turu(onceki)[0] == "hizmet" and sinir.personel_mi(once_k) is None:
            return bool(m.group(1) or m.group(2))                   # evet / "dayalı" -> True; hayır / değil / yok -> False
    return None


def _sinir_takip_benzeri(metin):
    """Sınır değer sorusuna verilen bilgi cevabı mı ("ym 100 bin teklifler 44 bin 48 bin…", "personele dayalı değil",
    "N 1,00", "diğer hizmetler")? Kendi sorusu ya da başka konusu olan mesaj YENİ sorudur. Tutarlar dışında en çok
    12 kelime (uzun teklif listesi de takip olabilir: "mesajın çoğu tutar")."""
    k = kurallar.sade(metin)
    if _tutarsiz_kelime(metin) > TAKIP_EN_COK or ESIK_SORU.search(k) or teminat_turleri(metin) \
            or sureler.sure_turu(metin) or esik.esik_turu(metin) or esik.kapsam_disi(metin) \
            or sinir.SD_KAPSAM_DISI.search(k) or _sinir_turu_tam(metin):
        return False
    return bool(kurallar.tutarlari_bul(metin)[0] or is_turu_bul(metin) or "personel" in k or EVET_HAYIR.match(k)
                or sinir.r_grubu(k)
                or sinir.n_degerleri(k) or sinir.N_100.search(k) or sinir.N_120.search(k) or TUR_IPUCU_SADE.search(k)
                or sureler.tarihleri_bul(metin))


SD_ACIK_HESAP = re.compile(r"sinir deger\w*\s+(?:ne\b(?! demek| anlama)|nedir|kac|hesapla(?!n)|bul|olur|cikar)|"
                           r"hesapla(?!n)")                         # açık sınır değer hesabı isteği
SD_KONUM_SORU = re.compile(r"(?:alt|ust|uzer)\w*\s+(?:mi|mu)\w*|asiri dusuk\s+(?:mu|mi|sayil|olur|kal)\w*")   # "altında mıyım"


def _sinir_sahiplenir(metinler):
    """"hesap" türündeki şimdiki mesajı sınır değer yolu alır mı? Teminat takip cevabı ("sınır değerin altındayız") ve
    soru olmayan tutarsız ifade almaz; aynı mesajda teminat da soruluyorsa ancak teklif listesi ya da açık sınır değer
    hesabı isteği varsa alır (spec §5.1: teminat yolu bugünkü gibi çalışır)."""
    k = kurallar.sade(metinler[0])
    tutar_var = bool(kurallar.tutarlari_bul(metinler[0])[0])
    if SD_ACIK_HESAP.search(k) or (tutar_var and sinir.LISTE_ET.search(k)):   # açık hesap isteği ya da teklif listesi
        return True
    if teminat_takip_mi(metinler) or sinir.TEMINAT.search(k):       # teminat sorusu / takip cevabı: teminat yolu
        return False
    return bool(tutar_var or SD_KONUM_SORU.search(k)               # "sınır değerin altındayız" / "nasıl değerlendirilir": hayır
                or SD_YUZDE.search(k))                              # "%80'i değil mi": yanlış öncül düzeltilir


SD_TAKIP_TUR = 6                                                    # kodun soru dizisi (tür, personel, kâr, YM, R grubu, ilan)


def sinir_sorusu(metinler, bugun):
    """(tür, kullanılan metinler eskiden yeniye). tür: "hesap" / "tanim_r" / "formul_yok" ya da None. En çok 3 kısa
    takip cevabı önceki sınır değer sorusuyla birleşir; zincir dışındaki eski mesajlar kullanılmaz."""
    if sureler.gecmis_yil_mi(metinler[0], bugun):
        return None, []                                             # "2023'te sınır değer": o yılın metni yüklü değil
    tur = _sinir_turu_tam(metinler[0])
    if tur == "hesap" and not _sinir_sahiplenir(metinler):
        return None, []                                             # teminat sorusunun parçası / soru değil: eski yollar
    if tur:
        return tur, [metinler[0]]
    for j in range(1, min(len(metinler), SD_TAKIP_TUR + 1)):
        if not _sinir_takip_benzeri(metinler[j - 1]):
            return None, []
        onceki = _sinir_turu_tam(metinler[j])
        if onceki == "hesap" and not _sinir_sahiplenir(metinler[j:]):
            return None, []                                         # önceki mesaj da sınır değer sorusu değildi
        if onceki in ("hesap", "formul_yok"):
            return onceki, list(reversed(metinler[:j + 1]))
        if onceki:                                                  # R tablosu sorusunun takibi yok
            return None, []
    return None, []


def _sinir_is_turu(kullanilan):
    """İş türü SADECE zincirdeki kullanıcı mesajlarından (en yeni önce): (tür, varsayım notu)."""
    for m in reversed(kullanilan):
        k = re.sub(r"hizmet binas\w*", "bina", kurallar.sade(m))    # "hizmet binası" yapım işidir, hizmet türü değil
        t = is_turu_bul(k)
        if t:
            return t, None
        if any(kalip.search(k) for kalip in TUR_KALIP_SADE.values()):   # iki tür birden yazılmış: sorulur
            return None, None
        if SD_HIZMET.search(k) or sinir.personel_mi(k) is not None:
            return "hizmet", None                                   # "bakım onarım hizmeti", "personele dayalı değil"
        ipucu = TUR_IPUCU_SADE.search(k)
        if ipucu:
            return "hizmet", f"'{ipucu.group(0)}' işi hizmet alımı olarak değerlendirildi."
    return None, None


def _kural_kaynaklari(idler, db):
    """Kural satırlarının birebir alıntıları; biri kapalı / bulunamazsa None (rakam verilmez)."""
    etkin = kurallar.etkin_kurallar(db)
    if not all(etkin.get(kid) for kid in idler):                    # dayanak metni değişmiş
        return None
    kaynaklar = []
    for kid in idler:
        a = _kural_alintisi(kid, db)
        if not a:
            return None
        if a not in kaynaklar:                                      # aynı satır bir kez
            kaynaklar.append(a)
    return kaynaklar


def _r_alintisi(gruplar, db):
    """R kararının ek tablosundaki grup satırları, BİREBİR (ardışıksa tek alıntı). Bulunamazsa None."""
    k = kurallar.KURAL["sd_r"]
    for ad, madde, fikra, metin, yururluk_bas, tur, guncel in kurallar.madde_parcalari(k, db):
        satirlar = [s.strip() for s in metin.split("\n") if any(s.strip().startswith(g + " |") for g in gruplar)]
        if len(satirlar) == len(gruplar):                           # her grubun satırı bu parçada
            p = {"ad": ad, "madde": madde, "fikra": fikra, "bolum": "", "guncel": guncel, "tur": tur,
                 "yururluk_bas": yururluk_bas}
            alinti = "\n".join(satirlar)
            if alinti not in metin:                                 # ardışık değilse satır satır
                return [{"etiket": etiket(p), "alinti": s} for s in satirlar]
            return [{"etiket": etiket(p), "alinti": alinti}]
    return None


def _sinir_sonuc(ad, cevap, kaynaklar, soru=None, varsayimlar=(), dikkat=None, hesap=True):
    """Ortak cevap biçimi: [Dikkat] + gövde + Varsayımlar + soru + kapsam (sadece hesap yapıldıysa) + son not."""
    parcalar_ = ([dikkat] if dikkat else []) + [cevap]
    if varsayimlar:
        parcalar_.append("Varsayımlar: " + " ".join(varsayimlar))
    if soru:
        parcalar_.append(soru)
    parcalar_ += ([SINIR_KAPSAM] if hesap else []) + [SON_NOT]    # hesap notu yalnız hesap yapılan cevapta
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": ad, "kaynaklar": kaynaklar, "soru_sor": soru,
            "kural": True}


def _sinir_soru(soru, dikkat=None, varsayimlar=()):
    """Hesap yok, sadece soru (rakam verilmez)."""
    parcalar_ = ([dikkat] if dikkat else []) + [soru]
    if varsayimlar:
        parcalar_.append("Varsayımlar: " + " ".join(varsayimlar))
    parcalar_.append(SON_NOT)
    return {"bulundu": True, "cevap": "\n\n".join(parcalar_), "sonuc": None, "kaynaklar": [], "soru_sor": soru,
            "kural": True}


def _sinir_ne_olur(is_turu, ym, kar_haric, k, bugun, ilan, db):
    """Spec §5.3 madde 4: sınır değerin altındaki teklife ne olur (YM ile eşik değerin yarısı) + 59(5)/60(5) liste notu.
    Döner (metin, kural id'leri, eşik alıntı anahtarları, soru)."""
    ek = "hizmet" if is_turu == "hizmet" else "yapim"
    liste = ("Ayrıca Kurum'un yayımladığı “aşırı düşük teklif açıklama istenilmeksizin reddedilecek tekliflere ilişkin "
             "alımlar listesi”nde yer alan işlerde (b) seçeneği (açıklama istenmeksizin ret) zorunludur; işinizin Kurum'un "
             "açıklama istenmeksizin reddedilecek alımlar listesinde olup olmadığını ilan/dokümandan kontrol edin.")
    idler = [f"sd_sonuc_{ek}", "sd_liste" if ek == "hizmet" else "sd_liste_yapim"]
    zorunlu = ("sınır değerin altında kalan tekliflerden açıklama istenmesi zorunludur ((a) seçeneği; açıklama "
               "istenmeden reddedilemez).")
    secenek = ("idare ilanda iki seçenekten birini yazar: (a) sınır değerin altındaki tekliflerden açıklama istenir ya da "
               "(b) açıklama istenmeksizin reddedilir. Hangisinin uygulanacağını ilandan / idari şartnameden kontrol edin.")
    genel = ("Sınır değerin altında kalan teklif için: yaklaşık maliyet eşik değerin yarısına eşit veya üstündeyse açıklama "
             "istenmesi zorunludur; yarısının altındaysa idare ilanda (a) açıklama istenmesi ya da (b) açıklama "
             "istenmeksizin ret seçeneğinden birini yazar (ilandan / idari şartnameden kontrol edin).")
    iki = idler + [f"sd_esik_yari_{ek}", f"sd_esik_alti_{ek}"]      # genel kuralın iki fıkrası
    d = esik.degerler(db, bugun)
    if "_hata" in d or (ilan and not d["_bas"] <= ilan <= d["_son"]):   # eşik tutarı yok / ilan başka dönemde
        return genel + " " + liste, iki, [], None
    if ek == "yapim":
        adaylar = [("esik_yapim", "yapım işleri")]
    else:
        idare = esik.idare_turu(k)                                  # 8/a mı 8/b mi: mesajdaki idare türü
        adaylar = [("esik_genel", "genel/katma bütçeli idarelerin hizmet alımları")] if idare == "genel" else \
            [("esik_diger", "diğer idarelerin hizmet alımları")] if idare == "diger" else \
            [("esik_genel", "genel/katma bütçeli idareler"), ("esik_diger", "diğer idareler (belediye, KİT vb.)")]
    yarilar = [(a, ad, Decimal(d[a]) / 2) for a, ad in adaylar]     # eşik değerin yarısı (kesin)
    anahtarlar = [a for a, _, _ in yarilar]
    olcu = ym
    if olcu is None and kar_haric is not None and all(kar_haric >= y for _, _, y in yarilar):
        olcu = kar_haric                                            # kâr hariç bile yarının üstünde: kâr dahil de üstünde
    yazi_yari = "; ".join(f"{ad} için eşik değer {kurallar.tl(d[a])}, yarısı {kurallar.tl(y)}" for a, ad, y in yarilar)
    if olcu is None:                                                # kâr dahil YM bilinmiyor: genel kural
        return genel + f" ({yazi_yari}.) " + liste, iki, anahtarlar, None
    ustte = [olcu >= y for _, _, y in yarilar]                      # "yarısına eşit veya üzerinde"
    if all(ustte):
        metin = f"Yaklaşık maliyet ({kurallar.tl(olcu)}) eşik değerin yarısına eşit veya üstünde ({yazi_yari}): " + zorunlu
        return metin + " " + liste, idler + [f"sd_esik_yari_{ek}"], anahtarlar, None
    if not any(ustte):
        metin = f"Yaklaşık maliyet ({kurallar.tl(olcu)}) eşik değerin yarısının altında ({yazi_yari}): " + secenek
        return metin + " " + liste, idler + [f"sd_esik_alti_{ek}"], anahtarlar, None
    soru = ("İdareniz genel/katma bütçeli bir idare mi (bakanlık vb.), yoksa belediye/KİT gibi diğer bir idare mi? Sınır "
            "değerin altındaki teklife ne olacağı buna göre değişiyor.")
    metin = (f"Yaklaşık maliyet ({kurallar.tl(olcu)}) idare türüne göre eşik değerin yarısının üstünde ya da altında "
             f"kalıyor ({yazi_yari}). Yarısına eşit veya üstündeyse " + zorunlu + " Altındaysa " + secenek)
    return metin + " " + liste, iki, anahtarlar, soru


def _esik_kaynaklari(anahtarlar, bugun, db):
    """Kullanılan eşik tutarlarının tebliğ satırları (birebir); okunamazsa boş."""
    if not anahtarlar:
        return []
    d = esik.degerler(db, bugun)
    if "_hata" in d:
        return []
    return [a for a in (_esik_alintisi(d["_yazi"][x], db) for x in anahtarlar) if a]


def _formul_yok(is_turu, db):
    """Mal / danışmanlık: sınır değer formülü yok, rakam yok."""
    if is_turu == "mal":
        kaynaklar = _kural_kaynaklari(["sd_mal_yok"], db)
        if kaynaklar is None:
            return {"kural_notu": KURAL_NOTU}
        metin = ("Mal alımında Kurum'un belirlediği bir sınır değer formülü yok: ihale komisyonu teklifleri değerlendirdikten "
                 "sonra diğer tekliflere veya yaklaşık maliyete göre aşırı düşük olanları kendisi tespit eder ve bu teklifleri "
                 "reddetmeden önce teklif sahibinden yazılı açıklama ister (Mal Alımı İhaleleri Uygulama Yönetmeliği Madde "
                 "58). Bu yüzden mal alımında sınır değer hesaplanamaz.")
        return _sinir_sonuc(None, metin, kaynaklar, hesap=False)
    kaynaklar = _kural_kaynaklari(["sd_yapim_formul", "sd_hizmet_formul"], db)   # formüllerin yeri: 45.1 ve 79.1
    if kaynaklar is None:
        return {"kural_notu": KURAL_NOTU}
    metin = ("Bu sistemde yüklü mevzuat metinlerinde danışmanlık hizmet alımları için bir sınır değer formülü bulunmuyor; "
             "Kamu İhale Genel Tebliği'ndeki sınır değer formülleri yapım işleri (45.1) ve hizmet alımları (79.1) içindir "
             "(aşağıdaki alıntılar). Bu yüzden danışmanlık için sınır değer hesaplamıyorum; kesin bilgi için idareye / "
             "Kamu İhale Kurumu'na danışın.")
    return _sinir_sonuc(None, metin, kaynaklar, hesap=False)


def _r_tablosu(kullanilan, bugun, db):
    """"R katsayısı kaç": karardaki tablo, karar adı ve dönemiyle (kod yazar)."""
    ilan = next((t["ilan"] for t in (sureler.tarihleri_bul(m, bugun) for m in reversed(kullanilan)) if "ilan" in t), None)
    r = sinir.r_degerleri(db, ilan or bugun)
    if "_hata" in r:
        return _sinir_sonuc(None, f"R katsayısı verilemiyor: {r['_hata']}. Güncel kararı Kamu İhale Kurumu'ndan "
                                  "doğrulayın.", [], hesap=False)
    kaynaklar = _kural_kaynaklari(["sd_r"], db)
    satir = _r_alintisi(sinir.GRUPLAR, db)
    if kaynaklar is None or not satir:
        return {"kural_notu": KURAL_NOTU}
    tablo = "\n".join(f"- {g}: {_ondalik(r[g])}" for g in sinir.GRUPLAR)
    metin = (f"Personel çalıştırılmasına dayalı olmayan hizmet alımlarında sınır değer tespit katsayısı (R), KİK Kurul "
             f"Kararı {r['_karar'] or ''} ile ilanı {r['_bas']:%d.%m.%Y}–{r['_son']:%d.%m.%Y} arasında yapılan ihaleler "
             f"için:\n{tablo}\n\nPersonel çalıştırılmasına dayalı hizmette R kullanılmaz (sınır değer kâr hariç yaklaşık "
             "maliyettir); yapım işlerinde R yerine N katsayısı kullanılır. R her yıl 1 Şubat'tan geçerli yeni kararla "
             "belirlenir.")
    return _sinir_sonuc(None, metin, kaynaklar + satir, hesap=False)


def _yapim_satiri(s, n):
    """Yapım hesap adımları (45.2 örneği gibi)."""
    adim = []
    if s["aralik_disi"]:
        adim.append(f"Yaklaşık maliyetin %40–%120 aralığı dışında kaldığı için hesaba alınmayan teklifler: "
                    f"{_tl_liste(s['aralik_disi'])}.")
    if s["durum"] == "aralik_bos":
        adim.append("Aralıkta geçerli teklif yok: sınır değer yaklaşık maliyetin %40'ıdır (45.1.1.4).")
        return " ".join(adim)
    if s["tek"]:
        adim.append(f"Aralıkta tek geçerli teklif var: Tort2 bu teklife eşittir ({kurallar.tl(s['tort2'])}; 45.1.1.4).")
    else:
        adim.append(f"Tort1 (ortalama) = {kurallar.tl(s['tort1'])}; standart sapma σ = {kurallar.tl(s['sigma'])}.")
        if s["sapma_disi"]:
            adim.append(f"Tort1 ± σ aralığı dışında kalanlar: {_tl_liste(s['sapma_disi'])}.")
        adim.append(f"Tort2 (aralıktakilerin ortalaması) = {kurallar.tl(s['tort2'])}.")
    adim.append(f"C = Tort2 / YM = {_ondalik(s['c'])}; K = {_ondalik(s['k'])}; N = {_ondalik(n)}; "
                "SD = (K × Tort2) / (C × N).")
    if s["durum"] == "taban":
        adim.append("Hesaplanan değer yaklaşık maliyetin %40'ının altında kaldığı için sınır değer yaklaşık maliyetin "
                    "%40'ıdır (45.1.1.4).")
    return " ".join(adim)


def _hizmet_satiri(s, r):
    """Hizmet (personele dayalı olmayan) hesap adımları."""
    adim = []
    if s["sayilan"]:
        adim.append(f"Hesaba alınan teklifler (yaklaşık maliyetin %60'ı ile yaklaşık maliyet arası): {_tl_liste(s['sayilan'])}.")
    else:
        adim.append("Yaklaşık maliyetin %60'ı ile yaklaşık maliyet arasında teklif yok: formülde yalnız yaklaşık maliyet "
                    "kalır (SD = YM × R).")
    if s["disarida"]:
        adim.append(f"Hesaba alınmayanlar: {_tl_liste(s['disarida'])}.")
    adim.append(f"(YM + teklifler) / (teklif sayısı + 1) = {kurallar.tl(s['ortalama'].quantize(sinir.KURUS))}; "
                f"R = {_ondalik(r)}; SD = ortalama × R.")
    return " ".join(adim)


def _teklifsiz_konum(is_turu, ym, katsayilar, benim):
    """Teklifler yokken kullanıcının teklifi kesin aralığın dışında mı (o zaman sonuç kesin)?"""
    kurus = sinir.KURUS
    altlar, ustler = [], []
    for x in katsayilar:
        if is_turu == "hizmet":
            altlar.append(ym * sinir.HIZMET_ALT * x)                # SD bundan BÜYÜK (kesin)
            ustler.append(ym * x)                                   # SD en çok bu
        else:
            altlar.append(ym * sinir.ALT_ORAN)                      # SD en az bu (45.1.1.4)
            ustler.append(ym * sinir.YAPIM_UST_K / x + kurus)       # yuvarlama payı (özellik testiyle doğrulanmış)
    if all(benim < a - kurus for a in altlar):
        return (f"Teklifiniz ({kurallar.tl(benim)}) bu aralığın altında: rakip teklifler ne olursa olsun sınır değerin "
                "ALTINDA kalır.")
    if all(benim > u + kurus for u in ustler):
        return (f"Teklifiniz ({kurallar.tl(benim)}) bu aralığın üstünde: rakip teklifler ne olursa olsun sınır değerin "
                "ÜSTÜNDE kalır.")
    return (f"Teklifiniz ({kurallar.tl(benim)}) bu aralığın içinde: sınır değerin altında mı üstünde mi olduğu rakip "
            "tekliflere bağlı.")


def _dikkat_yuzde(k, is_turu):
    """Yanlış öncül: "sınır değer YM'nin %80'i değil mi" -> Dikkat cümlesi ya da None."""
    y = SD_YUZDE.search(k)
    if not y:
        return None
    if SD_YUZDE_TEKLIF.search(k, max(0, y.start() - 35), y.end() + 25):   # "teklifimiz YM'nin %35'i", "%20 indirimle": teklif
        return None
    yuzde = y.group(1) or y.group(2)
    if is_turu == "yapim" and yuzde == "40":                        # doğru ama eksik: %40 sadece taban
        return ("Dikkat: yapım işlerinde %40 sınır değerin olabileceği EN DÜŞÜK değerdir (45.1.1.4); sınır değer "
                "tekliflere göre formülle hesaplanır.")
    return (f"Dikkat: sınır değer yaklaşık maliyetin sabit bir yüzdesi (%{yuzde}) değildir; yapımda tekliflerden standart "
            "sapmalı formülle, personele dayalı olmayan hizmette (YM + teklifler) ortalaması × R ile, personele dayalı "
            "hizmette kâr hariç yaklaşık maliyet olarak belirlenir.")


def sinir_cevabi(is_turu, metinler, bugun, db):
    """Sınır değer sorusunda cevabı kod yazar. Konu dışı -> None; kural devre dışı -> {"kural_notu"}.
    is_turu parametresi kullanılmaz: iş türü sadece sınır değer zincirindeki kullanıcı mesajlarından okunur.
    Beklenmeyen hata mevzuat_cevapla'yı çökertmez: rakam verilmez, kural notu döner."""
    try:
        return _sinir_cevabi(metinler, bugun, db)
    except Exception as e:                                          # noqa: BLE001  # hiçbir hata sessiz rakama dönüşmez
        print(f"[kural] sınır değer yolu hatası: {e!r}")            # terminale kayıt
        return {"kural_notu": KURAL_NOTU}


def _sinir_cevabi(metinler, bugun, db):
    """sinir_cevabi'nin gövdesi."""
    tur, kullanilan = sinir_sorusu(metinler, bugun)
    if not tur:
        return None
    if tur == "tanim_r":
        return _r_tablosu(kullanilan, bugun, db)
    is_turu, tur_notu = _sinir_is_turu(kullanilan)
    k = " ".join(kurallar.sade(m) for m in kullanilan)              # zincirin sade metni (eskiden yeniye)
    if tur == "formul_yok" or is_turu in ("mal", "danismanlik"):
        return _formul_yok(is_turu if is_turu in ("mal", "danismanlik") else "mal", db)
    varsayimlar = [tur_notu] if tur_notu else []
    dikkat = _dikkat_yuzde(k, is_turu)
    if is_turu is None:
        return _sinir_soru(SD_TUR_SORUSU, dikkat)
    personel = sinir.personel_mi(k) if is_turu == "hizmet" else None
    if is_turu == "hizmet" and personel is None:                    # çıplak "evet / hayır" personel sorusunun cevabı mı?
        personel = _personel_cevabi_mi(kullanilan)
    if is_turu == "hizmet" and personel is None:
        return _sinir_soru(SD_PERSONEL_SORUSU, dikkat, varsayimlar)
    g = sinir.girdiler(list(reversed(kullanilan)), bugun)           # tutarlar SADECE zincirdeki kullanıcı mesajlarından
    if g["_soru"]:                                                  # okuma belirsiz: hiçbir değer kullanılmaz
        return _sinir_soru(g["_soru"], dikkat, varsayimlar)
    ilan = g["ilan"]
    if g["teklifler"]:
        varsayimlar.append("Verilen tekliflerin hepsi geçerli (ilk oturumda teklif mektubu ve geçici teminatı usulüne "
                           "uygun) kabul edildi.")
    if g["gecersiz"]:
        varsayimlar.append(f"Elendiği / geçersiz olduğu yazıldığı için hesaba katılmayan teklifler: {_tl_liste(g['gecersiz'])}.")
    if g["benim_eklendi"]:
        varsayimlar.append(f"Teklifiniz ({kurallar.tl(g['benim'])}) listede yoktu; teklifiniz listeye eklendi (geçerli sayıldı).")
    if is_turu == "hizmet" and personel:                            # personele dayalı: SD = kâr hariç YM
        return _personel_cevabi(g, k, bugun, ilan, db, varsayimlar, dikkat)
    if g["ym"] is None:
        return _sinir_soru(SD_YM_SORUSU, dikkat, varsayimlar)
    ym = g["ym"]
    if is_turu == "hizmet":                                         # katsayı: hizmette R (karardan, ilan dönemi)
        gruplar = sinir.r_grubu(k)
        rd = sinir.r_degerleri(db, ilan or bugun)
        ipucu = g.get("ilan_ipucu") or {}                           # yılsız ay, "geçen yıl", başka yıl: dönem belirsiz
        donem_yil = rd["_bas"].year if "_bas" in rd else bugun.year
        ay_disi = "_bas" in rd and any(not (rd["_bas"].replace(day=1) <= date(y, a, 1) <= rd["_son"])
                                        for y, a in ipucu.get("ay_yil", set()))   # "Ocak 2026": dönem başlamadan
        if ipucu.get("ay") or ipucu.get("gecmis") or ay_disi or (ipucu.get("yillar", set()) - {donem_yil}):
            return _sinir_soru("İhalenin ilan tarihini gün.ay.yıl olarak yazar mısınız? R katsayısı ilan tarihine göre "
                               "belirlenir (yüklü karar 1 Şubat'tan itibaren yapılan ilanlar için); mesajınızdan ilanın "
                               "hangi döneme girdiği kesin anlaşılmıyor.", dikkat, varsayimlar)
        if "_hata" in rd:
            if ilan and "önceki" in rd["_hata"]:
                yazi = (f"İlan tarihi ({ilan:%d.%m.%Y}) için geçerli olan R katsayısı yüklü değil (o dönemin R katsayısı "
                        "kararı yüklenmedi); bu yüzden sınır değeri hesaplayamıyorum.")
            elif "yeni dönem" in rd["_hata"]:
                yazi = ("R katsayısı her yıl 1 Şubat'ta yeni kararla ilan edilir; bu dönem için yeni R katsayısı henüz yüklü "
                        "değil. Bu yüzden sınır değeri hesaplayamıyorum.")
            else:
                yazi = f"R katsayısı okunamadı ({rd['_hata']}); bu yüzden sınır değeri hesaplayamıyorum."
            return _sinir_sonuc(None, yazi, [], None, varsayimlar, dikkat, hesap=False)
        if not gruplar:
            secenek = ", ".join(f"{g_} ({_ondalik(rd[g_])})" for g_ in sinir.GRUPLAR)
            return _sinir_soru(f"İşiniz R katsayısı tablosunda hangi gruba giriyor? {secenek}. R grubuna göre sınır değer "
                               "değişir.", dikkat, varsayimlar)
        rler = {rd[g_] for g_ in gruplar}
        if len(rler) > 1:                                           # R grubu sonucu değiştiriyor: sor
            return _sinir_soru(f"İşiniz hangi gruba giriyor: {', '.join(gruplar)}? Bu grupların R katsayısı farklı "
                               f"({', '.join(_ondalik(rd[g_]) for g_ in gruplar)}), sınır değer buna göre değişir.",
                               dikkat, varsayimlar)
        r = rler.pop()
        varsayimlar.append(f"R = {_ondalik(r)} ({' / '.join(gruplar)}; mesajınızdaki iş tanımından, KİK Kurul Kararı "
                           f"{rd['_karar'] or ''}).")
        if not ilan:
            varsayimlar.append(f"İlan tarihi yazılmadığı için ilanın {rd['_bas']:%d.%m.%Y} ve sonrasında yapıldığı "
                               "varsayıldı (R katsayısı kararı bu ilanlar için).")
        yazilan = {Decimal(x.replace(",", ".")) for x in SD_R_YAZILAN.findall(k)} - {r}
        if yazilan:                                                 # yanlış öncül: eski / başka R
            dikkat = ((dikkat + "\n\n") if dikkat else "") + (
                f"Dikkat: yazdığınız R ({', '.join(_ondalik(x) for x in sorted(yazilan))}) bu dönemin yüklü kararındaki "
                f"değer değil; {' / '.join(gruplar)} için R = {_ondalik(r)} kullanıldı.")
        varsayimlar.append("Tebliğde ara yuvarlama yazmadığı için sınır değer kuruşa yuvarlanarak gösterildi.")
        katsayilar, idler = [r], ["sd_hizmet_formul", "sd_r"]
    else:                                                           # yapım: N
        gruplar = None
        if ilan and ilan < YAPIM_FORMUL_BAS:
            return _sinir_sonuc(None, f"İlan tarihi ({ilan:%d.%m.%Y}) yüklü formül metninden önceki döneme giriyor; o "
                                "dönemin sınır değer formülü yüklü değil, hesaplayamıyorum.", [], None, varsayimlar, dikkat,
                                hesap=False)
        n_acik = sinir.n_bul(k)
        if n_acik is not None:
            katsayilar = [n_acik]
            varsayimlar.append(f"N {_ondalik(n_acik)} (sizin yazdığınız).")
        elif sinir.n_degerleri(k) or re.search(r"\bn\b\s*(?:katsayi\w*)?\s*[:=]?\s*\d", k):   # yazılmış ama belirsiz
            katsayilar = [sinir.N_100_D, sinir.N_120_D]
        else:
            katsayilar = sinir.n_tahmin(k)
            if len(katsayilar) == 1:
                neden = "bina/tesisat/elektrik grubu" if katsayilar[0] == sinir.N_100_D else "yol/köprü/altyapı gibi"
                varsayimlar.append(f"N {_ondalik(katsayilar[0])} varsayıldı (işin tanımından: {neden} işi); uygulanacak N "
                                   "ilanda / idari şartnamede yazar, kontrol edin.")
        varsayimlar.append("Hesap tebliğin 45.2 örneğindeki gibi ara yuvarlamalarla yapıldı (ortalama ve sapma 2, C ve K 3 "
                           "ondalık); kesin hesapla ayrışan sonuç 'sınırda' diye belirtilir.")
        idler = ["sd_yapim_aralik", "sd_yapim_ort", "sd_yapim_k", "sd_yapim_formul", "sd_yapim_n", "sd_yapim_tek"]
    ne, ek_idler, anahtarlar, ne_soru = _sinir_ne_olur(is_turu, ym, None, k, bugun, ilan, db)
    kaynaklar = _kural_kaynaklari(idler + ek_idler, db)
    if kaynaklar is None:
        return {"kural_notu": KURAL_NOTU}
    if gruplar:
        r_satir = _r_alintisi(gruplar, db)
        if not r_satir:
            return {"kural_notu": KURAL_NOTU}
        kaynaklar += r_satir
    kaynaklar += _esik_kaynaklari(anahtarlar, bugun, db)
    if len(katsayilar) > 1:
        ne_soru = ((ne_soru + " ") if ne_soru else "") + "İlanda / idari şartnamede N katsayısı 1,00 mı, 1,20 mi?"
    if not g["teklifler"]:                                          # teklif öncesi: kesin aralık
        govde = _teklifsiz_govde(is_turu, ym, katsayilar, g["benim"])
        if govde is None:
            return _sinir_soru(SD_YM_SORUSU, dikkat, varsayimlar)
        return _sinir_sonuc(None, "\n\n".join(govde + [ne]), kaynaklar, ne_soru, varsayimlar, dikkat)
    return _teklifli_cevap(is_turu, ym, katsayilar, g, kaynaklar, ne, ne_soru, varsayimlar, dikkat)


def _personel_cevabi(g, k, bugun, ilan, db, varsayimlar, dikkat):
    """Personel çalıştırılmasına dayalı hizmet: SD = kâr hariç YM (79.1.1). Kâr hariç yazılmadıysa sorulur."""
    if g["kar_haric_ym"] is None:
        return _sinir_soru(SD_KAR_SORUSU, dikkat, varsayimlar)
    sd = g["kar_haric_ym"]
    s = {"sd": sd, "sd_tam": sd}                                    # yuvarlama yok: kullanıcının yazdığı tutar
    ne, ek_idler, anahtarlar, soru = _sinir_ne_olur("hizmet", g["ym"], sd, k, bugun, ilan, db)
    kaynaklar = _kural_kaynaklari(["sd_hizmet_personel"] + ek_idler, db)
    if kaynaklar is None:
        return {"kural_notu": KURAL_NOTU}
    govde = [f"**Sınır değer: {kurallar.tl(sd)}** (personel çalıştırılmasına dayalı hizmette sınır değer kâr hariç "
             "yaklaşık maliyettir; Genel Tebliğ 79.1.1)."]
    if g["benim"] is not None:
        govde.append(f"Teklifiniz ({kurallar.tl(g['benim'])}) {KONUM_YAZI[sinir.konum(g['benim'], s)]}.")
    alti = [t for t in g["teklifler"] if sinir.konum(t, s) == "alti"]
    if alti:
        govde.append(f"Sınır değerin altında kalan teklifler: {_tl_liste(alti)}.")
    govde.append(ne)
    return _sinir_sonuc("personel", "\n\n".join(govde), kaynaklar + _esik_kaynaklari(anahtarlar, bugun, db), soru,
                        varsayimlar, dikkat)


def _teklifsiz_govde(is_turu, ym, katsayilar, benim):
    """Teklif öncesi: formülden kesin aralık (tek SD yok). Hesap hatasında None."""
    ad_k = "R" if is_turu == "hizmet" else "N"
    satirlar = []
    for x in katsayilar:
        try:
            s = sinir.sinirlar_teklifsiz(is_turu, ym, r=x if is_turu == "hizmet" else None,
                                         n=x if is_turu == "yapim" else None)
        except ValueError:
            return None
        on = f"{ad_k} {_ondalik(x)} ise " if len(katsayilar) > 1 else ""
        if is_turu == "hizmet":
            satirlar.append(f"{on}sınır değer {kurallar.tl(s['alt'])}'den büyük olur ve {kurallar.tl(s['ust'])}'yi geçemez.")
        else:
            satirlar.append(f"{on}sınır değer {kurallar.tl(s['alt'])}'den (yaklaşık maliyetin %40'ı) az olamaz ve "
                            f"{kurallar.tl(s['ust'])}'yi geçemez.")
    govde = ["Teklifler bilinmeden tek bir sınır değer hesaplanamaz; formülden çıkan kesin aralık: " + " ".join(satirlar),
             "Bu aralık tebliğde yazmaz, formülden kodla çıkarılmıştır (hizmette hesaba giren teklifler yaklaşık maliyetin "
             "%60'ı ile yaklaşık maliyet arasında olduğundan; yapımda C en çok 1,20 olabildiğinden)."]
    if benim is not None:
        govde.append(_teklifsiz_konum(is_turu, ym, katsayilar, benim))
    govde.append("Rakiplerin tahmini tekliflerini yazarsanız sınır değeri hesaplarım (sonuç TAHMİNİ olur; gerçek teklifler "
                 "açıklanınca değişir).")
    return govde


def _teklifli_cevap(is_turu, ym, katsayilar, g, kaynaklar, ne, ne_soru, varsayimlar, dikkat):
    """Oturum sonrası (teklifler belli): SD, kullanıcının teklifinin yeri, hesap adımları, altında kalanlar."""
    supheli = [t for t in g["supheli"] if t in g["teklifler"]]
    kumeler = [g["teklifler"]] + ([[t for t in g["teklifler"] if t not in supheli]] if supheli else [])
    sonuclar = []                                                   # (katsayı, küme sırası, hesap)
    try:
        for x in katsayilar:
            for i, kume in enumerate(kumeler):
                s = sinir.yapim_sd(ym, kume, x) if is_turu == "yapim" else sinir.hizmet_sd(ym, kume, x)
                sonuclar.append((x, i, s))
    except (ValueError, ArithmeticError) as e:                      # beklenmeyen hesap hatası: rakam yok, çökme yok
        print(f"[kural] sınır değer hesap hatası: {e}")
        return _sinir_soru("Verdiğiniz tutarlarla sınır değeri güvenle hesaplayamadım. Yaklaşık maliyeti ve teklifleri "
                           "tek tek tutarıyla yeniden yazar mısınız?", dikkat, varsayimlar)
    benim = g["benim"]
    if supheli:                                                     # şüpheli teklif sonucu değiştiriyor mu?
        for x in katsayilar:
            ikisi = [s for x_, _, s in sonuclar if x_ == x]
            if ikisi[0]["sd"] != ikisi[1]["sd"] or (benim is not None and
                                                    sinir.konum(benim, ikisi[0]) != sinir.konum(benim, ikisi[1])):
                return _sinir_soru(f"Durumu belirsiz teklif(ler) ({_tl_liste(supheli)}) geçerli mi, elendi mi? Sonuç buna "
                                   "göre değişiyor; netleştirirseniz hesaplarım.", dikkat, varsayimlar)
        varsayimlar.append(f"Durumu belirsiz teklif(ler) ({_tl_liste(supheli)}) dahil ve hariç hesaplandı; sonuç değişmiyor.")
    asil = [(x, s) for x, i, s in sonuclar if i == 0]               # bütün tekliflerle hesap
    govde = []
    if len(asil) == 1:
        s = asil[0][1]
        govde.append(f"**Sınır değer: {kurallar.tl(s['sd'])}**")
        if benim is not None:
            govde.append(f"Teklifiniz ({kurallar.tl(benim)}) {KONUM_YAZI[sinir.konum(benim, s)]}.")
    else:                                                           # N belirsiz: iki sonuç + soru
        govde.append("N katsayısı mesajdan kesin anlaşılmadığı için iki sonuç: " + "; ".join(
            f"N {_ondalik(x)} ise sınır değer {kurallar.tl(s['sd'])}" for x, s in asil) + ".")
        if benim is not None:
            konumlar = {sinir.konum(benim, s) for _, s in asil}
            govde.append(f"Teklifiniz ({kurallar.tl(benim)}) iki durumda da {KONUM_YAZI[konumlar.pop()]}." if len(konumlar) == 1
                         else f"Teklifinizin ({kurallar.tl(benim)}) sınır değere göre yeri N katsayısına göre değişiyor.")
    for x, s in asil:
        on = f"N {_ondalik(x)} için hesap: " if len(asil) > 1 else "Hesap: "
        govde.append(on + (_yapim_satiri(s, x) if is_turu == "yapim" else _hizmet_satiri(s, x)))
        alti = [t for t in g["teklifler"] if sinir.konum(t, s) == "alti"]
        yakin = [t for t in g["teklifler"] if sinir.konum(t, s) in ("sinirda", "esit")]
        ek = f" (N {_ondalik(x)})" if len(asil) > 1 else ""
        if alti:
            govde.append(f"Sınır değerin altında kalan teklifler{ek}: {_tl_liste(alti)}.")
        elif len(asil) > 1:                                         # iki N: boş sonuç da açıkça söylenir
            govde.append(f"N {_ondalik(x)} ile sınır değerin altında kalan teklif yok.")
        if yakin:
            govde.append(f"Sınır değere eşit ya da çok yakın teklifler{ek} (eşit olan altında sayılmaz; çok yakın olanda "
                         f"ihale komisyonunun hesabına bakın): {_tl_liste(yakin)}.")
    if is_turu == "hizmet" and asil[0][1]["durum"] == "sayilan_yok":
        varsayimlar.append("Hesaba alınacak teklif kalmadığı için formül yalnız yaklaşık maliyetle uygulandı (SD = YM × R).")
    govde.append(ne)
    return _sinir_sonuc(None, "\n\n".join(govde), kaynaklar, ne_soru, varsayimlar, dikkat)
