"""Testler için bellekte sahte EKAP paketi üreten yardımcılar (dosyaya yazmaz)."""
import io                                                            # bellek içi dosya
import zipfile                                                       # zip üretimi
from pathlib import Path                                             # örnek şartname yolu

KOK = Path(__file__).resolve().parent.parent                         # proje kökü
S02 = KOK / "belgeler" / "sartnameler" / "s02_iku_guvenlik.pdf"      # metinli gerçek PDF örneği
S04 = KOK / "belgeler" / "sartnameler" / "s04_dhmi_elektrik.pdf"     # ikinci metinli PDF
S01 = KOK / "belgeler" / "sartnameler" / "s01_tobb_su_aritma.docx"   # gerçek docx


def html(baslik, govde, charset="iso-8859-9", bom=False):
    """EKAP biçiminde (.doc uzantılı) HTML belge baytları."""
    meta = f'<meta http-equiv="Content-Type" content="text/html; charset={charset}"/>' if charset else ""
    metin = (f"<html xmlns:o='urn:schemas-microsoft-com:office:office'><head>{meta}<style>p.MsoNormal{{margin:0}}</style>"
             f"</head><body><p>{baslik}</p>{govde}</body></html>")
    kod = {"iso-8859-9": "iso-8859-9", "windows-1254": "cp1254", None: "utf-8"}.get(charset, "utf-8")
    bayt = metin.encode(kod)
    return (b"\xef\xbb\xbf" + bayt) if bom else bayt


def maddeler(*ikililer):
    """[(no, başlık, gövde)] -> EKAP HTML gövdesi ("Madde N - Başlık" paragrafları)."""
    return "".join(f"<p>Madde {no} - {b}</p><p>{g}</p>" for no, b, g in ikililer)


IDARI = html("ELEKTRONİK ORTAMDA YAPILAN Motorin İHALESİNE AİT İDARİ ŞARTNAME",
             maddeler((1, "İdareye ilişkin bilgiler", "1.1. İdarenin adı: KELKİT İLÇE ÖZEL İDARESİ"),
                      (2, "İhale konusu işe ilişkin bilgiler", "2.1. İşin adı: Motorin alımı"),
                      (3, "İhaleye ilişkin bilgiler", "3.1. İhale usulü: Açık ihale"),
                      (7, "Katılım ve yeterlik kriterleri", "7.1. Katılım ve yeterlik kriterlerine ilişkin istekliler "
                       "tarafından e-teklif kapsamında sunulması gereken bilgi ve belgeler aşağıda sayılmıştır: "
                       "a) Teklif mektubu b) Geçici teminat.")))
SOZLESME = html("Motorin", "<p>MAL ALIMINA AİT SÖZLEŞME TASARISI</p>" +
                maddeler((1, "Sözleşmenin tarafları", "1.1. Bu sözleşme idare ile yüklenici arasında"),
                         (7, "Teminat", "7.1. Kesin teminat sözleşme bedelinin yüzde altısıdır."),
                         (9, "Ödeme", "9.1. Ödeme hakediş ile yapılır.")))
ZEYIL = html("İHTİYAÇ RAPORU", "<p>İDARİ ŞARTNAME</p><table><tr><td>Madde</td><td>Zeyilname Öncesi</td>"
             "<td>Zeyilname Sonrası</td></tr></table>")
ONYET = html("DANIŞMANLIK HİZMETİ ALIMINDA UYGULANACAK ÖN YETERLİK ŞARTNAMESİ",
             maddeler((1, "İdareye ilişkin bilgiler", "1.1 İdare"), (2, "Konu", "x"), (3, "Bilgi", "y")))


def zip_yap(dosyalar):
    """{ad: bayt} -> zip baytları (bellekte, sıkıştırmalı). Değer dict ise iç zip olur."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, icerik in dosyalar.items():
            z.writestr(ad, zip_yap(icerik) if isinstance(icerik, dict) else icerik)
    return tampon.getvalue()


def ekap_paketi(teknik=None):
    """Gerçek EKAP indirmesinin biçimi: dış zip -> {iç IhaleDokumani.zip, teknik şartname, okunmayanlar}."""
    ic = {"ihale_dokumani_2026-1/2026-1_idari_sartname.doc": IDARI,
          "ihale_dokumani_2026-1/2026-1_sozlesme_tasarisi.doc": SOZLESME,
          "ihale_dokumani_2026-1/16433805_IhaleyeKatilimBelgesi.html": b"<html><body>form</body></html>",
          "ihale_dokumani_2026-1/2026-1_Birim_Fiyat_Teklif_Cetveli.docx": S01.read_bytes()}
    dis = {"16433805_IhaleDokumani.zip": ic, "Teknik_Şartname.docx": teknik or S01.read_bytes(),
           "proje.rar": b"Rar!\x1a\x07\x00" + b"x" * 50, "cizim.dwg": b"AC1027" + b"x" * 50, "Thumbs.db": b"\x00" * 20}
    return zip_yap(dis)


def ad_degistir(zip_bayt, eski, yeni_bayt):
    """Zip içindeki ASCII adı ham baytlarla değiştirir (UTF-8 bayraksız Türkçe ad üretmek için; uzunluk aynı olmalı)."""
    assert len(eski.encode()) == len(yeni_bayt)
    return zip_bayt.replace(eski.encode(), yeni_bayt)


def sifreli_yap(zip_bayt, ad):
    """Verilen girdinin şifreli bayrağını (bit 0) yerel ve merkezi başlıkta açar."""
    b = bytearray(zip_bayt)
    adb = ad.encode()
    i = 0
    while True:
        i = b.find(b"PK\x03\x04", i)                                 # yerel başlık
        if i < 0:
            break
        if b[i + 30:i + 30 + len(adb)] == adb:
            b[i + 6] |= 1
        i += 4
    i = 0
    while True:
        i = b.find(b"PK\x01\x02", i)                                 # merkezi dizin
        if i < 0:
            break
        if b[i + 46:i + 46 + len(adb)] == adb:
            b[i + 8] |= 1
        i += 4
    return bytes(b)


def bos_pdf(sayfa=3):
    """Metinsiz (taranmış gibi) PDF baytları."""
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(sayfa):
        w.add_blank_page(width=595, height=842)
    t = io.BytesIO()
    w.write(t)
    return t.getvalue()
