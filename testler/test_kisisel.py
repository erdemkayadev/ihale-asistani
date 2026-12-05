"""Kişisel veri maskeleme testleri (ücretsiz, model yok)."""
import kisisel                                                       # test edilen modül

M = kisisel.MASKE                                                    # "[kişisel veri gizlendi]"


def test_ilgili_personel_satiri():
    # EKAP standart satırının değeri satır sonuna kadar gizlenir, sonraki satır kalır
    assert kisisel.maskele("e) İlgili personelinin adı, soyadı ve unvanı: Bayram Can KARAHAN- İnşaat Mühendisi\n1.2. İstekliler") \
        == f"e) İlgili personelinin adı, soyadı ve unvanı: {M}\n1.2. İstekliler"
    # zeyilname fark belgesindeki yazım ("Personelin Adı Soyadı")
    assert kisisel.maskele("İlgili Personelin Adı Soyadı ve unvanı: Hayati GÜNGÖR (Müdür Yrd.)") \
        == f"İlgili Personelin Adı Soyadı ve unvanı: {M}"


def test_bos_personel_satiri_dokunulmaz():
    # değer yoksa hiçbir şey değişmez (sonraki satır yutulmaz)
    metin = "e) İlgili personelinin adı, soyadı ve unvanı:\n1.2. İstekliler"
    assert kisisel.maskele(metin) == metin


def test_tc_kimlik():
    assert kisisel.tc_gecerli("10000000146")                         # kontrol haneleri tutuyor
    assert not kisisel.tc_gecerli("12345678901")                     # tutmuyor
    assert kisisel.maskele("TC: 10000000146.") == f"TC: {M}."
    assert kisisel.maskele("Tutar 12345678901 TL") == "Tutar 12345678901 TL"   # geçersiz: tutar sayılır


def test_cep_telefonu():
    for t in ["0532 123 45 67", "05321234567", "+90 532 123 45 67", "0 (532) 123-45-67", "532.123.45.67", "0532-123-4567"]:
        assert kisisel.maskele(f"Tel: {t} ara") == f"Tel: {M} ara", t


def test_maskelenmeyenler():
    for s in ["İKN: 2026/2252202", "0 312 123 45 67", "Vergi no 1234567890", "Vergi no 5321234567",
              "Faks: 2123843425", "c) Telefon numarası:02123843400", "Bedel: 532.123.456,78 TL", "5.321.234.567 TL"]:
        assert kisisel.maskele(s) == s, s


def test_eposta():
    assert kisisel.maskele("e-posta: ali.veli@gmail.com;") == f"e-posta: {M};"
    assert kisisel.maskele("bilgi@meb.gov.tr") == M


def test_personel_yazim_cesitleri():
    # gerçek EKAP paketlerinde (10/12) görülen yazımlar: büyük harf, "Ünvanı", unvansız, "ve"siz
    for bas in ["ç) İlgili Personelinin Adı, Soyadı ve Ünvanı:", "e) İLGİLİ PERSONELİNİN ADI, SOYADI VE ÜNVANI:",
                "İlgili personelin adı soyadı:", "İlgili Personelin Adı Soyadı Unvanı:", "İlgili personelin adı-soyadı ve unvanı :"]:
        assert kisisel.maskele(f"{bas} Murat OZULU(Şube Müd.)\n1.2. x") == f"{bas} {M}\n1.2. x", bas


def test_personel_degeri_alt_satirda():
    # EKAP zeyilname fark tablosu (gerçek 2025_990011): başlık ':'siz, ad boş satırdan sonra
    metin = "1.1\nİlgili Personelin Adı Soyadı ve unvanı\n\nBerrin ÇAM (Tıbbi Sekreter)\n\nİhale Tarihi"
    assert kisisel.maskele(metin) == f"1.1\nİlgili Personelin Adı Soyadı ve unvanı\n\n{M}\n\nİhale Tarihi"
    # tablo hücresi ayracı
    assert kisisel.maskele("İlgili personelin adı, soyadı ve unvanı | Ahmet YILMAZ") == \
        f"İlgili personelin adı, soyadı ve unvanı | {M}"
    # ':'siz başlığın ardından numaralı satır geliyorsa (değer yok) dokunulmaz
    metin = "İlgili Personelin Adı Soyadı ve unvanı\n1.2. İstekliler"
    assert kisisel.maskele(metin) == metin


def test_tc_ve_cep_bitisik_yazim():
    assert kisisel.maskele("T.C. Kimlik No: 10000000146, doğum yeri") == f"T.C. Kimlik No: {M}, doğum yeri"
    assert kisisel.maskele("T.C.10000000146") == f"T.C.{M}"
    assert kisisel.maskele("Tel.0532 123 45 67") == f"Tel.{M}"
    assert kisisel.maskele("Tutar 10000000146,50 TL") == "Tutar 10000000146,50 TL"   # ondalıklı tutar TC değil
    assert kisisel.maskele("1.10000000146") == "1.10000000146"        # sayı içinde


def test_personel_diger_ayraclar():
    assert kisisel.maskele("İlgili personelin adı, soyadı ve unvanı:\nAhmet Yılmaz") == \
        f"İlgili personelin adı, soyadı ve unvanı:\n{M}"
    b = "İlgili personelin adı, soyadı, unvanı (ihale yetkilisi tarafından belirlenen):"
    assert kisisel.maskele(f"{b} Ahmet Yılmaz") == f"{b} {M}"
    assert kisisel.maskele("e) İlgili personelin adı soyadı ve unvanı;  Ahmet Yılmaz") == \
        f"e) İlgili personelin adı soyadı ve unvanı; {M}"


def test_personel_cumle_icinde_yanlis_pozitif_yok():
    # gerçek 2026_2416444 teknik şartnamesi: cümle içinde geçen ifade, alt satır kişisel veri değil
    metin = ("sıra ilgili personelin adı ve soyadı en az 15 punto büyüklüğünde yazılacaktır. İdare, görevli kar-\n"
             "tının ön yüzünde soyadının ise en az 15 punto olmasını ister.")
    assert kisisel.maskele(metin) == metin
