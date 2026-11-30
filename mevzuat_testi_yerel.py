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
    print("hazirla (sıra): hepsi geçti")
