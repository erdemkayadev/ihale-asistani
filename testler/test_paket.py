"""EKAP paket okuyucu testleri (ücretsiz, model yok). Paketler bellekte üretilir."""
import os                                                            # diske yazılmadığını kontrol için
import zipfile                                                       # elle zip kurmak için

import pytest                                                        # hata beklentisi

import paket                                                         # test edilen modül
from testler import paket_yardimci as y                              # sahte paket üreticileri


def _turler(sonuc):
    return [b["tur"] for b in sonuc["belgeler"]]


def _okunmayan(sonuc):
    return [(x["ad"], x["neden"]) for x in sonuc["okunmayanlar"]]


def test_tek_pdf_onek_yok():
    s = paket.paket_oku(y.S02.read_bytes(), "s02.pdf")
    assert _turler(s) == [""] and len(s["belgeler"][0]["sayfalar"]) > 1 and s["okunmayanlar"] == []


def test_tek_docx_onek_yok():
    s = paket.paket_oku(y.S01.read_bytes(), "s01.docx")
    assert _turler(s) == [""] and len(s["belgeler"][0]["sayfalar"]) == 1


def test_html_doc_idari_tanima_icerikten():
    assert _turler(paket.paket_oku(y.IDARI, "x.doc")) == ["İdari Şartname"]
    assert _turler(paket.paket_oku(y.IDARI, "belge")) == ["İdari Şartname"]      # ad yok: içerikten
    assert _turler(paket.paket_oku(y.SOZLESME, "belge")) == ["Sözleşme Tasarısı"]
    assert _turler(paket.paket_oku(y.ONYET, "belge")) == ["Ön Yeterlik Şartnamesi"]
    assert _turler(paket.paket_oku(y.ZEYIL, "belge")) == ["Zeyilname Farkı"]


@pytest.mark.parametrize("charset,bom", [("iso-8859-9", False), ("windows-1254", False), (None, False), (None, True)])
def test_html_kodlamalari(charset, bom):
    b = y.html("BAŞLIK", "<p>ŞĞİÖÇÜ şğıöçü</p><table><tr><td>a</td><td>b</td></tr></table>", charset=charset, bom=bom)
    metin = paket.html_metni(b)
    assert "ŞĞİÖÇÜ şğıöçü" in metin and "a | b" in metin and "MsoNormal" not in metin


def test_ekap_paketi():
    s = paket.paket_oku(y.ekap_paketi(), "ihale_dokumani_2026_1.zip")
    assert _turler(s) == ["İdari Şartname", "Sözleşme Tasarısı", "Teknik Şartname"]
    assert s["belgeler"][2]["ad"] == "Teknik_Şartname.docx"
    assert _okunmayan(s) == [("proje.rar", "arşiv (.rar/.7z) açılamıyor"), ("cizim.dwg", "çizim (.dwg)")]


def test_on_kontrol_turleri():
    assert paket.on_kontrol(y.ekap_paketi(), "a.zip") == "zip"
    assert paket.on_kontrol(y.S02.read_bytes(), "a.pdf") == "pdf"
    assert paket.on_kontrol(y.S01.read_bytes(), "a.docx") == "docx"
    assert paket.on_kontrol(y.IDARI, "a.doc") == "html"


def test_turkce_ad_cp857():
    yer = "TEKNIK_SARTNAME_X.docx"                                   # aynı uzunlukta ASCII yer tutucu
    gercek = "TEKNİK_ŞARTNAME_X.docx".encode("cp857")
    z = y.ad_degistir(y.zip_yap({yer: y.S01.read_bytes(), "a_idari_sartname.doc": y.IDARI}), yer, gercek)
    s = paket.paket_oku(z, "p.zip")
    assert [b["ad"] for b in s["belgeler"]] == ["a_idari_sartname.doc", "TEKNİK_ŞARTNAME_X.docx"]


def test_yol_kacisi(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                                      # yanlışlıkla diske yazılırsa burada görünür
    s = paket.paket_oku(y.zip_yap({"../../x/Teknik.docx": y.S01.read_bytes()}), "p.zip")
    assert s["belgeler"][0]["ad"] == "Teknik.docx" and os.listdir(tmp_path) == []


def test_bomba():
    z = y.zip_yap({"Teknik.docx": b"\x00" * (5 * 1024 * 1024)})      # 5 MB sıfır: oran > 100
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(z, "p.zip")
    with pytest.raises(paket.PaketHatasi):
        paket.on_kontrol(z, "p.zip")


def test_girdi_siniri():
    z = y.zip_yap({f"d{i}.txt": b"x" for i in range(301)})
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(z, "p.zip")


def test_derinlik():
    ic3 = {"Teknik_3.docx": y.S01.read_bytes()}
    z = y.zip_yap({"a_idari_sartname.doc": y.IDARI, "z1.zip": {"z2.zip": {"Teknik_2.docx": y.S01.read_bytes(), "z3.zip": ic3}}})
    s = paket.paket_oku(z, "p.zip")
    assert "Teknik_2.docx" in [b["ad"] for b in s["belgeler"]]       # 2. seviye okunur
    assert ("z3.zip", "iç içe arşiv çok derin") in _okunmayan(s)     # 3. seviye açılmaz


def test_sifreli_girdi():
    z = y.sifreli_yap(y.zip_yap({"a_idari_sartname.doc": y.IDARI, "Teknik.docx": y.S01.read_bytes()}), "Teknik.docx")
    s = paket.paket_oku(z, "p.zip")
    assert ("Teknik.docx", "şifreli") in _okunmayan(s) and _turler(s) == ["İdari Şartname"]


def test_ole_doc():
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 100
    with pytest.raises(paket.PaketHatasi, match="(?i)eski Word"):
        paket.paket_oku(ole, "teknik.doc")
    s = paket.paket_oku(y.zip_yap({"a_idari_sartname.doc": y.IDARI, "teknik.doc": ole}), "p.zip")
    assert ("teknik.doc", "eski Word (.doc)") in _okunmayan(s)


def test_taranmis_pdf():
    s = paket.paket_oku(y.zip_yap({"a_idari_sartname.doc": y.IDARI, "Teknik.pdf": y.bos_pdf()}), "p.zip")
    assert ("Teknik.pdf", "taranmış (metin yok)") in _okunmayan(s)
    tek = paket.paket_oku(y.bos_pdf(), "Teknik.pdf")                 # tek yüklemede belge döner (metin boş)
    assert _turler(tek) == [""]


def test_bos_paket():
    with pytest.raises(paket.PaketHatasi, match="Pakette okunabilir şartname bulunamadı"):
        paket.paket_oku(y.zip_yap({"proje.rar": b"Rar!" + b"x" * 30}), "p.zip")


def test_iki_idari_zeyilname_secilir():
    eski = y.html("X İDARİ ŞARTNAME", "<p>Madde 1 - Eski</p><p>ESKİ METİN</p>")
    z = y.zip_yap({"ihale_dokumani_2026-1/2026-1_idari_sartname.doc": eski,
                   "27.11.2026-tarihli-zeyilname_2026-1/2026-1_idari_sartname.doc": y.IDARI})
    s = paket.paket_oku(z, "p.zip")
    assert _turler(s) == ["İdari Şartname"] and "ESKİ METİN" not in s["belgeler"][0]["sayfalar"][0]
    assert ("2026-1_idari_sartname.doc", "eski sürüm (zeyilname öncesi)") in _okunmayan(s)


def test_ayni_ad_iki_dosya():
    z = y.zip_yap({"a/Teknik.pdf": y.S02.read_bytes(), "b/Teknik.pdf": y.S04.read_bytes()})
    assert [b["ad"] for b in paket.paket_oku(z, "p.zip")["belgeler"]] == ["Teknik.pdf", "Teknik.pdf (2)"]


def test_ayni_icerik_bir_kez():
    z = y.zip_yap({"a/Teknik.pdf": y.S02.read_bytes(), "b/Teknik_kopya.pdf": y.S02.read_bytes()})
    assert len(paket.paket_oku(z, "p.zip")["belgeler"]) == 1


def test_sadece_teknik_zip():
    z = y.zip_yap({"Teknik Şartname 1.pdf": y.S02.read_bytes(), "Mahal_Listesi.pdf": y.S04.read_bytes()})
    assert _turler(paket.paket_oku(z, "p.zip")) == ["Teknik Şartname", "Ek Belge"]


def test_bozuk_zip():
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(b"PK\x03\x04" + b"bozuk" * 20, "p.zip")


def test_desteklenmeyen_tek_dosya():
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(b"GIF89a....", "resim.doc")


def test_ilk_girdisi_pdf_olan_zip():
    # sıkıştırmasız ilk PDF girdisi "%PDF"yi ilk 1 KB'a koyar: yine de zip sayılmalı
    import io
    t = io.BytesIO()
    with zipfile.ZipFile(t, "w", zipfile.ZIP_STORED) as z:
        z.writestr("bftc.pdf", y.S02.read_bytes())
        z.writestr("a_idari_sartname.doc", y.IDARI)
    assert paket.on_kontrol(t.getvalue(), "p.zip") == "zip"
    assert _turler(paket.paket_oku(t.getvalue(), "p.zip")) == ["İdari Şartname", "Ek Belge"]


def test_xlsx_ic_zip_gibi_acilmaz():
    xlsx = {"[Content_Types].xml": b"<x/>", "xl/workbook.xml": b"<x/>", "_rels/.rels": b"<x/>"}
    s = paket.paket_oku(y.zip_yap({"a_idari_sartname.doc": y.IDARI, "Dagilim.xlsx": xlsx}), "p.zip")
    assert _okunmayan(s) == [("Dagilim.xlsx", "tablo (.xls/.xlsx)")]


def test_eski_excel_tablo_sayilir():
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 100
    s = paket.paket_oku(y.zip_yap({"a_idari_sartname.doc": y.IDARI, "Pursantaj.xls": ole}), "p.zip")
    assert _okunmayan(s) == [("Pursantaj.xls", "tablo (.xls/.xlsx)")]


def test_ots_kisaltmasi_teknik():
    z = y.zip_yap({"KuruçayElektrikÖTŞ.docx": y.S01.read_bytes(), "KB_İnşaat_İşleri_ötş.pdf": y.S02.read_bytes()})
    assert _turler(paket.paket_oku(z, "p.zip")) == ["Teknik Şartname", "Teknik Şartname"]


def test_sozlesme_taslagi_adi():
    z = y.zip_yap({"hizmet_idari_sartname_acik.pdf": y.S02.read_bytes(), "hizmet_sozlesme_taslagi.pdf": y.S04.read_bytes()})
    assert _turler(paket.paket_oku(z, "p.zip")) == ["İdari Şartname", "Sözleşme Tasarısı"]


def test_dev_rar_paketi_reddetmez():
    # gerçek yapım paketleri: 45-190 MB proje .rar'ı; okunmayan dosya açılmadan atlanmalı, paket reddedilmemeli
    z = y.zip_yap({"a_idari_sartname.doc": y.IDARI, "PROJE.rar": b"Rar!\x1a\x07\x00" + b"\x00" * (120 * 1024 * 1024)})
    s = paket.paket_oku(z, "p.zip")
    assert _turler(s) == ["İdari Şartname"] and ("PROJE.rar", "arşiv (.rar/.7z) açılamıyor") in _okunmayan(s)
    assert paket.on_kontrol(z, "p.zip") == "zip"


def test_cok_buyuk_okunur_dosya_atlanir():
    z = y.zip_yap({"a_idari_sartname.doc": y.IDARI, "TEKNİK.pdf": b"%PDF-1.4" + b"\x00" * (paket.MAKS_TEK + 10)})
    s = paket.paket_oku(z, "p.zip")
    assert _turler(s) == ["İdari Şartname"] and ("TEKNİK.pdf", "çok büyük (40 MB üstü)") in _okunmayan(s)


def test_bozuk_uye_paket_hatasi():
    # CRC bozuk girdi: çıplak BadZipFile değil PaketHatasi (API 422, arayüz sade mesaj)
    z = bytearray(y.zip_yap({"a_idari_sartname.doc": y.IDARI}))
    i = z.find(b"PK\x03\x04")
    z[i + 14:i + 18] = b"\x00\x00\x00\x00"                           # yerel başlıkta CRC sıfır
    j = z.find(b"PK\x01\x02")
    z[j + 16:j + 20] = b"\x00\x00\x00\x00"                           # merkezi dizinde de
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(bytes(z), "p.zip")
    with pytest.raises(paket.PaketHatasi):
        paket.on_kontrol(bytes(z), "p.zip")
    ic = bytes(z)                                                    # bozuk iç zip: okunmayan olarak yazılır
    s = paket.paket_oku(y.zip_yap({"b_idari_sartname.doc": y.IDARI, "ic.zip": ic}), "p.zip")
    assert ("ic.zip", "okunamadı (bozuk dosya)") in _okunmayan(s)


def test_head_kapanmayan_html():
    b = b"<html><head><title>t</title><body><p>Madde 1 - Genel</p><p>Okunacak metin burada.</p></body></html>"
    assert "Okunacak metin" in paket.html_metni(b)


def test_html_icinde_pdf_yazisi():
    b = b"<html><head><title>%PDF rehberi</title></head><body><p>X</p></body></html>"
    assert paket.on_kontrol(b, "a.doc") == "html"


def test_idari_adli_ek_gercek_idariyi_dusurmez():
    # zorlayıcı K3: adı "idari şartname" geçen PDF ek, EKAP'ın HTML idari şartnamesini "eski sürüm" diye düşürüyordu
    z = y.zip_yap({"Idari Sartname (imzali).pdf": y.S02.read_bytes(),
                   "16433805_IhaleDokumani.zip": {"ihale_dokumani_2026-1/2026-1_idari_sartname.doc": y.IDARI}})
    s = paket.paket_oku(z, "p.zip")
    idari = [b for b in s["belgeler"] if b["tur"] == "İdari Şartname"]
    assert len(idari) == 1 and idari[0]["ad"] == "2026-1_idari_sartname.doc"
    assert "Idari Sartname (imzali).pdf" in [b["ad"] for b in s["belgeler"]]   # ek düşmez, ek belge olarak okunur


def test_lzma_bozuk_uye():
    import io
    t = io.BytesIO()
    with zipfile.ZipFile(t, "w", zipfile.ZIP_LZMA) as z:
        z.writestr("a_idari_sartname.doc", y.IDARI)
    b = bytearray(t.getvalue())
    i = b.find(b"PK\x03\x04") + 30 + len("a_idari_sartname.doc") + 20
    b[i:i + 8] = b"\xff" * 8                                          # sıkıştırılmış veriyi boz
    with pytest.raises(paket.PaketHatasi):
        paket.paket_oku(bytes(b), "p.zip")
