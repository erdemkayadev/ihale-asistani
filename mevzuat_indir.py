"""KİK kamu ihale mevzuatını indirir ve metne çevirir (ücretsiz: model çağrısı YOK, OpenAI'ye hiçbir şey gitmez).
Kaynak: kik.gov.tr Mevzuat sayfasının kendi kullandığı açık adresler (EKAP v2 / Cloudflare'e dokunulmaz):
  - ağaç: https://www.kik.gov.tr/Mevzuat.aspx  (başlık numaraları)
  - belge listesi: /MevzuatData.asmx/TekItemGetir?ItemID=<no>  (sürümler, Resmî Gazete tarih/sayı)
  - dosya: /DokumanDownload.aspx?DokumanID=<id>  (zip / docx / pdf)
  - kanunlar: dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx …
Kesilirse kaldığı yerden devam eder (inmiş dosyayı tekrar indirmez). İstekler arasında bekler (sunucuyu yormaz).
Çıktı: belgeler/mevzuat/ (katalog.json, dosya/, acik/, metin/, rapor.txt). .doc (eski Word) metne çevrilmez, saklanır.
Kullanım: python mevzuat_indir.py [--sinir 3] [--bekle 1.5]"""
import argparse                                                     # komut satırı seçenekleri
import hashlib                                                      # formül resminin parmak izi
import io                                                           # zip'i bellekte açmak için
import json                                                         # katalog ve servis cevabı
import re                                                           # sayfadan başlık numaralarını çıkarmak için
import ssl                                                          # KİK sunucusuyla uyumlu şifreleme ayarı
import time                                                         # istekler arası bekleme, süre
import zipfile                                                      # belgeler zip olarak geliyor
from datetime import datetime                                       # rapor zamanı
from pathlib import Path                                            # dosya yolları

import requests                                                     # HTTP
from docx import Document                                           # .docx metni
from docx.table import Table                                        # belgedeki sırayla tablo okumak için
from docx.text.paragraph import Paragraph                           # belgedeki sırayla paragraf okumak için
from pypdf import PdfReader                                         # .pdf metni
import logging                                                      # PDF okuyucunun yazı tipi uyarılarını susturmak için
logging.getLogger("pypdf").setLevel(logging.ERROR)

KOK = "https://www.kik.gov.tr"
KANUNLAR = ["4734", "4734_Gerekceli", "4735", "4735_Gerekceli"]     # Mevzuat sayfasında doğrudan bağlantılı
CIKTI = Path("belgeler/mevzuat")
DOSYA, ACIK, METIN = CIKTI / "dosya", CIKTI / "acik", CIKTI / "metin"
BASLIK = {"User-Agent": "Mozilla/5.0 (compatible; mevzuat-indirici)"}   # kişisel bilgi yok
UZANTI = {".zip", ".docx", ".doc", ".pdf", ".rar", ".xls", ".xlsx"}

class KikUyumlu(requests.adapters.HTTPAdapter):
    """KİK sunucuları eski bir şifreleme takımı kullanıyor; Python/OpenSSL 3 varsayılanı el sıkışmayı reddediyor
    (SSLV3_ALERT_HANDSHAKE_FAILURE). Güvenlik seviyesi BİR kademe düşürülür; sertifika doğrulaması AÇIK kalır."""
    def init_poolmanager(self, *args, **kwargs):
        baglam = ssl.create_default_context()                       # sertifika ve alan adı doğrulaması açık
        baglam.set_ciphers("DEFAULT:@SECLEVEL=1")
        kwargs["ssl_context"] = baglam
        return super().init_poolmanager(*args, **kwargs)


oturum = requests.Session()
oturum.headers.update(BASLIK)
for _alan in ("https://www.kik.gov.tr", "https://dosyalar.kik.gov.tr"):   # sadece KİK adresleri
    oturum.mount(_alan, KikUyumlu())


def gunluk(mesaj):
    """Ekrana ve rapor günlüğüne yazar (sabah okunacak)."""
    satir = f"{datetime.now():%H:%M:%S} {mesaj}"
    print(satir, flush=True)
    with (CIKTI / "gunluk.txt").open("a", encoding="utf-8") as f:
        f.write(satir + "\n")


def getir(url, bekle, deneme=3, **kw):
    """GET; hata olursa artan beklemeyle tekrar dener. Her istekten sonra bekler. Döner: Response ya da None."""
    for i in range(deneme):
        try:
            cevap = oturum.get(url, timeout=60, **kw)
            time.sleep(bekle)
            if cevap.status_code == 200:
                return cevap
            gunluk(f"  HTTP {cevap.status_code}: {url}")
        except requests.RequestException as hata:
            gunluk(f"  bağlantı hatası ({type(hata).__name__}): {url}")
        time.sleep(bekle * (i + 2) * 2)                             # artan bekleme
    return None


def agac(bekle):
    """Mevzuat sayfasındaki başlık numaraları ve adları: [(no, ad)] (e-form başlıkları hariç)."""
    cevap = getir(f"{KOK}/Mevzuat.aspx", bekle)
    if cevap is None:
        raise SystemExit("Mevzuat sayfası açılamadı.")
    html = cevap.content.decode("utf-8", errors="replace")
    bulunan = re.findall(r'<(?:span|h3)[^>]*\bid="(\d+)"[^>]*>(?:<a[^>]*>)?([^<]+)<', html)   # span ve ana başlıklar
    gorulen, sonuc = set(), []
    for no, ad in bulunan:
        if no not in gorulen:
            gorulen.add(no)
            sonuc.append((no, " ".join(ad.split())))
    return sonuc


def katalog_yap(bekle, sinir=None):
    """Her başlığın belge listesi. Döner: [{baslik_no, baslik, konu, id, ad, rg_tarih, rg_sayi, tur, ...}]."""
    yol = CIKTI / "katalog.json"
    if yol.exists() and not sinir:                                  # önceki çalışmadan kalan katalog
        return json.loads(yol.read_text(encoding="utf-8"))
    belgeler, basliklar = [], agac(bekle)
    gunluk(f"Ağaçta {len(basliklar)} başlık bulundu.")
    for no, ad in basliklar[:sinir] if sinir else basliklar:
        cevap = getir(f"{KOK}/MevzuatData.asmx/TekItemGetir", bekle, params={"ItemID": no},
                      headers={"Content-Type": "application/json"})
        if cevap is None:
            continue
        try:
            d = cevap.json()["d"]
        except (ValueError, KeyError):
            gunluk(f"  başlık {no} ({ad}): cevap okunamadı")
            continue
        for konu in d.get("Konular") or []:
            for dk in konu.get("Dokumanlar") or []:
                belgeler.append({"baslik_no": no, "baslik": ad, "konu": konu.get("KonuBaslik"), "id": str(dk.get("ID")),
                                 "ad": dk.get("DokumanBaslik"), "rg_tarih": dk.get("RGTarih"), "rg_sayi": dk.get("RGSayi"),
                                 "karar_tarih": dk.get("KararTarih"), "karar_sayi": dk.get("KararSayi"),
                                 "kanun_no": dk.get("KanunNo"), "tur": (dk.get("DokumanType") or "").lower()})
        gunluk(f"  başlık {no}: {ad[:60]} -> toplam {len(belgeler)} belge kaydı")
    for k in KANUNLAR:                                              # kanunlar ayrı adreste
        belgeler.append({"baslik_no": "kanun", "baslik": "Kanunlar", "konu": "Kanunlar", "id": f"kanun_{k}",
                         "ad": f"{k.replace('_', ' ')} sayılı Kanun", "rg_tarih": "22.01.2002", "rg_sayi": "24648",
                         "tur": ".docx", "url": f"https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/{k}.docx"})
    yol.write_text(json.dumps(belgeler, ensure_ascii=False, indent=1), encoding="utf-8")
    return belgeler


def indir(belge, bekle):
    """Belgeyi indirir (zaten inmişse atlar). Döner: dosya yolu ya da None."""
    tur = belge["tur"] if belge["tur"] in UZANTI else ".bin"
    yol = DOSYA / f"{belge['id']}{tur}"
    if yol.exists() and yol.stat().st_size > 0:
        return yol
    url = belge.get("url") or f"{KOK}/DokumanDownload.aspx?DokumanID={belge['id']}"
    cevap = getir(url, bekle)
    if cevap is None or not cevap.content:
        return None
    yol.write_bytes(cevap.content)
    return yol


def _zip_adi(bilgi):
    """Zip içindeki Türkçe dosya adını düzeltir (eski zip'ler cp437 sanılır, aslında Türkçe kod sayfası)."""
    if bilgi.flag_bits & 0x800:                                     # UTF-8 işaretli
        return bilgi.filename
    try:
        return bilgi.filename.encode("cp437").decode("cp857")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return bilgi.filename


FORMUL_BASLIK = {"Kamu İhale Genel Tebliği"}                       # formülleri düz metne çevrilecek belgeler (mevzuat_belge.baslik)
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"   # Word ad alanı
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"     # Word formül (OMML) ad alanı
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"   # ilişki (resim kimliği) ad alanı
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"          # çizim (a:blip) ad alanı
_V = "{urn:schemas-microsoft-com:vml}"                                  # eski VML resim (v:imagedata) ad alanı
_RUN_METNI = {"br", "cr", "noBreakHyphen", "ptab", "t", "tab"}          # python-docx'in run metnine kattığı ögeler (aynı sıra)


def _ad(oge):
    """XML ögesinin ad alanısız adı ("{...}oMath" -> "oMath")."""
    return oge.tag.split("}")[-1] if isinstance(oge.tag, str) else ""   # yorum/işlem ögelerinde tag str değil


def _parantez(s):
    """Metni tek parantez içine alır; zaten baştan sona tek parantezle sarılıysa dokunmaz ("(C+1)" -> "(C+1)")."""
    if s.startswith("(") and s.endswith(")"):                      # dıştaki "(" en sondaki ")" ile mi kapanıyor?
        derinlik = 0                                                # açık parantez sayısı
        for i, h in enumerate(s):
            derinlik += (h == "(") - (h == ")")                     # aç/kapa say
            if derinlik == 0:                                       # dış parantez burada kapandı
                if i == len(s) - 1:                                 # en sonda kapandıysa zaten sarılı
                    return s
                break                                               # ortada kapandı: "(a)/(b)" gibi, sarmak gerek
    return "(" + s + ")"                                            # sar


def _omml(oge):
    """Word formülünü (m:oMath) doğrusal metne çevirir: kesir (pay)/(payda), alt simge yan yana (Tort1),
    üst simge ^, kök √(…), toplam Σ(…), ayraç (…); diğerlerinde çocukların metni."""
    ad = _ad(oge)                                                   # öge türü
    if ad == "t":                                                   # formül metni
        return oge.text or ""
    if ad.endswith("Pr"):                                           # biçim ögeleri (rPr, fPr, naryPr…) metin taşımaz
        return ""
    cocuk = {_ad(c): c for c in oge}                                # alt ögeler adla (num, den, e, sub, sup, deg…)
    m = lambda a: _omml(cocuk[a]) if a in cocuk else ""             # alt ögenin metni (yoksa boş)
    if ad == "f":                                                   # kesir
        return _parantez(m("num")) + "/" + _parantez(m("den"))
    if ad == "sSub":                                                # alt simge: T + n -> Tn
        return m("e") + m("sub")
    if ad == "sSup":                                                # üst simge: C + 2 -> C^2
        return m("e") + "^" + m("sup")
    if ad == "sSubSup":                                             # alt ve üst simge birlikte
        return m("e") + m("sub") + "^" + m("sup")
    if ad == "rad":                                                 # kök (derece yazılıysa başa)
        return m("deg") + "√" + _parantez(m("e"))
    if ad == "nary":                                                # toplam / integral
        ozellik = cocuk.get("naryPr")                               # işaret ve sınır gizleme ayarları
        isaret = ozellik.find(_M + "chr") if ozellik is not None else None   # işaret ögesi (yoksa OMML varsayılanı integral)
        karakter = isaret.get(_M + "val") if isaret is not None else "∫"    # işaret karakteri
        karakter = "Σ" if karakter == "∑" else karakter            # toplam işareti tek biçimde (Yunan Σ)
        alt, ust = m("sub"), m("sup")                               # sınırlar (gizliyse boş)
        return (karakter + (f"_({alt})" if alt else "") + (f"^({ust})" if ust else "")
                + _parantez(m("e")))
    if ad == "d":                                                   # ayraç (parantez, köşeli…)
        ozellik = cocuk.get("dPr")                                  # ayraç karakterleri
        bul = lambda a, v: (ozellik.find(_M + a).get(_M + "val")    # karakter ayarı (yoksa varsayılan)
                            if ozellik is not None and ozellik.find(_M + a) is not None else v)
        icler = [_omml(c) for c in oge if _ad(c) == "e"]            # ayraç içindeki ögeler
        return bul("begChr", "(") + bul("sepChr", "|").join(icler) + bul("endChr", ")")
    return "".join(_omml(c) for c in oge)                           # diğerleri: çocukların metni


_KAPSAYICI = {"hyperlink", "sdt", "sdtContent", "ins", "moveTo", "smartTag", "fldSimple", "customXml", "dir", "bdo"}   # içine inilen paragraf ögeleri (silinmiş w:del / w:moveFrom hariç)


def _secenek(ac):
    """mc:AlternateContent'ten TEK dal: ilk Choice (Word'ün gösterdiği), yoksa Fallback (iki dal birden = çift iz)."""
    dallar = {}                                                     # dal adı -> ilk öge
    for c in ac:
        dallar.setdefault(_ad(c), c)                                # aynı adlı ikinci dal yok sayılır
    return dallar.get("Choice", dallar.get("Fallback"))             # Choice öncelikli


def _resim_kimlikleri(oge):
    """Öge altındaki resim ilişki kimlikleri (a:blip r:embed, v:imagedata r:id), sırayla; AlternateContent'te tek dal."""
    for c in oge:
        ad = _ad(c)                                                 # öge türü
        if ad == "blip":                                            # yeni çizim resmi
            yield c.get(_R + "embed")
        elif ad == "imagedata":                                     # eski VML resmi
            yield c.get(_R + "id")
        elif ad == "AlternateContent":                              # seçenekli içerik: sadece bir dal
            dal = _secenek(c)
            if dal is not None:
                yield from _resim_kimlikleri(dal)
        else:                                                       # diğer ögelerin içine in
            yield from _resim_kimlikleri(c)


def _resim_izi(oge, parca):
    """Öge içindeki resim(ler) için "[formül görseli sha256:<ilk 12 hex>]" (resim baytının parmak izi)."""
    izler = []
    for rid in _resim_kimlikleri(oge):
        resim = parca.related_parts.get(rid) if rid else None       # ilişkiden resim parçası
        if resim is not None:                                       # bağlantılı (dış) resim değilse
            izler.append(f"[formül görseli sha256:{hashlib.sha256(resim.blob).hexdigest()[:12]}]")
    return "".join(izler)


def _run_metni(r, parca):
    """Run metni python-docx ile aynı (t, tab, br…), ek olarak resimlerin parmak izi kendi yerinde."""
    parcalar = []
    for c in r:
        ad = _ad(c)                                                 # öge türü
        if ad in _RUN_METNI:                                        # python-docx'in de aldığı metin ögesi
            parcalar.append(str(c))
        elif ad in ("drawing", "pict", "object"):                   # resim / eski formül nesnesi
            parcalar.append(_resim_izi(c, parca))
        elif ad == "AlternateContent":                              # run içi seçenekli içerik (çizim/VML): tek dal
            dal = _secenek(c)
            if dal is not None:
                parcalar.append(_run_metni(dal, parca))             # dalın çocukları run içeriği gibi okunur
    return "".join(parcalar)


def _paragraf_metni(p, parca):
    """Formüllü paragraf metni: run/bağlantı metni + formüller (m:oMath) + resim izleri, sırayla. Bağlantı, içerik
    denetimi (sdt), izlenen ekleme (ins), smartTag vb. içine de inilir: hiçbir formül/resim kaçmaz, her biri bir kez."""
    parcalar = []
    for c in p:
        ad = _ad(c)                                                 # öge türü
        if ad == "r":                                               # düz run
            parcalar.append(_run_metni(c, parca))
        elif ad == "oMath":                                         # satır içi formül
            parcalar.append(_omml(c))
        elif ad == "oMathPara":                                     # ayrı satır formül(ler)
            parcalar.append(" ".join(_omml(o) for o in c if _ad(o) == "oMath"))
        elif ad == "AlternateContent":                              # seçenekli içerik: tek dal
            dal = _secenek(c)
            if dal is not None:
                parcalar.append(_paragraf_metni(dal, parca))
        elif ad in _KAPSAYICI:                                      # kapsayıcı: içine in
            parcalar.append(_paragraf_metni(c, parca))
    return "".join(parcalar)


def _metin(veri, uzanti, formul=False):
    """Word (.docx) ya da PDF baytlarından düz metin. Tablolar da alınır. Desteklenmeyen biçimde None.
    formul=True: Word formülleri doğrusal metne, resimler parmak izine çevrilir (formul=False çıktısı eskisiyle aynı)."""
    if uzanti == ".docx":
        belge = Document(io.BytesIO(veri))
        parca = belge.part                                          # resim ilişkileri buradan
        p_metni = (lambda p: _paragraf_metni(p, parca)) if formul else (lambda p: Paragraph(p, belge).text)   # paragraf okuyucu
        def tablo(oge):                                             # tablo: satır satır, hücreler " | " ile
            satirlar = []
            for satir in Table(oge, belge).rows:
                hucreler = []
                for h in satir.cells:
                    if any(c.tag.endswith("}tbl") for c in h._tc.iterchildren()):   # hücre içinde tablo (bütün metni
                        metin = govde(h._tc).strip()                # tablo hücresine koyan belgeler: Doğrudan Temin Tebliği)
                    else:
                        metin = "\n".join(p_metni(p._p) for p in h.paragraphs).strip()   # hücre metni (_Cell.text ile aynı birleştirme)
                    if not hucreler or metin != hucreler[-1]:       # birleştirilmiş hücre tekrar yazılmasın
                        hucreler.append(metin)
                satirlar.append(" | ".join(hucreler))
            return satirlar

        def govde(kap):                                             # BELGEDEKİ SIRAYLA: tablo ait olduğu maddenin içinde kalır
            parcalar = []
            for oge in kap.iterchildren():
                if oge.tag.endswith("}p"):                          # paragraf
                    parcalar.append(p_metni(oge))
                elif oge.tag.endswith("}tbl"):                      # tablo (iç içe tablolar da)
                    parcalar += tablo(oge)
            return "\n".join(parcalar)

        return govde(belge.element.body)
    if uzanti == ".pdf":
        return "\n".join(s.extract_text() or "" for s in PdfReader(io.BytesIO(veri)).pages)
    return None


def ac_ve_oku(belge, yol):
    """Dosyayı açar, okunabilen her parçayı metin/ altına başlık bilgisiyle yazar. Döner: {"metin": n, "doc": n, ...}."""
    sayim = {"metin": 0, "doc": 0, "diger": 0, "hata": 0}
    parcalar = []                                                   # (ad, uzantı, bayt)
    if yol.suffix == ".zip":
        try:
            with zipfile.ZipFile(yol) as z:
                for bilgi in z.infolist():
                    if not bilgi.is_dir():
                        ad = Path(_zip_adi(bilgi)).name             # sadece dosya adı (zip içi yol güvenliği)
                        parcalar.append((ad, Path(ad).suffix.lower(), z.read(bilgi)))
        except zipfile.BadZipFile:
            gunluk(f"  bozuk zip: {yol.name}")
            sayim["hata"] += 1
            return sayim
    else:
        parcalar.append((yol.name, yol.suffix.lower(), yol.read_bytes()))
    for i, (ad, uzanti, veri) in enumerate(parcalar):
        hedef_dosya = ACIK / belge["id"] / ad                       # açılmış hâli (eski .doc'lar sonra çevrilecek)
        hedef_dosya.parent.mkdir(parents=True, exist_ok=True)
        hedef_dosya.write_bytes(veri)
        if uzanti == ".doc":
            sayim["doc"] += 1
            continue
        try:
            metin = _metin(veri, uzanti, formul=belge["baslik"] in FORMUL_BASLIK)   # formüllü belgede formül metni
        except Exception as hata:                                   # bozuk / şifreli dosya: atla, rapora yaz
            gunluk(f"  okunamadı {belge['id']}/{ad}: {type(hata).__name__}")
            sayim["hata"] += 1
            continue
        if metin is None:
            sayim["diger"] += 1
            continue
        ust = (f"BAŞLIK: {belge['baslik']}\nKONU: {belge.get('konu')}\nBELGE: {belge['ad']}\nDOSYA: {ad}\n"
               f"RG: {belge.get('rg_tarih')} / {belge.get('rg_sayi')}\nKAYNAK: "
               f"{belge.get('url') or KOK + '/DokumanDownload.aspx?DokumanID=' + belge['id']}\n{'=' * 60}\n")
        (METIN / f"{belge['id']}__{i}.txt").write_text(ust + metin, encoding="utf-8")
        sayim["metin"] += 1
    return sayim


def metinleri_yenile():
    """metin/ altındaki .docx kaynaklı metinleri diskteki Word dosyalarından YENİDEN üretir (ağ yok, ücretsiz).
    Metin çıkarıcı değişince kullanılır (ör. tabloların belgedeki yerinde kalması). Başlık bilgisi korunur.
    Döner: (yenilenen, değişen)."""
    yenilenen = degisen = 0
    for yol in sorted(METIN.glob("*.txt")):
        ust, ayirici, eski = yol.read_text(encoding="utf-8").partition("=" * 60 + "\n")
        dosya = next((s[7:].strip() for s in ust.splitlines() if s.startswith("DOSYA: ")), "")
        kaynak = ACIK / yol.stem.split("__")[0] / Path(dosya).with_suffix(".docx").name   # .doc ise Word ile çevrilmiş hâli
        if not ayirici or Path(dosya).suffix.lower() not in (".docx", ".doc") or not kaynak.exists():
            continue
        baslik = next((s[8:].strip() for s in ust.splitlines() if s.startswith("BAŞLIK: ")), "")   # belge başlığı (formül kararı)
        yeni = _metin(kaynak.read_bytes(), ".docx", formul=baslik in FORMUL_BASLIK)
        yenilenen += 1
        if yeni != eski:
            yol.write_text(ust + ayirici + yeni, encoding="utf-8")
            degisen += 1
    return yenilenen, degisen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sinir", type=int, help="deneme: sadece ilk N başlık")
    ap.add_argument("--metin-yenile", action="store_true", help="diskteki Word dosyalarından metinleri yeniden üret")
    ap.add_argument("--bekle", type=float, default=1.5, help="istekler arası saniye")
    a = ap.parse_args()
    if a.metin_yenile:                                              # sadece metinleri yeniden üret (ağ yok)
        print("Yenilenen / değişen metin:", metinleri_yenile())
        return
    for klasor in (CIKTI, DOSYA, ACIK, METIN):
        klasor.mkdir(parents=True, exist_ok=True)
    bas = time.time()
    gunluk(f"Başladı (bekleme {a.bekle} sn{', deneme: ' + str(a.sinir) + ' başlık' if a.sinir else ''}).")
    belgeler = katalog_yap(a.bekle, a.sinir)
    tekil = list({b["id"]: b for b in belgeler}.values())           # aynı belge birden çok başlıkta olabilir
    gunluk(f"Katalog: {len(belgeler)} kayıt, {len(tekil)} farklı belge.")
    toplam = {"metin": 0, "doc": 0, "diger": 0, "hata": 0, "inmedi": 0}
    for i, b in enumerate(tekil, 1):
        yol = indir(b, a.bekle)
        if yol is None:
            toplam["inmedi"] += 1
            gunluk(f"  inmedi: {b['id']} {b['ad'][:70]}")
            continue
        for k, v in ac_ve_oku(b, yol).items():
            toplam[k] += v
        if i % 25 == 0:
            gunluk(f"{i}/{len(tekil)} belge işlendi; {toplam}")
    boyut = sum(p.stat().st_size for p in DOSYA.glob("*")) / 1e6
    rapor = (f"MEVZUAT İNDİRME RAPORU ({datetime.now():%Y-%m-%d %H:%M})\n"
             f"Süre: {(time.time() - bas) / 60:.1f} dk\n"
             f"Katalog: {len(belgeler)} kayıt, {len(tekil)} farklı belge (sürümler dahil)\n"
             f"İndirilen dosya: {len(list(DOSYA.glob('*')))} ({boyut:.1f} MB)\n"
             f"Metne çevrilen parça (.docx/.pdf): {toplam['metin']}\n"
             f"Eski Word (.doc), çevrilmedi, acik/ altında saklandı: {toplam['doc']}\n"
             f"Diğer biçim: {toplam['diger']} | Okunamayan: {toplam['hata']} | İnmeyen: {toplam['inmedi']}\n"
             f"Ayrıntı: {CIKTI / 'gunluk.txt'}\n")
    (CIKTI / "rapor.txt").write_text(rapor, encoding="utf-8")
    gunluk("Bitti.\n" + rapor)


if __name__ == "__main__":
    main()
