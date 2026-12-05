"""Orta ve Yüksek Teknolojili Sanayi Ürünleri Listesi mevzuat aramasına kayıpsız giriyor mu? (model yok, $0)
PDF (belgeler/mevzuat/teknoloji_listesi/liste.pdf, git dışı) yoksa testler atlanır."""
import re                                                           # metin kontrolü

import pytest                                                       # atlama

import mevzuat                                                      # etiket
import mevzuat_hazirla as mh                                        # okuyucu + parçalayıcı

pytestmark = pytest.mark.skipif(not (mh.LISTE_KLASOR / "liste.pdf").exists(), reason="liste PDF'i yok")


def _belge():
    d = mh.teknoloji_listesi()
    assert len(d) == 1
    return d[0]


def test_satirlar_eksiksiz():
    satirlar = mh.liste_satirlari(_belge()["metin"])
    assert len(satirlar) == 3142                                    # PDF'teki son sıra numarası
    assert [s["sira"] for s in satirlar] == list(range(1, 3143))    # sıra bitişik: satır kaybı yok
    sinif = [s["sinif"] for s in satirlar]
    assert sinif.count("Orta Yüksek Teknoloji") == 2130 and sinif.count("Yüksek Teknoloji") == 1012
    assert all(re.fullmatch(r"\d{8}", s["cpv"]) for s in satirlar)  # CPV 8 hane (baştaki sıfır geri konur)
    sunucu = next(s for s in satirlar if s["cpv"] == "48820000")
    assert sunucu["ad"] == "Sunucular" and sunucu["sinif"] == "Yüksek Teknoloji"
    assert next(s for s in satirlar if s["sira"] == 1)["cpv"] == "09211600"


def test_parcalar_kayipsiz_ve_kisa():
    d = _belge()
    parcalar = mh.parcala(d["metin"], d)
    govde = "\n".join(p["metin"] for p in parcalar)
    for s in mh.liste_satirlari(d["metin"]):                        # her satır parçalarda var
        assert f"\nCPV {s['cpv']} – {s['sinif']} – {s['ad']}" in govde
    assert sum(p["metin"].count("\nCPV ") for p in parcalar) == 3142
    assert all(len(p["metin"]) <= mh.EN_UZUN + 300 for p in parcalar)
    assert all(p["madde"] == "" and p["bolum"].startswith("CPV ") for p in parcalar)


def test_etiket_dosya_tarihini_soyler():
    d = _belge()
    p = mh.parcala(d["metin"], d)[0]
    e = mevzuat.etiket({**p, "ad": d["ad"], "tur": "liste", "guncel": True, "yururluk_bas": d["yururluk"]})
    assert "13.01.2023" in e and "Madde" not in e and "güncel metin" not in e


def _ara(soru, tur="mal"):
    """mevzuat.ara, soru embedding'i sahte (OpenAI'ye istek yok): sadece kod tarafı sınanır."""
    import mevzuat_db                                               # Docker ihale-pg
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    eski = mevzuat._vektor
    mevzuat._vektor = lambda metin: [1.0] + [0.0] * 1535            # sabit vektör: vektör sırası anlamsız
    try:
        return mevzuat.ara(soru, is_turu=tur, k=8, db=db)
    finally:
        mevzuat._vektor = eski


def _liste_bolumleri(sonuc):
    return [x["metin"] for x in sonuc if x["tur"] == "liste"]


def test_urun_adi_listede_aranir():
    for soru, kalem in [("sunucu alımında yerli malı teklif edene yüzde 15 avantaj vermek zorunlu mu", "Sunucular"),
                        ("tarım makinesi alıyoruz yerli malına fiyat avantajı zorunlu mu", "Tarım makineleri"),
                        ("hidrolik fren sivisi yuksek teknoloji listesinde var mi", "Hidrolik fren sıvısı")]:
        metinler = _liste_bolumleri(_ara(soru))
        assert any(f"– {kalem}\n" in m + "\n" for m in metinler[:2]), (soru, [m[:80] for m in metinler])


def test_cpv_kodu_dogrudan_bulunur():
    for soru in ["48820000 cpv kodlu mal orta yüksek teknoloji listesinde mi", "CPV 9211600 yerli malı avantajı"]:
        sonuc = _ara(soru)
        assert sonuc[0]["tur"] == "liste", soru                     # ilk parça o kodun geçtiği parça
        kod = "48820000" if "48820000" in soru else "09211600"
        assert f"CPV {kod} – " in sonuc[0]["metin"]


def test_liste_baska_sorulara_karismaz():
    for soru in ["mal alımında kesin teminat oranı", "mal alımında iş deneyim belgesi istenir mi",
                 "ihale 20240012345 numaralı ihalede şikayet süresi"]:   # sayı var ama liste sorusu değil
        assert _liste_bolumleri(_ara(soru)) == [], soru


def test_liste_sorusunda_kanun_63_hep_var_ve_liste_tasmaz():
    for soru in ["yüksek teknoloji listesi nedir", "48820000 cpv kodlu mal orta yüksek teknoloji listesinde mi",
                 "sunucu alımında yerli malı teklif edene avantaj zorunlu mu"]:
        sonuc = _ara(soru, tur=None)
        assert any(x["ad"].startswith("4734") and x["madde"] == "63" and "teknolojili" in x["metin"] for x in sonuc), soru
        assert len(_liste_bolumleri(sonuc)) <= 3, soru


def test_model_cevabinda_liste_notu_kodla_eklenir(monkeypatch):
    from datetime import date
    import mevzuat_db
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    sahte = {"bulundu": True, "cevap": "Sunucular listede yer alıyor.", "sonuc": None, "eksik_bilgi": None,
             "dayanaklar": [{"parca_no": 1, "alinti": "CPV 48820000 – Yüksek Teknoloji – Sunucular"}]}
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: sahte)   # model yok
    c = mevzuat._model_cevabi("sunucu yerli malı avantajı zorunlu mu", "mal", date(2026, 12, 4), date(2026, 12, 4), db)
    assert c["bulundu"] and "13.01.2023 tarihli dosyadır" in c["cevap"] and "CPV koduyla" in c["cevap"]
    assert "geçmiş" not in c["cevap"]                               # geçmiş tarih uyarısı karışmaz
    assert any("13.01.2023" in k["etiket"] for k in c["kaynaklar"])
    sahte_yok = {**sahte, "cevap": "Bu ürün listede yok.", "dayanaklar": []}   # model uydurursa: bulunamadı + not
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: sahte_yok)
    c = mevzuat._model_cevabi("sunucu yerli malı avantajı zorunlu mu", "mal", date(2026, 12, 4), date(2026, 12, 4), db)
    assert "listede yok" not in c["cevap"] and "CPV koduyla" in c["cevap"]


def test_liste_tetigi_dar_ve_asil_maddeleri_itmez():
    for soru in ["yerli malı belgesi nereden alınır", "mal alımında teknolojik ürün deneyim belgesi nedir",
                 "bilgi teknolojileri ürünleri alımında yerli malı belgesi isteniyor mu"]:
        assert _liste_bolumleri(_ara(soru)) == [], soru


def test_bulunamayan_urunde_de_liste_notu(monkeypatch):
    from datetime import date
    import mevzuat_db
    db = mevzuat_db.baglan(deneme=1)
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": True, "cevap": "Listede yok.", "sonuc": None,
                                                                 "eksik_bilgi": None, "dayanaklar": []})
    c = mevzuat._model_cevabi("drone alımında yerli malı fiyat avantajı zorunlu mu", "mal", date(2026, 12, 4),
                              date(2026, 12, 4), db)
    assert "CPV koduyla" in c["cevap"]


def test_noktali_cpv_ve_sayfa_basligi():
    sonuc = _ara("48.82.00.00 cpv kodu yüksek teknoloji listesinde mi")
    assert sonuc[0]["tur"] == "liste" and "CPV 48820000 – " in sonuc[0]["metin"]
    satir = next(s for s in mh.liste_satirlari(_belge()["metin"]) if s["cpv"] == "19732000")
    assert satir["ad"] == "Polipropilen"


def test_yuzdeli_soru_ve_bilgisayar_kelimesi():
    for soru, cpv in [("masaüstü bilgisayar alımında yerli malı %15 avantaj zorunlu mu", "30213300"),   # "%15" tetiği bozmasın
                      ("dizüstü bilgisayar ihalesi yerli malı fiyat avantajı", "30213100")]:   # "bilgi" dolgusu "bilgisayar"ı yutmasın
        assert any(f"CPV {cpv} – " in m for m in _liste_bolumleri(_ara(soru))), soru
