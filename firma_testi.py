"""Firma profili testi (ücretsiz, model çağırmaz): ad eşleştirme, profil rakamları, ajan bağlantısı.
Çalıştır: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe firma_testi.py"""
import time                                                                 # eşleştirme hızını ölçmek için
import firma                                                                # test edilen modül

# ---------- 1. ad biçimleme ----------
assert firma.anahtar("Imıcryl Diş Malzemeleri Sanayi ve Ticaret A.Ş") == \
       firma.anahtar("IMICRYL Diş Malzemeleri San. ve Tic. Anonim Şirketi")          # aynı firma, farklı yazım
assert firma.anahtar("Özkan Temizlik Ltd. Şti.") != firma.anahtar("Özkan Temizlik A.Ş.")   # Ltd ile A.Ş. ayrı
assert firma.anahtar("Özkan Temizlik") != firma.anahtar("Özkan Temizlik İnşaat")    # kelime silinmez
assert firma.ORTAKLIK.search(firma.anahtar("A Ltd. Şti., B A.Ş. İş Ortaklığı"))    # iş ortaklığı tanınır

# ---------- 1. eşleştirme ----------
bas = time.time()
firma.ad_tablosu()                                                          # ilk çağrı: ad tablosu hazırlanır
print(f"(bilgi) ad tablosu {time.time() - bas:.1f} sn")
s = firma.eslestir("imicryl")                                               # Türkçe harfsiz yazım, tek firma
assert s["tur"] == "tek" and "cryl" in s["adaylar"][0]["ad"].lower(), s
assert firma.eslestir("imicryl di")["tur"] == "aday"                        # kelime başıyla tek firma: yine sorulur
s = firma.eslestir("özkan temizlik")                                        # "özkan" sadece "özkanlar"ın başı: sormadan açma
assert s["tur"] != "tek", s
assert firma.eslestir("imicryl dis malzemeleri")["tur"] == "tek"            # tam kelimeler: doğrudan
s = firma.eslestir("imcryl")                                                # yazım hatası: öneri, doğrudan profil değil
assert s["tur"] == "oneri" and s["adaylar"], s
assert firma.eslestir("zzqxw")["tur"] == "yok"                              # hiç yok
s = firma.eslestir("özkan")                                                 # 100+ firmada geçiyor: aday listesi
assert s["tur"] == "aday" and s["toplam"] > firma.ADAY_SINIRI, s["toplam"]
assert len(s["adaylar"]) == min(s["toplam"], firma.LISTE_SINIRI)            # hepsi seçilebilsin (kutu), 200'e kadar
assert all(not firma.ORTAKLIK.search(a["anahtar"]) for a in s["adaylar"])  # ortaklık aday olmaz
assert s["adaylar"][0]["ihale"] >= s["adaylar"][-1]["ihale"]                # çok kazanan önce
assert all("is_turu" in a and "il" in a for a in s["adaylar"])              # rakibi tanımak için iş türü ve il
assert s["adaylar"][0]["is_turu"] in ("Mal", "Hizmet", "Yapım", "Danışmanlık")   # en çok kazandığı iş türü
assert sum(1 for a in s["adaylar"] if a["il"]) > len(s["adaylar"]) // 2     # çoğunun ili bulunur
bas = time.time()
s = firma.eslestir("temizlik")                                              # en geniş kelimelerden biri
assert time.time() - bas < 2.0, f"eşleştirme yavaş: {time.time() - bas:.1f} sn"   # il/iş türü dahil 2 sn'den kısa
assert len(s["adaylar"]) == firma.LISTE_SINIRI and s["toplam"] > firma.LISTE_SINIRI

# ---------- 1b. model kullanıcının yazmadığı adı gönderirse onay ----------
import veri                                                                 # arama metni
assert not firma.yazilmis_mi("Imıcryl", veri.arama_metni("Imıcrl nasıl bir firma?"))   # model düzeltti: onay iste
assert firma.yazilmis_mi("Özkan A.Ş.", veri.arama_metni("özkan nasıl bir firma"))      # şirket türü eki sayılmaz
assert firma.yazilmis_mi("Özkanlar Tabuldot Temizlik İnşaat Limited Şirketi",
                         veri.arama_metni("2 ... 2. Özkanlar Tabuldot Temizlik İnşaat ..."))   # listeden seçim
o = firma.firma_profili("Imıcryl", onay=True)                               # tek firma ama onay gerekli
assert o["durum"] == "aday" and len(o["adaylar"]) == 1, o.get("durum")
assert "Bunu mu kastettiniz" in firma.ozet(o)

# ---------- 2. profil: rakamlar doğrudan SQL ile aynı mı ----------
import araclar                                                              # ortak kurallar (dönem, asıl sonuç)
import veri                                                                 # doğrudan SQL
p = firma.firma_profili("imicryl")
assert p["durum"] == "profil", p
yazimlar = list(firma.ad_tablosu()[p["anahtar"]]["adlar"])                  # firmanın bütün yazımları
aylar = araclar.kapsam()["tam_aylar"]
sql = (f"FROM sonuclar WHERE ilan_turu = ? AND yuklenici IN ({','.join('?' * len(yazimlar))}) "
       f"AND substr(bulten_tarihi, 1, 7) IN ({','.join('?' * len(aylar))})")
par = [araclar.ASIL_SONUC] + yazimlar + aylar
ikn = [r[0] for r in veri.sorgu("SELECT ikn " + sql, par)]
assert p["sozlesme_sayisi"] == len(ikn)                                     # sözleşme sayısı
assert p["ihale_sayisi"] == len({i.split("-")[0] for i in ikn})            # ihale sayısı (kısımlar bir)
bedel = veri.sorgu("SELECT SUM(sozlesme_bedeli) " + sql + " AND COALESCE(para_birimi, 'TRY') = 'TRY'", par)[0][0] or 0
assert abs(p["toplam_bedel_try"] - bedel) < 1                               # toplam TL bedel
assert len(p["sonuclar"]) <= firma.TABLO_SINIRI and p["sonuclar"]           # tablo dolu, en çok 20
assert sum(n for _, n in p["idareler"]) <= p["ihale_sayisi"] and len(p["idareler"]) <= firma.ILK
assert sum(p["turler"].values()) == p["ihale_sayisi"]                       # iş türü dağılımı ihale sayısını tutar
assert p["oran_ortanca_yuzde"] is None or 40 <= p["oran_ortanca_yuzde"] <= 130
metin = firma.ozet(p)
assert "Imıcryl" in metin or "IMICRYL" in metin, metin                     # firma adı geçiyor
assert "%" in metin and "kaybettiği" in metin                               # oran ve "sadece kazandıkları" notu
import re
assert not re.search(r"\d'(i|ı|u|ü|inde|ında)\b", metin), metin             # "7'inde", "%44,7'i" gibi ek hatası yok
d = firma.firma_profili("imicryl", baslangic="2010-01-01", bitis="2010-12-31")
assert d.get("veri_yok") == araclar.DONEM_YOK, d                            # veride olmayan dönem çökmez
a = firma.firma_profili("özkan")                                            # aday listesi metni numaralı
assert a["durum"] == "aday" and "1. " in firma.ozet(a) and "2. " in firma.ozet(a)
assert "8. " in firma.ozet(a) and "\n9. " not in firma.ozet(a)               # metinde sadece ilk 8 numaralı
assert "kutu" in firma.ozet(a)                                              # kalanlar arama kutusundan seçilir
assert "bulamadım" in firma.ozet(firma.firma_profili("zzqxw"))
o = firma.firma_profili(anahtar_=p["anahtar"])                              # düğme yolu: eşleştirme atlanır
assert o["durum"] == "profil" and o["ihale_sayisi"] == p["ihale_sayisi"]
uye = firma.anahtar("1461 Yapı Grup İnşaat Sanayi Ticaret Limited Şirketi")   # veride ortaklıkla kazanmış bir firma
ort_yazim = [y for k, f in firma.ad_tablosu().items() if f["ortaklik"] and f" {uye} " in f" {k} " for y in f["adlar"]]
ort_ikn = veri.sorgu(f"SELECT ikn FROM sonuclar WHERE ilan_turu = ? AND yuklenici IN ({','.join('?' * len(ort_yazim))}) "
                     f"AND substr(bulten_tarihi, 1, 7) IN ({','.join('?' * len(aylar))})",
                     [araclar.ASIL_SONUC] + ort_yazim + aylar)
beklenen = len({r[0].split("-")[0] for r in ort_ikn})                       # ortaklıkla kazandığı ihale (doğrudan sayım)
assert beklenen >= 1                                                        # örnek gerçekten ortaklıkla kazanmış
pu = firma.firma_profili(anahtar_=uye) if uye in firma.ad_tablosu() else {"ortaklik_ihale": beklenen}   # tek başına kazanmamışsa
assert pu.get("ortaklik_ihale") == beklenen, (pu.get("ortaklik_ihale"), beklenen)

# ---------- 3. ajan bağlantısı (model çağırmaz) ----------
import ajan                                                                 # yönlendirme katmanı
p_, sil = ajan.filtreleri_temizle({"firma": "Özkanlar Tabuldot Temizlik"}, " 1",
                                  gecmis_metni=veri.arama_metni("1. Özkanlar Tabuldot Temizlik İnşaat — 14 ihale"))
assert p_.get("firma") and not sil, (p_, sil)                               # ad sadece önceki cevapta: silinmez
p_, sil = ajan.filtreleri_temizle({"firma": "Uydurma Firma"}, " en çok kim kazanıyor", gecmis_metni="")
assert "firma" not in p_ and sil                                            # uydurma firma silinir
r = ajan.firma_dogrudan(firma.eslestir("imicryl")["adaylar"][0]["anahtar"])   # düğme yolu: modelsiz
assert "firma_profili" in r["tablolar"] and r["araclar"][0][0] == "firma_profili", r.keys()
assert r["tablolar"]["firma_profili"][0]["İKN"] and "Kazanan" not in r["tablolar"]["firma_profili"][0]
r = ajan.firma_dogrudan("yok boyle bir anahtar")
assert "bulamadım" in r["cevap"] and not r["tablolar"]
n = ajan.gecmis_notu({"tablolar": {"firma_siralamasi": [{"Sıra": "1", "Firma": "A Ltd"}, {"Sıra": "2", "Firma": "B AŞ"}]}})
assert "1. A Ltd" in n and "2. B AŞ" in n, n                                # model "2. kim" sorusunu anlasın
n = ajan.gecmis_notu({"tablolar": {}, "secenekler": [{"anahtar": "x", "etiket": "X Ltd · 3 ihale", "ad": "X Ltd"}]})
assert "1. X Ltd" in n, n
r = ajan._firma_sonucu(firma.firma_profili("özkan"), [], {})                # düğme etiketinde iş türü ve il
assert len(r["secenekler"]) == min(firma.eslestir("özkan")["toplam"], firma.LISTE_SINIRI)
assert any(s_["etiket"].count(" · ") >= 3 for s_ in r["secenekler"]), r["secenekler"][0]   # ad · N ihale · tür · il
assert ajan.gecmis_notu(r).count("; ") == firma.ADAY_SINIRI - 1             # modelin notunda sadece ilk 8
p_ = ajan.firma_onayi({"firma": "Imıcryl"}, veri.arama_metni("Imıcrl nasıl bir firma?"))
assert p_["onay"] is True                                                   # model adı düzeltti: kod onay ister
p_ = ajan.firma_onayi({"firma": "Imıcryl"}, veri.arama_metni("Imıcryl nasıl bir firma?"))
assert p_["onay"] is False
assert any(t["name"] == "firma_profili" for t in ajan.ARAC_TANIMLARI)       # araç modele tanıtıldı

print("firma_testi: hepsi geçti")
