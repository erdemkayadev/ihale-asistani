import difflib                                                      # "Kırehir" gibi bozuk il adlarını en yakın ile eşlemek için
import re                                                           # bültendeki kalıpları yakalamak için
import sys                                                          # komut satırından dosya adı almak için
from pathlib import Path                                            # klasördeki PDF'leri listelemek için
from pypdf import PdfReader                                         # PDF'ten metin çıkarmak için
import veri                                                         # veritabanı işleri (tüm SQL orada)

AYLAR = {"OCAK": 1, "ŞUBAT": 2, "MART": 3, "NİSAN": 4, "MAYIS": 5, "HAZİRAN": 6, "TEMMUZ": 7,
         "AĞUSTOS": 8, "EYLÜL": 9, "EKİM": 10, "KASIM": 11, "ARALIK": 12}
# Her ilanın ilk satırı: "12.   2026/2283499       AĞ ANAHTARI ..." (içindekilerdeki "....... 7" satırları hariç)
ILAN = re.compile(r"^[ \t]*(\d+)\.\s+(\d{4}/\d+(?:-\d+)?)[ \t]{3,}(?![^\n]*\.{5})", re.M)   # "-3": kısım numarası
# Bölüm başlığı: "N. BAŞLIK" (en çok 2 devam satırı: uzun başlık bölünebiliyor) ve hemen ardından (boş satırlar
# olabilir) "N.1. ... BÜLTENİ" işareti. İşaret, ilan içindeki "4. İhaleye katılabilme ..." maddelerini eler.
_BUYUK = r"[A-ZÇĞİÖŞÜ0-9()/.,' \tb-]"                              # başlık karakterleri (büyük harf; "13(b)/1" için b)
BOLUM = re.compile(rf"^[ \t]*(\d+)\.[ \t]+({_BUYUK}+)\n"            # 1: numara, 2: başlığın ilk satırı
                   rf"((?:(?:[ \t]*\n)*[ \t]*[A-ZÇĞİÖŞÜ]{_BUYUK}*\n){{0,2}}?)"   # 3: devam satırları (harfle başlar,
                                                                    # numarasız; araya sayfa üst bilgisi boşluğu girebilir)
                   rf"(?:[ \t]*\n)*[ \t]*\1\.1\.[ \t][^\n]*BÜLTENİ", re.M)
# KİK'in bilinen bölüm başlıkları (2024-06..2026-11, 4.338 PDF taraması). ilan_turu = başlığın TAM metni.
BILINEN = {
    # ilan bültenleri (A: 4734 kapsamı)
    "İHALE ÖN İLANLARI", "İHALE İLANLARI", "İHALE DÜZELTME İLANLARI", "İHALE İPTAL İLANLARI",
    "ÇERÇEVE ANLAŞMA İHALE İLANLARI", "ÇERÇEVE ANLAŞMA İHALE DÜZELTME İLANLARI", "ÇERÇEVE ANLAŞMA İHALE İPTAL İLANLARI",
    "13(b)/1 KAPSAMINDAKİ İHALE İLANLARI", "13(b)/1 KAPSAMINDAKİ İHALE DÜZELTME İLANLARI",
    "13(b)/1 KAPSAMINDAKİ İHALE İPTAL İLANLARI",
    # ilan bültenleri (B: kapsam dışı / istisna)
    "İSTİSNA İHALE İLANLARI", "İSTİSNA DÜZELTME İLANLARI", "İSTİSNA ZEYİLNAME", "İSTİSNA İPTAL İLANLARI",
    "KAPSAM DIŞI İHALE İLANLARI", "KAPSAM DIŞI DÜZELTME İLANLARI", "KAPSAM DIŞI ZEYİLNAME", "KAPSAM DIŞI İPTAL İLANLARI",
    "KAPSAM DIŞI SATIŞ İHALELERİNİN İLANI",
    # sonuç bültenleri
    "İHALE SONUÇLARININ İLANLARI", "ÇERÇEVE ANLAŞMA İHALE SONUÇLARININ İLANLARI",
    "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI",
    "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI",
    "13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI",
    "İSTİSNA SONUÇLARININ İLANLARI", "KAPSAM DIŞI SONUÇLARININ İLANLARI",
}
YAZIM_HATASI = {"İHLE İLANLARI": "İHALE İLANLARI"}                 # KİK PDF'indeki bilinen yazım hataları (açık eşleme)
BILINMEYEN = "BİLİNMEYEN: "                                        # tanınmayan başlığın öneki: kontrol dosyayı reddeder
BASLIKSIZ = "BİLİNMİYOR"                                            # ilk başlıktan önce gelen ilan
# Bülten türü sayfa başlığından okunur. "DANIŞMANLIK HİZMET ALIMI", "HİZMET ALIMI"ndan önce denenmeli.
BASLIK = re.compile(r"(MAL ALIMI|YAPIM İŞLERİ|DANIŞMANLIK HİZMET ALIMI|HİZMET ALIMI) İHALELERİ BÜLTENİ[ \t]*(– Sonuç İlanları)?")
TURLER = {"MAL ALIMI": "Mal", "YAPIM İŞLERİ": "Yapım", "DANIŞMANLIK HİZMET ALIMI": "Danışmanlık", "HİZMET ALIMI": "Hizmet"}
DOSYA_TURU = {"MAL": "Mal", "YAPIM": "Yapım", "DANISMANLIK": "Danışmanlık", "HIZMET": "Hizmet"}   # dosya adındaki tür
ILLER = """Adana Adıyaman Afyonkarahisar Ağrı Aksaray Amasya Ankara Antalya Ardahan Artvin Aydın Balıkesir Bartın
Batman Bayburt Bilecik Bingöl Bitlis Bolu Burdur Bursa Çanakkale Çankırı Çorum Denizli Diyarbakır Düzce Edirne Elazığ
Erzincan Erzurum Eskişehir Gaziantep Giresun Gümüşhane Hakkari Hatay Iğdır Isparta İstanbul İzmir Kahramanmaraş Karabük
Karaman Kars Kastamonu Kayseri Kilis Kırıkkale Kırklareli Kırşehir Kocaeli Konya Kütahya Malatya Manisa Mardin Mersin
Muğla Muş Nevşehir Niğde Ordu Osmaniye Rize Sakarya Samsun Şanlıurfa Siirt Sinop Şırnak Sivas Tekirdağ Tokat Trabzon
Tunceli Uşak Van Yalova Yozgat Zonguldak""".split()                     # 81 il
# Her sayfanın üstündeki 3-4 satırlık başlık: "KAMU İHALE BÜLTENİ ... www.kik.gov.tr  17"
UST_BILGI = re.compile(r"KAMU İHALE BÜLTENİ[^\n]*\n[^\n]*BÜLTENİ[^\n]*\n[^\n]*\n[^\n]*www\.kik\.gov\.tr[ \t]*\d+[ \t]*\n")


def _alan(blok, desen):
    """Desene uyan ilk değeri, satır sonlarını tek boşluğa çevirerek döndürür. Yoksa None."""
    m = re.search(desen, blok, re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip(" :") if m else None


def _sayi(metin):
    """'3.170.000,00' -> 3170000.0 (Türkçe sayı yazımı)."""
    try:
        return float(metin.replace(".", "").replace(",", "."))
    except (AttributeError, ValueError):
        return None


def _tam(metin):
    """'12' -> 12, boşsa None."""
    return int(metin) if metin and metin.isdigit() else None


def _iso(tarih):
    """'14.10.2026' -> '2026-10-14' (sıralanabilir tarih biçimi)."""
    return f"{tarih[6:10]}-{tarih[3:5]}-{tarih[0:2]}" if tarih else None


def bulteni_oku(yol):
    """Bülten PDF'ini okur. Döner: (bilgi sözlüğü, kayıt listesi)."""
    metin = "\n".join(s.extract_text() or "" for s in PdfReader(yol).pages).replace("\r\n", "\n")   # tek satır sonu
    g, ay, yil = re.search(r"(\d{1,2}) ([A-ZÇĞİÖŞÜ]+) (\d{4}) – Sayı", metin).groups()
    baslik = BASLIK.search(metin)                                   # sayfa üstündeki "... İHALELERİ BÜLTENİ" satırı
    bilgi = {
        "bulten_tarihi": f"{yil}-{AYLAR[ay]:02d}-{int(g):02d}",       # "27 KASIM 2026" -> "2026-11-27"
        "tur": TURLER[baslik.group(1)],                             # içindekilerde geçen kelimelere değil, başlığa bak
        "sonuc": bool(baslik.group(2)),                             # "– Sonuç İlanları" varsa sonuç bülteni
    }
    metin = UST_BILGI.sub("\n", metin)                              # sayfa üst bilgilerini sil
    bas = [m.start() for m in re.finditer(r"A- 4734 SAYILI KANUN KAPSAMINDAKİ İLANLAR", metin)]
    metin = metin[bas[1]:] if len(bas) > 1 else metin               # 1. geçiş içindekiler, 2. geçişten itibaren ilanlar

    bolumler = bolumleri_bul(metin)
    turler = {"SONUÇ" in ad for _, ad in bolumler if not ad.startswith(BILINMEYEN)}   # sonuç bölümü mü, ilan mı
    if len(turler) > 1:                                             # aynı PDF'te ilan ve sonuç bölümü: beklenmiyor
        raise ValueError("ilan ve sonuç bölümleri karışık")
    if turler:                                                      # bölümler bülten türünü söyler (sayfa başlığı yanlış
        bilgi["sonuc"] = turler.pop()                               # olabiliyor: 03.06.2025 MAL ilan bülteni "Sonuç" diyor)
    es = list(ILAN.finditer(metin))
    kayitlar = []
    for i, e in enumerate(es):
        blok = metin[e.start(): es[i + 1].start() if i + 1 < len(es) else len(metin)]
        once = [ad for konum, ad in bolumler if konum < e.start()]  # bu ilandan önceki son bölüm başlığı
        kayit = {**bilgi, "sira": int(e.group(1)), "ikn": e.group(2), "ilan_turu": once[-1] if once else BASLIKSIZ}
        kayit.update(_sonuc_alanlari(blok) if bilgi["sonuc"] else _ilan_alanlari(blok))
        if bilgi["sonuc"] and "-" in kayit["ikn"]:                  # "2024/1406909-4": kısım numaralı İKN
            kayit["kisimli"] = 1
        kayitlar.append(kayit)
    bilgi["bolum_sorunlari"] = bolum_denetimi(metin)                # ikinci ağ (kayıtlara girmesin diye döngüden sonra)
    return bilgi, kayitlar


def _bolum_eslesmeleri(metin):
    """[(eşleşme, ad)]: BOLUM eşleşmeleri ve düzeltilmiş adları."""
    sonuc = []
    for m in BOLUM.finditer(metin):
        ad = re.sub(r"\s+", " ", f"{m.group(2)} {m.group(3)}").strip()   # iki satırlık başlığı birleştir
        ad = YAZIM_HATASI.get(ad, ad)                               # "İHLE İLANLARI" -> "İHALE İLANLARI"
        sonuc.append((m, ad if ad in BILINEN else BILINMEYEN + ad))
    return sonuc


def bolumleri_bul(metin):
    """Bölüm başlıkları: [(konum, ad)]. ad = KİK'in tam başlığı (satırlar birleşir, boşluk tekleşir); bilinen yazım
    hatası düzeltilir; tanınmayan başlık "BİLİNMEYEN: <metin>" olur (önceki bölüme SESSİZCE atanmaz)."""
    return [(m.start(), ad) for m, ad in _bolum_eslesmeleri(metin.replace("\r\n", "\n"))]


# İkinci ağ: BOLUM'u kaçırabilecek biçim değişikliklerini yakalayan GEVŞEK kalıplar
ADAY = re.compile(rf"^[ \t]*\d+\.[ \t]+(?:13\(b\)/1|İHALE|İHLE|ÇERÇEVE|İSTİSNA|KAPSAM)\b{_BUYUK}*$", re.M)   # başlık adayı
ISARET = re.compile(r"^[ \t]*\d+\.1\.?[ \t][^\n]*BÜLTENİ", re.M)   # "N.1. ... BÜLTENİ" (noktasız da)


def bolum_denetimi(metin):
    """Başlık tanıma eksiksiz mi? Her işaret satırı tanınmış bir başlığın sonu, her büyük harfli başlık adayı ya bir
    başlığın başı ya da o anki bölümün başlık kopyası (ya da kopyanın ilk satırı) olmalı. Döner: sorun listesi."""
    metin = metin.replace("\r\n", "\n")
    eslesmeler = _bolum_eslesmeleri(metin)
    sonlar = {m.end() for m, _ in eslesmeler}
    baslar = {m.start() for m, _ in eslesmeler}
    ilanlar = [e.start() for e in ILAN.finditer(metin)]

    def sonraki(konum):
        """Konumdan sonraki ilk tanınmış başlık; arada ilan varsa None (kopya ancak ilansız arayı karşılar)."""
        sonra = [(m, ad) for m, ad in eslesmeler if m.start() > konum]
        if not sonra or any(konum < i < sonra[0][0].start() for i in ilanlar):
            return None
        return sonra[0]

    sorunlar = []
    for i in ISARET.finditer(metin):                                # her işaret tanınmış bir başlığın sonu olmalı
        if i.end() in sonlar:
            continue
        s = sonraki(i.start())                                      # KİK metni bozuk ilk başlık ("L İLANLARI",
        no = re.match(r"\s*(\d+)\.", i.group(0)).group(1)           # "4.\nALE ...") + hemen ardından tanınan kopya
        if not (s and s[0].group(1) == no):
            sorunlar.append(f"tanınmayan işaret: {i.group(0).strip()!r}")
    for a in ADAY.finditer(metin):
        if a.start() in baslar:
            continue
        once = [ad for m, ad in eslesmeler if m.start() < a.start()]
        yazi = re.sub(r"\s+", " ", a.group(0)).strip().split(" ", 1)[1]   # numarasız aday metni
        yazi = YAZIM_HATASI.get(yazi, yazi)
        if once and once[-1].startswith(yazi):                      # o anki bölümün başlık kopyası
            continue
        s = sonraki(a.start())                                      # bozuk ilk başlık ("İLANLARI1. HİZMET ...", "41.")
        if s and (yazi.startswith(s[1]) or s[1].startswith(yazi)):  # + hemen ardından aynı başlığın tanınan kopyası
            continue
        sorunlar.append(f"tanınmayan başlık adayı: {a.group(0).strip()!r}")
    return sorunlar


def dosya_kontrol(dosya_adi, bilgi):
    """Dosya adı (BULTEN_gg.aa.yyyy_TUR[_SONUC].pdf) içerikle aynı türü ve ilan/sonuç ayrımını söylüyor mu?
    Döner: sorun listesi (boşsa uyumlu)."""
    m = re.search(r"BULTEN_\d{8}_([A-Z]+)(_SONUC)?\.pdf$", dosya_adi)
    if not m:                                                       # beklenmeyen ad: türü doğrulayamayız
        return [f"dosya adı beklenen biçimde değil: {dosya_adi}"]
    sorunlar = list(bilgi.get("bolum_sorunlari") or [])            # başlık tanıma ikinci ağı (bulteni_oku doldurur)
    if DOSYA_TURU.get(m.group(1)) != bilgi["tur"]:
        sorunlar.append(f"dosya adı {m.group(1)}, içerik {bilgi['tur']} diyor")
    if bool(m.group(2)) != bilgi["sonuc"]:
        sorunlar.append(f"dosya adı {'sonuç' if m.group(2) else 'ilan'}, içerik {'sonuç' if bilgi['sonuc'] else 'ilan'} diyor")
    return sorunlar


def kontrol_et(kayitlar):
    """Yazmadan önce dosya kontrolü. Döner: sorun listesi (boşsa yazılabilir)."""
    if not kayitlar:                                                # KİK bülteninde hep kayıt var: biçim değişmiş olabilir
        return ["hiç kayıt yok (ilan satırı kalıbı tutmadı mı?)"]
    sorunlar = []
    sira_listesi = {}                                               # bölüm -> okunan sıra numaraları (okuma sırasıyla)
    for k in kayitlar:
        sira_listesi.setdefault(k["ilan_turu"], []).append(k["sira"])
    for tur, siralar in sira_listesi.items():                       # her bölüm 1, 2, ..., n: boşluk = kaçan ilan satırı
        if siralar != list(range(1, len(siralar) + 1)):
            eksik = sorted(set(range(1, max(siralar) + 1)) - set(siralar))[:5]
            sorunlar.append(f"sıra bitişik değil: {tur} ({len(siralar)} kayıt, eksik ilk sıralar {eksik})")
    sayac = {}                                                      # (ilan_turu, sira) -> kaç kez
    for k in kayitlar:
        anahtar = (k["ilan_turu"], k["sira"])
        sayac[anahtar] = sayac.get(anahtar, 0) + 1
    tekrar = [a for a, n in sayac.items() if n > 1]
    if tekrar:                                                      # aynı birincil anahtar: biri ötekinin üstüne yazılır
        sorunlar.append(f"{len(tekrar)} (ilan_turu, sira) tekrarı, ilki {tekrar[0]}")
    bilinmeyen = sorted({k["ilan_turu"] for k in kayitlar
                         if k["ilan_turu"].startswith(BILINMEYEN) or k["ilan_turu"] == BASLIKSIZ})
    if bilinmeyen:                                                  # yeni / tanınmayan başlık: elle bakılmalı
        sorunlar.append(f"bilinmeyen bölüm: {', '.join(bilinmeyen)}")
    return sorunlar


def _ilk(blok, *desenler):
    """Desenleri sırayla dener, ilk bulunan değeri döndürür (bülten biçimi yıllar içinde değişti)."""
    for desen in desenler:
        deger = _alan(blok, desen)
        if deger:
            return deger
    return None


def _baslik_idaresi(blok):
    """Eski bültenlerde idare adı, ilan başlığının hemen altında yazar:
    '1.  2022/10133  AKARYAKIT SATIN ALINACAKTIR' / 'TARIM VE ORMAN ... MÜDÜRLÜĞÜ' / boş satır."""
    ust = re.split(r"\n[ \t]*\n", blok, maxsplit=1)[0].split("\n")    # ilk boş satıra kadar olan satırlar
    for i, satir in enumerate(ust):
        if re.search(r"(?:CAKTIR|CEKTİR)\.?\s*$", satir):          # başlık "...ALINACAKTIR" ile biter
            return " ".join(s.strip() for s in ust[i + 1:]).strip() or None
    return None


def _il(adres):
    """Adresteki "/İl" kalıplarından 81 ile uyan sonuncuyu döndürür.
    "Çankaya/Ankara Maltepe V.D. ..." gibi il adından sonra yazı gelen adresleri ve "Kırehir" gibi bozuk harfleri de çözer."""
    adaylar = re.findall(r"/\s*([A-Za-zÇĞİÖŞÜçğıöşü]+)", adres or "")
    for aday in reversed(adaylar):                                  # sondan başa: il genelde en sonda yazar
        yakin = difflib.get_close_matches(aday, ILLER, n=1, cutoff=0.85)   # birebir ya da 1 harf farklı
        if yakin:
            return yakin[0]
    return None


def _ilan_alanlari(blok):
    """Yeni ihale ilanından alanları çıkarır. 2022'den bugüne üç farklı biçim desteklenir."""
    adres = _ilk(blok, r"1\.2\.?\s*Adresi\s*:\s*(.*?)\n\s*1\.3\.?",                     # 2025 sonu ve sonrası ("1.2" noktasız da olur)
                 r"İdarenin\s*\n.*?[ab]\)\s*Adresi\s*:\s*(.*?)\n\s*[b-d]\)")            # daha eski bültenler
    konu = _ilk(blok, r"3\.1\.?\s*Adı\s*:\s*(.*?)\n\s*3\.2\.?",
                r"İhale konusu[^\n]*\n\s*a\)\s*Adı\s*:\s*(.*?)\n\s*b\)")
    if not konu:                                                    # en eski biçim: "Akaryakıt mal alımı 4734 sayılı ..."
        cumle = _alan(re.split(r"\n[ \t]*\n", blok, maxsplit=1)[-1], r"^\s*(.*?)\s+4734\s+sayılı")
        konu = re.sub(r"\s+(?:mal\s+alımı|hizmet\s+alımı|yapım\s+işi|alımı)$", "", cumle or "") or None
    tarih = re.search(r"[Tt]arih(?:i)?\s+ve\s+[Ss]aati\s*:\s*(\d\d)\.(\d\d)\.(\d{4})\s*-?\s*(\d\d)[:.](\d\d)", blok)   # danışmanlıkta tire yok
    return {
        "idare": _ilk(blok, r"1\.1\.?\s*Adı\s*:\s*(.*?)\n\s*1\.2\.?",
                      r"İdarenin\s*\n\s*a\)\s*Adı\s*:\s*(.*?)\n\s*b\)") or _baslik_idaresi(blok),
        "il": _il(adres),                                           # adresteki "/İstanbul"
        "konu": konu,
        "ihale_tarihi": f"{tarih[3]}-{tarih[2]}-{tarih[1]} {tarih[4]}:{tarih[5]}" if tarih else None,   # "2026-12-22 10:00"
        "usul": _alan(blok, r"(açık\s+ihale|belli\s+istekliler\s+arasında\s+ihale|pazarlık)\s+usulü\s+ile\s+ihale"),
        "gecici_teminat": _tam(_alan(blok, r"teklif\s+ettikleri\s+bedelin\s*%\s*(\d+)")),
        "gecerlilik_gun": _tam(_alan(blok, r"geçerlilik\s+süresi,?\s+.{0,60}?tarihinden\s+itibaren\s*(\d+)")),   # "ihale tarihinden" / "ilk teklif verme tarihinden"
    }


def _sonuc_idaresi(blok):
    """Sonuç ilanının başı: 'başlık + aynı başlık tekrar + idare adı'. Tekrarlanan başlığı atıp idareyi bırakır.
    Satır sonlarında kelimeler bölünebildiği için ("YAN" / "GIN") karşılaştırma boşluksuz yapılır."""
    bas = re.sub(r"^\s*\d+\.\s+\S+", "", blok[:blok.find("hale kayıt numarası")])[:-1]   # sıra no ve İKN'yi at
    sikisik = re.sub(r"\s", "", bas)                                # tüm boşluklar silinmiş hali
    for n in range(len(sikisik) // 2, 0, -1):                       # en uzun tekrar eden başlığı ara
        if sikisik[:n] == sikisik[n:2 * n]:
            sayac = 0
            for konum, harf in enumerate(bas):                      # 2n. dolu harfin asıl metindeki yerini bul
                if not harf.isspace():
                    sayac += 1
                    if sayac == 2 * n:
                        return re.sub(r"\s+", " ", bas[konum + 1:]).strip() or None
    return None


def _sonuc_alanlari(blok):
    """Sonuç ilanından alanları çıkarır."""
    bedel = re.search(r"b\)\s*Bedeli[ \t]*:[ \t]*([\d.,]+)[ \t]*([A-Z]{3})", blok)
    return {
        "idare": _sonuc_idaresi(blok),
        "konu": _alan(blok, r"2-\s*İhale konusu[^\n]*\n\s*a\)\s*Adı\s*:\s*(.*?)\n\s*[b3]"),
        "ihale_tarihi": _iso(_alan(blok, r"1-\s*İhalenin\s*\n\s*a\)\s*(?:Ön yeterlik )?[Tt]arihi\s*:\s*(\d\d\.\d\d\.\d{4})")),   # danışmanlıkta "Ön yeterlik tarihi"
        "usul": _alan(blok, r"Usulü\s*:\s*([^\n]+)"),
        "yaklasik_maliyet": _sayi(_alan(blok, r"Yaklaşık Maliyeti[ \t]*:[ \t]*([\d.,]+)[ \t]*[A-Z]{3}")),   # boşsa alt satıra kaymasın
        # Kısımlı ihalede yaklaşık maliyet tüm ihalenin, sözleşme bedeli tek kısmındır: oran hesaplanmamalı
        "kisimli": int("Kısımlarının" in blok),
        # "e) Sözleşmeye Esas Kısımlarının / Yaklaşık Maliyeti / : 61.500,00 TRY" (3 satıra bölünmüş olabilir).
        # Eski bültenlerde kısmın gerçek maliyeti; 2026'da çoğu zaman toplamla aynı yazılıyor.
        "kisim_yaklasik": _sayi(_alan(blok, r"Kısımlarının\s*Yaklaşık\s*Maliyeti\s*:\s*([\d.,]+)\s*[A-Z]{3}")),
        "dokuman_indiren": _tam(_alan(blok, r"indiren sayısı\s*:[ \t]*(\d+)[ \t]*\n")),
        "teklif_sayisi": _tam(_alan(blok, r"Toplam Teklif Sayısı[ \t]*:[ \t]*(\d+)")),
        "gecerli_teklif": _tam(_alan(blok, r"Geçerli Teklif Sayısı[ \t]*:[ \t]*(\d+)")),
        "sozlesme_bedeli": _sayi(bedel.group(1)) if bedel else None,
        "para_birimi": bedel.group(2) if bedel else None,
        "sozlesme_tarihi": _iso(_alan(blok, r"4-\s*Sözleşmenin\s*\n\s*a\)\s*Tarihi\s*:\s*(\d\d\.\d\d\.\d{4})")),
        "yuklenici": _alan(blok, r"Yüklenici(?:si)?\s*:\s*(.*?)\n\s*[e-g]\)"),     # "Yüklenicisi" ya da "Yüklenici"
    }


# ---------- Ana program ----------

if __name__ == "__main__":
    klasor = Path(sys.argv[1] if len(sys.argv) > 1 else "belgeler/bulten")   # varsayılan: belgeler/bulten
    pdfler = sorted(klasor.glob("*.pdf"))
    yeni = [p for p in pdfler if not veri.islenmis_mi(p.name)]      # sadece daha önce okunmamış olanlar
    print(f"{len(pdfler)} PDF var, {len(pdfler) - len(yeni)} tanesi daha önce okunmuş, {len(yeni)} yeni.")
    for sira, pdf in enumerate(yeni, start=1):
        try:
            bilgi, kayitlar = bulteni_oku(pdf)
        except Exception as hata:                                   # bozuk ya da farklı biçimli PDF: atla, devam et
            print(f"[{sira}/{len(yeni)}] {pdf.name}: OKUNAMADI ({hata})")
            continue
        sorunlar = dosya_kontrol(pdf.name, bilgi) + kontrol_et(kayitlar)   # ad/içerik uyumu, tekrar, bilinmeyen bölüm
        if sorunlar:                                                # şüpheli dosya yazılmaz, elle bakılır
            print(f"[{sira}/{len(yeni)}] {pdf.name}: YAZILMADI: {'; '.join(sorunlar)}")
            continue
        veri.dosyayi_yaz(pdf.name, "sonuclar" if bilgi["sonuc"] else "ilanlar", kayitlar, bilgi)   # kayıt + işaret tek işlem
        print(f"[{sira}/{len(yeni)}] {pdf.name}: {bilgi['tur']} {'sonuç' if bilgi['sonuc'] else 'ilan'} bülteni, "
              f"{bilgi['bulten_tarihi']}, {len(kayitlar)} kayıt")