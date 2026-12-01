"""Belgenin saklanabilir hâli: belge_hazirla -> belge_kaydi -> JSON -> belge_yukle sonrası her şey aynı (OpenAI'ye istek yok)."""
import glob                                                           # örnek şartnameleri bulmak için
import json                                                           # veritabanına yazılacak biçim JSON
from types import SimpleNamespace                                     # sahte arama sonucu

import pytest

import rag

DOSYALAR = sorted(glob.glob("belgeler/sartnameler/s*"))               # s01 ... s10
SORULAR = ("iş deneyim belgesi", "geçici teminat", "teklif geçerlilik süresi")


class SahteArama:
    """Vektör aramasının sahtesi: hep aynı sıraları döner (pgvector / Chroma yerine)."""
    def __init__(self, siralar):
        self.siralar = siralar

    def similarity_search(self, soru, k):
        return [SimpleNamespace(metadata={"sira": s}) for s in self.siralar[:k]]


@pytest.fixture(autouse=True)
def embedding_yasak(monkeypatch):
    """vektor=False iken embedding'e hiç gidilmemeli; giderse test patlar."""
    def patla():
        raise AssertionError("embedding çağrıldı")
    monkeypatch.setattr(rag, "_embedding", patla)


def _gidip_gel(belge, arama=None):
    """Kaydı JSON'a çevirip geri okur (veritabanına yazıp okumanın aynısı)."""
    kayit = rag.belge_kaydi(belge)
    return rag.belge_yukle(json.loads(json.dumps(kayit, ensure_ascii=False)), vektor_arama=arama)


def test_ornek_var():
    assert len(DOSYALAR) == 10                                         # 10 örnek şartname


@pytest.mark.parametrize("yol", DOSYALAR)
def test_kayit_esdeger(yol):
    b = rag.belge_hazirla(yol, "ornek", vektor=False)
    b2 = _gidip_gel(b, SahteArama([0, 2]))
    assert [x["etiket"] for x in b2["bolumler"]] == [x["etiket"] for x in b["bolumler"]]
    assert [x["metin"] for x in b2["bolumler"]] == [x["metin"] for x in b["bolumler"]]
    assert [x["kokler"] for x in b2["bolumler"]] == [x["kokler"] for x in b["bolumler"]]   # yeniden hesaplandı
    assert b2["istenen"] == b["istenen"]
    assert rag.is_deneyim_durumu(b2["istenen"]) == rag.is_deneyim_durumu(b["istenen"])
    assert (b2["ad"], b2["metin"], b2["duz"], b2["tam"]) == (b["ad"], b["metin"], b["duz"], b["tam"])
    for soru in SORULAR:
        assert rag._anahtar_kelimeyle_bul(b2, soru, 6) == rag._anahtar_kelimeyle_bul(b, soru, 6)


def test_kart_saklanir():
    b = rag.belge_hazirla(DOSYALAR[0], "ornek", vektor=False)
    b["kart"] = {"idare": "X", "liste": [1, 2]}                       # ihale kartı (model üretir; burada elle)
    assert _gidip_gel(b)["kart"] == {"idare": "X", "liste": [1, 2]}


def test_buyuk_belge_baglam_ayni(monkeypatch):
    monkeypatch.setattr(rag, "TAM_SINIR", 10_000)                     # örnekleri "büyük belge" yap
    b = rag.belge_hazirla(DOSYALAR[1], "ornek", vektor=False)
    assert b["tam"] is False and b["db"] is None                      # vektörsüz hazırlandı
    b["db"] = SahteArama([5, 9, 12])                                  # Streamlit'teki Chroma yerine
    b2 = _gidip_gel(b, SahteArama([5, 9, 12]))
    for soru in SORULAR:
        assert rag._baglam(b2, soru) == rag._baglam(b, soru)


def test_parca_metinleri():
    b = rag.belge_hazirla(DOSYALAR[0], "ornek", vektor=False)
    parcalar = rag.parca_metinleri(b)
    assert len(parcalar) == len(b["bolumler"]) and all(len(p) <= 6000 for p in parcalar)


def test_kayitta_db_ve_kokler_yok():
    b = rag.belge_hazirla(DOSYALAR[0], "ornek", vektor=False)
    kayit = rag.belge_kaydi(b)
    assert "db" not in kayit and all("kokler" not in x for x in kayit["bolumler"])
    assert b["bolumler"][0]["kokler"]                                 # asıl belge bozulmadı
