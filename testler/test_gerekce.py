"""4734/4735 gerekçeleri: kayıpsız ve doğru maddeye bağlı parçalanıyor mu, sadece 'neden' sorularında aranıyor mu? ($0)
Metin dosyaları (belgeler/mevzuat/metin, git dışı) yoksa atlanır."""
import re                                                           # metin kontrolü
from datetime import date                                           # model cevabı testi

import pytest                                                       # atlama

import mevzuat                                                      # arama + etiket
import mevzuat_hazirla as mh                                        # okuyucu + parçalayıcı

pytestmark = pytest.mark.skipif(not all((mh.METIN / f"kanun_{k}_Gerekceli__0.txt").exists() for k in ("4734", "4735")),
                                reason="gerekçeli metin yok")


def _belgeler():
    d = {x["id"]: x for x in mh.gerekce_belgeleri()}
    assert set(d) == {"gerekce_4734", "gerekce_4735"}
    return d


def _parcalar(kanun):
    d = _belgeler()[f"gerekce_{kanun}"]
    return d, mh.parcala(d["metin"], d)


def test_belge_alanlari():
    for d in _belgeler().values():
        assert d["tur"] == "gerekce" and d["is_turu"] == "ortak" and d["yururluk"] == date(2002, 1, 22)
        assert "gerekçe" in d["ad"].lower()


def test_her_gerekce_paragrafi_bir_parcada_kayipsiz():
    for kanun, en_az in (("4734", 250), ("4735", 60)):
        d, parcalar = _parcalar(kanun)
        isaretler = re.findall(r"(?m)^[ \t]*(\(\d{4}/\d+\)[^\n]{0,60})", d["metin"])
        assert len(isaretler) >= en_az
        govde = "\n".join(p["metin"] for p in parcalar)
        for i in isaretler:                                         # her gerekçe paragrafının başı parçalarda
            assert i.strip() in govde, i


def test_dogru_maddeye_bagli():
    _, p34 = _parcalar("4734")
    madde = lambda no: "\n".join(p["metin"] for p in p34 if p["madde"] == no)
    assert "(4734/33) Gerekçe madde 33" in madde("33")              # geçici teminat
    assert "Geçici 4 üncü maddeye" in madde("Geçici 4")
    assert "eklenen geçici 19 uncu madde" in madde("Geçici 19")     # başlık 18 sonrasında ama metin 19 diyor
    assert "Kanunun 3 üncü maddesinin (e) bendinde" in madde("3")   # metinde madde adı yok: önceki başlık
    assert any(p["bolum"] == "Genel gerekçe" for p in p34)         # madde 1'den önceki genel gerekçe
    _, p35 = _parcalar("4735")
    assert "(4735/1) Gerekçe madde 1" in "\n".join(p["metin"] for p in p35 if p["madde"] == "1")


def test_kanun_madde_metni_parcalara_girmez():
    for kanun in ("4734", "4735"):
        _, parcalar = _parcalar(kanun)
        for p in parcalar:                                          # asıl kanun metniyle yarışmasın
            assert not re.search(r"(?m)^[ \t]*(EK MADDE|GEÇİCİ MADDE|Ek Madde|Geçici Madde|MADDE|Madde)\s*\d+\s*[-–]",
                                 p["metin"].split("\n", 1)[1]), p["metin"][:120]


def test_etiket():
    d, parcalar = _parcalar("4734")
    p = next(x for x in parcalar if x["madde"] == "33")
    e = mevzuat.etiket({**p, "ad": d["ad"], "tur": "gerekce", "guncel": True, "yururluk_bas": d["yururluk"]})
    assert "Madde 33" in e and "kanun gerekçesi" in e and "güncel metin" not in e


def _ara(soru):
    import mevzuat_db
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    eski = mevzuat._vektor
    mevzuat._vektor = lambda metin: [1.0] + [0.0] * 1535            # OpenAI yok
    try:
        return mevzuat.ara(soru, k=8, db=db), db
    finally:
        mevzuat._vektor = eski


def test_sadece_neden_sorusunda_aranir():
    for soru in ["geçici teminat oranı nedir", "4734 sayılı kanunun 33. maddesi", "doğrudan temin limiti ne kadar"]:
        assert not [x for x in _ara(soru)[0] if x["tur"] == "gerekce"], soru
    for soru, no in [("geçici teminat neden alınır", "33"), ("4734 33. madde neden konmuş gerekçesi ne", "33"),
                     ("dogrudan temin neden var, amaci ne", "22")]:
        sonuc = _ara(soru)[0]
        assert any(x["tur"] == "gerekce" and x["madde"] == no for x in sonuc), (soru, [(x["tur"], x["madde"]) for x in sonuc])


def test_gerekce_notu_kodla_eklenir(monkeypatch):
    sonuc, db = _ara("geçici teminat neden alınır")
    p = next(x for x in sonuc if x["tur"] == "gerekce")
    alinti = " ".join(p["metin"].split("\n", 1)[1].split()[:12])   # parçadan birebir alıntı (tam kelimeler)
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": True, "cevap": "Gerekçesi şudur.", "sonuc": None,
                        "eksik_bilgi": None, "dayanaklar": [{"parca_no": 1, "alinti": alinti}]})
    c = mevzuat._model_cevabi("geçici teminat neden alınır", None, date(2026, 12, 4), date(2026, 12, 4), db)
    assert c["bulundu"] and "bağlayıcı olan maddenin kendisidir" in c["cevap"]
    assert any("kanun gerekçesi" in k["etiket"] for k in c["kaynaklar"])


def _cevapla(soru, monkeypatch):
    import mevzuat_db
    try:
        db = mevzuat_db.baglan(deneme=1)
    except Exception:
        pytest.skip("mevzuat veritabanı yok")
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None,
                                                                 "dayanaklar": [], "eksik_bilgi": None})
    return mevzuat.mevzuat_cevapla(soru, bugun=date(2026, 12, 4), db=db, kullanici_metni=soru, kullanici_metinleri=[soru])


def test_neden_sorusunda_kural_once_gerekce_arkasina(monkeypatch):
    for soru in ["kesin teminat neden yüzde 6", "Mal alımı için 2010 tarihli iş deneyim belgem geçerli mi, neden?",
                 "Mal alımında iş deneyim belgem 2010 yılında kabul edildi, neden geçersiz sayıldı?",
                 "büyükşehirde doğrudan temin limiti ne kadar, neden bu kadar düşük?",
                 "İdarenin gerekçeli kararı geldi itirazen şikayet için kaç gün var"]:
        c = _cevapla(soru, monkeypatch)                            # sahte model dayanak vermez: gerekçe eklenmez
        assert c["kaynaklar"] and "MODEL_YOLU" not in c["cevap"], soru   # kural cevabı kaybolmadı
    assert not mevzuat.gerekce_sorusu_mu("İdarenin gerekçeli kararı geldi itirazen şikayet için kaç gün var")
    for soru in ["Mücbir sebep halleri nelerdir", "teminat amacıyla verilen mektup", "iptale neden olur mu"]:
        assert not mevzuat.gerekce_sorusu_mu(soru), soru
        assert not [x for x in _ara(soru)[0] if x["tur"] == "gerekce"], soru
    for soru in ["kesin teminat oranının sebebi ne", "hangi nedenle 10 gün", "amacı nedir bu maddenin"]:
        assert mevzuat.gerekce_sorusu_mu(soru), soru


def test_kural_cevabina_gerekce_eklenir(monkeypatch):
    sonuc, db = _ara("kesin teminat neden alınır")
    p = next(x for x in sonuc if x["tur"] == "gerekce")
    alinti = " ".join(p["metin"].split("\n", 1)[1].split()[:12])
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": True, "cevap": "Gerekçesi şudur.", "sonuc": None,
                        "eksik_bilgi": None, "dayanaklar": [{"parca_no": 1, "alinti": alinti}]})
    soru = "kesin teminat neden yüzde 6"
    c = mevzuat.mevzuat_cevapla(soru, bugun=date(2026, 12, 4), db=db, kullanici_metni=soru, kullanici_metinleri=[soru])
    assert "%6" in c["cevap"].split("Gerekçe")[0]                   # önce kuralın kendi cevabı
    assert "Gerekçesi şudur." in c["cevap"] and "bağlayıcı olan maddenin kendisidir" in c["cevap"]
    assert c["cevap"].count(mevzuat.SON_NOT) == 1
    assert any("kanun gerekçesi" in k["etiket"] for k in c["kaynaklar"])


def test_gerekcedeki_eski_oran_sonuc_olamaz(monkeypatch):
    import mevzuat_db
    db = mevzuat_db.baglan(deneme=1)
    monkeypatch.setattr(mevzuat, "_vektor", lambda metin: [1.0] + [0.0] * 1535)
    p = db.execute("SELECT p.metin FROM mevzuat_parca p WHERE p.belge_id = 'gerekce_4734' AND p.madde = '43' "
                   "AND p.metin LIKE %s ORDER BY p.sira LIMIT 1", ("%10%",)).fetchone()[0]
    i = p.index("% 10")
    alinti = " ".join(p[max(0, p.rfind(" ", 0, i - 40)):i + 30].split()[1:-1])   # "%10" geçen birebir alıntı
    assert "10" in alinti
    monkeypatch.setattr(mevzuat, "_json_iste", lambda *a, **k: {"bulundu": True, "cevap": "Kesin teminat %10'dur.",
                        "sonuc": "Kesin teminat %10'dur.", "eksik_bilgi": None,
                        "dayanaklar": [{"parca_no": 1, "alinti": alinti}]})
    c = mevzuat._model_cevabi("kesin teminatın gerekçesi ne", None, date(2026, 12, 4), date(2026, 12, 4), db)
    assert "%10" not in c["cevap"] and not c["sonuc"]               # eski taslak oranı hüküm gibi gösterilmez


def test_hesap_isteyen_neden_sorusu_kuralda_kalir(monkeypatch):
    for soru in ["teklifimiz 2.450.000 TL kesin teminat ne kadar, neden %6",       # tutar var: hesap kuralda
                 "bildirim 01.12.2026 geldi şikayet son gün ne, neden 10 gün"]:     # tarih var: hesap kuralda
        assert _cevapla(soru, monkeypatch).get("kural"), soru
    c = _cevapla("eksik belge ihalenin iptaline neden olur mu", monkeypatch)       # "neden olur": gerekçe sorusu değil
    assert mevzuat.gerekce_sorusu_mu("eksik belge ihalenin iptaline neden olur mu") is False


def test_kayip_gerekceler_alinir():
    _, p34 = _parcalar("4734")
    madde = lambda no: "\n".join(p["metin"] for p in p34 if p["madde"] == no)
    assert "Gerekçe madde 9." in madde("9")                          # işaretsiz asıl gerekçe
    assert "Geçici md." in madde("Geçici 1") and "Geçici md." in madde("Geçici 4")   # "(4734/Geçici md.N)"
    for no, khk in [("Ek 9", "678/31"), ("Geçici 11", "661/58"), ("Geçici 17", "678/32"), ("Geçici 18", "684/3")]:
        assert f"({khk})" in madde(no), no                         # 3 haneli KHK işaretleri
    _, p35 = _parcalar("4735")
    assert "Geçici md.1" in "\n".join(p["metin"] for p in p35 if p["madde"] == "Geçici 1")


def test_sonraki_madde_basligi_yapismaz():
    _, p34 = _parcalar("4734")
    for no, baslik in [("42", "Kesin teminat"), ("43", "Sözleşme yapılmasında isteklinin görev ve sorumluluğu")]:
        son = [p for p in p34 if p["madde"] == no][-1]["metin"].rstrip().splitlines()[-1].strip()
        assert son != baslik, no


def test_kabul_edilmedi_ve_gecersiz_mi_kuralda(monkeypatch):
    for soru in ["Mal alımı için 2010 tarihli iş deneyim belgem neden kabul edilmedi?",
                 "Mal alımı için 2010 tarihli iş deneyim belgem reddedildi, neden?",
                 "Mal alımı, iş deneyim belgem 2012 tarihli, geçersiz mi?"]:
        c = _cevapla(soru, monkeypatch)
        assert c.get("kural") and "MODEL_YOLU" not in c["cevap"], soru
