"""Firma / rakip profili: firma adını eşleştirme (eksik, hatalı, Türkçe harfsiz yazım) ve kazandığı ihalelerin profili.
Rakamları ve cevap metnini KOD üretir; model sadece aracı çağırır. Veride sadece kazanan var (kaybedilen teklif yok)."""
import functools                                                    # ad tablosunu bir kez hazırlayıp bellekte tutmak için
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
    satirlar = veri.sorgu("SELECT yuklenici, ikn, tur, idare FROM sonuclar WHERE ilan_turu = ? AND yuklenici IS NOT NULL "
                          "AND yuklenici != ''", [araclar.ASIL_SONUC])
    ilan_il = dict(veri.sorgu("SELECT ikn, il FROM ilanlar WHERE il IS NOT NULL"))   # İKN -> il (ihale ilanından)
    tek_il = _tek_il_idareler()                                     # yoksa: sadece tek ilde görünen idare
    yazim_anahtari, idare_il, tablo = {}, {}, {}
    for yazim, ikn, tur, idare in satirlar:
        if yazim not in yazim_anahtari:                             # aynı yazımı bir kez biçimle (60 bin farklı yazım)
            yazim_anahtari[yazim] = anahtar(yazim)
        a = yazim_anahtari[yazim]
        if not a:
            continue
        f = tablo.setdefault(a, {"adlar": Counter(), "ihaleler": {}})
        f["adlar"][yazim] += 1
        kod = araclar._ihale_kodu(ikn)
        if kod not in f["ihaleler"]:                                # kısımlı ihale bir kez: (iş türü, il)
            if idare not in idare_il:
                idare_il[idare] = tek_il.get(veri.tr_kucuk(idare or ""))
            f["ihaleler"][kod] = (tur, ilan_il.get(kod) or idare_il[idare])
    sonuc = {}
    for a, f in tablo.items():
        turler = Counter(t for t, _ in f["ihaleler"].values() if t)
        iller = Counter(i for _, i in f["ihaleler"].values() if i)
        sonuc[a] = {"adlar": dict(f["adlar"]), "ihale": len(f["ihaleler"]), "ortaklik": bool(ORTAKLIK.search(a)),
                    "kelimeler": a.split(), "is_turu": turler.most_common(1)[0][0] if turler else None,
                    "il": iller.most_common(1)[0][0] if iller else None}
    return sonuc


@functools.lru_cache(maxsize=1)
def _tek_il_idareler():
    """Sadece tek ilde görünen idare adları -> il (araclar._filtre'deki il kuralının aynısı; bir kez hesaplanır)."""
    return dict(veri.sorgu("SELECT k, i FROM (SELECT tr_kucuk(idare) AS k, COUNT(DISTINCT il) AS n, MAX(il) AS i "
                           "FROM ilanlar WHERE il IS NOT NULL AND idare IS NOT NULL GROUP BY k) WHERE n = 1"))


def yazilmis_mi(firma_adi, metin):
    """Modelin araca verdiği firma adı kullanıcının yazdıklarında (soru + önceki mesajlar) geçiyor mu?
    Şirket türü kelimeleri sayılmaz. Geçmiyorsa model adı kendisi düzeltmiş/tamamlamıştır: kod onay ister
    ('Imıcrl' -> model 'Imıcryl' gönderdi; tahmini doğru olsa da kullanıcıya sorulmadan profil açılmaz)."""
    yazilan = set(anahtar(metin).split())
    return all(k in yazilan for k in anahtar(firma_adi).split() if k not in TUR_KELIMELERI)


def gorunen_ad(a):
    """Anahtarın ekranda gösterilecek adı: en sık kullanılan yazım."""
    adlar = ad_tablosu()[a]["adlar"]
    return max(adlar, key=adlar.get)


def _benzer_kelime(aranan, kelime):
    """Yazım hatası toleransı (5+ harf): aranan, kelimenin başıyla tek harf farkla eşleşiyor mu ('imcryl' ~ 'imicryl')."""
    from ajan import _bir_harf_farkli                               # aynı kural il/konu süzgecinde de kullanılıyor
    n = len(aranan)
    return any(_bir_harf_farkli(aranan, kelime[:m]) for m in (n - 1, n, n + 1) if m > 0)


def eslestir(aranan):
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
    return {"tur": tur, "adaylar": [_aday(a) for a in bulunan[:LISTE_SINIRI]], "toplam": len(bulunan), "benzer": 0}


def _aday(a):
    """Aday satırı: anahtar, görünen ad, kazandığı ihale sayısı, en çok kazandığı iş türü ve il."""
    f = ad_tablosu()[a]
    return {"anahtar": a, "ad": gorunen_ad(a), "ihale": f["ihale"], "is_turu": f["is_turu"], "il": f["il"]}


# ---------- profil ----------


def _iller(kayitlar):
    """Her ihalenin ili: aynı İKN'nin ihale ilanı, yoksa tek ilde görünen idare. Bulunamayan sayılmaz (alt sınır)."""
    kodlar = sorted({araclar._ihale_kodu(r["ikn"]) for r in kayitlar})
    ilan_il = {}
    for i in range(0, len(kodlar), 900):                            # SQLite parametre sınırı için parça parça
        parca = kodlar[i:i + 900]
        ilan_il.update(veri.sorgu(f"SELECT ikn, il FROM ilanlar WHERE il IS NOT NULL AND ikn IN "
                                  f"({','.join('?' * len(parca))})", parca))
    tek_il, il_sayim, gorulen = _tek_il_idareler(), Counter(), set()
    for r in kayitlar:
        kod = araclar._ihale_kodu(r["ikn"])
        if kod in gorulen:                                          # kısımlı ihale bir kez sayılır
            continue
        gorulen.add(kod)
        il = ilan_il.get(kod) or tek_il.get(veri.tr_kucuk(r["idare"] or ""))
        if il:
            il_sayim[il] += 1
    return il_sayim


def _yazim_kosulu(yazimlar):
    """yuklenici IN (...) koşulu ve parametreleri."""
    return f"yuklenici IN ({','.join('?' * len(yazimlar))})", list(yazimlar)


def firma_profili(firma=None, konu=None, baslangic=None, bitis=None, anahtar_=None, onay=False):
    """Bir firmanın kazandığı ihalelerin profili. firma: kullanıcının yazdığı ad (eksik/hatalı olabilir);
    anahtar_: düğmeden gelen kesin firma (eşleştirme atlanır); onay: tek firma bulunsa da kullanıcıya sor
    (model adı kendisi düzelttiyse; ajan.firma_onayi). Tek firma bulunamazsa aday/öneri listesi döner."""
    tablo = ad_tablosu()
    if anahtar_:
        if anahtar_ not in tablo:
            return {"durum": "yok", "aranan": anahtar_, "adaylar": [], "toplam": 0}
        a, benzer = anahtar_, 0
    else:
        e = eslestir(firma or "")
        if e["tur"] == "tek" and onay:                              # tahmin doğru olabilir ama kullanıcı onaylasın
            e["tur"] = "aday"
        if e["tur"] != "tek":                                       # birden çok / öneri / yok: kullanıcı seçsin
            return {"durum": e["tur"], "aranan": firma, "adaylar": e["adaylar"], "toplam": e["toplam"]}
        a, benzer = e["adaylar"][0]["anahtar"], e["benzer"]
    ad = gorunen_ad(a)
    aylar, uyarilar = araclar._donem(baslangic, bitis)
    if not aylar:
        return {"veri_yok": araclar.DONEM_YOK, "firma": ad, "kapsam": araclar.kapsam()["ozet"]}
    kosul, param, hata, notlar = araclar._filtre("sonuclar", konu=konu)   # isteğe bağlı konu süzgeci
    if hata:
        return {"hata": hata}
    yk, yp = _yazim_kosulu(tablo[a]["adlar"])
    kayitlar = araclar._sonuclari_getir(kosul + [yk], param + yp, aylar)   # en yeni önce
    if not kayitlar:
        return {"veri_yok": "Bu firmanın bu dönemde" + (" bu konuda" if konu else "") + " kazandığı ihale yok.",
                "firma": ad, "donem": araclar._araliklar(aylar)}

    kodlar = {araclar._ihale_kodu(r["ikn"]) for r in kayitlar}
    oranlar = [o for o in (araclar._oran(r)[0] for r in kayitlar) if o is not None]
    teklif = {}                                                     # ihale -> teklif sayısı (kısımlarda en büyüğü)
    for r in kayitlar:
        if r["teklif_sayisi"] is not None:
            k = araclar._ihale_kodu(r["ikn"])
            teklif[k] = max(teklif.get(k, 0), r["teklif_sayisi"])
    sinir = (date.today() - timedelta(days=30 * AY_SAYISI_SON)).isoformat()   # son 6 ay
    idare, tur = Counter(), Counter()
    for k, r in {araclar._ihale_kodu(r["ikn"]): r for r in reversed(kayitlar)}.items():   # ihale başına bir kayıt
        idare[r["idare"] or "-"] += 1
        tur[r["tur"] or "-"] += 1
    ortak = [y for k, f in tablo.items() if f["ortaklik"] and f" {a} " in f" {k} " for y in f["adlar"]]   # firmanın ortaklıkları
    ortaklik_ihale = 0
    if ortak:
        ok_, op = _yazim_kosulu(ortak)
        ortaklik_ihale = len({araclar._ihale_kodu(r["ikn"]) for r in araclar._sonuclari_getir(kosul + [ok_], param + op, aylar)})
    if len(oranlar) < araclar.AZ_VERI:
        uyarilar.append(f"Oran sadece {len(oranlar)} sözleşmeye dayanıyor; temkinli yorumlanmalı.")
    return {
        "durum": "profil", "anahtar": a, "firma": ad, "benzer": benzer, "konu": konu,
        "donem": araclar._araliklar(aylar),
        "ihale_sayisi": len(kodlar), "sozlesme_sayisi": len(kayitlar),
        "toplam_bedel_try": round(sum(r["sozlesme_bedeli"] or 0 for r in kayitlar
                                      if (r["para_birimi"] or "TRY") == "TRY"), 2),
        "son_6_ay_ihale": len({araclar._ihale_kodu(r["ikn"]) for r in kayitlar if (r["bulten_tarihi"] or "") >= sinir}),
        "oran_ortanca_yuzde": round(100 * statistics.median(oranlar), 1) if oranlar else None,
        "indirim_ortanca_yuzde": round(100 - 100 * statistics.median(oranlar), 1) if oranlar else None,
        "oran_dayandigi_sozlesme": len(oranlar),
        "tek_teklif_ihale": sum(t == 1 for t in teklif.values()), "teklif_bilinen_ihale": len(teklif),
        "idareler": [[ad_, n] for ad_, n in idare.most_common(ILK)],
        "iller": [[il, n] for il, n in _iller(kayitlar).most_common(ILK)],
        "turler": dict(tur), "ortaklik_ihale": ortaklik_ihale,
        "sonuclar": [_satir(r) for r in kayitlar[:TABLO_SINIRI]],
        "uyarilar": notlar + uyarilar,
    }


def _satir(r):
    """Profil tablosu satırı (sonuc_listesi biçimi; ajan.LISTE_ARACLARI sütunları)."""
    oran, _ = araclar._oran(r)
    return {"ikn": r["ikn"], "idare": r["idare"], "konu": (r["konu"] or "")[:100], "usul": r["usul"],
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
    """Aday yazısı: 'Ad · 37 ihale · Hizmet · Konya' (il / iş türü bilinmiyorsa yazılmaz)."""
    return " · ".join(p for p in (x["ad"], f"{x['ihale']} ihale", x.get("is_turu"), x.get("il")) if p)


def _liste(adaylar):
    """Numaralı aday listesi (ilk ADAY_SINIRI): '1. Ad · 37 ihale · Hizmet · Konya'."""
    return "\n".join(f"{i + 1}. {aday_etiketi(x)}" for i, x in enumerate(adaylar[:ADAY_SINIRI]))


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
        toplam = ham["toplam"]
        if durum == "oneri":                                        # sadece yazım hatası toleransıyla bulundu
            bas = f"\"{aranan}\" adıyla tam eşleşen firma bulamadım. Bunlardan birini mi kastettiniz?"
        elif toplam == 1:                                           # kelime başıyla ya da düzeltilmiş adla tek firma: onay
            bas = f"\"{aranan}\" ile şu firmayı buldum. Bunu mu kastettiniz?"
        else:
            bas = f"\"{aranan}\" adıyla {toplam} firma buldum. Hangisini kastettiniz?"
        son = "Düğmeye tıklayın ya da numarasını yazın."
        if toplam > ADAY_SINIRI:                                    # kalanlar arama kutusunda
            kutuda = min(toplam, LISTE_SINIRI)
            son += (f" Listede olmayanlar dahil {kutuda} firmayı aşağıdaki kutuda ad, il ya da iş türü yazarak "
                    "arayabilirsiniz.")
            if toplam > LISTE_SINIRI:
                son += f" Kutuda en çok kazanan {LISTE_SINIRI} firma var; aradığınız yoksa adı biraz daha yazın."
        return f"{bas}\n\n{_liste(ham['adaylar'])}\n\n{son}"
    p = ham
    satirlar = [f"**{p['firma']}** — {p['donem']}" + (f" (konu: {p['konu']})" if p.get("konu") else ""), ""]
    satirlar.append(f"- **{p['ihale_sayisi']} ihale** kazandı ({p['sozlesme_sayisi']} sözleşme), toplam "
                    f"{_tl(p['toplam_bedel_try'])}; son 6 ayda {p['son_6_ay_ihale']} ihale.")
    if p["oran_ortanca_yuzde"] is not None:
        satirlar.append(f"- Kazanan teklif / yaklaşık maliyet: ortanca **{_yuzde(p['oran_ortanca_yuzde'])}** "
                        f"(yaklaşık {_yuzde(p['indirim_ortanca_yuzde'])} indirim; {p['oran_dayandigi_sozlesme']} sözleşmeye göre).")
    if p["teklif_bilinen_ihale"]:
        satirlar.append(f"- Tek teklifle kazandığı ihale: {p['tek_teklif_ihale']} / {p['teklif_bilinen_ihale']} "
                        "(teklif sayısı bilinenler içinde).")   # ek uyumu derdi olmasın diye sayılar ekten ayrı
    if p["idareler"]:
        satirlar.append("- En çok kazandığı idareler: " + "; ".join(f"{a} ({n})" for a, n in p["idareler"]) + ".")
    if p["iller"]:
        satirlar.append("- İller: " + ", ".join(f"{il} ({n})" for il, n in p["iller"]) +
                        " (il her ihalede bulunamadığı için alt sınır).")
    satirlar.append("- İş türü: " + ", ".join(f"{t} {n}" for t, n in sorted(p["turler"].items(), key=lambda x: -x[1])) + ".")
    if p["ortaklik_ihale"]:
        satirlar.append(f"- Ayrıca {p['ortaklik_ihale']} ihaleyi iş ortaklığıyla kazandı (yukarıdaki sayılara dahil değil).")
    satirlar += [f"- ⚠️ {u}" for u in p.get("uyarilar", [])]
    if p.get("benzer"):
        satirlar.append(f"\nBenzer adlı {p['benzer']} firma daha var; başkasını kastettiyseniz adı farklı yazın.")
    satirlar.append("\nSon kazandığı sözleşmeler aşağıdaki tabloda. Bu bilgiler sadece kazandığı ihaleleri kapsar; "
                    "kaybettiği teklifler bültende yer almaz.")
    return "\n".join(satirlar)
