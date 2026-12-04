"""Ajanın veritabanı araçları. Model SQL yazmaz; sadece bu fonksiyonları parametreyle çağırır.
Halüsinasyona karşı kurallar kodun içinde: kapsam kontrolü, kısımlı ihale kuralı, şüpheli kayıt ayıklama, az veri uyarısı."""
import re                                                           # tarih biçimi
import math                                                          # ondalık toplam (fsum: sıradan bağımsız)
import statistics                                                    # ortanca (medyan) ve çeyrekler için
from datetime import datetime                                       # "henüz teklif tarihi geçmemiş" ilanlar için
from bulten import ILLER                                            # 81 il listesi (tek yerde tutulur)
import veri                                                         # tüm SQL veri.py'den geçer

TAM_AY_ESIGI = 15            # bir ay en az bu kadar günün bülteni okunmuşsa istatistiğe girer
AZ_VERI = 20                 # bundan az kayda dayanan oranlarda "az veri" uyarısı
ORAN_ALT, ORAN_UST = 0.2, 1.5    # bedel / yaklaşık maliyet bu aralığın dışındaysa kaynakta şüpheli değer
ORNEK_SAYISI = 5             # cevapta gösterilecek örnek İKN sayısı (kullanıcı EKAP'tan doğrulayabilsin)
LISTE_SINIRI = 20            # listelerde en fazla kaç satır döner
KISA_KELIME = 2              # bu uzunlukta ve daha kısa konu kelimesi tam kelime aranır ("et" "etüt"ü bulmasın; "süt" "sütü"yü bulsun)
DONEM_YOK ="İstenen dönemde tam okunmuş ay yok."   # ajan bu mesajı görünce cevaba elimdeki dönemi ekler
ASIL_SONUC = "İHALE SONUÇLARININ İLANLARI"
# Sonuç kayıt türleri (bülten bölümü -> ekranda görünen ad). İhalesiz alımlarda (istisna, kapsam dışı) yaklaşık maliyet
# çoğu zaman işin TAMAMININ maliyeti (DMO: tek İKN, firmalara kalem kalem iş): oran ve teklif istatistiğine girmez.
ESKI_MUNFERIT = "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME"           # eski okuyucunun kesik etiketi (aşağıda)
# Adlar KİK'in TAM bölüm başlığı (bulten.BILINEN; 2026-12-04 düzeltmesinden önce münferit adı kesik okunuyordu).
# 13(b)/1: 4734 m.13/b-1 kapsamında ilan edilen ihaleler; ihale ile yapılan alım, rekabetli sayılır.
ALIM_TURLERI = {"İHALE SONUÇLARININ İLANLARI": "İhale",
                "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI": "İhale (13/b-1)",
                "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI": "Çerçeve anlaşma",
                "13(b)/1 KAPSAMINDAKİ ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI":
                    "Çerçeve anlaşma (13/b-1)",
                "İSTİSNA SONUÇLARININ İLANLARI": "İstisna",
                "KAPSAM DIŞI SONUÇLARININ İLANLARI": "Kapsam dışı",
                # ESKİ OKUMA (2026-12-04 öncesi): 13(b)/1 sonuçları bu kesik adla yazılmıştı (3.949 kayıt, 2024-06..08).
                # SQLite donmuş arşivi bu adı tutuyor; yeniden okuma öncesi PostgreSQL de. Araçlardan düşmesin.
                ESKI_MUNFERIT: "İhale (13/b-1)"}
REKABETLI = tuple(t for t in ALIM_TURLERI if "İSTİSNA" not in t and "KAPSAM DIŞI" not in t)   # ihaleyle yapılan alımlar
IHALESIZ = ("İSTİSNA SONUÇLARININ İLANLARI", "KAPSAM DIŞI SONUÇLARININ İLANLARI")          # ihale yapılmadan
ALIMLAR = {"hepsi": REKABETLI + IHALESIZ, "ihale": REKABETLI, "ihalesiz": IHALESIZ}       # araçların "alim" filtresi
IHALESIZ_NOTU = ("İhalesiz alımlar (istisna ve kapsam dışı; ör. Devlet Malzeme Ofisi ilaç ve tıbbi sarf alımları) ayrı "
                 "sayıldı: ihale yapılmadığı ve yaklaşık maliyet çoğu zaman işin tamamını gösterdiği için oran ve teklif "
                 "istatistiğine katılmadı. Toplam bedele sadece TL sözleşmeler dahil.")
ASIL_ILAN = "İHALE İLANLARI"
ASIL_ILANLAR = (ASIL_ILAN, "13(b)/1 KAPSAMINDAKİ İHALE İLANLARI")   # açık ihale aramasında asıl ilanlar
DEGISIKLIK_ILANLARI = ("İHALE DÜZELTME İLANLARI", "İHALE İPTAL İLANLARI",   # açık ilanda uyarı: düzeltme / iptal
                       "13(b)/1 KAPSAMINDAKİ İHALE DÜZELTME İLANLARI", "13(b)/1 KAPSAMINDAKİ İHALE İPTAL İLANLARI")
TURLER = ["Mal", "Hizmet", "Yapım", "Danışmanlık"]
# Usul adı iki tabloda farklı yazılıyor ("açık ihale" / "Açık", "pazarlık" / "Pazarlık (MD 21 F)"); hepsi bu başlangıçlarla eşleşir
USULLER = {"açık": "açık%", "pazarlık": "pazarlık%", "belli istekliler": "belli%"}


# ---------- yardımcılar ----------

AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _ay_adi(ay):
    """'2024-06' -> 'Haziran 2024' (model dönemi kullanıcıya bu haliyle aktarsın)."""
    return f"{AY_ADLARI[int(ay[5:7]) - 1]} {ay[:4]}"


def _araliklar(aylar):
    """['2024-06','2024-07','2024-09'] -> 'Haziran 2024 – Temmuz 2024, Eylül 2024' (modele hazır, okunur metin)."""
    if not aylar:
        return "yok"
    sayi = lambda ay: int(ay[:4]) * 12 + int(ay[5:7])               # ayı tek bir sayıya çevir: ardışıklığı anlamak için
    parcalar, bas, onceki = [], aylar[0], aylar[0]
    for ay in aylar[1:] + [None]:
        if ay is None or sayi(ay) != sayi(onceki) + 1:              # ardışıklık bozuldu: bir aralığı kapat
            parcalar.append(_ay_adi(bas) if bas == onceki else f"{_ay_adi(bas)} – {_ay_adi(onceki)}")
            bas = ay
        onceki = ay or onceki
    return ", ".join(parcalar)


def kapsam():
    """Hangi aylar istatistik için yeterince okunmuş? Araçlar her hesaptan önce buna bakar."""
    satirlar = veri.sorgu("SELECT substr(bulten_tarihi, 1, 7) AS ay, COUNT(DISTINCT bulten_tarihi) "
                          "FROM islenen_dosyalar GROUP BY ay /* sira: kume */")   # ay tekil; sıra Python'da
    satirlar = sorted(satirlar)                                     # ay sırası (kesin, kaynaktan bağımsız)
    tam = [ay for ay, gun in satirlar if gun >= TAM_AY_ESIGI]
    eksik = [ay for ay, gun in satirlar if gun < TAM_AY_ESIGI]
    son = veri.sorgu("SELECT MAX(bulten_tarihi) FROM islenen_dosyalar")[0][0]
    return {"tam_aylar": tam, "eksik_aylar": eksik, "son_bulten": son,
            "ozet": f"Tam okunmuş aylar: {_araliklar(tam)}. Eksik aylar: {_araliklar(eksik)}. Son bülten: {son}."}


def _il_bul(il):
    """'izmir' / 'İZMİR' -> 'İzmir'. 81 il dışındaysa None."""
    for ad in ILLER:
        if veri.tr_kucuk(ad) == veri.tr_kucuk(il.strip()):
            return ad
    return None


MAKS_KELIME = 20                                                    # bir alanda en çok kaç kelime/ifade (SQLite ifade sınırı, hız)
MAKS_KELIME_UZUNLUK = 100                                           # bir kelime/ifadenin en çok uzunluğu (SQLite LIKE sınırı 50.000 bayt)
TARIH = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")                      # "2025", "2025-01", "2025-01-01"


def _ayir(metin):
    """'perde, stor perde' ya da ['perde','stor perde'] -> ['perde', 'stor perde'] (arama biçimine çevrilmiş).
    Tekrarlar atılır; en çok MAKS_KELIME ifade, her biri en çok MAKS_KELIME_UZUNLUK karakter (iki kaynakta aynı sonuç)."""
    liste = metin if isinstance(metin, list) else str(metin).split(",")
    sonuc = []
    for k in liste:
        a = (veri.arama_metni(str(k)) or "").strip()[:MAKS_KELIME_UZUNLUK].strip() if k else ""
        if a and a not in sonuc:
            sonuc.append(a)
    return sonuc[:MAKS_KELIME]


def tarih_hatasi(*tarihler):
    """Tarih parametreleri metin ve YYYY / YYYY-AA / YYYY-AA-GG biçiminde mi? Değilse sade hata metni (yoksa None).
    Model şemaya rağmen sayı/liste/True gönderebilir: SQLite metne çevirip YANLIŞ veri, PostgreSQL hata verirdi."""
    for t in tarihler:
        if t is None:
            continue
        if not isinstance(t, str) or not TARIH.fullmatch(t):
            return f"Geçersiz tarih: {t!r}. Biçim YYYY-AA-GG olmalı (ör. 2025-01-01)."
    return None


def _kelimeler(metin, kelime_basi=False):
    """LIKE kalıpları. kelime_basi=True: '% perde%' (kelime 'perde' ile başlamalı; 'stor perde' gibi ifade de olur);
    False: '%perde%' (metnin herhangi bir yeri: idare ve firma adı için)."""
    if not kelime_basi:
        return [f"%{k}%" for k in _ayir(metin)]
    kaliplar = []
    for k in _ayir(metin):
        if len(k) <= KISA_KELIME:                                   # "et": tam kelime ("etüt", "etiket" eşleşmesin)
            kaliplar += [f"% {k} %", f"% {k}"]                      # ortada ya da sonda
        else:
            kaliplar.append(f"% {k}%")                              # kelime başı: "perde" -> "perdeler" de olur
    return kaliplar


def _eslesen(konu, kelimeler):
    """Konuda hangi arama kelimesi geçti? Yanlış eşleşmeyi (ör. 'stor' -> 'storage') görünür kılmak için."""
    metin = (veri.arama_metni(konu) or "") + " "                    # sonda boşluk: tam kelime kontrolü için
    return next((k for k in _ayir(kelimeler) if (f" {k} " if len(k) <= KISA_KELIME else f" {k}") in metin),
                None) if kelimeler else None


def _ihale_kodu(ikn):
    """'2024/1406909-4' -> '2024/1406909': kısımlı ihalenin kısımları tek ihale sayılsın."""
    return ikn.split("-")[0]


def _tur_bul(tur):
    """'mal' / 'YAPIM' / 'yapim' / 'danismanlik' -> 'Mal' / 'Yapım' / 'Danışmanlık'. Bulunamazsa None."""
    sade = lambda s: veri.tr_kucuk(s).translate(str.maketrans("çğıöşü", "cgiosu"))   # Türkçe harfsiz yazımı da kabul et
    return next((t for t in TURLER if sade(t) == sade(tur.strip())), None)


def _filtre(tablo, tur=None, usul=None, il=None, konu=None, idare=None, yuklenici=None, haric=None):
    """Ortak WHERE parçalarını kurar. Döner: (koşullar, parametreler, hata, notlar)."""
    kosul, param, notlar = [], [], []
    if tur:
        if not _tur_bul(tur):
            return None, None, f"Geçersiz tür: {tur}. Seçenekler: {', '.join(TURLER)}", notlar
        kosul.append("tur = ?"); param.append(_tur_bul(tur))
    if usul:
        if usul not in USULLER:
            return None, None, f"Geçersiz usul: {usul}. Seçenekler: {', '.join(USULLER)}", notlar
        kosul.append(f"{veri.KUCUK('usul')} LIKE ?"); param.append(USULLER[usul])
    if konu:
        k = _kelimeler(konu, kelime_basi=True)                      # kelimelerden HERHANGİ biri, kelime başında geçsin (VEYA)
        if not k:                                                   # "/" gibi: aranacak kelime kalmadı
            return None, None, f"Konu anlaşılamadı: {str(konu)[:50]!r}. Bir iş adı yazın (ör. temizlik).", notlar
        kosul.append("(" + " OR ".join(f"{veri.ARAMA('konu')} LIKE ?" for _ in k) + ")"); param += k
    if haric:
        for k in _kelimeler(haric, kelime_basi=True):               # bu kelimelerden biri geçen konular atılır ('storage' gibi)
            kosul.append(f"{veri.ARAMA('konu')} NOT LIKE ?"); param.append(k)
    if idare and veri.arama_metni(str(idare)).split() == ["dmo"]:   # DMO adı çoğu kayıtta kısaltmasız yazılı
        idare = "devlet malzeme ofisi"
    if idare:
        if not _kelimeler(idare):
            return None, None, f"İdare adı anlaşılamadı: {str(idare)[:50]!r}.", notlar
        kosul.append(f"{veri.ARAMA('idare')} LIKE ?"); param += _kelimeler(idare)[:1]
    if yuklenici and tablo == "sonuclar":
        if not _kelimeler(yuklenici):
            return None, None, f"Firma adı anlaşılamadı: {str(yuklenici)[:50]!r}.", notlar
        kosul.append(f"{veri.ARAMA('yuklenici')} LIKE ?"); param += _kelimeler(yuklenici)[:1]
    if il:
        ad = _il_bul(il)
        if not ad:
            return None, None, f"Geçersiz il: {il}", notlar
        if tablo == "ilanlar":
            kosul.append("il = ?"); param.append(ad)
        else:
            # Sonuç ilanında il yazmıyor. İl iki yoldan bulunur: aynı İKN'nin ihale ilanı, ya da ilanlarda
            # SADECE bu ilde görünen bir idare adı ("İL SAĞLIK MÜDÜRLÜĞÜ" gibi birçok ilde olan adlar kullanılmaz).
            kosul.append(f"(ikn IN (SELECT ikn FROM ilanlar WHERE il = ?) OR {veri.KUCUK('idare')} IN ("
                         f"SELECT k FROM (SELECT {veri.KUCUK('idare')} AS k, COUNT(DISTINCT il) AS n, MAX(il) AS i "
                         "FROM ilanlar WHERE il IS NOT NULL AND idare IS NOT NULL GROUP BY k) AS tek_il "
                         "WHERE n = 1 AND i = ?))")
            param += [ad, ad]
            notlar.append("Sonuç ilanlarında il yazmadığı için il, idarenin ihale ilanından bulundu; "
                          "eşleşmeyen sonuçlar bu sayıya dahil değil, gerçek sayı daha yüksek olabilir.")
    return kosul, param, None, notlar


def _donem(baslangic, bitis):
    """İstenen tarih aralığındaki TAM ayları seçer. Döner: (aylar, uyarılar)."""
    k = kapsam()
    bas, son = (baslangic or "0000-00")[:7], (bitis or "9999-99")[:7]
    aylar = [ay for ay in k["tam_aylar"] if bas <= ay <= son]
    eksik = [ay for ay in k["eksik_aylar"] if aylar and aylar[0] <= ay <= aylar[-1]]   # dönemin içindeki boşluklar
    uyari = [f"Şu aylar eksik okunduğu için hesaba katılmadı: {_araliklar(eksik)}."] if eksik else []
    return aylar, uyari


def alim_kosulu(alim):
    """alim filtresi -> (SQL koşulu, parametreler, hata). None: 'hepsi'."""
    alim = alim or "hepsi"
    if not isinstance(alim, str) or alim not in ALIMLAR:          # liste / sayı gibi yanlış tip: sade hata
        return None, None, f"Geçersiz alım türü: {str(alim)[:30]}. Seçenekler: {', '.join(ALIMLAR)}"
    turler = list(ALIMLAR[alim])
    return f"ilan_turu IN ({','.join('?' * len(turler))})", turler, None


def _oran(r):
    """Kazanan teklif / yaklaşık maliyet. Döner: (oran ya da None, neden)."""
    if r.get("ilan_turu") in IHALESIZ:                              # yaklaşık maliyet çoğu zaman tüm işin: kıyaslanamaz
        return None, "ihalesiz"
    bedel, yaklasik, kisim, kisimli, para = r["sozlesme_bedeli"], r["yaklasik_maliyet"], r["kisim_yaklasik"], r["kisimli"], r["para_birimi"]
    if para != "TRY" or not bedel:
        return None, "doviz_ya_da_bedel_yok"
    if not kisimli and yaklasik:
        oran = bedel / yaklasik
    elif kisimli and kisim and yaklasik and 0 < kisim < yaklasik - 0.01:
        oran = bedel / kisim                                        # kısmın kendi yaklaşık maliyeti biliniyor
    else:
        return None, "kisimli_kisim_maliyeti_yok"                   # tüm ihalenin maliyetiyle tek kısmın bedeli kıyaslanamaz
    if not ORAN_ALT <= oran <= ORAN_UST:
        return None, "supheli_oran"                                 # kaynakta tutarsız giriş (ör. aylık maliyet, toplam bedel)
    return oran, None


SONUC_ALANLARI = ["ikn", "idare", "konu", "bulten_tarihi", "ihale_tarihi", "usul", "tur", "yaklasik_maliyet",
                  "kisim_yaklasik", "kisimli", "sozlesme_bedeli", "para_birimi", "teklif_sayisi", "yuklenici", "ilan_turu"]


# Sözleşmenin kendi yaklaşık maliyeti: kısımlı ihalede kısmın maliyeti (biliniyorsa), değilse ihalenin. Sadece TL.
# _kendi_yaklasik ile aynı kural (SQL'de sıralama için).
YAKLASIK_SQL = ("CASE WHEN COALESCE(para_birimi, 'TRY') != 'TRY' THEN NULL "
                "WHEN ilan_turu IN ('" + "', '".join(IHALESIZ) + "') THEN NULL "   # ihalesiz: tüm işin maliyeti
                "WHEN COALESCE(kisimli, 0) = 0 THEN yaklasik_maliyet "
                "WHEN kisim_yaklasik > 0 AND kisim_yaklasik < yaklasik_maliyet - 0.01 THEN kisim_yaklasik END")
SIRALAMA = {"yeni": "bulten_tarihi DESC, tur, ilan_turu, sira",     # varsayılan: en yeni sonuç ilanı önce; eşitse anahtar
            "bedel": "CASE WHEN COALESCE(para_birimi, 'TRY') = 'TRY' THEN sozlesme_bedeli END DESC NULLS LAST, "
                     "bulten_tarihi DESC, tur, ilan_turu, sira",
            "yaklasik_maliyet": f"{YAKLASIK_SQL} DESC NULLS LAST, bulten_tarihi DESC, tur, ilan_turu, sira"}


def _kendi_yaklasik(r):
    """Sözleşmenin kendi yaklaşık maliyeti (TL). Kısımlı ihalede kısmın maliyeti bilinmiyorsa None:
    tüm ihalenin maliyeti tek kısmınki gibi gösterilmez."""
    if (r["para_birimi"] or "TRY") != "TRY" or r.get("ilan_turu") in IHALESIZ:
        return None
    if not r["kisimli"]:
        return r["yaklasik_maliyet"]
    kisim, yaklasik = r["kisim_yaklasik"], r["yaklasik_maliyet"]
    return kisim if kisim and yaklasik and 0 < kisim < yaklasik - 0.01 else None


def _sonuclari_getir(kosul, param, aylar=None, sinir=None, siralama="yeni", alim="hepsi"):
    """Sonuç kayıtlarını sözlük listesi olarak getirir. siralama: SIRALAMA anahtarı; alim: ALIMLAR anahtarı."""
    turler = list(ALIMLAR[alim])
    kosul = [f"ilan_turu IN ({','.join('?' * len(turler))})"] + kosul
    param = turler + param
    if aylar is not None:
        kosul.append("substr(bulten_tarihi, 1, 7) IN (" + ",".join("?" * len(aylar)) + ")"); param = param + aylar
    sql = (f"SELECT {', '.join(SONUC_ALANLARI)} FROM sonuclar WHERE {' AND '.join(kosul)} "
           f"ORDER BY {SIRALAMA[siralama]}" + (f" LIMIT {int(sinir)}" if sinir else ""))
    return [dict(zip(SONUC_ALANLARI, s)) for s in veri.sorgu(sql, param)]


# ---------- ajanın çağıracağı araçlar ----------

def _ihalesiz_ozeti(kayitlar):
    """İhalesiz alım kayıtlarının sayısı ve TL toplamı (oran yok: yaklaşık maliyet çoğu zaman tüm işin)."""
    return {"alim_sayisi": len({_ihale_kodu(r["ikn"]) for r in kayitlar}), "sozlesme_sayisi": len(kayitlar),
            "toplam_bedel_try": round(math.fsum(r["sozlesme_bedeli"] or 0 for r in kayitlar
                                                if (r["para_birimi"] or "TRY") == "TRY"), 2),
            "not": IHALESIZ_NOTU}


def sonuc_istatistigi(tur=None, usul=None, il=None, konu=None, haric=None, idare=None, baslangic=None, bitis=None,
                      alim=None):
    """Sonuçlanmış ihalelerin özeti: kazanan teklif / yaklaşık maliyet (ortanca, sözleşme bazında),
    teklif sayısı ve tek teklif oranı (ihale bazında: kısımlı ihale bir kez sayılır). Oran ve teklif sadece ihaleyle
    yapılan alımlardan (ihale + çerçeve); ihalesiz alımlar (istisna, kapsam dışı) "ihalesiz" bloğunda sayı ve bedel."""
    if tarih_hatasi(baslangic, bitis):                                 # sayı/liste/bozuk tarih: sade hata
        return {"hata": tarih_hatasi(baslangic, bitis)}
    alim = alim or "hepsi"
    if alim_kosulu(alim)[2]:
        return {"hata": alim_kosulu(alim)[2]}
    kosul, param, hata, notlar = _filtre("sonuclar", tur, usul, il, konu, idare, haric=haric)
    if hata:
        return {"hata": hata}
    aylar, uyarilar = _donem(baslangic, bitis)
    if not aylar:
        return {"veri_yok": DONEM_YOK, "kapsam": kapsam()["ozet"]}
    kayitlar = _sonuclari_getir(kosul, param, aylar, alim="ihale") if alim != "ihalesiz" else []
    ihalesiz = _sonuclari_getir(kosul, param, aylar, alim="ihalesiz") if alim != "ihale" else []
    if not kayitlar and not ihalesiz:
        return {"veri_yok": "Bu filtrelere uyan sonuçlanmış ihale bulunamadı.", "donem": _araliklar(aylar)}

    oranlar, dislanan = [], {"doviz_ya_da_bedel_yok": 0, "kisimli_kisim_maliyeti_yok": 0, "supheli_oran": 0}
    for r in kayitlar:
        oran, neden = _oran(r)
        r["oran"] = oran
        if oran is None:
            dislanan[neden] += 1
        else:
            oranlar.append(oran)
    ihale_teklif = {}                                               # İKN -> teklif sayısı (kısımlar tek ihale)
    for r in kayitlar:
        if r["teklif_sayisi"] is not None:
            kod = _ihale_kodu(r["ikn"])
            ihale_teklif[kod] = max(ihale_teklif.get(kod, 0), r["teklif_sayisi"])
    teklifler = list(ihale_teklif.values())

    sonuc = {
        "donem": _araliklar(aylar),
        "sozlesme_sayisi": len(kayitlar),
        "ihale_sayisi": len({_ihale_kodu(r["ikn"]) for r in kayitlar}),
        "oran_dayandigi_sozlesme": len(oranlar),
        "oran_ortanca_yuzde": round(100 * statistics.median(oranlar), 1) if oranlar else None,
        "indirim_ortanca_yuzde": round(100 - 100 * statistics.median(oranlar), 1) if oranlar else None,   # "yüzde kaç indirim" sorusu
        "oran_ceyrekler_yuzde": [round(100 * q, 1) for q in statistics.quantiles(oranlar, n=4)][0::2] if len(oranlar) >= 4 else None,
        "teklif_sayisi_ortanca": statistics.median(teklifler) if teklifler else None,
        "tek_teklif_yuzde": round(100 * sum(t == 1 for t in teklifler) / len(teklifler), 1) if teklifler else None,
        "oran_disi_birakilan": dislanan,
        "ornekler": [{"ikn": r["ikn"], "idare": r["idare"], "konu": (r["konu"] or "")[:80], "sonuc_ilani": r["bulten_tarihi"],
                      "eslesen_kelime": _eslesen(r["konu"], konu), "alim_turu": ALIM_TURLERI[r["ilan_turu"]],
                      "oran_yuzde": round(100 * r["oran"], 1) if r.get("oran") else None}
                     for r in (kayitlar or ihalesiz)[:ORNEK_SAYISI]],
        "uyarilar": uyarilar + notlar,
        "not": "Oran = kazanan teklif / yaklaşık maliyet, ortanca, sözleşme bazında. Kısımlı ihalelerde sadece kısmın "
               "kendi maliyeti biliniyorsa hesaplanır. Teklif sayısı ve tek teklif oranı ihale bazında. Tutarlar nominal TL.",
    }
    if ihalesiz:
        sonuc["ihalesiz"] = _ihalesiz_ozeti(ihalesiz)
    if alim == "ihalesiz":                                          # ihale istatistiği istenmedi: "0 sözleşme" denmesin
        for k in ("sozlesme_sayisi", "ihale_sayisi", "oran_dayandigi_sozlesme", "oran_disi_birakilan"):
            sonuc[k] = None
    elif not kayitlar:
        sonuc["uyarilar"].append("Bu filtrelerde ihaleyle yapılmış alım yok; oran ve teklif istatistiği hesaplanamadı.")
    elif len(oranlar) < AZ_VERI:
        sonuc["uyarilar"].append(f"Oran sadece {len(oranlar)} kayda dayanıyor; temkinli yorumlanmalı.")
    return sonuc


def sonuc_listesi(tur=None, usul=None, il=None, konu=None, haric=None, idare=None, yuklenici=None, baslangic=None, bitis=None,
                  sirala=None, alim=None):
    """Tek tek sonuçlanmış ihaleler: kim, ne kadara, kaç teklifle kazandı. sirala: 'yeni' (varsayılan, en yeniden eskiye),
    'bedel' (sözleşme bedeli büyükten), 'yaklasik_maliyet' (yaklaşık maliyet büyükten). alim: hepsi / ihale / ihalesiz;
    her satırda alım türü (İhale / Çerçeve anlaşma / İstisna / Kapsam dışı)."""
    if tarih_hatasi(baslangic, bitis):                                 # sayı/liste/bozuk tarih: sade hata
        return {"hata": tarih_hatasi(baslangic, bitis)}
    sirala = sirala or "yeni"
    if sirala not in SIRALAMA:
        return {"hata": f"Geçersiz sıralama: {sirala}. Seçenekler: {', '.join(SIRALAMA)}"}
    alim = alim or "hepsi"
    if alim_kosulu(alim)[2]:
        return {"hata": alim_kosulu(alim)[2]}
    kosul, param, hata, notlar = _filtre("sonuclar", tur, usul, il, konu, idare, yuklenici, haric)
    if hata:
        return {"hata": hata}
    if baslangic:
        kosul.append("bulten_tarihi >= ?"); param.append(baslangic)
    if bitis:
        kosul.append("bulten_tarihi <= ?"); param.append(bitis)
    ak, ap, _ = alim_kosulu(alim)
    sayim = veri.sorgu(f"SELECT ikn, ilan_turu FROM sonuclar WHERE {ak}" + "".join(f" AND {k}" for k in kosul)
                       + " /* sira: kume */", ap + param)            # sadece sayılır
    toplam = len(sayim)
    ihale = len({_ihale_kodu(i) for i, t in sayim if t not in IHALESIZ})          # ihaleyle yapılan alım (ihale) sayısı
    ihalesiz_alim = len({_ihale_kodu(i) for i, t in sayim if t in IHALESIZ})
    dagilim = {}
    for _, t in sayim:
        dagilim[ALIM_TURLERI[t]] = dagilim.get(ALIM_TURLERI[t], 0) + 1
    kayitlar = _sonuclari_getir(kosul, param, sinir=LISTE_SINIRI, siralama=sirala, alim=alim)
    liste = []
    for r in kayitlar:
        oran, neden = _oran(r)
        liste.append({"ikn": r["ikn"], "idare": r["idare"], "konu": (r["konu"] or "")[:100],
                      "eslesen_kelime": _eslesen(r["konu"], konu), "usul": r["usul"],
                      "alim_turu": ALIM_TURLERI[r["ilan_turu"]],
                      "sonuc_ilani": r["bulten_tarihi"], "yuklenici": r["yuklenici"],
                      "yaklasik_maliyet": _kendi_yaklasik(r),       # kısımlıda kısmın kendi maliyeti; bilinmiyorsa boş
                      "sozlesme_bedeli": r["sozlesme_bedeli"], "para_birimi": r["para_birimi"],
                      "teklif_sayisi": r["teklif_sayisi"],
                      "oran_yuzde": round(100 * oran, 1) if oran else None,
                      "oran_yok_nedeni": neden})
    uyarilar = notlar + (["Bazı aylar eksik okundu; liste tam olmayabilir."] if kapsam()["eksik_aylar"] else [])
    if sirala == "yaklasik_maliyet":
        uyarilar.append("Kısımlı ihalelerde kısmın kendi yaklaşık maliyeti bilinmiyorsa o sözleşme sıralamada sona kalır; "
                        "döviz sözleşmeler sıralamaya girmez.")
    if any(t in dagilim for t in ("İstisna", "Kapsam dışı")):
        uyarilar.append("Listede ihalesiz alımlar (istisna / kapsam dışı) da var; bunlarda yaklaşık maliyet işin tamamını "
                        "gösterdiği için yaklaşık maliyet ve oran yazılmadı.")
    return {"eslesen_sozlesme": toplam, "eslesen_ihale": ihale, "eslesen_ihalesiz_alim": ihalesiz_alim, "alim_dagilimi": dict(sorted(dagilim.items())),
            "gosterilen": len(liste), "siralama": sirala, "sonuclar": liste, "uyarilar": uyarilar}


def acik_ihaleler(tur=None, usul=None, il=None, konu=None, haric=None, idare=None):
    """Teklif tarihi henüz geçmemiş ihale ilanları (en yakın tarihten başlayarak)."""
    kosul, param, hata, notlar = _filtre("ilanlar", tur, usul, il, konu, idare, haric=haric)
    if hata:
        return {"hata": hata}
    simdi = datetime.now().strftime("%Y-%m-%d %H:%M")
    kosul = ["ilan_turu IN (" + ",".join("?" * len(ASIL_ILANLAR)) + ")", "ihale_tarihi >= ?"] + kosul
    param = [*ASIL_ILANLAR, simdi] + param
    alanlar = ["ikn", "tur", "idare", "il", "konu", "ihale_tarihi", "usul", "bulten_tarihi"]
    satirlar = veri.sorgu(f"SELECT {', '.join(alanlar)} FROM ilanlar WHERE {' AND '.join(kosul)} "
                          f"ORDER BY ihale_tarihi NULLS FIRST, bulten_tarihi DESC, tur, ilan_turu, sira", param)   # aynı İKN: en yeni bülten
    tekil = {}
    for s in satirlar:                                              # aynı İKN birden fazla bültende olabilir: birini tut
        tekil.setdefault(s[0], dict(zip(alanlar, s)))
        tekil[s[0]]["eslesen_kelime"] = _eslesen(s[4], konu)
    ilanlar = list(tekil.values())[:LISTE_SINIRI]
    if ilanlar:                                                     # takip edilecek ihalede düzeltme ya da iptal ilanı var mı?
        ikn_listesi = [i["ikn"] for i in ilanlar]
        degisen = veri.sorgu("SELECT ikn, ilan_turu FROM ilanlar WHERE ikn IN (" + ",".join("?" * len(ikn_listesi)) + ") "
                             "AND ilan_turu IN (" + ",".join("?" * len(DEGISIKLIK_ILANLARI)) + ") "
                             "ORDER BY bulten_tarihi, tur, ilan_turu, sira",
                             ikn_listesi + list(DEGISIKLIK_ILANLARI))   # son ilan uyarıyı belirler
        for ikn, tur_adi in degisen:
            tekil[ikn]["uyari"] = "İPTAL EDİLMİŞ" if "İPTAL" in tur_adi else "Düzeltme ilanı var, EKAP'tan kontrol et"
    if not konu and len(tekil) > 200:                               # konu verilmemiş: kullanıcı büyük ihtimalle belli bir iş arıyordu
        notlar.append("Konu filtresi verilmedi, tüm açık ilanlar listelendi. Soruda iş konusu varsa konu ile tekrar çağır.")
    return {"toplam_eslesen": len(tekil), "gosterilen": len(ilanlar), "ilanlar": ilanlar,
            "son_bulten": kapsam()["son_bulten"], "uyarilar": notlar}


def firma_siralamasi(tur=None, usul=None, il=None, konu=None, haric=None, idare=None, baslangic=None, bitis=None,
                     alim=None):
    """En çok iş alan firmalar (ilk 10): ihaleyle kazandığı ihale + ihalesiz alım (istisna / kapsam dışı) sayısı.
    Sadece tam okunmuş aylar sayılır."""
    if tarih_hatasi(baslangic, bitis):                                 # sayı/liste/bozuk tarih: sade hata
        return {"hata": tarih_hatasi(baslangic, bitis)}
    alim = alim or "hepsi"
    if alim_kosulu(alim)[2]:
        return {"hata": alim_kosulu(alim)[2]}
    kosul, param, hata, notlar = _filtre("sonuclar", tur, usul, il, konu, idare, haric=haric)
    if hata:
        return {"hata": hata}
    aylar, uyarilar = _donem(baslangic, bitis)
    if not aylar:
        return {"veri_yok": DONEM_YOK, "kapsam": kapsam()["ozet"]}
    kayitlar = [r for r in _sonuclari_getir(kosul, param, aylar, alim=alim) if r["yuklenici"]]
    if not kayitlar:
        return {"veri_yok": "Bu filtrelere uyan sonuçlanmış ihale bulunamadı.", "donem": _araliklar(aylar)}
    firmalar = {}
    for r in kayitlar:                                              # büyük/küçük harf ve noktalama farkını birleştir
        anahtar = veri.arama_metni(r["yuklenici"]).strip()
        f = firmalar.setdefault(anahtar, {"adlar": {}, "ihaleler": set(), "ihalesiz": set(), "sozlesme": 0,
                                          "bedeller": [], "ornek": []})
        f["adlar"][r["yuklenici"]] = f["adlar"].get(r["yuklenici"], 0) + 1
        f["ihalesiz" if r["ilan_turu"] in IHALESIZ else "ihaleler"].add(_ihale_kodu(r["ikn"]))
        f["sozlesme"] += 1
        if r["sozlesme_bedeli"] and (r["para_birimi"] or "TRY") == "TRY":
            f["bedeller"].append(r["sozlesme_bedeli"])
        if len(f["ornek"]) < 3:
            f["ornek"].append(r["ikn"])
    for f in firmalar.values():
        f["bedel"] = math.fsum(f["bedeller"])
    if alim == "ihalesiz":                                          # sadece ihalesiz: ihalesiz alım sayısına göre
        anahtar_ = lambda f: (-len(f["ihalesiz"]), -f["bedel"])
    else:                                                           # "en çok ihale kazanan": ihale sayısı önce
        anahtar_ = lambda f: (-len(f["ihaleler"]), -len(f["ihalesiz"]), -f["bedel"])
    sirali = sorted(firmalar.values(), key=anahtar_)[:10]
    ihalesiz_ilk = []                                               # ihalesiz alımlarda (DMO vb.) en çok alanlar
    if alim == "hepsi":
        ihalesiz_ilk = [{"yuklenici": max(f["adlar"], key=f["adlar"].get), "ihalesiz_alim": len(f["ihalesiz"])}
                        for f in sorted((f for f in firmalar.values() if f["ihalesiz"]),
                                        key=lambda f: (-len(f["ihalesiz"]), -f["bedel"]))[:5]]
    liste = [{"sira": i + 1, "yuklenici": max(f["adlar"], key=f["adlar"].get), "ihale_sayisi": len(f["ihaleler"]),
              "ihalesiz_alim": len(f["ihalesiz"]),
              "sozlesme_sayisi": f["sozlesme"], "toplam_bedel_try": round(f["bedel"], 2),
              "ornek_ikn": ", ".join(f["ornek"])} for i, f in enumerate(sirali)]
    uyarilar = notlar + uyarilar + ["Firma adları sadece büyük/küçük harf ve noktalama farkına göre birleştirildi; "
                                    "aynı firma farklı yazılmışsa ayrı satırlarda görünebilir.",
                                    "Toplam bedele sadece TL sözleşmeler dahil."]
    return {"donem": _araliklar(aylar), "sozlesme_sayisi": len(kayitlar),
            "ihale_sayisi": len({_ihale_kodu(r["ikn"]) for r in kayitlar if r["ilan_turu"] not in IHALESIZ}),
            "ihalesiz_alim_sayisi": len({_ihale_kodu(r["ikn"]) for r in kayitlar if r["ilan_turu"] in IHALESIZ}),
            "firma_sayisi": len(firmalar), "firmalar": liste, "ihalesiz_ilk": ihalesiz_ilk,
            "uyarilar": uyarilar + (["İhalesiz alımlar (istisna ve kapsam dışı; ör. Devlet Malzeme Ofisi ilaç ve "
                                     "tıbbi sarf alımları) ayrı sütunda sayıldı; sıralama "
                                     + ("ihalesiz alım sayısına göre." if alim == "ihalesiz" else
                                        "ihale sayısına göre, ihalesiz alımlarda en çok alan firmalar ayrıca verildi.")]
                                    if any(r["ilan_turu"] in IHALESIZ for r in kayitlar) else [])}