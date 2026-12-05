"""Kişisel veri maskeleme (KVKK). Yüklenen belgenin metni modele, vektöre ve veritabanına gitmeden önce buradan geçer.
Gizlenenler: EKAP'taki "İlgili personelin adı, soyadı ve unvanı" değeri, geçerli TC kimlik no, cep telefonu, e-posta.
Gizlenmeyenler: idare adı/adresi, kurumsal sabit telefon ve faks, firma unvanı, İKN, tutar, tarih, vergi no."""
import re                                                            # desen eşleştirme

MASKE = "[kişisel veri gizlendi]"                                    # gizlenen verinin yerine yazılan metin
_I = "[ıiIİ]"                                                        # Türkçe ı/i büyük-küçük dört biçim (IGNORECASE İ'yi tutmaz)

PERSONEL = re.compile(                                               # EKAP Madde 1.1 e) satırı: değer satır sonuna kadar
    rf"({_I}lg{_I}l{_I}\s+personel\w*\s+ad{_I}(?![a-zçğıöşü])[^:\n]{{0,40}}?:)[ \t]*(\S[^\n]*)",   # "Adı, Soyadı ve Ünvanı:"
    re.IGNORECASE)                                                   # yazım çeşitleri: unvansız, "ve"siz, büyük harf
TC = re.compile(r"(?<![\d.,/])[1-9]\d{10}(?![\d,])")                  # 11 haneli aday; kontrol hanesiyle süzülür
_AYRAC = r"[ \t.-]"                                                  # telefon hane grupları arasındaki ayraç
CEP = re.compile(                                                    # cep telefonu: önekli (0 / +90) ya da ayraçlı 5xx
    rf"(?<![\w/.,+])(?:(?:\+90|0){_AYRAC}?\(?5\d{{2}}\)?{_AYRAC}?\d{{3}}{_AYRAC}?\d{{2}}{_AYRAC}?\d{{2}}"
    rf"|\(?5\d{{2}}\)?{_AYRAC}\d{{3}}{_AYRAC}\d{{2}}{_AYRAC}\d{{2}})(?!\d|,\d)")
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")                 # e-posta adresi (hepsi gizlenir)


def tc_gecerli(s):
    """TC kimlik numarasının resmî kontrol hanelerini doğrular (rastgele 11 haneli sayı çoğunlukla tutmaz)."""
    if not (len(s) == 11 and s.isdigit() and s[0] != "0"):            # 11 hane, sıfırla başlamaz
        return False
    h = [int(c) for c in s]                                          # haneler
    onuncu = ((h[0] + h[2] + h[4] + h[6] + h[8]) * 7 - (h[1] + h[3] + h[5] + h[7])) % 10   # 10. hane kuralı
    return onuncu == h[9] and sum(h[:10]) % 10 == h[10]             # 11. hane = ilk on hanenin toplamı mod 10


def maskele(metin):
    """Metindeki kişisel verileri MASKE ile değiştirir. Döner: maskeli metin (başka hiçbir şey değişmez)."""
    if not metin:                                                    # boş metin: dokunma
        return metin
    metin = PERSONEL.sub(lambda e: f"{e.group(1)} {MASKE}", metin)   # ilgili personel adı-soyadı-unvanı
    metin = EPOSTA.sub(MASKE, metin)                                 # e-posta (telefondan önce: adres içindeki rakamlar)
    metin = TC.sub(lambda e: MASKE if tc_gecerli(e.group()) else e.group(), metin)   # sadece geçerli TC
    return CEP.sub(MASKE, metin)                                     # cep telefonu
