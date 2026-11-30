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


def _metin(veri, uzanti):
    """Word (.docx) ya da PDF baytlarından düz metin. Tablolar da alınır. Desteklenmeyen biçimde None."""
    if uzanti == ".docx":
        belge = Document(io.BytesIO(veri))
        parcalar = []
        for oge in belge.element.body.iterchildren():               # BELGEDEKİ SIRAYLA: tablo ait olduğu maddenin içinde kalır
            if oge.tag.endswith("}p"):                              # paragraf
                parcalar.append(Paragraph(oge, belge).text)
            elif oge.tag.endswith("}tbl"):                          # tablo: satır satır, hücreler " | " ile
                for satir in Table(oge, belge).rows:
                    hucreler = []
                    for h in satir.cells:
                        if not hucreler or h.text.strip() != hucreler[-1]:   # birleştirilmiş hücre tekrar yazılmasın
                            hucreler.append(h.text.strip())
                    parcalar.append(" | ".join(hucreler))
        return "\n".join(parcalar)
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
            metin = _metin(veri, uzanti)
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
        yeni = _metin(kaynak.read_bytes(), ".docx")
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
