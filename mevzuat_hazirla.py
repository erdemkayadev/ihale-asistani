"""Mevzuatı dizinlemeye hazırlar (ücretsiz, model çağrısı yok): hangi sürüm güncel, yürürlük tarihi, iş türü, belge
türü, ana metin / ek ayrımı, madde/fıkra parçaları, atıflar. Girdi: mevzuat_indir.py çıktısı (katalog.json, metin/).
Seçim TAHMİNE bırakılmaz: dahil edilen başlıklar aşağıdaki açık listede (ZINCIR, TUM_GUNCEL, KANUNLAR)."""
import json                                                         # katalog
import re                                                           # tarih, atıf, madde kalıpları
from datetime import date                                           # yürürlük tarihleri
from pathlib import Path                                            # metin dosyaları

import rag                                                          # madde bulucu ve Türkçe küçük harf (şartnameyle ortak)

METIN = Path("belgeler/mevzuat/metin")
KAYNAK = "https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID="
EN_UZUN = 2500                                                      # bir parçanın en uzun gövdesi (karakter)
EN_KISA_DOSYA = 1000                                                # bundan kısa metin: boş form şablonu, atlanır

# Tek bir belgenin sürümleri olan başlıklar: her birinden bugün yürürlükteki EN SON tam metin alınır.
ZINCIR = [
    "Mal Alımı İhaleleri Uygulama Yönetmeliği", "Hizmet Alımı İhaleleri Uygulama Yönetmeliği",
    "Yapım İşleri İhaleleri Uygulama Yönetmeliği", "Danışmanlık Hizmet Alımı İhaleleri Uygulama Yönetmeliği",
    "Kamu İhale Genel Tebliği", "İhalelere Yönelik Başvurular Hakkında Yönetmelik",
    "İhalelere Yönelik Başvurular Hakkında Tebliğ", "Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik",
    "Hizmet Alımları Muayene ve Kabul Yönetmeliği", "Yapım İşleri Muayene ve Kabul Yönetmeliği",
    "Danışmanlık Hizmet Alımları Muayene ve Kabul Yönetmeliği",
    "Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ", "Yapım İşlerinde Benzer İş Grupları Tebliği",
    "Eşik Değerler ve Parasal Limitler Tebliği", "Çerçeve Anlaşma İhaleleri Uygulama Yönetmeliği",
    "Kamu Alımlarının Elektronik Ortamda Yapılmasına İlişkin Uygulama Yönetmeliği",
]
TUM_GUNCEL = ["Esaslar"]                                            # ayrı belgeler (mal/hizmet/yapım fiyat farkı): adında "Güncel" olanların hepsi
KANUNLAR = {"kanun_4734": "4734 sayılı Kamu İhale Kanunu", "kanun_4735": "4735 sayılı Kamu İhale Sözleşmeleri Kanunu"}

TARIH_AD = re.compile(r"Yürürlük Tarihi\s*:?\s*(\d{2})\.(\d{2})\.(\d{4})", re.IGNORECASE)   # "2.Yürürlük Tarihi: 09.05.2026"
TARIH_DOSYA = re.compile(r"yururluk_tarihi_(\d{2})-(\d{2})-(\d{4})", re.IGNORECASE)        # Genel Tebliğ dosya adı
TARIH_RG = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
EK_DOSYA = re.compile(r"(^\d+\s*[-–.])|(^|[\s_\-(])(ek|tip|standart|form|şartname|sartname|sözle|sozle)", re.IGNORECASE)
SIRA = r"(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)"                   # Türkçe sıra eki: 38 inci, 10 uncu, 7 nci
ATIF_KANUN = re.compile(rf"(\d{{4}})\s+sayılı\s+[^.;]{{0,60}}?Kanun\w*\s+(\d+)\s*'?\s*{SIRA}\b(?=[^.;]{{0,80}}?madde)",
                        re.IGNORECASE)
ATIF_AYNI = re.compile(rf"\bbu\s+(?:Yönetmeliğin|Tebliğin|Kanunun|Esasların)\s+(\d+)\s*'?\s*{SIRA}\b(?=[^.;]{{0,80}}?madde)",
                       re.IGNORECASE)
ALT_MADDE = re.compile(r"(?m)^[ \t]*(\d+\.\d+)\.[ \t]")             # Genel Tebliğ / tip şartname: "3.1. ..."
OZEL_BOSLUK = re.compile(r"[        　]")   # bölünmez / ince boşluklar
EN_KISA_MADDE = 40                                                  # başlık satırı dışında bundan kısa madde: içindekiler satırı
FIKRA = re.compile(r"(?m)(?:^|(?<=[–-] ))[ \t]*\((\d+)\)[ \t]")    # "(2) ..." satır başında ya da "MADDE 5 – (1)"


def _tarih(eslesme):
    """Düzenli ifade eşleşmesinden (gün, ay, yıl) tarih."""
    g, a, y = (int(x) for x in eslesme.groups())
    return date(y, a, g)


def yururluk(belge, dosya=""):
    """Metnin yürürlüğe girdiği gün: adda 'Yürürlük Tarihi', yoksa dosya adında, yoksa Resmî Gazete tarihi."""
    for kalip, metin in ((TARIH_AD, belge.get("ad") or ""), (TARIH_DOSYA, dosya or "")):
        bulunan = list(kalip.finditer(metin))
        if bulunan:
            return _tarih(bulunan[-1])                              # birden çoksa sonuncusu ("2.Yürürlük")
    m = TARIH_RG.search(belge.get("rg_tarih") or "")
    return _tarih(m) if m else None


def is_turu(belge):
    """mal / hizmet / yapim / danismanlik / ortak (başlık ve addan). Danışmanlık önce: 'Danışmanlık Hizmet Alımı'."""
    metin = rag._kucuk(f"{belge.get('baslik', '')} {belge.get('ad', '')}")
    for kelime, tur_ in (("danışmanlık", "danismanlik"), ("yapım", "yapim"), ("hizmet alım", "hizmet"),
                         ("mal alım", "mal")):
        if kelime in metin:
            return tur_
    return "ortak"


def tur(belge, dosya):
    """Belge türü: ek (tip şartname, tip sözleşme, genel şartname, form) / kanun / teblig / esas / yonetmelik / karar."""
    if EK_DOSYA.search(Path(dosya).stem):
        return "ek"
    if str(belge.get("id", "")).startswith("kanun_"):
        return "kanun"
    baslik = rag._kucuk(belge.get("baslik", ""))
    for kelime, t in (("tebliğ", "teblig"), ("esas", "esas"), ("yönetmeli", "yonetmelik")):
        if kelime in baslik:
            return t
    return "karar"


def _metin_dosyalari(belge_id):
    """Belgenin metin dosyaları: [(dosya yolu, başlıktaki DOSYA adı, gövde)] (mevzuat_indir başlığı ayrılır)."""
    sonuc = []
    for yol in sorted(METIN.glob(f"{belge_id}__*.txt")):
        ust, _, govde = yol.read_text(encoding="utf-8").partition("=" * 60 + "\n")
        dosya = next((s[7:].strip() for s in ust.splitlines() if s.startswith("DOSYA: ")), yol.name)
        sonuc.append((yol, dosya, govde))
    return sonuc


def _ana_dosya(belge):
    """Belgenin ana (ek olmayan) metin dosyasının adı; yoksa ''."""
    return next((d for _, d, g in _metin_dosyalari(belge["id"]) if not EK_DOSYA.search(Path(d).stem)), "")


def _degisiklik_ya_da_mulga(belge):
    """'… Değişiklik Yapılmasına Dair …' ve mülga belgeler tam metin değildir."""
    ad = rag._kucuk(f"{belge.get('ad', '')} {belge.get('baslik', '')}")
    return "değişiklik yap" in ad or "mülga" in ad


def _guncel_mi(belge):
    """KİK'in 'Güncel' / 'Değişiklikler İşlenmiş' işareti."""
    ad = rag._kucuk(belge.get("ad") or "")
    return "güncel" in ad or "değişiklikler işlenmiş" in ad


def guncel_belgeler(katalog, bugun=None):
    """Kapsam A: bugün yürürlükte olan güncel tam metinler (açık başlık listesine göre)."""
    bugun = bugun or date.today()
    secilen = [b for b in katalog if b["id"] in KANUNLAR]
    for baslik in ZINCIR:
        adaylar = []
        for b in katalog:
            if b["baslik"].strip() != baslik or _degisiklik_ya_da_mulga(b):
                continue
            t = yururluk(b, _ana_dosya(b))
            if t and t <= bugun:                                    # henüz yürürlüğe girmemiş sürüm alınmaz
                adaylar.append((t, _guncel_mi(b), int(b["id"]) if b["id"].isdigit() else 0, b))
        if adaylar:
            secilen.append(max(adaylar, key=lambda x: x[:3])[3])    # en son yürürlük; eşitse "Güncel" işaretli, sonra yeni kayıt
    secilen += [b for b in katalog if b["baslik"].strip() in TUM_GUNCEL and _guncel_mi(b)
                and (yururluk(b, _ana_dosya(b)) or bugun) <= bugun]
    return secilen


def _sade_ad(belge):
    """Ekranda görünecek belge adı: '(Güncel - …)' gibi ekler atılır; kanunlar tam adıyla."""
    if belge["id"] in KANUNLAR:
        return KANUNLAR[belge["id"]]
    ad = re.sub(r"\s*\((Güncel|Değişiklikler).*$", "", belge.get("ad") or "", flags=re.IGNORECASE).strip()
    if belge["baslik"].strip() == "Eşik Değerler ve Parasal Limitler Tebliği":
        return f"Eşik Değerler ve Parasal Limitler Tebliği ({ad})"     # "2026/1 Sayılı Tebliğ" tek başına anlamsız
    return ad or belge["baslik"]


EK_TURLERI = [("standart form", "Standart Formlar"), ("genel şartname", "Genel Şartname"),
              ("münferit", "Münferit Sözleşme"), ("çerçeve anlaşma", "Çerçeve Anlaşma"), ("sözle", "Tip Sözleşme"),
              ("ön yeterlik", "Tip Ön Yeterlik Şartnamesi"), ("yeterlik", "Tip Ön Yeterlik Şartnamesi"),
              ("idari", "Tip İdari Şartname"), ("açık", "Tip İdari Şartname"), ("pazarlık", "Tip İdari Şartname"),
              ("belli", "Tip İdari Şartname"), ("şartname", "Tip Şartname")]   # ilk eşleşen (sıra önemli)
EK_USULU = [("elektronik", "Elektronik İhale"), ("açık", "Açık İhale"), ("belli", "Belli İstekliler"),
            ("pazarlık", "Pazarlık")]


def ek_adi(stem):
    """Ek dosya adından okunur ad: '2- Yapım Açık' -> 'Tip İdari Şartname (Açık İhale)'; '7- Yapım Sözleşme' ->
    'Tip Sözleşme'. Tanınmazsa baştaki numara atılmış dosya adı."""
    k = rag._kucuk(stem).replace("sartname", "şartname").replace("sozles", "sözleş").replace("acik", "açık")
    k = k.replace("pazarlìk", "pazarlık").replace("anlasma", "anlaşma").replace("_", " ")
    tur_ = next((ad for kelime, ad in EK_TURLERI if kelime in k), None)
    if not tur_:
        return re.sub(r"^\s*(ek[\s-]*)?\d+\s*[-–.]\s*", "", stem, flags=re.IGNORECASE).strip()
    usul = next((ad for kelime, ad in EK_USULU if kelime in k), None) if tur_ == "Tip İdari Şartname" else None
    if usul == "Pazarlık":                                          # iki ayrı pazarlık şartnamesi: 21/b-c-f ve 21/a-d-e
        bent = re.search(r"\(?([a-f])\)?\s*\(?([a-f])\)?\s*\(?([a-f])?\)?(?=\W*(?:tip|idari|şartname|$))", k.split("pazarlık", 1)[1])
        usul += f", 21/{'-'.join(x for x in bent.groups() if x)}" if bent else ""
    return f"{tur_} ({usul})" if usul else tur_


def dokumanlar(belge):
    """Belgenin dizinlenecek metinleri: ana metin ve ekler (boş form ve mülga ekler atlanır).
    Döner: [{id, ust_id, dosya, ek, ad, tur, is_turu, yururluk, rg_tarih, rg_sayi, kaynak_url, metin}]."""
    sonuc = []
    for yol, dosya, govde in _metin_dosyalari(belge["id"]):
        if len(govde.strip()) < EN_KISA_DOSYA or "mülga" in rag._kucuk(dosya):
            continue
        ek = bool(EK_DOSYA.search(Path(dosya).stem))
        ad = metin_adi = _sade_ad(belge)
        if ek:
            metin_adi = f"{ad} - {re.sub(r'[_]+', ' ', Path(dosya).stem).strip()}"   # parça başlığı (dizinlenmiş metin: DEĞİŞMEZ)
            ad = f"{ad} eki: {ek_adi(Path(dosya).stem)}"            # ekranda: "… Yönetmeliği eki: Tip İdari Şartname (Açık İhale)"
        govde = OZEL_BOSLUK.sub(" ", govde)                         # "Madde\xa01\xa0-": bölünmez boşluk madde bulucuyu şaşırtıyor
        kes = govde.find("İŞLENEMEYEN HÜKÜMLER")                    # kanun metinlerinin sonundaki başka kanun maddeleri
        kok = belge["baslik"].strip() if belge["baslik"].strip() in ZINCIR else _sade_ad(belge)   # "Kanunlar"/"Esaslar" ortak başlık
        zincir = kok + (f" | {Path(dosya).stem}" if ek else "")    # aynı belgenin sürümlerini bağlar
        sonuc.append({"id": yol.stem, "ust_id": belge["id"], "zincir": zincir, "dosya": dosya, "ek": ek, "ad": ad,
                      "metin_adi": metin_adi,
                      "tur": tur(belge, dosya), "is_turu": is_turu(belge), "yururluk": yururluk(belge, dosya),
                      "rg_tarih": belge.get("rg_tarih"), "rg_sayi": belge.get("rg_sayi"),
                      "kaynak_url": belge.get("url") or KAYNAK + belge["id"],
                      "metin": govde[:kes] if kes != -1 else govde})
    return sonuc


R_ZINCIR = "Sınır Değer Tespit Katsayısı Kararı"                    # R katsayısı kararlarının sürüm zinciri anahtarı
R_KLASOR = Path("belgeler/mevzuat/r_katsayisi")                     # yıl klasörleri: <yıl>/karar.docx + bilgi.json


def yerel_belgeler(bugun=None):
    """KİK kataloğunda olmayan, elle konan belgeler (R katsayısı kararı): bugün geçerli olan EN YENİ yıl, tek belge.
    Döner: dokumanlar() ile aynı anahtarlı sözlüklerin listesi (geçerli karar yoksa boş)."""
    import mevzuat_indir                                            # metin çıkarıcı (geç içe aktarma)
    bugun = bugun or date.today()                                   # verilmediyse bugün
    adaylar = []                                                    # (geçerlilik başı, yıl klasörü, bilgi, metin)
    for bilgi_yolu in sorted(R_KLASOR.glob("*/bilgi.json")):        # her yıl klasöründeki bilgi dosyası
        try:                                                        # bozuk bir yıl tüm yüklemeyi durdurmasın
            bilgi = json.loads(bilgi_yolu.read_text(encoding="utf-8"))   # ad, karar_tarihi, gecerli_bas, kaynak_url
            bas = date.fromisoformat(bilgi["gecerli_bas"])          # kararın uygulanmaya başladığı gün
            bilgi["ad"], bilgi["kaynak_url"]                        # zorunlu anahtarlar var mı
            if bas > bugun:                                         # henüz geçerli değil
                continue
            metin = mevzuat_indir._metin((bilgi_yolu.parent / "karar.docx").read_bytes(), ".docx")   # tablo "satır | hücre"
            metin = OZEL_BOSLUK.sub(" ", metin)                     # bölünmez boşluk temizliği (dokumanlar ile aynı)
            if len(metin.strip()) < EN_KISA_DOSYA:                  # boş / bozuk dosya
                raise ValueError("karar metni çok kısa")
            adaylar.append((bas, bilgi_yolu.parent, bilgi, metin))
        except Exception as e:                                      # bu yıl atlanır, eski geçerli yıl kazanır
            print(f"[yerel] {bilgi_yolu.parent.name} atlandı: {e!r}")
    if not adaylar:
        return []
    bas, klasor, bilgi, metin = max(adaylar, key=lambda x: x[0])    # en yeni geçerli karar
    return [{"id": f"r_katsayisi_{klasor.name}", "ust_id": f"r_katsayisi_{klasor.name}", "zincir": R_ZINCIR,
             "dosya": "karar.docx", "ek": False, "ad": bilgi["ad"], "metin_adi": bilgi["ad"], "tur": "karar",
             "is_turu": "hizmet", "yururluk": bas, "rg_tarih": None, "rg_sayi": None,
             "kaynak_url": bilgi["kaynak_url"], "metin": metin}]


def atiflar(metin):
    """Metindeki madde atıfları: '4734 sayılı Kanunun 38 inci maddesi' -> '4734:38'; 'bu Yönetmeliğin 63 üncü
    maddesi' -> '@:63' (aynı belge). Sıra korunur, tekrar yok."""
    bulunan = [(m.start(), f"{m.group(1)}:{m.group(2)}") for m in ATIF_KANUN.finditer(metin)]
    bulunan += [(m.start(), f"@:{m.group(1)}") for m in ATIF_AYNI.finditer(metin)]
    sonuc = []
    for _, a in sorted(bulunan):
        if a not in sonuc:
            sonuc.append(a)
    return sonuc


def _paketle(metin, sinir=EN_UZUN):
    """Uzun metni satır sınırlarından, sığmazsa cümle/kelime sınırından en çok `sinir` karakterlik parçalara böler."""
    parcalar, simdiki = [], ""
    for satir in metin.split("\n"):
        while len(satir) > sinir:                                   # tek satır bile sığmıyor: cümle/kelime sınırından kes
            kes = max(satir.rfind(". ", 0, sinir), satir.rfind(" ", 0, sinir))
            kes = kes + 1 if kes > sinir // 2 else sinir
            if simdiki.strip():
                parcalar.append(simdiki.strip()); simdiki = ""
            parcalar.append(satir[:kes].strip()); satir = satir[kes:]
        if len(simdiki) + len(satir) + 1 > sinir and simdiki.strip():
            parcalar.append(simdiki.strip()); simdiki = ""
        simdiki += satir + "\n"
    if simdiki.strip():
        parcalar.append(simdiki.strip())
    return parcalar


def _bol(govde, kalip):
    """Gövdeyi kalıbın eşleştiği satırlardan böler. Döner: [(etiket ya da None, metin)]; ilk parça (başlık kısmı) None."""
    es = list(kalip.finditer(govde))
    if not es:
        return [(None, govde)]
    parcalar = [(None, govde[:es[0].start()])] if govde[:es[0].start()].strip() else []
    for i, e in enumerate(es):
        son = es[i + 1].start() if i + 1 < len(es) else len(govde)
        parcalar.append((e.group(1), govde[e.start():son]))
    return parcalar


MULGA_FIKRA = re.compile(r"(\(\d+\)\s*)?\((Mülga|Mülga:)[^)]*\)\.?", re.IGNORECASE)   # içeriği kaldırılmış fıkra
EK_BASLIGI = re.compile(                                            # "EK", "EK-1", "EKLER" ya da "Ek-1: BÜYÜK HARFLİ BAŞLIK"
    r"(?m)^[ \t]*(?:EK|Ek|EKLER|Ekler)(?:[- ]?(?:\d+|[IVX]+))?[ \t]*[:.\-–]?[ \t]*"
    r"(?:[A-ZÇĞİÖŞÜ0-9][A-ZÇĞİÖŞÜ0-9 ,()'’/\-]{2,})?[ \t]*$")      # devamı küçük harfse cümledir ("Ek-1’de yer alan…")
CUMLE_SONU = re.compile(r"[.:;]\s*$")                               # gerçek madde metninde satır noktayla / iki noktayla biter


def _icindekiler_mi(icerik):
    """'Madde n-' sonrası içerik bir içindekiler satırı mı? Gerçek maddede en az bir CÜMLE vardır (4+ kelime, noktayla
    bitiyor); içindekiler ve sayfa başlıklarında ('Yürütme', 'RESMİ GAZETE SAYISI: …', 'BİRİNCİ BÖLÜM') yoktur."""
    satirlar = [s.strip() for s in icerik.split("\n") if s.strip()]
    if not satirlar:
        return True
    if len(satirlar[0]) > 150:                                      # uzun ilk satır: madde metni
        return False
    return not any(len(s.split()) >= 4 and CUMLE_SONU.search(s) for s in satirlar)


def _maddeler(metin):
    """Mevzuat için KAYIPSIZ madde bölme (şartname bulucusundaki 'içindekiler sanılan diziyi tümden at' kuralı yok):
    her madde bir sonrakinin başına kadar sürer; ilk maddeden önceki metin 'Giriş'; içi boş madde (içindekiler satırı)
    atılmaz, önceki parçaya katılır; numara başa dönünce (ekler) bölüm adı verilir.
    Döner: [{"no", "tur", "baslik", "bolum", "govde"}] (no=None: giriş / madde dışı metin)."""
    es = list(rag.BASLIK.finditer(metin))
    if len(es) < 3:
        return []
    ust = [rag._ust_satir_basligi(metin, e) for e in es]            # başlık üst satırda mı (kanun düzeni) aynı satırda mı
    ayni = [rag._ayni_satir_basligi(e) for e in es]
    kanun_tipi = sum(1 for b, _ in ust if b) > sum(1 for b in ayni if b)
    baslar, basliklar = [], []
    for e, (ub, upos), ab in zip(es, ust, ayni):
        if kanun_tipi and ub:
            baslar.append(upos if upos is not None else e.start()); basliklar.append(ub)
        else:
            baslar.append(e.start()); basliklar.append(ab or ub)
    sonuc = [{"no": None, "tur": "", "baslik": "Giriş", "bolum": "", "govde": metin[:baslar[0]]}]
    onceki, dizi = 0, 0
    for i, e in enumerate(es):
        son = baslar[i + 1] if i + 1 < len(es) else len(metin)
        govde = metin[baslar[i]:son]
        tur_ = rag._kucuk(e.group(1) or "").capitalize()            # "GEÇİCİ" -> "Geçici" (capitalize İ harfini bozar)
        no = int(e.group(2))
        icerik = metin[e.start(3):son]                              # "Madde 1 –" sonrası (tek satırlık madde de sayılsın)
        if len(icerik.strip()) < EN_KISA_MADDE or _icindekiler_mi(icerik):   # içindekiler satırı: kaybolmasın, öncekine katılsın
            sonuc[-1]["govde"] += govde
            continue                                                # sayaç ilerlemez (gerçek "Madde 1" başa dönüş sayılmasın)
        if not tur_ and no <= 2 and onceki >= 5:                    # numara başa döndü: yeni bölüm (ek, şartname eki)
            dizi += 1
        if not tur_:
            onceki = no
        bolum = (rag._bolum_adi(metin, baslar[i]) or f"Bölüm {dizi + 1}") if dizi else ""
        ek = EK_BASLIGI.search(govde, e.end() - baslar[i])          # maddeden sonra gelen "EK" bölümü maddeye ait değil
        sonuc.append({"no": no, "tur": tur_, "baslik": (basliklar[i] or "").strip(), "bolum": bolum,
                      "govde": govde[:ek.start()] if ek else govde})
        if ek:                                                      # "EK" / "EK-1" / "EKLER" tek başına satır: ayrı, maddesiz parça
            sonuc.append({"no": None, "tur": "", "baslik": "Ek", "bolum": "", "govde": govde[ek.start():]})
    return [m for m in sonuc if m["govde"].strip()]


def parcala(metin, dok):
    """Metni madde / alt madde (Genel Tebliğ: '3.1.') / fıkra ('(2)') parçalarına böler; metin KAYBOLMAZ. Her parçanın
    başına belge adı ve madde başlığı eklenir (aramada bağlam kaybolmasın). Döner: [{madde, fikra, bolum, metin, atiflar}]."""
    maddeler = _maddeler(metin)
    parcalar = []

    def ekle(madde, fikra, bolum, govde):
        if MULGA_FIKRA.fullmatch(govde.strip()):                    # "(4) (Mülga: RG-…)": içi boş, alıntılanırsa yanıltır
            return
        for p in _paketle(govde.strip()):                           # yine uzunsa satır/cümle sınırından
            adi = dok.get("metin_adi", dok["ad"])                     # dizinlenmiş başlık biçimi (ekran adı ayrı)
            ust = f"{adi} - Madde {madde}" + (f" - {bolum}" if bolum else "") if madde else adi
            parcalar.append({"madde": madde, "fikra": fikra, "bolum": bolum or "", "metin": f"{ust}\n{p}",
                             "atiflar": atiflar(p)})

    if len(maddeler) < 3:                                           # madde yapısı yok: paragraf grupları
        for p in _paketle(metin.strip()):
            ekle("", "", "", p)
        return parcalar
    for m in maddeler:
        if m["no"] is None:                                         # ilk maddeden önceki metin: madde numarasız
            if len(m["govde"].strip()) > 80:
                ekle("", "", m["baslik"], m["govde"])
            continue
        no = f"{m['tur']} {m['no']}".strip()                        # "Geçici 5", "Ek 1", "38"
        baslik = " - ".join(x for x in (m["bolum"], m["baslik"]) if x)   # ekteki madde: "EK-1 ... - Amaç"
        govde = m["govde"]
        alt = []                                                    # alt maddeler; başka numaralı satır ATILMAZ, öncekine katılır
        for e, g in _bol(govde, ALT_MADDE):
            if e is not None and e.split(".")[0] == str(m["no"]):
                alt.append([e, g])
            elif alt:
                alt[-1][1] += g                                     # "5.1." gibi atıf satırı: önceki alt maddenin devamı
            else:
                alt.append([None, g])                               # madde başlığı / giriş cümlesi
        if len(alt) > 1 and any(e for e, _ in alt):                 # Genel Tebliğ tarzı: her alt madde ayrı parça
            if alt[0][0] is None and len(alt[0][1].strip()) <= 80:  # sadece başlık satırı: ilk alt maddeye katılır
                bas = alt.pop(0)[1]
                alt[0][1] = bas + alt[0][1]
            for e, g in alt:
                ekle(e or no, "", baslik, g)
        elif len(govde) > EN_UZUN:                                  # uzun yönetmelik maddesi: fıkralara
            fikralar = [list(x) for x in _bol(govde, FIKRA)]
            if len(fikralar) > 1 and fikralar[0][0] is None and len(fikralar[0][1].strip()) <= 150:
                bas = fikralar.pop(0)[1]                            # sadece başlık ("… MADDE 37 –"): ilk fıkraya katılır
                fikralar[0][1] = bas + fikralar[0][1]
            for e, g in fikralar:
                ekle(no, f"({e})" if e else "", baslik, g)
        else:
            ekle(no, "", baslik, govde)
    return parcalar
