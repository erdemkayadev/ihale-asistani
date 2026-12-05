"""Gerçek EKAP paketleri (s11+): kodun iş deneyimi tespiti, kaynak belge, okunmayanlar ve maske elle okunan değerlerle
aynı mı (ücretsiz, model yok). Paketler git dışında: belgeler/ekap_paketleri/ yoksa testler atlanır."""
import json                                                          # beklenen değerler
import re                                                            # boşluk sadeleştirme
from pathlib import Path                                             # dosya yolları

import pytest                                                        # parametreli test, atlama

import kisisel                                                       # maske metni
import paket                                                         # belge türleri
import rag                                                           # test edilen modül

KOK = Path(__file__).resolve().parent.parent                         # proje kökü
KLASOR = KOK / "belgeler" / "ekap_paketleri"                         # gerçek paketler (git dışı)
BEKLENEN = {k: v for k, v in json.loads((KOK / "testler" / "veri" / "ekap_beklenen.json").read_text(encoding="utf-8")).items()
            if not k.startswith("_")}                                # "_aciklama" anahtarı test değil
_ONBELLEK = {}                                                       # aynı paket bir kez okunur (her biri birkaç saniye)


def _belge(ad):
    yol = KLASOR / ad
    if not yol.exists():
        pytest.skip(f"gerçek paket yok: {yol}")
    if ad not in _ONBELLEK:
        _ONBELLEK[ad] = rag.belge_hazirla(str(yol), ad, vektor=False)
    return _ONBELLEK[ad]


def _sade(metin):
    """'% 25' ile '%25' aynı sayılsın; satır sonu / çoklu boşluk tek boşluk."""
    return re.sub(r"\s+", " ", metin).replace("% ", "%")


@pytest.mark.parametrize("ad", sorted(BEKLENEN))
def test_is_deneyimi(ad):
    b, bek = _belge(ad), BEKLENEN[ad]
    durum, bentler = rag.is_deneyim_durumu(b["istenen"])
    assert b["kaynak_turu"] == bek["kaynak_turu"]                    # istenen belgeler doğru şartnameden
    assert durum == bek["durum"]
    if bek["madde"]:
        assert bentler and bentler[0]["bent"].startswith(bek["madde"])   # dayanak doğru madde
    else:
        assert not bentler                                           # istenmiyor: listede iş deneyimi bendi yok
    if bek["oran"]:
        assert any(bek["oran"] in _sade(x["metin"]) for x in bentler)   # oran / tutar dayanakta


@pytest.mark.parametrize("ad", sorted(BEKLENEN))
def test_okunmayanlar_ve_maske(ad):
    b, bek = _belge(ad), BEKLENEN[ad]
    assert len(b["okunmayanlar"]) == bek["okunmayan_sayisi"]
    idari = [x for x in b["bolumler"] if x["belge"] in (paket.IDARI, paket.ONYET)]
    personel = [s for x in idari for s in x["metin"].split("\n") if re.search(r"(?i)[iİ]lgili personel\w* ad", s)]
    assert personel and all(kisisel.MASKE in s for s in personel)    # ilgili personel adı maskeli


def test_zeyilname_guncel_metin():
    b = _belge("ihale_dokumani_2026_2371347.zip")                    # zeyilnameyle eklenen benzer iş ifadesi
    assert any("ARAÇ VE/VEYA İŞ MAKİNESİ" in x["metin"] for x in b["bolumler"] if x["belge"] == paket.IDARI)
