"""EKAP uygulama notları (docs/ekap_notlari.docx) mevzuat aramasına doğru ve kayıpsız giriyor mu? (model yok, $0)"""
import re                                                           # metin kontrolü
from datetime import date                                           # derleme tarihi

import mevzuat                                                      # etiket
import mevzuat_hazirla as mh                                        # okuyucu + parçalayıcı


def _belge():
    d = mh.ekap_notlari()                                           # docx'ten belge sözlüğü
    assert len(d) == 1                                              # tek belge
    return d[0]


def test_belge_alanlari():
    d = _belge()
    assert d["tur"] == "not" and d["is_turu"] == "ortak"            # her iş türünde aranır
    assert d["yururluk"] == date(2026, 12, 5)                       # docx'teki "Derleme tarihi"
    assert "mevzuat değil" in d["ad"].lower()                       # kullanıcı mevzuat sanmasın


def test_her_not_ayri_parca_ve_kayipsiz():
    d = _belge()
    parcalar = mh.parcala(d["metin"], d)
    basliklar = re.findall(r"(?m)^Not (\d+) – ", d["metin"])        # Word'deki not başlıkları
    assert len(basliklar) >= 20 and [int(x) for x in basliklar] == list(range(1, len(basliklar) + 1))
    assert len(parcalar) == len(basliklar)                          # her not tek parça
    for i, p in enumerate(parcalar, 1):
        assert p["bolum"].startswith(f"Not {i} – ") and p["madde"] == ""   # "Madde" diye etiketlenmez
        assert "Kaynak: KİK" in p["metin"]                          # kaynak satırı parçada
    govde = "\n".join(p["metin"] for p in parcalar)
    for satir in d["metin"].split("Not 1 – ", 1)[1].splitlines():   # ilk nottan sonraki her satır parçalarda var
        assert satir.strip() in govde


def test_etiket_mevzuat_gibi_gorunmez():
    d = _belge()
    p = mh.parcala(d["metin"], d)[6]
    e = mevzuat.etiket({**p, "ad": d["ad"], "tur": "not", "guncel": True, "yururluk_bas": d["yururluk"]})
    assert ", Not 7 – " in e and "Madde" not in e and "güncel metin" not in e
    assert "05.12.2026" in e


def test_dosya_yoksa_bos(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "NOT_DOSYA", tmp_path / "yok.docx")     # dosya silinmişse yükleme çökmesin
    assert mh.ekap_notlari() == []

