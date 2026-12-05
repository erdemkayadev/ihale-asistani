"""Karma bağlam: büyük pakette idari/sözleşme tam, teknik şartname seçmeli + kodla not (ücretsiz, model yok)."""
import ajan                                                          # karma_notu
import paket                                                         # belge türleri
import rag                                                           # test edilen modül
from testler import paket_yardimci as y                              # sahte paket üreticileri


class SahteDb:
    """belge["db"] yerine: similarity_search hep aynı sıra listesini döner (vektör/para yok)."""
    def __init__(self, sira):
        self.sira = sira

    def similarity_search(self, soru, k):
        class D:                                                     # Chroma Document benzeri
            def __init__(self, i):
                self.metadata = {"sira": i}
        return [D(i) for i in self.sira[:k]]


def _govde(no, boy):
    """Her maddeye kendine özgü kelime: 'kalemNN' (anahtar kelime araması ayırt edebilsin)."""
    return f"kalem{no:03d} " + ("Bu bölümde teknik özellikler ayrıntılı olarak açıklanmaktadır. " * (boy // 64 + 1))[:boy]


def _paket(idari_boy=60_000, soz_boy=40_000, teknik_boy=300_000, madde=100):
    """idari + sözleşme + teknik (EKAP html .doc) zip'i; boyutlar yaklaşık karakter."""
    idari = y.html("X İHALESİNE AİT İDARİ ŞARTNAME",
                   y.maddeler(*[(i, f"İdari başlık {i}", _govde(i, idari_boy // 20)) for i in range(1, 21)]))
    soz = y.html("X", "<p>MAL ALIMINA AİT SÖZLEŞME TASARISI</p>" +
                 y.maddeler(*[(i, f"Sözleşme başlık {i}", _govde(100 + i, soz_boy // 20)) for i in range(1, 21)]))
    teknik = y.html("TEKNİK ŞARTNAME",
                    y.maddeler(*[(i, f"Teknik başlık {i}", _govde(200 + i, teknik_boy // madde)) for i in range(1, madde + 1)]))
    return y.zip_yap({"a_idari_sartname.doc": idari, "a_sozlesme_tasarisi.doc": soz, "Teknik.doc": teknik})


def _hazirla(tmp_path, bayt, db_sira=()):
    yol = tmp_path / "p.zip"
    yol.write_bytes(bayt)
    b = rag.belge_hazirla(str(yol), "p.zip", vektor=False)
    b["db"] = SahteDb(list(db_sira))
    return b


def _turleri(belge, metin):
    """Bağlamda hangi bölümler var: etiketleri sayar."""
    return [x for x in belge["bolumler"] if f"[{x['etiket']}" in metin]


def test_kucuk_paket_tam(tmp_path):
    b = _hazirla(tmp_path, y.ekap_paketi())
    metin, okunan, secilen = rag._baglam(b, "teminat ne kadar")
    assert b["tam"] and okunan == "belgenin tamamı" and secilen is None
    assert len(_turleri(b, metin)) == len(b["bolumler"])


def test_buyuk_paket_karma(tmp_path):
    b = _hazirla(tmp_path, _paket())
    assert not b["tam"]
    idari_sira = [i for i, x in enumerate(b["bolumler"]) if x["belge"] == paket.IDARI]
    teknik_sira = [i for i, x in enumerate(b["bolumler"]) if x["belge"] == paket.TEKNIK]
    b["db"] = SahteDb(idari_sira[:5] + teknik_sira[40:60])          # vektör idari de döndürse yalnız teknik sayılır
    metin, okunan, secilen = rag._baglam(b, "kalem250 hakkında bilgi")
    icerde = _turleri(b, metin)
    assert all(b["bolumler"][i] in icerde for i in idari_sira)       # idari tam
    assert all(x in icerde for x in b["bolumler"] if x["belge"] == paket.SOZLESME)   # sözleşme tam
    teknik_icerde = [x for x in icerde if x["belge"] == paket.TEKNIK]
    assert len(teknik_icerde) == rag.SECILEN_BOLUM and len(secilen) == rag.SECILEN_BOLUM
    assert any("kalem250" in x["metin"] for x in teknik_icerde)       # anahtar kelime eşleşmesi seçildi
    assert secilen == [x["etiket"] for x in teknik_icerde]
    assert len(metin) < 250_000


def test_karma_not_bicimi():
    etiketler = [f"e{i}" for i in range(1, 9)]
    assert rag.karma_notu_yaz(etiketler) == ("Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı: "
                                            "e1; e2; e3; e4; e5; e6 ve 2 bölüm daha")
    assert rag.karma_notu_yaz(["a", "b"]) == "Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı: a; b"


def test_karma_not_bulunamadi_da(tmp_path, monkeypatch):
    b = _hazirla(tmp_path, _paket())
    monkeypatch.setattr(rag, "_json_iste", lambda *a, **k: {"bulundu": False, "cevap": "Belgede yok.", "kaynaklar": []})
    s = rag.sartname_cevapla(b, "kalem250 rengi ne")
    assert s["karma_not"] and s["karma_not"].startswith("Not: Teknik şartname uzun")
    monkeypatch.setattr(rag, "_json_iste", lambda *a, **k: {"bulundu": True, "cevap": "Var.", "kaynaklar": []})
    assert rag.sartname_cevapla(b, "kalem250 rengi ne")["karma_not"]   # bulundu cevabında da


def test_kucuk_pakette_not_yok(tmp_path, monkeypatch):
    b = _hazirla(tmp_path, y.ekap_paketi())
    monkeypatch.setattr(rag, "_json_iste", lambda *a, **k: {"bulundu": False, "cevap": "Yok.", "kaynaklar": []})
    assert rag.sartname_cevapla(b, "teminat ne")["karma_not"] is None


def test_tam_giden_cok_buyuk(tmp_path):
    b = _hazirla(tmp_path, _paket(idari_boy=300_000, soz_boy=20_000, teknik_boy=20_000, madde=10))   # idari tek başına > TAM_SINIR
    b["db"] = SahteDb([0, 1, 2])
    metin, okunan, secilen = rag._baglam(b, "kalem005 nedir")
    assert secilen is None and isinstance(okunan, list)              # bugünkü genel seçmeli yol
    assert len(_turleri(b, metin)) < len(b["bolumler"])


def _eski_baglam(belge, soru):
    """Değişiklikten önceki seçmeli yol (karşılaştırma için)."""
    secilen = list(range(min(3, len(belge["bolumler"]))))
    secilen += rag._anahtar_kelimeyle_bul(belge, soru, rag.SECILEN_BOLUM // 2)
    secilen += [d.metadata["sira"] for d in belge["db"].similarity_search(soru, k=rag.SECILEN_BOLUM // 2)]
    secilen = sorted(set(secilen))
    return "\n\n".join(rag._bolum_metni(belge["bolumler"][i]) for i in secilen), [belge["bolumler"][i]["etiket"] for i in secilen]


def test_tek_buyuk_belge_degismedi(tmp_path):
    teknik = y.html("TEKNİK ŞARTNAME", y.maddeler(*[(i, f"Başlık {i}", _govde(i, 3000)) for i in range(1, 101)]))
    yol = tmp_path / "t.doc"
    yol.write_bytes(teknik)
    b = rag.belge_hazirla(str(yol), "t.doc", vektor=False)
    b["db"] = SahteDb([50, 60, 70])
    assert not b["tam"]
    metin, okunan, secilen = rag._baglam(b, "kalem042 nedir")
    assert (metin, okunan) == _eski_baglam(b, "kalem042 nedir") and secilen is None


def test_ajan_karma_notu():
    n = "Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı: a"
    assert ajan.karma_notu("Cevap.", [n, n]) == "Cevap.\n\n" + n
    assert ajan.karma_notu("Cevap.", []) == "Cevap."
    assert ajan.karma_notu("Cevap.\n\n" + n, [n]) == "Cevap.\n\n" + n   # zaten varsa tekrar eklenmez


def test_maddesiz_uzun_belge_parcalanir(tmp_path):
    # Madde numarası olmayan 450 bin karakterlik Word/HTML (RfP gibi) tek bölüm kalırsa her soruda tamamı modele gider
    satirlar = "".join(f"<p>Paragraf {i}: teklif sahibi bu koşulları sağlamalıdır ve belgeleri sunmalıdır.</p>" for i in range(5000))
    yol = tmp_path / "rfp.doc"
    yol.write_bytes(y.html("REQUEST FOR PROPOSALS", satirlar))
    b = rag.belge_hazirla(str(yol), "rfp.doc", vektor=False)
    assert len(b["bolumler"]) > 10 and all(len(x["metin"]) <= rag.PARCA_BOY for x in b["bolumler"])
    assert b["bolumler"][0]["etiket"] == "Bölüm 1" and b["bolumler"][1]["etiket"] == "Bölüm 2"
    assert "".join(x["metin"] for x in b["bolumler"]).replace("\n", "") == b["metin"].replace("\n", "")   # kayıpsız
    b["db"] = SahteDb([])
    metin, _, _ = rag._baglam(b, "Paragraf 4321 nedir")
    assert len(metin) < 120_000 and "Paragraf 4321:" in metin


def test_kisa_maddesiz_belge_tek_bolum(tmp_path):
    yol = tmp_path / "k.doc"
    yol.write_bytes(y.html("KISA", "<p>" + "Kısa metin. " * 300 + "</p>"))
    b = rag.belge_hazirla(str(yol), "k.doc", vektor=False)
    assert [x["etiket"] for x in b["bolumler"]] == ["Belge"]


def test_sozlesme_buyukse_secmeli(tmp_path):
    # gerçek 2025_1623899: idari 182 bin + sözleşme 115 bin > TAM_SINIR; idari yine TAM gitmeli
    b = _hazirla(tmp_path, _paket(idari_boy=180_000, soz_boy=120_000, teknik_boy=20_000, madde=10))
    metin, _, secilen = rag._baglam(b, "kalem110 nedir")
    icerde = _turleri(b, metin)
    assert all(x in icerde for x in b["bolumler"] if x["belge"] == paket.IDARI)       # idari tam
    soz = [x for x in b["bolumler"] if x["belge"] == paket.SOZLESME]
    assert 0 < len([x for x in icerde if x in soz]) < len(soz)                        # sözleşme seçmeli
    assert any("kalem110" in x["metin"] for x in icerde)
    assert rag.karma_notu_yaz(secilen).startswith("Not: Belge paketi uzun olduğu için sözleşme tasarısı ve ekler")


def test_karma_butce(tmp_path):
    # gerçek 2026_2371131: seçilen teknik/ek bölümler çok uzun (35 bin karakterlik sayfalar) -> bağlam 250 bini aşıyordu
    b = _hazirla(tmp_path, _paket(idari_boy=100_000, soz_boy=40_000, teknik_boy=600_000, madde=15))
    metin, _, secilen = rag._baglam(b, "kalem205 kalem206 kalem207 kalem208 kalem209 kalem210")
    assert secilen and len(metin) <= rag.TAM_SINIR


def test_karma_not_bos():
    assert rag.karma_notu_yaz([]) == ("Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakılır; "
                                      "bu soruyla ilgili bölüm bulunamadı")


def test_karma_not_sozlesme_secilmediyse():
    # zorlayıcı Ö3: sözleşme seçmeli ama hiç bölümü seçilmediyse not sözleşmeyi de söylemeli
    assert rag.karma_notu_yaz(["Teknik Şartname (t.doc) Madde 1"], sozlesme_secmeli=True).startswith(
        "Not: Belge paketi uzun olduğu için sözleşme tasarısı ve eklerin")
