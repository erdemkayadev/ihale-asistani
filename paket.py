"""EKAP ihale dokümanı paketi okuyucu (saf Python, model yok).
Yükleme bir PDF, Word (.docx), EKAP'ın HTML içerikli .doc'u ya da EKAP zip paketi olabilir. Zip yalnız BELLEKTE açılır;
dosya adları sadece etikette görünür, diske hiçbir şey yazılmaz. Sınırlar zip bombasına ve aşırı büyük paketlere karşı.
Döner: belgeler (tür, ad, sayfa metinleri) + okunmayan dosyalar (ad, neden)."""
import codecs                                                        # HTML kodlamasını doğrulamak için
import hashlib                                                       # aynı içeriği bir kez okumak için
import io                                                            # bellek içi dosya
import posixpath                                                     # zip içi yol: klasör / ad ayırma
import re                                                            # desenler
import zipfile                                                       # zip okuma (bellekte)
import lzma                                                          # bozuk LZMA hatası
import zlib                                                          # bozuk deflate hatası
from html.parser import HTMLParser                                   # HTML -> metin (standart kütüphane)

MAKS_GIRDI = 300                                                     # pakette en çok dosya (iç zip'ler dahil)
MAKS_ACIK = 100 * 1024 * 1024                                        # açılmış toplam en çok 100 MB
MAKS_TEK = 40 * 1024 * 1024                                          # tek dosya açılmış en çok 40 MB
MAKS_ORAN = 100                                                      # sıkıştırma oranı sınırı (bomba şüphesi)
ORAN_ALT = 1024 * 1024                                               # oran kontrolü 1 MB üstü dosyalarda
MAKS_DERINLIK = 2                                                    # iç içe zip: dış paketin içinde en çok 2 seviye
MAKS_SAYFA = 150                                                     # paket içindeki PDF başına sayfa sınırı
TARANMIS_ESIK = 200                                                  # sayfa başına ortalama karakter bunun altındaysa taranmış
MAKS_METIN = 3_000_000                                               # paketteki toplam metin sınırı (karakter)
MAKS_DOCX_ACIK = 20 * 1024 * 1024                                    # docx açılınca en çok 20 MB (API ile aynı)

IDARI, ONYET, SOZLESME, ZEYIL = "İdari Şartname", "Ön Yeterlik Şartnamesi", "Sözleşme Tasarısı", "Zeyilname Farkı"
TEKNIK, EK = "Teknik Şartname", "Ek Belge"
SIRA = [IDARI, ONYET, SOZLESME, ZEYIL, TEKNIK, EK]                   # belgelerin birleşik metindeki sırası
TAM_GIDEN = {IDARI, ONYET, SOZLESME, ZEYIL}                          # büyük pakette de her soruda tam giden belgeler
SURUMLU = {IDARI, ONYET, SOZLESME}                                   # birden çok sürümü olabilen EKAP belgeleri

SESSIZ = re.compile(r"ihaleyekatilim|teklif_?cetvel|teklif_?mektub|teminat|kefalet|is_?ortakl|yeterlik_?bilgi"
                    r"|kik0?\d{3}|^thumbs\.db$|^desktop\.ini$|^\.ds_store$|\.kml$|\.kmz$")   # boş EKAP formları, sistem dosyaları
NEDEN = {".rar": "arşiv (.rar/.7z) açılamıyor", ".7z": "arşiv (.rar/.7z) açılamıyor", ".dwg": "çizim (.dwg)",
         ".dxf": "çizim (.dwg)", ".xls": "tablo (.xls/.xlsx)", ".xlsx": "tablo (.xls/.xlsx)", ".ods": "tablo (.xls/.xlsx)",
         ".csv": "tablo (.xls/.xlsx)", ".rtf": "RTF"}                 # uzantıya göre okunmama nedeni
ACILMAZ = {".rar", ".7z", ".dwg", ".dxf", ".xls", ".xlsx", ".ods", ".csv"}   # hiç açılmadan "okunmadı" (dev proje arşivleri)
BUYUK = "çok büyük (40 MB üstü)"                                     # okunabilir türde ama tek dosya sınırını aşan
ESKI_WORD = ("Eski Word (.doc) biçimi okunamıyor. Belgeyi Word'de açıp PDF ya da .docx olarak kaydedip yükleyin.")
DESTEKSIZ = "Desteklenmeyen dosya türü. PDF, Word (.docx) ya da EKAP ihale dokümanı (.zip) yükleyin."
_TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosucgiosuaiu")             # Türkçe harfsiz karşılaştırma için


class PaketHatasi(Exception):
    """Kullanıcıya gösterilecek sade Türkçe mesajla."""


def _sade(s):
    """Türkçe harfsiz, küçük harf (dosya adı ve başlık karşılaştırması için)."""
    return (s or "").translate(_TR).lower()


# ---------- tür tanıma (içerik imzası) ----------

def _imza(bayt):
    """İçerikten tür: pdf / docx / office / zip / html / ole / rtf / None. Uzantıya bakılmaz."""
    bas = bayt[:1024]
    if bas.startswith((b"PK\x03\x04", b"PK\x05\x06")):              # zip ÖNCE (içindeki PDF "%PDF"yi başa koyabilir)
        try:
            with zipfile.ZipFile(io.BytesIO(bayt)) as z:
                adlar = set(z.namelist())
        except zipfile.BadZipFile:
            return "zip"                                             # bozuk zip: açarken hata verilecek
        if "word/document.xml" in adlar:
            return "docx"
        if "[Content_Types].xml" in adlar:                           # xlsx / pptx gibi Office dosyası: arşiv değil
            return "office"
        return "zip"
    html_mi = re.match(rb"(\xef\xbb\xbf)?\s*<", bas) is not None     # HTML başlığında "%PDF" yazısı PDF yapmaz
    if b"%PDF" in bas and not html_mi:                              # PDF başında birkaç bayt çöp olabilir
        return "pdf"
    if bas.startswith(b"\xd0\xcf\x11\xe0"):                          # eski Office (OLE) biçimi
        return "ole"
    if bas.startswith(b"{\\rtf"):
        return "rtf"
    kirp = bas[3:] if bas.startswith(b"\xef\xbb\xbf") else bas       # UTF-8 BOM
    if re.match(rb"\s*(<!doctype\s+html|<html)", kirp, re.IGNORECASE):
        return "html"
    return None


# ---------- metin çıkarma ----------

class _Okuyucu(HTMLParser):
    """HTML'den düz metin: stil/kod atlanır, blok etiketleri satır sonu, tablo hücreleri ' | '."""
    BLOK = {"p", "div", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "li", "table", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)                      # &amp; gibi karakterler çözülür
        self.parca, self.atla = [], 0                                # toplanan metin, atlanan etiket derinliği

    def handle_starttag(self, etiket, nitelik):
        if etiket == "body":
            self.atla = 0                                            # </head> kapanmamış olsa bile gövde okunur
        elif etiket in ("style", "script", "head"):
            self.atla += 1                                           # bunların içi metne girmez
        elif etiket in self.BLOK:
            self.parca.append("\n")
        elif etiket in ("td", "th"):
            self.parca.append(" | ")                                 # hücre ayracı (docx okuyucusuyla aynı)

    def handle_endtag(self, etiket):
        if etiket in ("style", "script", "head"):
            self.atla = max(0, self.atla - 1)
        elif etiket in self.BLOK:
            self.parca.append("\n")

    def handle_data(self, veri):
        if not self.atla:
            self.parca.append(veri)


def _html_coz(bayt):
    """HTML baytlarını metne çözer: BOM > belgedeki charset > UTF-8 > cp1254."""
    if bayt.startswith(b"\xef\xbb\xbf"):
        return bayt[3:].decode("utf-8", "replace")
    e = re.search(rb"charset\s*=\s*[\"']?([\w-]+)", bayt[:4096], re.IGNORECASE)
    if e:
        try:
            return bayt.decode(codecs.lookup(e.group(1).decode("ascii")).name, "replace")
        except LookupError:
            pass                                                     # bilinmeyen kodlama adı: tahmine geç
    try:
        return bayt.decode("utf-8")
    except UnicodeDecodeError:
        return bayt.decode("cp1254", "replace")                      # Türkçe Windows varsayılanı


def html_metni(bayt):
    """EKAP'ın .doc uzantılı HTML belgesinden düz metin."""
    o = _Okuyucu()
    o.feed(_html_coz(bayt))
    metin = "".join(o.parca).replace("\xa0", " ")                     # bölünmez boşluk
    satirlar = [re.sub(r"[ \t]+", " ", s).strip().strip("|").strip() for s in metin.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(satirlar)).strip()


def pdf_sayfalari(bayt, sayfa_siniri=None):
    """PDF'in sayfa metinleri. sayfa_siniri aşılırsa ValueError('sayfa')."""
    from pypdf import PdfReader                                      # PDF okuyucu
    r = PdfReader(io.BytesIO(bayt))
    if r.is_encrypted:
        raise ValueError("sifreli")
    if sayfa_siniri and len(r.pages) > sayfa_siniri:
        raise ValueError("sayfa")
    return [(s.extract_text() or "") for s in r.pages]


def docx_metni(bayt):
    """Word (.docx) metni: paragraflar ve tablo satırları (hücreler ' | ' ile)."""
    with zipfile.ZipFile(io.BytesIO(bayt)) as z:
        if sum(i.file_size for i in z.infolist()) > MAKS_DOCX_ACIK:   # açılınca devleşen docx
            raise ValueError("buyuk")
    import docx                                                      # python-docx
    belge = docx.Document(io.BytesIO(bayt))
    satirlar = [p.text for p in belge.paragraphs]                    # normal paragraflar
    for tablo in belge.tables:                                       # tablolardaki yazılar
        for satir in tablo.rows:
            satirlar.append(" | ".join(h.text.strip() for h in satir.cells))
    return "\n".join(satirlar)


# ---------- belge türü (içerik başlığı, yoksa dosya adı) ----------

def _html_turu(metin):
    """EKAP HTML belgesinin türü, ilk 'Madde 1'den önceki başlık bölgesinden. Tanınmazsa None."""
    s = _sade(metin[:4000])
    if "zeyilname oncesi" in s and "zeyilname sonrasi" in s:          # fark belgesi ("İDARİ ŞARTNAME" başlığı da içerir)
        return ZEYIL
    bas = _sade(re.split(r"madde\s*1\s*[-–.]", s, maxsplit=1)[0][:1500])   # başlık bölgesi
    if "on yeterlik sartname" in bas:
        return ONYET
    if "sozlesme tasarisi" in bas:
        return SOZLESME
    if "idari sartname" in bas:
        return IDARI
    return None


def _ad_turu(ad):
    """Dosya adından tür (yedek yol): EKAP adları, yoksa teknik / ek."""
    s = _sade(ad)
    if "onyeterlik" in s or re.search(r"on[\s_-]*yeterlik", s):
        return ONYET
    if re.search(r"idari[\s_-]*sartname", s):
        return IDARI
    if re.search(r"sozlesme[\s_-]*(tasari|taslag)", s):              # "sözleşme tasarısı" / "sözleşme taslağı"
        return SOZLESME
    if "zfarkdok" in s or re.search(r"zeyilname[\s_-]*fark", s):
        return ZEYIL
    ots = re.search(r"(?:^|[^a-z])ots(?:[^a-z]|$)|[a-z]ots\.[a-z]{3,4}$", s)   # "ÖTŞ" = özel teknik şartname kısaltması
    return TEKNIK if ("teknik" in s or "sartname" in s or ots) else EK


def _ad_coz(bilgi):
    """Zip girdisinin adı: UTF-8 bayrağı yoksa eski DOS (cp857, Türkçe) kodlaması."""
    if bilgi.flag_bits & 0x800:
        return bilgi.filename
    try:
        return bilgi.filename.encode("cp437").decode("cp857")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return bilgi.filename


# ---------- zip gezintisi (sınırlarla) ----------

class _Durum:
    """Gezinti boyunca sayaçlar ve bulunanlar."""
    def __init__(self):
        self.girdi, self.acik = 0, 0                                 # sayılan dosya ve açılan bayt
        self.adaylar, self.okunmayan, self.gorulen = [], [], set()   # (klasör, ad, bayt, imza), (ad, neden), içerik özetleri


def _gez(zbayt, derinlik, d):
    """Zip'i bellekte gezer; sınır aşımında PaketHatasi. Okunabilir adaylar ve okunmayanlar d'ye eklenir."""
    try:
        z = zipfile.ZipFile(io.BytesIO(zbayt))
        bilgiler = z.infolist()
    except (zipfile.BadZipFile, ValueError, EOFError):
        if derinlik == 0:
            raise PaketHatasi("Zip dosyası okunamadı; dosya bozuk olabilir.")
        raise ValueError("bozuk")                                    # iç zip bozuk: çağıran okunmayana yazar
    with z:
        for i in bilgiler:
            if i.is_dir():
                continue
            d.girdi += 1
            if d.girdi > MAKS_GIRDI:
                raise PaketHatasi(f"Pakette çok fazla dosya var (en fazla {MAKS_GIRDI}).")
            tam_ad = _ad_coz(i).replace("\\", "/")
            klasor, ad = posixpath.dirname(tam_ad), posixpath.basename(tam_ad)[:120]   # sadece ad: yol kaçışı yok
            if not ad or "__macosx" in _sade(klasor) or SESSIZ.search(_sade(ad)):
                continue                                             # boş form / sistem dosyası: sessizce atla
            uzanti = posixpath.splitext(ad.lower())[1]
            if uzanti in ACILMAZ:                                    # okuyamadığımız tür: AÇILMAZ, boyut sınırına sayılmaz
                d.okunmayan.append((ad, NEDEN[uzanti]))
                continue
            if i.file_size > MAKS_TEK:                               # tek dosya çok büyük: açılmadan atlanır
                d.okunmayan.append((ad, BUYUK))
                continue
            if i.file_size > ORAN_ALT and i.file_size / max(i.compress_size, 1) > MAKS_ORAN:
                raise PaketHatasi("Paket açıldığında çok büyük (güvenlik sınırı). Belgeleri ayrı ayrı yükleyin.")   # bomba şüphesi
            if i.flag_bits & 0x1:
                d.okunmayan.append((ad, "şifreli"))
                continue
            try:
                with z.open(i) as f:
                    veri = f.read(MAKS_TEK + 1)                      # başlık yalan söylese de en çok bu kadar
            except (zipfile.BadZipFile, NotImplementedError, zlib.error, lzma.LZMAError, EOFError, RuntimeError):
                if derinlik == 0:                                    # bozuk / desteklenmeyen sıkıştırma
                    raise PaketHatasi("Zip dosyası okunamadı; dosya bozuk olabilir.")
                raise ValueError("bozuk")                            # iç zip: çağıran okunmayana yazar
            d.acik += len(veri)
            if len(veri) > MAKS_TEK or d.acik > MAKS_ACIK:
                raise PaketHatasi("Paket açıldığında çok büyük (güvenlik sınırı). Belgeleri ayrı ayrı yükleyin.")
            ozet = hashlib.sha256(veri).digest()
            if ozet in d.gorulen:
                continue                                             # aynı içerik ikinci kez: bir kez okunur
            d.gorulen.add(ozet)
            imza = _imza(veri)
            if imza == "zip":
                if derinlik >= MAKS_DERINLIK:
                    d.okunmayan.append((ad, "iç içe arşiv çok derin"))
                    continue
                try:
                    _gez(veri, derinlik + 1, d)
                except ValueError:
                    d.okunmayan.append((ad, "okunamadı (bozuk dosya)"))
                continue
            d.adaylar.append((klasor, ad, veri, imza))


# ---------- adaydan belgeye ----------

def _oku(ad, veri, imza, pakette):
    """Tek dosyayı okur. Döner: (tür, sayfalar) ya da (None, okunmama nedeni)."""
    uzanti = posixpath.splitext(ad.lower())[1]
    if imza == "ole":                                                # eski Office: .doc / .xls / .ppt aynı imzayı taşır
        return None, NEDEN.get(uzanti, "eski Word (.doc)" if uzanti in (".doc", ".dot", "") else "desteklenmeyen tür")
    if imza == "rtf":
        return None, "RTF"
    if imza not in ("pdf", "docx", "html"):
        return None, NEDEN.get(uzanti, "desteklenmeyen tür")
    try:
        if imza == "pdf":
            sayfalar = pdf_sayfalari(veri, MAKS_SAYFA if pakette else None)
            if pakette and sum(len(s.strip()) for s in sayfalar) / max(len(sayfalar), 1) < TARANMIS_ESIK:
                return None, "taranmış (metin yok)"
            return _ad_turu(ad), sayfalar
        if imza == "docx":
            return _ad_turu(ad), [docx_metni(veri)]
        metin = html_metni(veri)
        return _html_turu(metin) or _ad_turu(ad), [metin]
    except ValueError as h:
        return None, {"sifreli": "şifreli", "sayfa": f"{MAKS_SAYFA} sayfadan uzun"}.get(str(h), "okunamadı (bozuk dosya)")
    except Exception:
        return None, "okunamadı (bozuk dosya)"                       # bozuk PDF/docx: paketi düşürmez


def _surum_puani(klasor):
    """Aynı EKAP belgesinin sürümleri arasında seçim: zeyilname klasörü ve en yeni tarih önce."""
    s = _sade(klasor)
    t = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", s)
    return ("zeyilname" in s, (t.group(3), t.group(2), t.group(1)) if t else ("", "", ""))


def paket_oku(bayt, ad):
    """Yüklenen dosyayı okur. Döner: {"belgeler": [{"tur","ad","sayfalar"}], "okunmayanlar": [{"ad","neden"}]}.
    Tek PDF/docx: tür "" (önek yok). Okunamazsa PaketHatasi (sade mesaj)."""
    ad = posixpath.basename((ad or "belge").replace("\\", "/"))[:120]
    imza = _imza(bayt)
    if imza == "ole":
        raise PaketHatasi(ESKI_WORD)
    if imza not in ("pdf", "docx", "html", "zip"):
        raise PaketHatasi(DESTEKSIZ)
    if imza != "zip":                                                # tek dosya
        tur, sayfalar = _oku(ad, bayt, imza, pakette=False)
        if tur is None:
            raise PaketHatasi(f"Belge okunamadı ({sayfalar}).")
        tur = (_html_turu(sayfalar[0]) or "") if imza == "html" else ""   # tek HTML: içerikten; PDF/docx önek yok
        return {"belgeler": [{"tur": tur, "ad": ad, "sayfalar": sayfalar}], "okunmayanlar": []}
    d = _Durum()
    _gez(bayt, 0, d)
    okunan = []                                                      # (tür, klasör, ad, sayfalar)
    for klasor, dad, veri, dimza in d.adaylar:
        tur, sonuc = _oku(dad, veri, dimza, pakette=True)
        if tur is None:
            d.okunmayan.append((dad, sonuc))
        else:
            okunan.append((tur, klasor, dad, sonuc, dimza))
    for tur in SURUMLU:                                              # aynı belgenin birden çok sürümü: en yenisi
        ayni = [x for x in okunan if x[0] == tur]
        if any(x[4] == "html" for x in ayni):                        # EKAP'ın kendi HTML belgesi varsa adı "idari
            for x in [x for x in ayni if x[4] != "html"]:             # şartname" olan PDF/Word ek belgedir, onu düşürmez
                okunan[okunan.index(x)] = (EK,) + x[1:]
            ayni = [x for x in ayni if x[4] == "html"]
        if len(ayni) > 1:
            secilen = max(ayni, key=lambda x: _surum_puani(x[1]))
            for x in ayni:
                if x is not secilen:
                    okunan.remove(x)
                    d.okunmayan.append((x[2], "eski sürüm (zeyilname öncesi)"))
    okunan.sort(key=lambda x: SIRA.index(x[0]))                      # idari, ön yeterlik, sözleşme, zeyilname, teknik, ek
    toplam = sum(len(s) for x in okunan for s in x[3])
    for dusur in (EK, TEKNIK):                                       # metin sınırı: önce ek, sonra teknik belgeler sondan
        while toplam > MAKS_METIN and any(x[0] == dusur for x in okunan):
            x = [x for x in okunan if x[0] == dusur][-1]
            okunan.remove(x)
            toplam -= sum(len(s) for s in x[3])
            d.okunmayan.append((x[2], "metin sınırı aşıldı"))
    if not okunan:
        liste = ", ".join(f"{a} ({n})" for a, n in d.okunmayan[:8])
        raise PaketHatasi("Pakette okunabilir şartname bulunamadı." + (f" Okunmayan dosyalar: {liste}." if liste else ""))
    belgeler, adlar = [], {}
    for tur, _, dad, sayfalar, _ in okunan:
        adlar[dad] = adlar.get(dad, 0) + 1                           # aynı ad: "ad (2)" ile ayrışır
        belgeler.append({"tur": tur, "ad": dad if adlar[dad] == 1 else f"{dad} ({adlar[dad]})", "sayfalar": sayfalar})
    return {"belgeler": belgeler, "okunmayanlar": [{"ad": a, "neden": n} for a, n in d.okunmayan]}


def on_kontrol(bayt, ad):
    """Yükleme anında hızlı kontrol (metin çıkarmadan). Döner: 'pdf' / 'docx' / 'zip' / 'html'; sorunda PaketHatasi."""
    imza = _imza(bayt)
    if imza == "ole":
        raise PaketHatasi(ESKI_WORD)
    if imza not in ("pdf", "docx", "html", "zip"):
        raise PaketHatasi(DESTEKSIZ)
    if imza == "zip":
        d = _Durum()
        _gez(bayt, 0, d)                                             # sınırlar burada da uygulanır
        if not any(x[3] in ("pdf", "docx", "html") for x in d.adaylar):
            raise PaketHatasi("Pakette okunabilir şartname bulunamadı.")
    return imza
