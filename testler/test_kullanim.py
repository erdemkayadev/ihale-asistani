"""kullanim.py testleri: model çağrılarının token sayısı sayaç bloğu içinde toplanır (OpenAI'ye istek GİTMEZ)."""
from types import SimpleNamespace                                    # sahte usage / yanıt nesneleri için

import kullanim                                                       # test edilen modül
from kullanim import Cagri                                            # kayıt satırı


def _usage(girdi, cikti, onbellek=None):
    """Responses API usage nesnesinin sahtesi."""
    detay = SimpleNamespace(cached_tokens=onbellek) if onbellek is not None else None   # önbellek ayrıntısı
    return SimpleNamespace(input_tokens=girdi, output_tokens=cikti, input_tokens_details=detay)


def test_blok_disinda_sessiz():
    kullanim.kaydet("x", "m", _usage(5, 2))                           # blok dışında: hata da kayıt da yok


def test_responses_usage():
    with kullanim.sayac() as c:                                       # sayaç açık
        kullanim.kaydet("kart", "gpt-6.1-terra", _usage(1000, 50, 800))
    assert c == [Cagri("kart", "gpt-6.1-terra", 1000, 800, 50)]       # önbellek ayrı alanda


def test_embedding_usage():
    with kullanim.sayac() as c:
        kullanim.kaydet("embedding", "text-embedding-3-small", SimpleNamespace(prompt_tokens=42))
    assert c[0].girdi_token == 42 and c[0].cikti_token is None       # embedding'de çıktı yok


def test_usage_yok():
    with kullanim.sayac() as c:
        kullanim.kaydet("x", "m", None)                               # usage gelmezse
    assert c == [Cagri("x", "m", None, None, None)]                  # uydurma yok: boş


def test_ic_ice():
    with kullanim.sayac() as dis:                                     # dış blok
        kullanim.kaydet("a", "m", _usage(1, 1))
        with kullanim.sayac() as ic:                                  # iç blok
            kullanim.kaydet("b", "m", _usage(2, 2))
    assert [x.ad for x in ic] == ["b"]                                # iç sadece kendisininkini görür
    assert [x.ad for x in dis] == ["a", "b"]                          # dış hepsini görür


def test_blok_sonrasi_sessiz():
    with kullanim.sayac() as c:
        pass
    kullanim.kaydet("x", "m", _usage(1, 1))                           # blok kapandıktan sonra
    assert c == []                                                    # listeye eklenmez


class _SahteResponses:
    """client.responses.create yerine geçer; düz metin cevap döner."""
    def __init__(self, metin):
        self.metin = metin                                            # dönecek output_text
        self.sayi = 0                                                 # kaç kez çağrıldı

    def create(self, **k):
        self.sayi += 1
        return SimpleNamespace(output=[], output_text=self.metin, usage=_usage(100, 10, 0))


def test_rag_json_iste_sayilir(monkeypatch):
    import rag
    monkeypatch.setattr(rag, "client", SimpleNamespace(responses=_SahteResponses("{}")))   # OpenAI'ye gitmesin
    with kullanim.sayac() as c:
        rag._json_iste("t", "g", {}, "deneme")
    assert len(c) == 1 and c[0].ad == "deneme" and c[0].girdi_token == 100


def test_mevzuat_vektor_sayilir(monkeypatch):
    import mevzuat
    yanit = SimpleNamespace(data=[SimpleNamespace(embedding=[0.1, 0.2])], usage=SimpleNamespace(prompt_tokens=7))
    sahte = SimpleNamespace(embeddings=SimpleNamespace(create=lambda **k: yanit))   # embedding sahtesi
    monkeypatch.setattr(mevzuat, "_openai", lambda: sahte)
    with kullanim.sayac() as c:
        assert mevzuat._vektor("soru") == [0.1, 0.2]
    assert c == [Cagri("mevzuat_vektor", c[0].model, 7, None, None)]


def test_ajan_sor_sayilir(monkeypatch):
    import ajan
    monkeypatch.setattr(ajan, "client", SimpleNamespace(responses=_SahteResponses("Merhaba")))
    with kullanim.sayac() as c:
        sonuc = ajan.sor("merhaba")                                   # araç çağrısız düz cevap
    assert sonuc["cevap"].startswith("Merhaba")
    assert len(c) >= 1 and c[0].ad == "ajan"


def test_embedding_al_gruplar(monkeypatch):
    istekler = []                                                     # gelen grup boyları

    def create(model, input):
        istekler.append(len(input))
        return SimpleNamespace(data=[SimpleNamespace(embedding=[float(i)]) for i in range(len(input))],
                               usage=SimpleNamespace(prompt_tokens=len(input)))
    monkeypatch.setattr(kullanim, "_istemci", lambda: SimpleNamespace(embeddings=SimpleNamespace(create=create)))
    with kullanim.sayac() as c:
        vektorler = kullanim.embedding_al([f"m{i}" for i in range(250)])
    assert istekler == [100, 100, 50] and len(vektorler) == 250 and len(c) == 3
