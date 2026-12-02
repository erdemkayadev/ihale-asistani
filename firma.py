"""Firma / rakip profili: firma adını eşleştirme (eksik, hatalı, Türkçe harfsiz yazım) ve kazandığı ihalelerin profili.
Rakamları ve cevap metnini KOD üretir; model sadece aracı çağırır. Veride sadece kazanan var (kaybedilen teklif yok)."""
import functools                                                    # ad tablosunu bir kez hazırlayıp bellekte tutmak için
import math                                                         # ondalık toplam (fsum)
import re                                                           # ortaklık adını tanımak için
import statistics                                                   # ortanca oran için
from datetime import date, timedelta                                # "son 6 ay" sınırı için
from collections import Counter                                     # yazım ve sayım tabloları için

import araclar                                                      # ortak kurallar: dönem, oran, ihale kodu, asıl sonuç
import veri                                                         # SQL ve arama metni

TURKCESIZ = str.maketrans("çğıöşüâîû", "cgiosuaiu")                 # "imicryl" = "ımıcryl", "ozkan" = "özkan"
AY_SAYISI_SON = 6                                                   # "son 6 ayda kaç ihale"
ADAY_SINIRI = 8                                                     # metinde numaralı / düğme olarak kaç aday
LISTE_SINIRI = 200                                                  # arama kutusunda en çok kaç aday (çok kazanan önce)
TABLO_SINIRI = 20                                                   # profil tablosunda son kaç sözleşme
ILK = 5                                                             # en çok kazandığı ilk 5 idare / il

KISALTMA_IKILI = {("a", "s"): ["anonim", "sirketi"],                # "A.Ş." -> "a s"
                  ("ltd", "sti"): ["limited", "sirketi"]}           # "Ltd. Şti."
KISALTMA = {"as": ["anonim", "sirketi"], "ltd": ["limited"], "sti": ["sirketi"], "san": ["sanayi"],
            "tic": ["ticaret"], "koop": ["kooperatif"], "ins": ["insaat"], "taah": ["taahhut"],
            "ith": ["ithalat"], "ihr": ["ihracat"], "paz": ["pazarlama"], "hiz": ["hizmetleri"],
            "mak": ["makina"], "muh": ["muhendislik"], "ltdsti": ["limited", "sirketi"]}   # tek biçime çevrilir
ORTAKLIK = re.compile(r"\bis ortakligi\b|\bortak girisim\b")         # iş ortaklığı adları (anahtar üzerinde)
TUR_KELIMELERI = {"anonim", "sirketi", "limited", "sanayi", "ticaret", "ve", "ithalat", "ihracat",
                  "kooperatif", "koop"}                             # "kullanıcı yazdı mı" kontrolünde sayılmaz


def anahtar(ad):
    """Firma adının karşılaştırma biçimi: küçük harf, noktalama yok, Türkçe harfsiz, kısaltmalar tam hâliyle.
    Kelime SİLİNMEZ: 'Ltd. Şti.' ile 'A.Ş.' ayrı kalır, 'Özkan Temizlik' ile 'Özkan Temizlik İnşaat' ayrı kalır."""
    kelimeler = (veri.arama_metni(ad) or "").translate(TURKCESIZ).split()   # "A.Ş" -> ["a", "s"]
    sonuc, i = [], 0
    while i < len(kelimeler):
        ikili = tuple(kelimeler[i:i + 2])                           # iki kelimelik kısaltma ("a s", "ltd sti")
        if ikili in KISALTMA_IKILI:
            sonuc += KISALTMA_IKILI[ikili]; i += 2
            continue
        sonuc += KISALTMA.get(kelimeler[i], [kelimeler[i]])         # tek kelimelik kısaltma ya da kelimenin kendisi
        i += 1
    return " ".join(sonuc)


@functools.lru_cache(maxsize=1)
def ad_tablosu():
    """Asıl sonuçlardaki bütün kazanan adları anahtarına göre toplar (bir kez, bellekte):
    {anahtar: {"adlar": {yazım: sözleşme}, "ihale": farklı ihale sayısı, "ortaklik": bool, "kelimeler": [...],
               "is_turu": en çok kazandığı iş türü, "il": en çok kazandığı il (bulunamazsa None)}}.
    İl ve iş türü aday listesinde rakibi tanımak için (kullanıcı rakibini adından çok ilinden ve işinden tanır).
    Not: yeni bülten okununca uygulama yeniden başlatılmalı (tablo bellekte)."""
    ak, ap, _ = araclar.alim_kosulu("hepsi")                        # ihaleli + ihalesiz alımlar (istisna / kapsam dışı)
    satirlar = veri.sorgu(f"SELECT yuklenici, ikn, tur, idare, sozlesme_tarihi, ilan_turu FROM sonuclar WHERE {ak} "
                          "AND yuklenici IS NOT NULL AND yuklenici != '' "
                          "ORDER BY sozlesme_tarihi DESC NULLS LAST, bulten_tarihi DESC, tur, ilan_turu, sira",
                          ap)                                       # kesin sıra: en yeni sözleşme önce
    ilan_il = dict(veri.sorgu("SELECT ikn, il FROM ilanlar WHERE il IS NOT NULL "
                              "ORDER BY bulten_tarihi, tur, ilan_turu, sira"))   # İKN -> il; aynı İKN'de en yeni ilan kazanır
    tek_il = _tek_il_idareler()                                     # yoksa: sadece tek ilde görünen idare
    yazim_anahtari, idare_il, tablo = {}, {}, {}
    for yazim, ikn, tur, idare, tarih, ilan_turu in satirlar:
        if yazim not in yazim_anahtari:                             # aynı yazımı bir kez biçimle (60 bin farklı yazım)
            yazim_anahtari[yazim] = anahtar(yazim)
        a = yazim_anahtari[yazim]
        if not a:
            continue
        f = tablo.setdefault(a, {"adlar": Counter(), "ihaleler": {}, "son_tur": {}, "son_il": {}, "ihalesiz": set()})
        f["adlar"][yazim] += 1
        kod = araclar._ihale_kodu(ikn)
        if ilan_turu in araclar.IHALESIZ:                           # ihalesiz alım (istisna / kapsam dışı) İKN'si
            f["ihalesiz"].add(kod)
        if kod not in f["ihaleler"]:                                # kısımlı ihale bir kez: (iş türü, il)
            if idare not in idare_il:
                idare_il[idare] = tek_il.get(veri.tr_kucuk(idare or ""))
            f["ihaleler"][kod] = (tur, ilan_il.get(kod) or idare_il[idare])
        t, i = f["ihaleler"][kod]
        if tarih:                                                   # eşitlik kuralı için her il/türün EN SON sözleşmesi
            if t and tarih > f["son_tur"].get(t, ""):
                f["son_tur"][t] = tarih
            if i and tarih > f["son_il"].get(i, ""):
                f["son_il"][i] = tarih
    sonuc = {}
    for a, f in tablo.items():
        turler = Counter(t for t, _ in f["ihaleler"].values() if t)
        iller = Counter(i for _, i in f["ihaleler"].values() if i)
        ihalesiz = len(f["ihalesiz"] & f["ihaleler"].keys())
        sonuc[a] = {"adlar": dict(f["adlar"]), "ihale": len(f["ihaleler"]), "ortaklik": bool(ORTAKLIK.search(a)),
                    "ihaleli": len(f["ihaleler"]) - ihalesiz, "ihalesiz": ihalesiz,   # "ihale": toplam (sıralama için)
                    "kelimeler": a.split(), "is_turu": _en_cok(turler, f["son_tur"]),
                    "il": _en_cok(iller, f["son_il"]),
                    "iller": dict(iller), "turler": dict(turler)}   # il / tür ipucuyla aday bulmak için
    return sonuc


def _en_cok(sayac, son_tarih):
    """En çok geçen değer; eşitlikte EN SON sözleşmesi olan (firma şu an nerede/ne iş yapıyor), o da eşitse ad sırası.
    Counter.most_common eşitlikte satır sırasına bakar: kaynaktan bağımsız ve anlamlı kural (Erdem onayı, 2026-12-02)."""
    if not sayac:
        return None
    return min(sayac, key=lambda d: (-sayac[d], _ters(son_tarih.get(d, "")), d))


def _ters(tarih):
    """Tarihi azalan sıraya çeviren anahtar (yeni önce; tarihsiz en sona)."""
    return tuple(-ord(h) for h in tarih) + (1,) if tarih else (2,)


@functools.lru_cache(maxsize=1)
def _tek_il_idareler():
    """Sadece tek ilde görünen idare adları -> il (araclar._filtre'deki il kuralının aynısı; bir kez hesaplanır)."""
    return dict(veri.sorgu(f"SELECT k, i FROM (SELECT {veri.KUCUK('idare')} AS k, COUNT(DISTINCT il) AS n, MAX(il) AS i "
                           "FROM ilanlar WHERE il IS NOT NULL AND idare IS NOT NULL GROUP BY k) AS tek_il "
                           "WHERE n = 1 /* sira: kume */"))         # k tekil (GROUP BY): sözlük


def yazilmis_mi(firma_adi, soru, gecmis=""):
    """Modelin araca verdiği firma adını kullanıcı gerçekten yazdı ya da seçti mi? Şirket türü kelimeleri sayılmaz.
    - Adın bir kelimesi ŞU ANKİ soruda geçiyorsa kullanıcı yeni ad yazıyordur: bütün kelimeler soruda geçmeli
      (model önceki listeden ya da kendi bilgisinden ad tamamlayamaz: 'özkan tekirdağda' -> 'Özkan Asbaş' onaylı).
    - Hiçbiri geçmiyorsa ('2', 'ilki', 'o firma') listeden seçimdir: ad önceki mesajlarda geçmeli.
    Yazılmamışsa kod onay ister ('Imıcrl' -> model 'Imıcryl'; tahmin doğru olsa da sormadan profil açılmaz)."""
    kelimeler = [k for k in anahtar(firma_adi).split() if k not in TUR_KELIMELERI]
    sorudaki = set(anahtar(soru).split())
    if any(k in sorudaki for k in kelimeler):                       # yeni ad yazıyor
        return all(k in sorudaki for k in kelimeler)
    gecmistekiler = set(anahtar(gecmis).split())                    # listeden seçim
    return bool(kelimeler) and all(k in gecmistekiler for k in kelimeler)


def gorunen_ad(a):
    """Anahtarın ekranda gösterilecek adı: en sık kullanılan yazım."""
    adlar = ad_tablosu()[a]["adlar"]
    return max(adlar, key=adlar.get)


def _benzer_kelime(aranan, kelime):
    """Yazım hatası toleransı (5+ harf): aranan, kelimenin başıyla tek harf farkla eşleşiyor mu ('imcryl' ~ 'imicryl')."""
    from ajan import _bir_harf_farkli                               # aynı kural il/konu süzgecinde de kullanılıyor
    n = len(aranan)
    return any(_bir_harf_farkli(aranan, kelime[:m]) for m in (n - 1, n, n + 1) if m > 0)


def eslestir(aranan, sinir=LISTE_SINIRI):
    """Yazılan adı firmalarla eşleştirir. Döner: {"tur": "tek" | "aday" | "oneri" | "yok",
    "adaylar": [{"anahtar", "ad", "ihale", "is_turu", "il"}] (en çok LISTE_SINIRI, çok kazanan önce),
    "toplam": eşleşen firma sayısı, "benzer": int}.
    tek: tek firma ya da adın birebir yazıldığı firma (benzer = aynı kelimeleri taşıyan diğer firma sayısı);
    aday: birden çok firma (kullanıcı seçer); oneri: sadece yazım hatası toleransıyla bulunanlar (kullanıcı seçer)."""
    hedef = anahtar(aranan)
    parcalar = hedef.split()
    if not parcalar:
        return {"tur": "yok", "adaylar": [], "toplam": 0, "benzer": 0}
    firmalar = {a: f for a, f in ad_tablosu().items() if not f["ortaklik"]}   # ortaklık ayrı firma sayılmaz
    bulunan = [a for a, f in firmalar.items()
               if all(any(k.startswith(p) for k in f["kelimeler"]) for p in parcalar)]   # her kelime bir kelime başı
    tur = "aday"
    if hedef in bulunan:                                            # ad birebir yazılmış: o firma (listeden seçim döngüsü olmaz)
        return {"tur": "tek", "adaylar": [_aday(hedef)], "toplam": 1, "benzer": len(bulunan) - 1}
    if not bulunan:                                                 # yazım hatası: tek harf farkıyla dene, sadece öneri
        tur = "oneri"
        bulunan = [a for a, f in firmalar.items()
                   if all(any(k.startswith(p) or (len(p) >= 5 and _benzer_kelime(p, k)) for k in f["kelimeler"])
                          for p in parcalar)]
    if not bulunan:
        return {"tur": "yok", "adaylar": [], "toplam": 0, "benzer": 0}
    tam_kelime = all(p in firmalar[bulunan[0]]["kelimeler"] for p in parcalar)   # yazılan her kelime adda TAM geçiyor mu
    if len(bulunan) == 1 and tur == "aday" and tam_kelime:          # "özkan" -> "özkanlar" gibi kelime başı ise yine sor
        tur = "tek"
    bulunan.sort(key=lambda a: -firmalar[a]["ihale"])               # çok kazanan önce
    return {"tur": tur, "adaylar": [_aday(a) for a in bulunan[:sinir]], "toplam": len(bulunan), "benzer": 0}


def _aday(a):
    """Aday satırı: anahtar, görünen ad, kazandığı ihale / ihalesiz alım sayısı, en çok kazandığı iş türü ve il."""
    f = ad_tablosu()[a]
    return {"anahtar": a, "ad": gorunen_ad(a), "ihale": f["ihale"], "ihaleli": f["ihaleli"], "ihalesiz": f["ihalesiz"],
            "is_turu": f["is_turu"], "il": f["il"]}


# ---------- profil ----------


def _iller(kayitlar):
    """İl dağılımı: ihale başına bir il (Counter). Bulunamayan sayılmaz (alt sınır)."""
    return Counter(il for il in _ihale_illeri(kayitlar).values() if il)


def _ihale_illeri(kayitlar):
    """Her ihalenin ili: aynı İKN'nin ihale ilanı, yoksa tek ilde görünen idare. Döner: {ihale kodu: il ya da None}."""
    kodlar = sorted({araclar._ihale_kodu(r["ikn"]) for r in kayitlar})
    ilan_il = {}
    for i in range(0, len(kodlar), 900):                            # SQLite parametre sınırı için parça parça
        parca = kodlar[i:i + 900]
        ilan_il.update(veri.sorgu(f"SELECT ikn, il FROM ilanlar WHERE il IS NOT NULL AND ikn IN "
                                  f"({','.join('?' * len(parca))}) ORDER BY bulten_tarihi, tur, ilan_turu, sira",
                                  parca))                           # aynı İKN'de en yeni ilan kazanır
    tek_il, ihale_il = _tek_il_idareler(), {}
    for r in kayitlar:
        kod = araclar._ihale_kodu(r["ikn"])
        if kod not in ihale_il:                                     # kısımlı ihale bir kez
            ihale_il[kod] = ilan_il.get(kod) or tek_il.get(veri.tr_kucuk(r["idare"] or ""))
    return ihale_il


def _yazim_kosulu(yazimlar):
    """yuklenici IN (...) koşulu ve parametreleri."""
    return f"yuklenici IN ({','.join('?' * len(yazimlar))})", list(yazimlar)


def _ipucu_uyanlar(anahtarlar, il=None, tur=None, konu=None):
    """İpucuna uyan firmalar: verilen HER ipucunda en az bir kazanılmış ihale (il: o ilde, tür: o türde,
    konu: konusu eşleşen ihale). Döner: uyan anahtarlar kümesi."""
    tablo = ad_tablosu()
    uyan = {a for a in anahtarlar
            if (not il or tablo[a]["iller"].get(il)) and (not tur or tablo[a]["turler"].get(tur))}
    if konu and uyan:                                               # konu: SQL ile (ad tablosunda konu yok)
        kosul, param, _, _ = araclar._filtre("sonuclar", konu=konu)
        ak, ap, _ = araclar.alim_kosulu("hepsi")
        yazim_firma = {y: a for a in uyan for y in tablo[a]["adlar"]}
        yazimlar, konulu = list(yazim_firma), set()
        for i in range(0, len(yazimlar), 900):                      # SQLite parametre sınırı için parça parça
            parca = yazimlar[i:i + 900]
            yk, yp = _yazim_kosulu(parca)
            konulu |= {yazim_firma[r[0]] for r in veri.sorgu(
                f"SELECT DISTINCT yuklenici FROM sonuclar WHERE {ak} AND {yk} AND {' AND '.join(kosul)} "
                "/* sira: kume */",                                # küme olarak kullanılır
                ap + yp + param)}
        uyan &= konulu
    return uyan


def _ipucu_metni(il=None, tur=None, konu=None):
    """'il: Tekirdağ, iş: yemek' (ek uyumu derdi olmasın diye ekli yazılmaz)."""
    return ", ".join(p for p in (f"il: {il}" if il else None, f"iş: {konu}" if konu else None,
                                 f"tür: {tur}" if tur else None) if p)


def _ipucuyla_adaylar(e, aranan, il, tur, konu):
    """Belirsiz eşleşmede il / iş / tür ipucu: uyan firmalar başta (etikette ipucu ili ve o ildeki ihale sayısı)."""
    tablo = ad_tablosu()
    hepsi = [x["anahtar"] for x in e["adaylar"]]                    # çok kazanan önce sıralı
    uyan = _ipucu_uyanlar(hepsi, il, tur, konu)
    sirali = [a for a in hepsi if a in uyan] + [a for a in hepsi if a not in uyan]
    adaylar = []
    for a in sirali[:LISTE_SINIRI]:
        x = _aday(a)
        if il and a in uyan:                                        # rakibi aradığı ilde görsün
            x["il"] = f"{il} ({tablo[a]['iller'][il]} ihale)"
        adaylar.append(x)
    return {"durum": "oneri" if e["tur"] == "oneri" else "aday", "aranan": aranan, "adaylar": adaylar,
            "toplam": len(hepsi), "ipucu_uyan": len(uyan), "ipucu": _ipucu_metni(il, tur, konu)}


def firma_profili(firma=None, konu=None, baslangic=None, bitis=None, anahtar_=None, onay=False, il=None, tur=None):
    """Bir firmanın kazandığı ihalelerin profili. firma: kullanıcının yazdığı ad (eksik/hatalı olabilir);
    anahtar_: düğmeden gelen kesin firma (eşleştirme atlanır); onay: tek firma bulunsa da kullanıcıya sor
    (model adı kendisi düzelttiyse; ajan.firma_onayi). Tek firma bulunamazsa aday/öneri listesi döner.
    il / tur / konu: firma KESİN belliyse profili süzer ('Özkan Asbaş'ın Tekirdağ'daki ihaleleri'); belirsizse
    firmayı bulmak için İPUCU olur ('Tekirdağ'daki Özkan')."""
    tablo = ad_tablosu()
    il_adi = araclar._il_bul(il) if il else None                    # "tekirdağ" -> "Tekirdağ"; tanınmazsa yok sayılır
    tur_adi = araclar._tur_bul(tur) if tur else None
    if anahtar_:
        if anahtar_ not in tablo:
            return {"durum": "yok", "aranan": anahtar_, "adaylar": [], "toplam": 0}
        a, benzer = anahtar_, 0
    else:
        ipucu = bool(il_adi or tur_adi or konu)
        e = eslestir(firma or "", sinir=None if ipucu else LISTE_SINIRI)   # ipucunda bütün eşleşenlere bakılır
        if e["tur"] == "tek" and onay:                              # tahmin doğru olabilir ama kullanıcı onaylasın
            e["tur"] = "aday"
        if e["tur"] in ("aday", "oneri") and ipucu:                 # belirsiz: ipucuyla bul
            return _ipucuyla_adaylar(e, firma, il_adi, tur_adi, konu)
        if e["tur"] != "tek":                                       # birden çok / öneri / yok: kullanıcı seçsin
            return {"durum": e["tur"], "aranan": firma, "adaylar": e["adaylar"], "toplam": e["toplam"]}
        a, benzer = e["adaylar"][0]["anahtar"], e["benzer"]
    ad = gorunen_ad(a)
    if araclar.tarih_hatasi(baslangic, bitis):                      # sayı/liste/bozuk tarih: sade hata
        return {"hata": araclar.tarih_hatasi(baslangic, bitis)}
    aylar, uyarilar = araclar._donem(baslangic, bitis)
    if not aylar:
        return {"veri_yok": araclar.DONEM_YOK, "firma": ad, "kapsam": araclar.kapsam()["ozet"]}
    # Firma kesin: profil HER ZAMAN tam (kullanıcı ili/işi çoğu zaman firmayı tanıtmak için söyler: "Gaziantep'te
    # Sibort diye bir firma"). Verilen il / iş / tür ayrı satırda sayılır, tablo o ihaleleri gösterir.
    yk, yp = _yazim_kosulu(tablo[a]["adlar"])
    kayitlar = araclar._sonuclari_getir([yk], yp, aylar)            # en yeni önce
    notlar = []
    if not kayitlar:
        return {"veri_yok": "Bu firmanın bu dönemde kazandığı ihale ya da ihalesiz alım yok.", "firma": ad,
                "donem": araclar._araliklar(aylar)}
    suzgec = _ipucu_metni(il_adi, tur_adi, konu)
    suzulmus = kayitlar
    if suzgec:
        kosul, param, hata, notlar = araclar._filtre("sonuclar", tur=tur_adi, konu=konu)   # il ayrıca (aşağıda)
        if hata:
            return {"hata": hata}
        if kosul:
            uyan_ikn = {r["ikn"] for r in araclar._sonuclari_getir(kosul + [yk], param + yp, aylar)}
            suzulmus = [r for r in suzulmus if r["ikn"] in uyan_ikn]
        if il_adi:                                                  # il: profildeki il dağılımıyla AYNI kural
            ihale_il = _ihale_illeri(kayitlar)
            suzulmus = [r for r in suzulmus if ihale_il.get(araclar._ihale_kodu(r["ikn"])) == il_adi]
            notlar = []                                             # alt sınır notu il satırında yazılıyor

    ihaleli = [r for r in kayitlar if r["ilan_turu"] not in araclar.IHALESIZ]   # oran / teklif / ihale sayısı bunlardan
    ihalesiz = [r for r in kayitlar if r["ilan_turu"] in araclar.IHALESIZ]
    kodlar = {araclar._ihale_kodu(r["ikn"]) for r in ihaleli}
    oranlar = [o for o in (araclar._oran(r)[0] for r in ihaleli) if o is not None]
    teklif = {}                                                     # ihale -> teklif sayısı (kısımlarda en büyüğü)
    for r in ihaleli:
        if r["teklif_sayisi"] is not None:
            k = araclar._ihale_kodu(r["ikn"])
            teklif[k] = max(teklif.get(k, 0), r["teklif_sayisi"])
    sinir = (date.today() - timedelta(days=30 * AY_SAYISI_SON)).isoformat()   # son 6 ay
    idare, tur, ihalesiz_idare = Counter(), Counter(), Counter()  # dağılımlar ihale sayısını tutar; ihalesiz ayrı
    for k, r in {araclar._ihale_kodu(r["ikn"]): r for r in reversed(ihaleli)}.items():   # ihale başına bir kayıt
        idare[r["idare"] or "-"] += 1
        tur[r["tur"] or "-"] += 1
    for k, r in {araclar._ihale_kodu(r["ikn"]): r for r in reversed(ihalesiz)}.items():  # alım başına bir kayıt
        ihalesiz_idare[r["idare"] or "-"] += 1
    ortak = [y for k, f in tablo.items() if f["ortaklik"] and f" {a} " in f" {k} " for y in f["adlar"]]   # firmanın ortaklıkları
    ortaklik_ihale = 0
    if ortak:
        ok_, op = _yazim_kosulu(ortak)
        ortaklik_ihale = len({araclar._ihale_kodu(r["ikn"])
                              for r in araclar._sonuclari_getir([ok_], op, aylar, alim="ihale")})   # metin "ihale" der
    if ihaleli and len(oranlar) < araclar.AZ_VERI:
        uyarilar.append(f"Oran sadece {len(oranlar)} sözleşmeye dayanıyor; temkinli yorumlanmalı.")
    return {
        "durum": "profil", "anahtar": a, "firma": ad, "benzer": benzer, "suzgec": suzgec,
        "suzgec_ihale": len({araclar._ihale_kodu(r["ikn"]) for r in suzulmus
                             if r["ilan_turu"] not in araclar.IHALESIZ}) if suzgec else None,
        "suzgec_ihalesiz": len({araclar._ihale_kodu(r["ikn"]) for r in suzulmus
                                if r["ilan_turu"] in araclar.IHALESIZ}) if suzgec else None,
        "donem": araclar._araliklar(aylar),
        "ihale_sayisi": len(kodlar), "sozlesme_sayisi": len(ihaleli),
        "toplam_bedel_try": _toplam(ihaleli),
        "ihalesiz_alim": len({araclar._ihale_kodu(r["ikn"]) for r in ihalesiz}), "ihalesiz_sozlesme": len(ihalesiz),
        "ihalesiz_bedel_try": _toplam(ihalesiz),
        "son_6_ay_ihale": len({araclar._ihale_kodu(r["ikn"]) for r in kayitlar if (r["bulten_tarihi"] or "") >= sinir}),
        "oran_ortanca_yuzde": round(100 * statistics.median(oranlar), 1) if oranlar else None,
        "indirim_ortanca_yuzde": round(100 - 100 * statistics.median(oranlar), 1) if oranlar else None,
        "oran_dayandigi_sozlesme": len(oranlar),
        "tek_teklif_ihale": sum(t == 1 for t in teklif.values()), "teklif_bilinen_ihale": len(teklif),
        "idareler": [[ad_, n] for ad_, n in idare.most_common(ILK)],
        "iller": [[il, n] for il, n in _iller(ihaleli).most_common(ILK)],
        "ihalesiz_idareler": [[ad_, n] for ad_, n in ihalesiz_idare.most_common(3)],
        "turler": dict(tur), "ortaklik_ihale": ortaklik_ihale,
        "sonuclar": [_satir(r) for r in (suzulmus or kayitlar)[:TABLO_SINIRI]],   # süzgece uyan yoksa son sözleşmeler
        "uyarilar": notlar + uyarilar,
    }


def _toplam(kayitlar):
    """TL sözleşme bedellerinin toplamı (fsum: sıradan bağımsız)."""
    return round(math.fsum(r["sozlesme_bedeli"] or 0 for r in kayitlar if (r["para_birimi"] or "TRY") == "TRY"), 2)


def _satir(r):
    """Profil tablosu satırı (sonuc_listesi biçimi; ajan.LISTE_ARACLARI sütunları)."""
    oran, _ = araclar._oran(r)
    return {"ikn": r["ikn"], "idare": r["idare"], "konu": (r["konu"] or "")[:100], "usul": r["usul"],
            "alim_turu": araclar.ALIM_TURLERI[r["ilan_turu"]],
            "sonuc_ilani": r["bulten_tarihi"], "yuklenici": r["yuklenici"], "yaklasik_maliyet": araclar._kendi_yaklasik(r),
            "sozlesme_bedeli": r["sozlesme_bedeli"], "para_birimi": r["para_birimi"], "teklif_sayisi": r["teklif_sayisi"],
            "oran_yuzde": round(100 * oran, 1) if oran else None}


# ---------- cevap metni (kod yazar) ----------

def _tl(sayi):
    """1234567.8 -> '1.234.568 TL'."""
    return f"{sayi:,.0f}".replace(",", ".") + " TL"


def _yuzde(sayi):
    """86.2 -> '%86,2'."""
    return "%" + str(sayi).replace(".", ",")


def aday_etiketi(x):
    """Aday yazısı: 'Ad · 37 ihale · Hizmet · Konya'; ihalesiz alımı varsa 'Ad · 0 ihale + 812 ihalesiz alım · Mal'
    (il / iş türü bilinmiyorsa yazılmaz)."""
    sayi = (f"{x['ihaleli']} ihale + {x['ihalesiz']} ihalesiz alım" if x.get("ihalesiz") else f"{x['ihale']} ihale")
    return " · ".join(p for p in (x["ad"], sayi, x.get("is_turu"), x.get("il")) if p)


def gosterilen(ham):
    """Metinde numaralı / düğme olarak gösterilecek aday sayısı: ipucu varsa sadece uyanlar (en çok ADAY_SINIRI),
    kalanlar kutuda. Arayüz ve geçmiş notu da bunu kullanır (numara ile düğme aynı firmayı göstersin)."""
    uyan = ham.get("ipucu_uyan")
    return min(uyan, ADAY_SINIRI) if uyan else min(len(ham.get("adaylar", [])), ADAY_SINIRI)


def _liste(adaylar, n):
    """Numaralı aday listesi (ilk n): '1. Ad · 37 ihale · Hizmet · Konya'."""
    return "\n".join(f"{i + 1}. {aday_etiketi(x)}" for i, x in enumerate(adaylar[:n]))


def ozet(ham):
    """firma_profili sonucunun kullanıcıya gösterilecek metni (model yazmaz)."""
    if ham.get("hata"):
        return f"Firma profili çıkarılamadı: {ham['hata']}"
    if ham.get("veri_yok"):
        donem = ham.get("donem") or araclar._araliklar(araclar.kapsam()["tam_aylar"])
        return f"{ham.get('firma', '')}: {ham['veri_yok']} Elimdeki veri şu dönemi kapsıyor: {donem}.".strip(": ")
    durum, aranan = ham.get("durum"), ham.get("aranan")
    if durum == "yok":
        return (f"\"{aranan}\" adıyla ihale kazanmış bir firma bulamadım. Adın bir kısmını (ör. ilk kelimesini) "
                "yazarak tekrar deneyin.")
    if durum in ("aday", "oneri"):
        toplam, n, uyan = ham["toplam"], gosterilen(ham), ham.get("ipucu_uyan")
        if uyan is not None and uyan == 0:                          # ipucu verildi ama uyan yok: açıkça söyle
            bas = (f"\"{aranan}\" adıyla, verdiğiniz bilgiye ({ham['ipucu']}) uyan firma bulamadım. "
                   f"Bu adla eşleşen {toplam} firma:")
        elif uyan == 1:                                             # ipucuna uyan tek firma: yine de onay
            bas = (f"\"{aranan}\" adıyla, verdiğiniz bilgiye ({ham['ipucu']}) uyan tek firma bu. "
                   "Bunu mu kastettiniz?")
        elif uyan:
            bas = (f"\"{aranan}\" adıyla {toplam} firma var; verdiğiniz bilgiye ({ham['ipucu']}) uyan {uyan} tanesi "
                   "aşağıda. Hangisini kastettiniz?")
        elif durum == "oneri":                                      # sadece yazım hatası toleransıyla bulundu
            bas = f"\"{aranan}\" adıyla tam eşleşen firma bulamadım. Bunlardan birini mi kastettiniz?"
        elif toplam == 1:                                           # kelime başıyla ya da düzeltilmiş adla tek firma: onay
            bas = f"\"{aranan}\" ile şu firmayı buldum. Bunu mu kastettiniz?"
        else:
            bas = f"\"{aranan}\" adıyla {toplam} firma buldum. Hangisini kastettiniz?"
        son = "Düğmeye tıklayın ya da numarasını yazın."
        if len(ham["adaylar"]) > n:                                 # kalanlar arama kutusunda
            kutuda = min(toplam, LISTE_SINIRI)
            son += (f" Diğerleri dahil {kutuda} firmayı aşağıdaki kutuda ad, il ya da iş türü yazarak "
                    "arayabilirsiniz.")
            if toplam > LISTE_SINIRI:
                son += f" Kutuda {LISTE_SINIRI} firma var; aradığınız yoksa adı biraz daha yazın."
        return f"{bas}\n\n{_liste(ham['adaylar'], n)}\n\n{son}"
    p = ham
    satirlar = [f"**{p['firma']}** — {p['donem']}", ""]
    if p["ihale_sayisi"]:
        satirlar.append(f"- **{p['ihale_sayisi']} ihale** kazandı ({p['sozlesme_sayisi']} sözleşme), toplam "
                        f"{_tl(p['toplam_bedel_try'])}.")
    else:
        satirlar.append("- Bu dönemde ihale yoluyla kazandığı sözleşme yok.")
    if p.get("ihalesiz_alim"):
        satirlar.append(f"- **İhalesiz alım** (istisna / kapsam dışı; ör. Devlet Malzeme Ofisi): {p['ihalesiz_alim']} alımda "
                        f"{p['ihalesiz_sozlesme']} sözleşme, toplam {_tl(p['ihalesiz_bedel_try'])} (TL sözleşmeler). Bunlarda ihale yapılmadığı "
                        "için oran hesaplanmadı.")
    satirlar.append(f"- Son 6 ayda {p['son_6_ay_ihale']} ihale / alım.")
    if p.get("suzgec"):                                             # sorulan il / iş: profil tam, bu ayrı satır
        alt = " (il her ihalede bulunamadığı için alt sınır)" if "il:" in p["suzgec"] else ""
        ihalesiz_ek = f" + {p['suzgec_ihalesiz']} ihalesiz alım" if p.get("suzgec_ihalesiz") else ""
        satirlar.append(f"- **{p['suzgec']}** için: {p['suzgec_ihale']} ihale{ihalesiz_ek}{alt}; aşağıdaki tablo "
                        "bunları gösteriyor." if p["suzgec_ihale"] or ihalesiz_ek else
                        f"- **{p['suzgec']}** için kazandığı ihale yok{alt}; tabloda son kazandığı sözleşmeler var.")
    if p["oran_ortanca_yuzde"] is not None:
        satirlar.append(f"- Kazanan teklif / yaklaşık maliyet: ortanca **{_yuzde(p['oran_ortanca_yuzde'])}** "
                        f"(yaklaşık {_yuzde(p['indirim_ortanca_yuzde'])} indirim; {p['oran_dayandigi_sozlesme']} sözleşmeye göre).")
    if p["teklif_bilinen_ihale"]:
        satirlar.append(f"- Tek teklifle kazandığı ihale: {p['tek_teklif_ihale']} / {p['teklif_bilinen_ihale']} "
                        "(teklif sayısı bilinenler içinde).")   # ek uyumu derdi olmasın diye sayılar ekten ayrı
    if p["idareler"]:
        satirlar.append("- En çok kazandığı idareler: " + "; ".join(f"{a} ({n})" for a, n in p["idareler"]) + ".")
    if p.get("ihalesiz_idareler"):
        satirlar.append("- İhalesiz alımlarda en çok: " + "; ".join(f"{a} ({n})" for a, n in p["ihalesiz_idareler"]) + ".")
    if p["iller"]:
        satirlar.append("- İller: " + ", ".join(f"{il} ({n})" for il, n in p["iller"]) +
                        " (il her ihalede bulunamadığı için alt sınır).")
    if p["turler"]:                                                 # ihalesi olmayan firmada (ör. sadece DMO) yazılmaz
        satirlar.append("- İş türü: " + ", ".join(f"{t} {n}" for t, n in sorted(p["turler"].items(), key=lambda x: -x[1]))
                        + ".")
    if p["ortaklik_ihale"]:
        satirlar.append(f"- Ayrıca {p['ortaklik_ihale']} ihaleyi iş ortaklığıyla kazandı (yukarıdaki sayılara dahil değil).")
    satirlar += [f"- ⚠️ {u}" for u in p.get("uyarilar", [])]
    if p.get("benzer"):
        satirlar.append(f"\nBenzer adlı {p['benzer']} firma daha var; başkasını kastettiyseniz adı farklı yazın.")
    tablo_metni = (f"{p['suzgec']} için kazandığı sözleşmeler" if p.get("suzgec_ihale") or p.get("suzgec_ihalesiz")
                   else "Son kazandığı sözleşmeler")
    satirlar.append(f"\n{tablo_metni} aşağıdaki tabloda. Bu bilgiler sadece kazandığı ihaleleri ve ihalesiz alımları "
                    "kapsar; kaybettiği teklifler bültende yer almaz.")
    return "\n".join(satirlar)
