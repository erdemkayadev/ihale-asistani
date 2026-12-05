"""rag + paket entegrasyonu: birleşik belge, önekli etiket, maske, istenen/kart kaynağı (ücretsiz, model yok)."""
import os                                                            # ortam değişkeni
import re                                                            # karakter sayısını yok saymak için
import subprocess                                                    # toplu_kontrol'ü ayrı süreçte koşmak için
import sys                                                           # python yolu
from pathlib import Path                                             # dosya yolları

import kisisel                                                       # maske metni
import rag                                                           # test edilen modül
from testler import paket_yardimci as y                              # sahte paketler

KOK = Path(__file__).resolve().parent.parent                         # proje kökü
UZUN = "Bu maddede ilgili bilgiler ayrıntılı olarak yer almaktadır. "   # madde bulucu 40+ karakter gövde ister


def _hazirla(tmp_path, bayt, ad="paket.zip"):
    yol = tmp_path / ad
    yol.write_bytes(bayt)
    return rag.belge_hazirla(str(yol), ad, vektor=False)


def _etiketler(belge):
    return [b["etiket"] for b in belge["bolumler"]]


def test_s01_s10_degismedi():
    ortam = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=str(KOK))
    cikti = subprocess.run([sys.executable, "toplu_kontrol.py"], cwd=KOK, env=ortam, capture_output=True,
                           text=True, encoding="utf-8").stdout
    karakter = re.compile(r": [\d,]+ karakter, ")                    # maske metin uzunluğunu değiştirir (beklenen tek fark)
    yeni = [karakter.sub(": N karakter, ", s) for s in cikti.splitlines() if not s.startswith(("  Belgeler:", "  Okunmadı:"))]
    taban = [karakter.sub(": N karakter, ", s)
             for s in (KOK / "testler" / "veri" / "toplu_kontrol_taban.txt").read_text(encoding="utf-8").splitlines()]
    assert yeni == taban


def test_paket_etiketleri(tmp_path):
    b = _hazirla(tmp_path, y.ekap_paketi())
    e = _etiketler(b)
    assert "İdari Şartname Madde 7 - Katılım ve yeterlik kriterleri" in e
    assert "Sözleşme Tasarısı Madde 7 - Teminat" in e and "Sözleşme Tasarısı Madde 9 - Ödeme" in e
    assert any(x.startswith("Teknik Şartname (Teknik_Şartname.docx) Madde 7") for x in e)   # s01 docx teknik yerinde
    assert [x["tur"] for x in b["belgeler"]] == ["İdari Şartname", "Sözleşme Tasarısı", "Teknik Şartname"]
    assert [x["ad"] for x in b["okunmayanlar"]] == ["proje.rar", "cizim.dwg"]
    assert {x["belge"] for x in b["bolumler"]} == {"İdari Şartname", "Sözleşme Tasarısı", "Teknik Şartname"}


def test_istenen_idariden(tmp_path):
    b = _hazirla(tmp_path, y.ekap_paketi())
    assert b["istenen"]["etiket"].startswith("İdari Şartname Madde 7") and b["kaynak_turu"] == "İdari Şartname"


def test_istenen_sozlesmeden_alinmaz(tmp_path):
    idari = y.html("X İHALESİNE AİT İDARİ ŞARTNAME", y.maddeler((1, "İdare", UZUN), (2, "İş", UZUN), (3, "Diğer", UZUN)))
    soz = y.html("X", "<p>MAL ALIMINA AİT SÖZLEŞME TASARISI</p>" + y.maddeler(
        (1, "Taraflar", UZUN), (2, "Konu", UZUN), (3, "Katılım ve yeterlik kriterleri", "3.1. Liste:\na) Belge")))
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": idari, "a_sozlesme_tasarisi.doc": soz}))
    assert "Sözleşme Tasarısı Madde 3 - Katılım ve yeterlik kriterleri" in _etiketler(b)   # test boşuna geçmesin
    assert b["istenen"] is None and b["kaynak_turu"] is None


def test_istenen_onyeterlikten(tmp_path):
    idari = y.html("DANIŞMANLIK HİZMETİ ALIMINDA UYGULANACAK İDARİ ŞARTNAME",
                   y.maddeler((1, "İdare", UZUN), (2, "İş", UZUN), (3, "İhaleye girebilmek için gereken belgeler", "3.1. " + UZUN)))
    onyet = y.html("DANIŞMANLIK HİZMETİ ALIMINDA UYGULANACAK ÖN YETERLİK ŞARTNAMESİ", y.maddeler(
        (1, "İdare", UZUN), (2, "İş", UZUN),
        (3, "Katılabilmek için gereken belgeler ve yeterlik kriterleri",
         "3.1. Adaylar aşağıdaki belgeleri sunar:</p><p>a) Teklif mektubu</p><p>b) İş deneyim belgesi")))
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": idari, "a_onyeterlik_idari_sartname.doc": onyet}))
    assert b["kaynak_turu"] == "Ön Yeterlik Şartnamesi" and b["istenen"]["etiket"].startswith("Ön Yeterlik Şartnamesi Madde 3")


def test_kart_metni_idariden(tmp_path, monkeypatch):
    b = _hazirla(tmp_path, y.ekap_paketi())
    giden = []
    monkeypatch.setattr(rag, "_json_iste", lambda talimat, girdi, *a, **k: giden.append(girdi) or {})
    rag.ihale_karti(b)
    assert "İdareye ilişkin bilgiler" in giden[0] and "Sözleşmenin tarafları" not in giden[0] and "Teknik Şartname" not in giden[0]


def test_maske_uygulanir(tmp_path, monkeypatch):
    idari = y.html("X İHALESİNE AİT İDARİ ŞARTNAME", y.maddeler(
        (1, "İdareye ilişkin bilgiler", "e) İlgili personelinin adı, soyadı ve unvanı: Ali VELİ - Mühendis"),
        (2, "İş", "Bu madde ihale konusu işe ilişkin bilgileri içerir. " * 5), (3, "İhale", "İhale usulü açık ihaledir. " * 5)))
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": idari}))
    assert "Ali VELİ" not in b["metin"] and kisisel.MASKE in b["metin"]
    cagri = []
    gercek = kisisel.maskele
    monkeypatch.setattr(kisisel, "maskele", lambda m: cagri.append(1) or gercek(m))
    _hazirla(tmp_path, y.S02.read_bytes(), "s02.pdf")                 # tek PDF yüklemede de maske çalışır
    assert cagri


def test_gercek_etiket_belge_tercihi(tmp_path):
    ortak = "<p>Ödemeler yüklenicinin banka hesabına havale yoluyla yapılacaktır.</p>"
    idari = y.html("X İHALESİNE AİT İDARİ ŞARTNAME", y.maddeler((1, "İdare", UZUN), (2, "İş", UZUN), (3, "Ödeme", UZUN)) + ortak)
    soz = y.html("X", "<p>MAL ALIMINA AİT SÖZLEŞME TASARISI</p>" + y.maddeler((1, "Taraflar", UZUN), (2, "Konu", UZUN),
                                                                            (3, "Ödeme yeri", UZUN)) + ortak)
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": idari, "a_sozlesme_tasarisi.doc": soz}))
    alinti = "Ödemeler yüklenicinin banka hesabına havale yoluyla yapılacaktır."
    assert rag.gercek_etiket(alinti, b, "Sözleşme Tasarısı Madde 3").startswith("Sözleşme Tasarısı Madde 3")
    assert rag.gercek_etiket(alinti, b).startswith("İdari Şartname Madde 3")


def test_kayit_geri_uyum():
    eski = {"ad": "x", "metin": "m", "duz": " m ", "bolumler": [{"etiket": "Madde 1", "metin": "m", "sayfa": 0}],
            "tam": True, "kart": None, "istenen": None}
    b = rag.belge_yukle(eski)
    assert b["okunmayanlar"] == [] and b["belgeler"] == [] and b["kaynak_turu"] is None
    assert rag._bolum_metni(b["bolumler"][0]) == "[Madde 1]\nm"


def test_kayit_yeni_alanlar(tmp_path):
    b = _hazirla(tmp_path, y.ekap_paketi())
    k = rag.belge_kaydi(b)
    assert k["okunmayanlar"] and k["belgeler"] and k["kaynak_turu"] == "İdari Şartname"
    assert rag.belge_yukle(k)["bolumler"][0]["belge"] == "İdari Şartname"


def test_sadece_teknik_zip(tmp_path):
    b = _hazirla(tmp_path, y.zip_yap({"Teknik_Şartname.docx": y.S01.read_bytes()}))
    assert b["kaynak_turu"] is None and b["istenen"]["etiket"].startswith("Teknik Şartname (Teknik_Şartname.docx) Madde 7")


def test_zeyilname_notu(tmp_path):
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": y.IDARI, "ZFarkDok_ZeyilnameFarkDokumani.doc": y.ZEYIL}))
    z = [x for x in b["bolumler"] if x["belge"] == "Zeyilname Farkı"]
    assert z and "güncel hüküm ilgili belgededir" in rag._bolum_metni(z[0])
    assert "güncel hüküm" not in b["metin"]                         # not sadece modele giden bağlamda, belgede değil


def test_kart_dogrulamasi_dosya_adina_bakmaz(tmp_path):
    teknik = y.html("TEKNİK ŞARTNAME", y.maddeler((1, "Genel", "Malzemeler TSE belgeli olacak ve depoya teslim edilecektir. " * 2),
                                                 (2, "Diğer", UZUN), (3, "Son", UZUN)))
    b = _hazirla(tmp_path, y.zip_yap({"a_idari_sartname.doc": y.IDARI, "Ödeme_Planı_teknik.doc": teknik}))
    alinti = "Malzemeler TSE belgeli olacak ve depoya teslim edilecektir."
    assert rag.gercek_etiket(alinti, b).startswith("Teknik Şartname (Ödeme_Planı_teknik.doc)")
    assert not rag._alan_uyuyor_mu("odeme", "Hakediş ile", alinti, b)   # "ödeme" sadece dosya adında


def test_tutarli_deneyim_cumlesi():
    # danışmanlık ön yeterlik (gerçek 2026_1942505): oran yerine TL tutarı, "teklif edilen bedel" yok
    c = ("Aday tarafından 200.000.000 TRY (Türk Lirası) 'den, az olmamak üzere, ihale konusu iş veya benzer işlere ait tek "
         "sözleşmeye ilişkin iş deneyimini gösteren belgelerin sunulması gerekir.")
    istenen = {"etiket": "Ön Yeterlik Şartnamesi Madde 8", "maddeler": [
        {"bent": "8.2.1 d)", "metin": "Devredilen işlerde ilk sözleşme bedelinin en az % 80'inin gerçekleştirilmesi. " + c,
         "kisa": "x"}]}
    assert [x["metin"] for x in rag._oran_cumleleri(istenen)] == [c]


def test_tek_dosya_belge_adi_gecici_ad_degil(tmp_path):
    b = _hazirla(tmp_path, y.IDARI, "tmpdv5kz088.doc")               # app/API diske geçici adla yazar
    b2 = rag.belge_hazirla(str(tmp_path / "tmpdv5kz088.doc"), "Motorin İdari.doc", vektor=False)
    assert [x["ad"] for x in b2["belgeler"]] == ["Motorin İdari.doc"] and b["belgeler"][0]["tur"] == "İdari Şartname"


def test_liste_ozeti_virgullu_onek(monkeypatch):
    belge = {"istenen": {"etiket": "Teknik Şartname (Ek, 2.pdf) Madde 7 - Katılım, Sayfa 3",
                         "maddeler": [{"bent": "a)", "metin": "Teklif mektubu", "kisa": "Teklif mektubu"}]}}
    assert "(Teknik Şartname (Ek, 2.pdf) Madde 7 - Katılım)" in rag.liste_ozeti(belge)


def test_oran_cumlesi_noktasiz_ayrilir():
    # zorlayıcı Ö2: EKAP yapım metninde "...değerlendirilir İstekli tarafından teklif edilen bedelin % 70'inden az olmamak..."
    # (arada nokta yok) -> ilk dayanak %80 kuralı görünüyordu; asıl oran cümlesi ayrı ve ÖNDE olmalı
    istenen = {"etiket": "İdari Şartname Madde 7", "maddeler": [
        {"bent": "7.3.1", "kisa": "x", "metin": "İsteklinin benzer işlere ilişkin deneyimini gösteren belgeleri sunması zorunludur."},
        {"bent": "7.3.1 d)", "kisa": "x", "metin":
         "Devredilen işlerde ilk sözleşme bedelinin en az % 80'inin gerçekleştirilmesi şartıyla geçici kabulü yapılan, "
         "işlere ilişkin deneyimini gösteren belgeleri sunması zorunludur. Geçici kabul tarihi veya gerçekleşme oranının "
         "toplam sözleşme bedelinin en az % 80ine ulaştığı tarihin, ilk ilan veya davet tarihi ile ihale tarihi arasında "
         "olduğu işler de bu kapsamda değerlendirilir İstekli tarafından teklif edilen bedelin % 70'inden az olmamak üzere, "
         "ihale konusu iş veya benzer işlere ait tek sözleşmeye ilişkin iş deneyimini gösteren belgelerin sunulması gerekir."}]}
    durum, bentler = rag.is_deneyim_durumu(istenen)
    assert durum == "isteniyor" and bentler[0]["metin"].startswith("İstekli tarafından teklif edilen bedelin % 70")


def test_danismanlik_tutar_cumlesi_once():
    # zorlayıcı Ö1: 200.000.000 TRY şartı 6. sıradaydı; liste_ozeti/deneyim_tamamla ilk 2'yi gösteriyor
    c = ("Aday tarafından 200.000.000 TRY (Türk Lirası) 'den, az olmamak üzere, ihale konusu iş veya benzer işlere ait tek "
         "sözleşmeye ilişkin iş deneyimini gösteren belgelerin sunulması gerekir.")
    istenen = {"etiket": "Ön Yeterlik Şartnamesi Madde 8", "maddeler": [
        {"bent": "8.2.1 b)", "kisa": "x", "metin": "İlk ilan veya davet tarihinden geriye doğru son onbeş yıl içinde kabul "
         "işlemleri tamamlanan işlerde ilk sözleşme bedelinin en az % 80'i oranında denetlenen işlerle ilgili iş deneyimini gösteren belgeler"},
        {"bent": "8.2.1 d)", "kisa": "x", "metin": "Devredilen işlerde % 80. sunması zorunludur. " + c}]}
    _, bentler = rag.is_deneyim_durumu(istenen)
    assert bentler[0]["metin"] == c


def test_madde_tamamla_numarasiz_alinti():
    # Luna ui_testi s04: model alıntıyı "20.1." öneki olmadan kopyaladı -> "Madde 20" kaldı; numara belgeden bulunmalı
    import ajan
    b = rag.belge_hazirla(str(y.S04), "s04.pdf", vektor=False)
    al = [{"etiket": "Madde 20 - Kısmi teklif verilmesi, Sayfa 7", "alinti": "Bu ihalede işin tamamı için teklif verilecektir."}]
    assert ajan.madde_tamamla("Dayanak: Madde 20.", al, b) == "Dayanak: Madde 20.1."
    assert ajan.madde_tamamla("Dayanak: Madde 20.", al) == "Dayanak: Madde 20."      # belge yoksa eski davranış
