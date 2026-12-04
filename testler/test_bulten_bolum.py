"""Bülten okuyucu bölüm başlıkları (2026-12-04): 13(b)/1, bölünmüş başlık, KİK yazım hatası, bilinmeyen başlık.
Model yok. PDF testleri dosya yoksa atlanır (PDF'ler git dışında)."""
import collections                                                  # tekrar sayımı için
from pathlib import Path                                            # PDF var mı bakmak için

import pytest

import bulten

KLASOR = Path("belgeler/bulten")                                    # bülten PDF'leri (git dışı)
B13_ILAN = "13(b)/1 KAPSAMINDAKİ İHALE İLANLARI"
B13_IPTAL = "13(b)/1 KAPSAMINDAKİ İHALE İPTAL İLANLARI"
B13_SONUC = "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI"
MUNFERIT = "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI"

# Saf metin: başlık + "N.1. ... BÜLTENİ" işareti + başlığın ikinci kopyası (PDF'te hep böyle) + ilanlar
METIN = """
2. İHALE İLANLARI
2.1. HİZMET ALIMI İHALELERİ BÜLTENİ
2. İHALE İLANLARI
1.   2024/111       TEMİZLİK HİZMETİ
3. İhale dokümanı EKAP üzerinden görülebilir.
4. 13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ
İLANI
4.1. HİZMET ALIMI İHALELERİ BÜLTENİ – Sonuç İlanları
4. 13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT
SÖZLEŞME SONUÇLARININ İLANI

4.1. HİZMET ALIMI İHALELERİ BÜLTENİ – Sonuç İlanları
1.   2024/222       YEMEK HİZMETİ
5. İHLE İLANLARI
5.1. MAL ALIMI İHALELERİ BÜLTENİ
1.   2024/333       KIRTASİYE
6. YENİ BİR BÖLÜM
6.1. MAL ALIMI İHALELERİ BÜLTENİ
1.   2024/444       ÇİMENTO
"""


def _ad(konum):
    """METIN'deki bir konumdan önceki son bölüm adı."""
    once = [ad for k, ad in bulten.bolumleri_bul(METIN) if k < konum]
    return once[-1] if once else None


def test_tam_baslik_ve_isaret():
    adlar = [ad for _, ad in bulten.bolumleri_bul(METIN)]
    assert adlar[0] == "İHALE İLANLARI"                              # sondaki boşluk atılır
    assert "İhale dokümanı" not in " ".join(adlar)                  # ilan içindeki "3. ..." maddesi başlık değil
    assert "13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI" in adlar   # iki satır birleşir


def test_ilanlar_dogru_bolumde():
    assert _ad(METIN.index("2024/111")) == "İHALE İLANLARI"
    assert _ad(METIN.index("2024/222")).startswith("13(b)/1 KAPSAMINDAKİ ÇERÇEVE")
    assert _ad(METIN.index("2024/333")) == "İHALE İLANLARI"          # KİK yazım hatası "İHLE" açık eşlemeyle düzelir
    assert _ad(METIN.index("2024/444")) == "BİLİNMEYEN: YENİ BİR BÖLÜM"   # önceki bölüme SESSİZCE atanmaz


def test_kontrol_bilinmeyen_ve_tekrar():
    temiz = [{"ilan_turu": "İHALE İLANLARI", "sira": 1}, {"ilan_turu": "İHALE İLANLARI", "sira": 2}]
    assert bulten.kontrol_et(temiz) == []
    tekrar = temiz + [{"ilan_turu": "İHALE İLANLARI", "sira": 2}]
    assert any("tekrar" in h for h in bulten.kontrol_et(tekrar))
    bilinmeyen = [{"ilan_turu": "BİLİNMEYEN: X", "sira": 1}]
    assert any("bilinmeyen" in h.lower() for h in bulten.kontrol_et(bilinmeyen))
    bos = [{"ilan_turu": "BİLİNMİYOR", "sira": 1}]                   # başlıktan önce gelen ilan
    assert bulten.kontrol_et(bos) != []


def test_bilinen_basliklar():
    for ad in (B13_ILAN, B13_IPTAL, B13_SONUC, MUNFERIT, "İHALE İLANLARI", "İSTİSNA SONUÇLARININ İLANLARI",
               "KAPSAM DIŞI SATIŞ İHALELERİNİN İLANI"):
        assert ad in bulten.BILINEN


def _oku(ad):
    yol = KLASOR / f"{ad}.pdf"
    if not yol.exists():
        pytest.skip(f"{yol} yok (PDF'ler git dışında)")
    bilgi, kayitlar = bulten.bulteni_oku(yol)
    assert bilgi["bolum_sorunlari"] == []                          # ikinci ağ: kaçan başlık yok
    return kayitlar


def _tekrarsiz(kayitlar):
    c = collections.Counter((k["ilan_turu"], k["sira"]) for k in kayitlar)
    assert [a for a, n in c.items() if n > 1] == []
    assert bulten.kontrol_et(kayitlar) == []


def test_pdf_13b_ilan():
    k = _oku("BULTEN_01082024_HIZMET")
    _tekrarsiz(k)
    tur = {r["ikn"]: r["ilan_turu"] for r in k}
    assert tur["2024/1001549"] == B13_ILAN
    assert tur["2024/870163"] == B13_IPTAL
    assert "ÇERÇEVE ANLAŞMA İHALE İPTAL İLANLARI" not in tur.values()   # bu bültende gerçek çerçeve iptali yok


def test_pdf_13b_sonuc():
    k = _oku("BULTEN_01082024_HIZMET_SONUC")
    _tekrarsiz(k)
    tur = {r["ikn"]: r["ilan_turu"] for r in k}
    assert tur["2023/1208917"] == B13_SONUC                         # 13(b)/1 bölümünün ilk ilanı
    assert MUNFERIT not in tur.values()                              # bu bültende münferit bölümü boş


def test_pdf_ihle_yazim_hatasi():
    k = _oku("BULTEN_15042025_MAL")
    _tekrarsiz(k)
    assert not any(r["ilan_turu"].startswith("BİLİNMEYEN") for r in k)


def test_dosya_adi_kontrolu():
    ilan = {"tur": "Mal", "sonuc": False}
    assert bulten.dosya_kontrol("BULTEN_03062025_MAL.pdf", ilan) == []
    assert bulten.dosya_kontrol("BULTEN_03062025_MAL_SONUC.pdf", ilan) != []     # ad sonuç, içerik ilan
    assert bulten.dosya_kontrol("BULTEN_03062025_HIZMET.pdf", ilan) != []        # ad hizmet, içerik mal
    assert bulten.dosya_kontrol("BULTEN_03062025_MAL.pdf", {"tur": "Mal", "sonuc": True}) != []


def test_pdf_sayfa_basligi_yanlis_sonuc():
    """KİK 03.06.2025 mal İLAN bülteninin sayfa başlıklarına "– Sonuç İlanları" yazmış: tür bölümlerden okunur."""
    yol = KLASOR / "BULTEN_03062025_MAL.pdf"
    if not yol.exists():
        pytest.skip(f"{yol} yok")
    bilgi, k = bulten.bulteni_oku(yol)
    assert bilgi["sonuc"] is False
    assert bulten.dosya_kontrol(yol.name, bilgi) == []
    _tekrarsiz(k)
    assert sum(r["ilan_turu"] == "İHALE İLANLARI" for r in k) == 113             # eski okuma sonuç tablosuna 113 yazmıştı


# ---------- veri.dosyayi_yeniden_yaz / sayı doğrulaması (test veritabanı ihale_veri_test) ----------
import veri                                                         # noqa: E402

BILGI = {"bulten_tarihi": "2025-06-03", "tur": "Mal", "sonuc": True}


def _k(sira, ilan_turu="İHALE SONUÇLARININ İLANLARI", **e):
    return {**BILGI, "sira": sira, "ikn": f"2025/{sira}", "ilan_turu": ilan_turu, **e}


def _say(tablo):
    return veri.sorgu(f"SELECT COUNT(*) FROM {tablo} /* sira: tekil */")[0][0]


def test_yeniden_yaz_eskiyi_siler(iki_kaynak):
    iki_kaynak("postgres")
    eski = [_k(1), _k(2), _k(1, "İHALE İLANLARI"), _k(2, "İHALE İPTAL İLANLARI")]   # yanlış tabloya yazılmış ilanlar dahil
    veri.dosyayi_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", eski, BILGI)
    sonuc = veri.dosyayi_yeniden_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", [_k(1), _k(2), _k(3)], BILGI)
    assert sonuc == {"silinen": 4, "yazilan": 3}
    assert _say("sonuclar") == 3
    assert veri.sorgu("SELECT kayit FROM islenen_dosyalar /* sira: tekil */") == [(3,)]


def test_yeniden_yaz_isaret_bayragi(iki_kaynak):
    iki_kaynak("postgres")
    veri.dosyayi_yaz("BULTEN_03062025_MAL.pdf", "sonuclar", [_k(1, "İHALE İLANLARI")], BILGI)   # eski hata: sonuc=1
    ilan = {**BILGI, "sonuc": False}
    veri.dosyayi_yeniden_yaz("BULTEN_03062025_MAL.pdf", "ilanlar", [{**_k(1, "İHALE İLANLARI"), "sonuc": False}], ilan)
    assert veri.sorgu("SELECT sonuc, kayit FROM islenen_dosyalar /* sira: tekil */") == [(0, 1)]
    assert _say("ilanlar") == 1


def test_sayi_tutmazsa_geri_alinir(iki_kaynak):
    iki_kaynak("postgres")
    veri.dosyayi_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", [_k(1), _k(2)], BILGI)
    with pytest.raises(ValueError):                                 # aynı anahtar iki kez: biri ötekinin üstüne yazılır
        veri.dosyayi_yeniden_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", [_k(1), _k(1), _k(3)], BILGI)
    assert _say("sonuclar") == 2                                    # hiçbir şey değişmedi
    assert veri.sorgu("SELECT kayit FROM islenen_dosyalar /* sira: tekil */") == [(2,)]
    with pytest.raises(ValueError):                                 # yeni dosyada da aynı kontrol
        veri.dosyayi_yaz("BULTEN_04062025_MAL_SONUC.pdf", "sonuclar",
                         [{**_k(1), "bulten_tarihi": "2025-06-04"}] * 2, {**BILGI, "bulten_tarihi": "2025-06-04"})
    assert _say("sonuclar") == 2


# ---------- İkinci ağ: tanınmayan başlık biçimi SESSİZCE önceki bölüme gitmesin (inceleme ajanı, 2026-12-04) ----------
SABLON = """
2. İHALE İLANLARI
2.1. HİZMET ALIMI İHALELERİ BÜLTENİ
2. İHALE İLANLARI
1.   2024/111       TEMİZLİK HİZMETİ
3. ÇERÇEVE ANLAŞMA İHALE İPTAL İLANLARI
3.1. HİZMET ALIMI İHALELERİ BÜLTENİ
3. ÇERÇEVE ANLAŞMA İHALE İPTAL İLANLARI
{BASLIK}
5.   2024/555       YEMEK
"""
B13 = "4. 13(b)/1 KAPSAMINDAKİ İHALE İLANLARI"
VARYANTLAR = {
    "isaret noktasız": f"{B13}\n4.1 HİZMET ALIMI İHALELERİ BÜLTENİ\n1.   2024/444       X",
    "3 devam satırı": "4. 13(b)/1\nKAPSAMINDAKİ\nİHALE\nİLANLARI\n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ\n1.   2024/444       X",
    "küçük harf": "4. 13(b)/1 Kapsamındaki İhale İlanları\n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ\n1.   2024/444       X",
    "işaret yok": f"{B13}\n1.   2024/444       X",
}


def test_ikinci_ag_normal_temiz():
    metin = SABLON.replace("{BASLIK}", f"{B13}\n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ\n{B13}\n1.   2024/444       X")
    assert bulten.bolum_denetimi(metin) == []
    assert bulten.bolum_denetimi(METIN) == []                       # bölünmüş başlık + kopyası, İHLE
    crlf = metin.replace("\n", "\r\n")                              # Windows satır sonu: aynı sonuç
    assert bulten.bolumleri_bul(crlf) and bulten.bolum_denetimi(crlf) == []
    assert [a for _, a in bulten.bolumleri_bul(crlf)] == [a for _, a in bulten.bolumleri_bul(metin)]


@pytest.mark.parametrize("ad", VARYANTLAR)
def test_ikinci_ag_kacan_baslik(ad):
    assert bulten.bolum_denetimi(SABLON.replace("{BASLIK}", VARYANTLAR[ad])) != [], ad


def test_ikinci_ag_ilan_maddesi_baslik_degil():
    """İlan metnindeki küçük harfli numaralı maddeler aday sayılmaz (yanlış red olmasın)."""
    metin = SABLON.replace("{BASLIK}", "4. İhaleye katılabilme şartları ve istenilen belgeler\n4.1. İsteklilerin ...")
    assert bulten.bolum_denetimi(metin) == []


def test_bolunmus_baslik_arasinda_bos_satir():
    """Sayfa üst bilgisi bölünmüş başlığın arasına düşerse UST_BILGI.sub boş satır bırakır: başlık yine tanınır."""
    metin = SABLON.replace("{BASLIK}", "4. 13(b)/1 KAPSAMINDAKİ İHALE\n\nİLANLARI\n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ\n"
                                       "1.   2024/444       X")
    assert bulten.bolum_denetimi(metin) == []
    once = [a for k, a in bulten.bolumleri_bul(metin) if k < metin.index("2024/444")]
    assert once[-1] == B13[3:]                                      # numarasız tam ad


def test_kontrol_sifir_kayit_ve_sira_boslugu():
    assert any("kayıt yok" in h for h in bulten.kontrol_et([]))      # hiç kayıt okunmadı: biçim değişmiş olabilir
    bosluk = [{"ilan_turu": "İHALE İLANLARI", "sira": s} for s in (1, 2, 4)]   # 3 okunamadı (kalıp kaçırdı)
    assert any("sıra" in h for h in bulten.kontrol_et(bosluk))
    bas = [{"ilan_turu": "İHALE İLANLARI", "sira": s} for s in (2, 3)]   # 1'den başlamıyor
    assert any("sıra" in h for h in bulten.kontrol_et(bas))
    iki_bolum = [{"ilan_turu": "İHALE İLANLARI", "sira": 1}, {"ilan_turu": "İHALE İPTAL İLANLARI", "sira": 1},
                 {"ilan_turu": "İHALE İLANLARI", "sira": 2}]
    assert bulten.kontrol_et(iki_bolum) == []


def test_yeniden_yaz_bos_liste_reddedilir(iki_kaynak):
    iki_kaynak("postgres")
    veri.dosyayi_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", [_k(1), _k(2)], BILGI)
    with pytest.raises(ValueError):
        veri.dosyayi_yeniden_yaz("BULTEN_03062025_MAL_SONUC.pdf", "sonuclar", [], BILGI)
    assert _say("sonuclar") == 2


def test_eski_munferit_adi_rekabetli():
    """SQLite arşivi (ve yeniden okuma öncesi PostgreSQL) eski kesik adı tutuyor: araçlardan düşmesin."""
    import araclar
    eski = "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME"
    assert eski in araclar.REKABETLI and araclar.ALIM_TURLERI[eski] == "İhale (13/b-1)"


# KİK PDF metninde görülen bozuk ilk başlık + hemen ardından tanınan kopya (2026-12-04 tam tarama): yanlış alarm olmasın
ONCEKI = "3. İHALE DÜZELTME İLANLARI\n3.1. YAPIM İŞLERİ İHALELERİ BÜLTENİ\n1.   2024/1       X\n"
BOZUK_ILK = {
    "işaret noktasız (12092024_YAPIM)": "4. İHALE İPTAL İLANLARI \n41. YAPIM İŞLERİ İHALELERİ BÜLTENİ \n"
                                       "4. İHALE İPTAL İLANLARI \n \n4.1. YAPIM İŞLERİ İHALELERİ BÜLTENİ \n",
    "yapışık (27112025_HIZMET)": "4. İHALE İPTAL İLANLARI1. HİZMET ALIMI İHALELERİ BÜLTENİ \n4. İHALE İPTAL İLANLARI \n"
                                "4.1. HİZMET ALIMI İHALELERİ BÜLTENİ \n",
    "kesik (15112024_MAL)": "L İLANLARI \n4.1. MAL ALIMI İHALELERİ BÜLTENİ \n4. İHALE İPTAL İLANLARI \n \n"
                           "4.1. MAL ALIMI İHALELERİ BÜLTENİ \n",
    "kesik iki satır (16112026_HIZMET)": "4.\nALE İPTAL İLANLARI \n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ \n"
                                        "4. İHALE İPTAL İLANLARI \n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ \n",
    "Dizin yapışık (25122025_HIZMET_SONUC)": "Dizin4. İHALE İPTAL İLANLARI \n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ \n"
                                            "4. İHALE İPTAL İLANLARI \n4.1. HİZMET ALIMI İHALELERİ BÜLTENİ \n",
}


@pytest.mark.parametrize("ad", BOZUK_ILK)
def test_bozuk_ilk_baslik_kopya_karsilar(ad):
    metin = ONCEKI + BOZUK_ILK[ad] + "1.   2024/2       Y\n"
    assert bulten.bolum_denetimi(metin) == [], ad
    once = [a for k, a in bulten.bolumleri_bul(metin) if k < metin.index("2024/2")]
    assert once[-1] == "İHALE İPTAL İLANLARI", ad


def test_bozuk_ilk_baslik_arada_ilan_varsa_sorun():
    """Kopya ancak ARADA İLAN YOKSA karşılar: tanınmayan işaretten sonra ilan geliyorsa o ilan yanlış bölümde."""
    metin = ONCEKI + "L İLANLARI \n4.1. MAL ALIMI İHALELERİ BÜLTENİ \n1.   2024/2       Y\n" \
                     "4. İHALE İPTAL İLANLARI \n4.1. MAL ALIMI İHALELERİ BÜLTENİ \n1.   2024/3       Z\n"
    assert bulten.bolum_denetimi(metin) != []
