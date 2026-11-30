"""Mevzuat soru-cevabı yerel testleri (ücretsiz; Task 4'teki arama testleri sorgu embedding'i için kuruşun çok altında
harcar). Çalıştır: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe mevzuat_testi_yerel.py [bolum]
bolum: db, hazirla, ara, cevap, ajan (verilmezse hepsi)."""
import sys                                                                  # hangi bölümün koşacağı
BOLUM = sys.argv[1] if len(sys.argv) > 1 else "hepsi"


def kos(ad):
    """Bu bölüm koşulsun mu?"""
    return BOLUM in ("hepsi", ad)


# ---------- Task 1: PostgreSQL şeması ----------
if kos("db"):
    import mevzuat_db                                                       # test edilen modül
    db = mevzuat_db.baglan()
    mevzuat_db.sema_kur(db)
    mevzuat_db.sema_kur(db)                                                 # iki kez: hata vermemeli (idempotent)
    sutun = lambda t: {r[0] for r in db.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = %s", (t,))}
    assert sutun("mevzuat_belge") >= {"id", "baslik", "ad", "tur", "is_turu", "yururluk_bas", "yururluk_son",
                                      "rg_tarih", "rg_sayi", "guncel", "kaynak_url", "dosya"}, sutun("mevzuat_belge")
    assert sutun("mevzuat_parca") >= {"id", "belge_id", "madde", "fikra", "bolum", "metin", "arama", "embedding",
                                      "atiflar"}, sutun("mevzuat_parca")
    assert db.execute("SELECT to_tsvector('turkish','teklifler') @@ plainto_tsquery('turkish','teklif')").fetchone()[0]
    indeks = {r[0] for r in db.execute("SELECT indexdef FROM pg_indexes WHERE tablename = 'mevzuat_parca'")}
    assert any("hnsw" in i for i in indeks) and any("gin" in i for i in indeks), indeks
    print("db: hepsi geçti")


# ---------- Task 2: belge seçimi, yürürlük, sınıflandırma, parçalama ----------
if kos("hazirla"):
    import json                                                             # katalog
    from datetime import date                                               # yürürlük tarihleri
    import mevzuat_hazirla as mh                                            # test edilen modül
    katalog = json.load(open("belgeler/mevzuat/katalog.json", encoding="utf-8"))
    kat = {b["id"]: b for b in katalog}
    secilen = {b["id"] for b in mh.guncel_belgeler(katalog, bugun=date(2026, 12, 1))}
    beklenen = {"kanun_4734", "kanun_4735", "1550", "1544", "1565", "1553", "1571", "1554", "1555", "1426", "1500",
                "1499", "1498", "1454", "1025", "1541", "1519", "1520", "1518", "1364", "1495"}
    assert secilen == beklenen, (sorted(secilen - beklenen), sorted(beklenen - secilen))   # eksik/fazla açıkça görünsün
    assert "1497" not in secilen and "1445" not in secilen                  # eski "Güncel" ve eski e-ihale yönetmeliği
    assert mh.guncel_belgeler(katalog, bugun=date(2026, 11, 1)) and \
        "1571" not in {b["id"] for b in mh.guncel_belgeler(katalog, bugun=date(2026, 11, 1))}   # 15.11.2026 henüz yürürlükte değil
    # yürürlük: adda / dosya adında / Resmî Gazete
    assert mh.yururluk(kat["1550"], "Mal Alımı İhaleleri Uygulama Yönetmeliği.docx") == date(2026, 5, 9)
    assert mh.yururluk(kat["1571"], "kamu_ihale_genel_tebligiguncel_-_yururluk_tarihi_15-11-2026.docx") == date(2026, 11, 15)
    assert mh.yururluk(kat["1554"], "1554.doc") == date(2026, 4, 9)
    assert mh.yururluk(kat["1519"], "1519.docx") == date(2025, 7, 30)
    # iş türü
    tur = {i: mh.is_turu(kat[i]) for i in ("1553", "1544", "1565", "1550", "1426", "1498", "1519", "1518", "1571",
                                            "kanun_4734", "1025")}
    assert tur == {"1553": "danismanlik", "1544": "hizmet", "1565": "yapim", "1550": "mal", "1426": "mal",
                   "1498": "danismanlik", "1519": "mal", "1518": "yapim", "1571": "ortak", "kanun_4734": "ortak",
                   "1025": "yapim"}, tur
    # belgenin metin dosyaları: ana metin / ek; çok kısa (boş form) ve mülga atlanır
    d = {x["dosya"]: x for x in mh.dokumanlar(kat["1550"])}
    assert d["Mal Alımı İhaleleri Uygulama Yönetmeliği.docx"]["ek"] is False
    assert d["EK-2- Mal Açık ihale Usulü Tip idari Sartname.doc"]["ek"] is True
    assert "Ek-1 Standart formlar.doc" not in d                             # 467 karakter: boş şablon
    assert all("Mülga" not in x["dosya"] for x in mh.dokumanlar(kat["1571"]))
    assert mh.tur(kat["1550"], "EK-7- Mal Tip Sözlesme.doc") == "ek" and mh.tur(kat["1550"], "x.docx") == "yonetmelik"
    assert mh.tur(kat["kanun_4734"], "kanun_4734.docx") == "kanun" and mh.tur(kat["1571"], "a.docx") == "teblig"
    # atıflar
    assert mh.atiflar("4734 sayılı Kanunun 38 inci maddesinin ikinci fıkrası") == ["4734:38"]
    assert mh.atiflar("bu Yönetmeliğin 63 üncü maddesinde") == ["@:63"]
    assert sorted(mh.atiflar("4735 sayılı Kanunun 10 uncu ve bu Yönetmeliğin 7 nci maddesi")) == ["4735:10", "@:7"]
    # parçalama
    k4734 = mh.dokumanlar(kat["kanun_4734"])[0]
    p = mh.parcala(k4734["metin"], k4734)
    m10 = [x for x in p if x["madde"] == "10"]
    assert m10 and "yeterlik" in m10[0]["metin"].lower(), [x["madde"] for x in p][:15]
    assert m10[0]["metin"].startswith("4734"), m10[0]["metin"][:80]          # başında belge adı (aramada bağlam)
    gt = [x for x in mh.dokumanlar(kat["1571"]) if not x["ek"]][0]
    pg = mh.parcala(gt["metin"], gt)
    assert any(x["madde"] == "3.1" for x in pg), [x["madde"] for x in pg][:20]   # Genel Tebliğ alt madde
    mal = [x for x in mh.dokumanlar(kat["1550"]) if not x["ek"]][0]
    pm = mh.parcala(mal["metin"], mal)
    assert max(len(x["metin"]) for x in pm + pg + p) <= mh.EN_UZUN + 300, max(len(x["metin"]) for x in pm + pg + p)
    assert len({x["madde"] for x in pm if x["madde"]}) >= 60                 # yönetmelikte en az 60 farklı madde
    m37 = [x for x in pm if x["madde"] == "37"]                              # fıkralara bölünen madde: ilk parça sadece başlık olmasın
    assert m37 and "(1)" in m37[0]["metin"], m37[0]["metin"][:200]
    sadece_baslik = [x["metin"][:120] for x in pm + pg + p                     # "… MADDE 37 –" ile biten, içeriksiz parça
                     if x["metin"].split("\n", 1)[1].rstrip().endswith(("–", "-")) and len(x["metin"]) < 300]
    assert not sadece_baslik, sadece_baslik[:3]
    assert all(x["metin"].strip() for x in pm + pg + p)                      # boş parça yok
    # elle incelemede bulunan hatalar: metin kaybı (bölünmez boşluk \xa0) ve tümden reddedilen madde dizileri
    import re
    sade = lambda s: len(re.sub(r"\s+", "", s))
    dusuk = []
    for b in mh.guncel_belgeler(katalog, bugun=date(2026, 12, 1)):
        for d_ in mh.dokumanlar(b):
            pp = mh.parcala(d_["metin"], d_)
            oran = sum(sade(x["metin"].split("\n", 1)[1]) for x in pp) / max(1, sade(d_["metin"]))
            if oran < 0.97:
                dusuk.append((d_["id"], round(oran, 3)))
    assert not dusuk, f"metin kaybı: {dusuk}"                                 # hiçbir belgede metin kaybolmamalı
    madde_say = lambda i: len({x["madde"] for x in mh.parcala(*(lambda d_: (d_["metin"], d_))(
        next(d_ for d_ in mh.dokumanlar(kat[i.split("__")[0]]) if d_["id"] == i))) if x["madde"]})
    assert madde_say("1544__d4") >= 40, madde_say("1544__d4")                 # "Madde\xa01\xa0-" yakalanmalı
    assert madde_say("1499__d1") >= 15, madde_say("1499__d1")                 # başta içindekiler olan yönetmelik
    assert madde_say("1519__0") >= 9, madde_say("1519__0")                    # numarası başa dönen esaslar
    t1499 = next(d_ for d_ in mh.dokumanlar(kat["1499"]) if d_["id"] == "1499__d1")["metin"]
    nolar = [(m["tur"], m["no"]) for m in mh._maddeler(t1499) if m["no"] is not None and not m["bolum"]]
    assert nolar.count(("", 13)) == 1 and nolar.count(("", 19)) == 1, nolar    # içindekiler satırı sahte madde olmasın
    gt_p = mh.parcala(gt["metin"], gt)
    assert all("̇" not in x["madde"] for x in gt_p), [x["madde"] for x in gt_p if "̇" in x["madde"]][:3]   # "Geçi̇ci̇" bozuk harf yok
    assert any(x["madde"].startswith("Geçici ") for x in gt_p)              # "GEÇİCİ MADDE 1" -> "Geçici 1"
    assert not [x for x in pm + pg + p if re.fullmatch(r"\(\d+\)\s*\(Mülga[^)]*\)\.?", x["metin"].split("\n", 1)[1].strip())]
    assert mh._icindekiler_mi("Yürütme\n\nRESMİ GAZETE SAYISI: 27159\nBİRİNCİ BÖLÜM\nAmaç, Kapsam, Dayanak ve Tanımlar")
    assert not mh._icindekiler_mi("Yürürlük\n(1) Bu Yönetmelik yayımı tarihinde yürürlüğe girer.")
    assert not mh._icindekiler_mi("(1) Bu Yönetmeliğin amacı, 4734 sayılı Kanun kapsamındaki idarelerin usul ve esasları düzenlemektir.")
    print("hazirla: hepsi geçti")


# ---------- Task 4: arama (sorgu embedding'i: soru başına binde bir sentin altında) ----------
if kos("ara"):
    from datetime import date                                               # tarih süzgeci
    import mevzuat                                                          # test edilen modül
    B = date(2026, 12, 1)
    # iş türü
    assert mevzuat.is_turu_bul("mal alımında iş deneyim belgesi oranı") == "mal"
    assert mevzuat.is_turu_bul("yapım işlerinde benzer iş") == "yapim"
    assert mevzuat.is_turu_bul("danışmanlık hizmet alımında teminat") == "danismanlik"
    assert mevzuat.is_turu_bul("temizlik hizmet alımı ihalesinde") == "hizmet"
    assert mevzuat.is_turu_bul("iş deneyim belgesi kaç yıl geçerli") is None           # belirsiz
    assert mevzuat.is_turu_bul("mal ve hizmet alımlarında") is None                    # iki tür: belirsiz
    assert mevzuat.is_turu_bul("malzeme listesi") is None                              # "mal" kelime içinde değil
    # tarih
    assert mevzuat.tarih_bul("2023'teki ihalemde fiyat farkı", B) == date(2023, 12, 31)
    assert mevzuat.tarih_bul("15.03.2024 tarihli ihalede", B) == date(2024, 3, 15)
    assert mevzuat.tarih_bul("geçici teminat oranı nedir", B) == B
    assert mevzuat.tarih_bul("4734 sayılı kanun", B) == B                              # kanun no yıl sanılmasın
    # türe özgü soru
    assert mevzuat.TURE_OZGU.search("iş deneyim belgesi") and not mevzuat.TURE_OZGU.search("şikayet süresi kaç gün")
    # arama kalitesi
    sonuc = mevzuat.ara("mal alımında iş deneyim belgesinin tutarı yaklaşık maliyetin yüzde kaçı olabilir", "mal", B)
    assert sonuc and len(sonuc) <= 8
    assert all(s["is_turu"] in ("mal", "ortak") for s in sonuc), {s["is_turu"] for s in sonuc}   # yapım/hizmet gelmez
    assert any(s["belge_id"] == "1550__7" for s in sonuc), [s["ad"][:40] for s in sonuc]       # Mal yönetmeliği ana metni
    y = mevzuat.ara("aşırı düşük teklif sorgulaması nasıl yapılır", "yapim", B)
    assert all(s["is_turu"] in ("yapim", "ortak") for s in y) and any(s["is_turu"] == "yapim" for s in y)
    m10 = mevzuat.ara("4734 sayılı kanunun 10. maddesi ne diyor", None, B)
    assert m10[0]["belge_id"] == "kanun_4734__0" and m10[0]["madde"] == "10", (m10[0]["ad"], m10[0]["madde"])
    assert mevzuat.ara("geçici teminat", None, date(2001, 1, 1)) == []                 # o tarihte yürürlükte metin yok
    lim = mevzuat.ara("doğrudan temin limiti ne kadar", None, B)        # güncel tutar Eşik Değerler Tebliği'nde
    assert any("800.366" in s["metin"] for s in lim), [(s["ad"][:30], s["madde"]) for s in lim]
    assert mevzuat.PARASAL.search("eşik değer kaç tl") and not mevzuat.PARASAL.search("şikayet süresi kaç gün")
    kt = mevzuat.ara("Kesin teminat oranı yüzde kaçtır?", None, B)           # gerçek testte bulunamamıştı
    assert any(s["belge_id"] == "kanun_4734__0" and s["madde"] == "43" for s in kt), [(s["ad"][:25], s["madde"]) for s in kt]
    gt_ = mevzuat.ara("geçici teminat oranı nedir", None, B)
    assert any(s["belge_id"] == "kanun_4734__0" and s["madde"] == "33" for s in gt_), [(s["ad"][:25], s["madde"]) for s in gt_]
    ide = mevzuat.ara("İş deneyim belgem 2010 tarihli, mal alımı ihalesinde geçerli mi?", "mal", B)   # Erdem'in denemesi
    assert any(s["belge_id"] == "1550__7" and s["madde"] == "37" for s in ide), [(s["ad"][:25], s["madde"]) for s in ide]
    print("ara: hepsi geçti")


# ---------- Task 2b: Word metni belgedeki sırayla (tablo, ait olduğu maddenin içinde kalsın) ----------
if kos("hazirla"):
    import io                                                               # bellekte Word belgesi
    from docx import Document                                               # deneme belgesi üretmek için
    import mevzuat_indir                                                    # metin çıkarıcı
    belge = Document()
    belge.add_paragraph("MADDE 1- Limitler aşağıdadır.")
    tablo = belge.add_table(rows=1, cols=2)
    tablo.rows[0].cells[0].text, tablo.rows[0].cells[1].text = "Doğrudan temin", "1.000 TL"
    belge.add_paragraph("MADDE 2- Yürütme.")
    tampon = io.BytesIO(); belge.save(tampon)
    metin = mevzuat_indir._metin(tampon.getvalue(), ".docx")
    assert metin.index("Limitler") < metin.index("1.000 TL") < metin.index("MADDE 2"), metin
    d1541 = mh.dokumanlar(kat["1541"])[0]
    p1541 = mh.parcala(d1541["metin"], d1541)
    assert any("800.366" in x["metin"] and x["madde"] == "3" for x in p1541)   # doğrudan temin limiti Madde 3'te
    assert not any("4734 SAYILI" in x["metin"] and x["madde"] == "6" for x in p1541)   # EK tablosu "Yürütme" maddesinde değil
    assert any(x["madde"] == "" and x["bolum"] == "Ek" and "4734 SAYILI" in x["metin"] for x in p1541)
    d1025 = mh.dokumanlar(kat["1025"])[0]
    p1025 = mh.parcala(d1025["metin"], d1025)
    assert not any("ÜSTYAPI" in x["metin"] and x["madde"] == "7" for x in p1025)   # liste "Yürütme" maddesinde değil
    assert any("ÜSTYAPI" in x["metin"] and x["madde"] == "" and x["bolum"] == "Ek" for x in p1025)
    for s, beklenen_ in [("Ek-1: YAPIM İŞLERİNDE BENZER İŞ GRUPLARI LİSTESİ", True), ("EK", True), ("EK-1", True),
                         ("EKLER", True), ("Ek-1’de yer alan listedeki işlerle ilgili", False), ("Ekler kısmında", False)]:
        assert bool(mh.EK_BASLIGI.search(s)) == beklenen_, s
    ekler = {d_["dosya"]: d_["ad"] for b in (kat["1565"], kat["1550"], kat["1544"]) for d_ in mh.dokumanlar(b) if d_["ek"]}
    assert ekler["2- Yapım Açık.docx"] == "Yapım İşleri İhaleleri Uygulama Yönetmeliği eki: Tip İdari Şartname (Açık İhale)", ekler
    assert ekler["EK-7- Mal Tip Sözlesme.doc"] == "Mal Alımı İhaleleri Uygulama Yönetmeliği eki: Tip Sözleşme"
    assert ekler["Ek 8 Hizmet Genel Şartname.doc"] == "Hizmet Alımı İhaleleri Uygulama Yönetmeliği eki: Genel Şartname"
    d_ek = next(d_ for d_ in mh.dokumanlar(kat["1565"]) if d_["dosya"] == "2- Yapım Açık.docx")
    assert mh.parcala(d_ek["metin"], d_ek)[3]["metin"].startswith("Yapım İşleri İhaleleri Uygulama Yönetmeliği - 2- Yapım Açık")   # arama metni AYNI (yeniden dizinleme yok)
    zincirler = [d_["zincir"] for b in mh.guncel_belgeler(katalog, bugun=date(2026, 12, 1)) for d_ in mh.dokumanlar(b)]
    assert len(zincirler) == len(set(zincirler)), [z for z in zincirler if zincirler.count(z) > 1]   # zincir çakışması yok
    print("hazirla (sıra): hepsi geçti")


# ---------- Task 5: cevap ve kod kontrolleri (SAHTE model: ücretsiz; arama sorgusu embedding'i kuruşun altında) ----------
if kos("cevap"):
    import re as _re                                                        # girdiden parça metni ayıklamak için
    from datetime import date                                               # sabit "bugün"
    import mevzuat                                                          # test edilen modül
    B = date(2026, 12, 1)
    cagri = []                                                              # sahte modele gelen çağrılar

    def ilk_cumle(girdi, no=1):
        """Sahte modelin 'alıntısı': girdideki [no] numaralı parçanın gövdesinden birebir ilk 12 TAM kelime
        (yarım kelimeyle biten alıntıyı doğrulama zaten reddeder)."""
        blok = girdi.split(f"[{no}]", 1)[1].split("\n", 2)[2]               # başlık satırları sonrası gövde
        return " ".join(blok.split()[:12])

    def sahte(cevaplar):
        """Sırayla verilen cevapları döndüren sahte _json_iste (cevap fonksiyon da olabilir: girdiyi görür)."""
        def f(talimat, girdi, sema, ad, sabit="", model=None):
            cagri.append(girdi)
            c = cevaplar[min(len(cagri), len(cevaplar)) - 1]
            return c(girdi) if callable(c) else c
        return f

    def kos_(soru, cevaplar, **kw):
        cagri.clear()
        mevzuat._json_iste = sahte(cevaplar)
        return mevzuat.mevzuat_cevapla(soru, bugun=B, **kw)

    S = "hizmet alımında geçici teminat nasıl verilir"   # oran/tutar sorusu artık kural yolunda (model yok)
    # 1) doğru alıntı: etiketi ve tarih notunu kod koyar
    r = kos_(S, [lambda g: {"bulundu": True, "cevap": "Geçici teminat teklif bedeline göre hesaplanır.", "sonuc": None,
                            "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}], "eksik_bilgi": None}])
    assert r["bulundu"] and r["kaynaklar"] and "metin" in r["kaynaklar"][0]["etiket"], r
    # Erdem'in denemesi: kanun etiketi "22.01.2002 tarihli metin" yanıltıcı (güncel metin); ek etiketi açık olmalı
    k_ = {"ad": "4734 sayılı Kamu İhale Kanunu", "madde": "55", "fikra": "", "bolum": "", "guncel": True, "tur": "kanun",
          "yururluk_bas": date(2002, 1, 22)}
    assert mevzuat.etiket(k_) == "4734 sayılı Kamu İhale Kanunu, Madde 55 (güncel metin)", mevzuat.etiket(k_)
    y_ = {**k_, "ad": "Mal Alımı İhaleleri Uygulama Yönetmeliği", "tur": "yonetmelik", "yururluk_bas": date(2026, 5, 9)}
    assert mevzuat.etiket(y_) == "Mal Alımı İhaleleri Uygulama Yönetmeliği, Madde 55 (güncel metin, yürürlük 09.05.2026)"
    # eksik bilgi: model kural + açıklama verdiyse önce o yazılır, soru sonra (kullanıcı kuralı görsün)
    r_eb = kos_(S + " benim teklifime uygun mu", [lambda g: {"bulundu": True, "cevap": "Kurala göre teminat teklif bedeline göre belirlenir.",
                 "sonuc": None, "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}],
                 "eksik_bilgi": "Teklif bedeliniz ne kadar?"}])
    assert r_eb["soru_sor"] == "Teklif bedeliniz ne kadar?" and r_eb["cevap"].startswith("Kurala göre") \
        and "Teklif bedeliniz ne kadar?" in r_eb["cevap"] and r_eb["kaynaklar"], r_eb
    r = kos_(S, [lambda g: {"bulundu": True, "cevap": "Geçici teminat teklif bedeline göre hesaplanır.", "sonuc": None,
                            "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}], "eksik_bilgi": None}])   # sonraki kontroller için
    assert "Kurul kararlarına bakılmadı" in r["cevap"] and "karar desteğidir" in r["cevap"].lower()
    assert "henüz yüklü değil" not in r["cevap"]                             # bugünün sorusunda eski sürüm notu yok
    # 2) uydurma alıntı: bir kez düzelttirilir, yine uydurmaysa "bulamadım"
    uyd = {"bulundu": True, "cevap": "Uydurma.", "sonuc": None, "eksik_bilgi": None,
           "dayanaklar": [{"parca_no": 1, "alinti": "Bu cümle hiçbir mevzuat metninde geçmeyen tamamen uydurma bir cümledir."}]}
    r = kos_(S, [uyd, uyd])
    assert len(cagri) == 2 and not r["bulundu"] and "bulamadım" in r["cevap"] and not r["kaynaklar"], (len(cagri), r)
    # 3) sonuçtaki sayı dayanakta yok: sonuç gösterilmez
    r = kos_(S, [lambda g: {"bulundu": True, "cevap": "İlgili madde aşağıda.", "sonuc": "Oran %99 olmalıdır.",
                            "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}], "eksik_bilgi": None}])
    assert r["sonuc"] is None and "%99" not in r["cevap"], r
    # 4) eksik bilgi: önce sorulur, sonuç verilmez
    r = kos_(S + " benim durumuma uygun mu", [{"bulundu": False, "cevap": "", "sonuc": None, "dayanaklar": [],
                                               "eksik_bilgi": "Teklif bedeliniz ve ihale türü nedir?"}])
    assert r["soru_sor"] == "Teklif bedeliniz ve ihale türü nedir?" and r["cevap"].startswith("Teklif bedeliniz"), r
    # 5) iş türü belirsiz + türe özgü konu: model HİÇ çağrılmaz
    r = kos_("iş deneyim belgesi kaç yıl geçerli", [uyd])
    assert len(cagri) == 0 and r["soru_sor"] and "hizmet" in r["soru_sor"], (len(cagri), r)
    # 6) eski tarih: o tarihin metni yüklü değil notu (A aşamasında sadece güncel sürümler var)
    r = kos_("2023'teki hizmet alımı ihalemde geçici teminat oranı", [lambda g: {"bulundu": True, "cevap": "Açıklama.",
              "sonuc": None, "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}], "eksik_bilgi": None}])
    assert "henüz yüklü değil" in r["cevap"], r["cevap"]
    assert "o tarihte de" in cagri[0] and "güncel" in cagri[0].split("SORU:")[0][-600:], cagri[0][-400:]   # modele not gitti
    assert "Dayanak:" not in r["cevap"]                                       # etiketlerde zaten var; tekrar satırı yok
    # 7) cevap metninde dayanakta olmayan sayı: bir kez düzelttirilir; yine varsa cevap metni gösterilmez
    say = lambda g: {"bulundu": True, "cevap": "Bu oran %77 olarak uygulanır.", "sonuc": None,
                     "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}], "eksik_bilgi": None}
    r = kos_(S, [say, say])
    assert len(cagri) == 2 and "%77" not in r["cevap"] and r["kaynaklar"], (len(cagri), r["cevap"][:200])
    # 8) model yanlış parça numarası verse de alıntının geçtiği gerçek parça etiketlenir
    r = kos_(S, [lambda g: {"bulundu": True, "cevap": "Açıklama.", "sonuc": None, "eksik_bilgi": None,
                            "dayanaklar": [{"parca_no": 2, "alinti": ilk_cumle(g, 1)}]}])
    b1 = cagri[0].split("[1]", 1)[1].split("\n", 1)[0]                     # [1] parçasının başlık satırı
    assert r["kaynaklar"] and r["kaynaklar"][0]["etiket"].split(",")[0] in b1, (r["kaynaklar"], b1)
    # yazıyla yazılmış sayılar (alıntı "son beş yıl", cevap "5 yıl") doğrulanmış sayılır; "altında" 6 sayılmaz
    dg = lambda metin, alinti: mevzuat._dogrulanmayan_sayilar(metin, [{"alinti": alinti}], "")
    assert dg("Son 5 yıl içinde olmalı.", "son beş yıl içinde kabul işlemleri tamamlanan") == []
    assert dg("% 15 oranında", "yüzde on beş oranında") == [] and dg("% 3", "bedelin yüzde üçünü") == []
    assert dg("6 ay", "ihale tarihinin altında kalan") == ["6"]
    assert dg("120 gün", "yüz yirmi gün") == [] and dg("10 gün", "on gün içinde") == [] and dg("10", "onay verilir") == ["10"]
    # model kullanıcıdan MEVZUAT METNİ isterse (gerçek testte görüldü) yok sayılır: cevap + eski sürüm uyarısı verilir
    r = kos_("2023'teki hizmet alımı ihalemde kesin teminat oranı neydi", [lambda g: {"bulundu": True, "cevap": "Açıklama.",
              "sonuc": None, "dayanaklar": [{"parca_no": 1, "alinti": ilk_cumle(g)}],
              "eksik_bilgi": "2023 yılına ait oranı doğrulamak için, o tarihte yürürlükte olan mevzuat metni paylaşılabilir mi?"}])
    assert r["soru_sor"] is None and r["kaynaklar"] and "henüz yüklü değil" in r["cevap"], r
    c = ("Kesin teminat % 6 oranında alınır. Verilen mevzuat parçaları 2023 yılına özgü bir düzenleme içermiyor. "
         "Yedek parça alımlarında da aynı kural uygulanır.")
    assert mevzuat.ic_terim_temizle(c) == "Kesin teminat % 6 oranında alınır. Yedek parça alımlarında da aynı kural uygulanır."
    assert mevzuat.ic_terim_temizle("Parçalarda bu bilgi yok.") == ""
    print("cevap: hepsi geçti")


# ---------- Task 6: ajan entegrasyonu (model çağırmaz) ----------
if kos("ajan"):
    import ajan                                                             # yönlendirme
    import mevzuat
    # belge yokken "yükleyin" mesajı sadece belirli bir ihaleye/belgeye atıf varsa
    assert not ajan.belge_gerekli_mi("4734'e göre geçici teminat oranı nedir", None)
    assert not ajan.belge_gerekli_mi("iş deneyim belgesi kaç yıl içinde olmalı", None)
    assert ajan.belge_gerekli_mi("Bu ihalede iş deneyimi isteniyor mu?", None)
    assert ajan.belge_gerekli_mi("şartnamede geçici teminat ne kadar", None)
    assert not ajan.belge_gerekli_mi("Bu ihalede iş deneyimi isteniyor mu?", {"ad": "x"})   # belge varsa erken dönüş yok
    assert any(t["name"] == "mevzuat_sor" for t in ajan.ARAC_TANIMLARI)
    # modelin uydurduğu iş türü / tarih atılır; kullanıcının söylediği kalır
    p = ajan.mevzuat_parametreleri({"soru": "x", "is_turu": "yapim", "tarih": "2023-05-01"}, " geçici teminat oranı")
    assert "is_turu" not in p and "tarih" not in p, p
    p = ajan.mevzuat_parametreleri({"soru": "x", "is_turu": "yapim", "tarih": "2023-05-01"}, " yapım işinde 2023 yılında teminat")
    assert p.get("is_turu") == "yapim" and "tarih" not in p, p             # sadece yıl: modelin uydurduğu gün atılır
    p = ajan.mevzuat_parametreleri({"soru": "x", "tarih": "2024-03-15"}, " 15.03.2024 tarihli ihalede teminat")
    assert p.get("tarih") == "2024-03-15", p                                # kullanıcı tam tarih verdiyse kalır
    # araç çalışır (sahte model)
    mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "", "sonuc": None, "dayanaklar": [], "eksik_bilgi": None}
    r = ajan._araci_calistir("mevzuat_sor", {"soru": "4734 sayılı kanunun 10. maddesi"}, None, "4734 10. madde")
    assert "bulamadım" in r["cevap"], r
    print("ajan: hepsi geçti")
