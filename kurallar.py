"""Kural motoru: kritik mevzuat sorularında sonucu KOD hesaplar (tasarım: docs/superpowers/specs/2026-12-01-kural-motoru-design.md).
Değerler aşağıdaki tabloda, her satır dayandığı maddeyi ve o maddede birebir geçmesi gereken ifadeyi (kanit) taşır.
Kanıt güncel metinde bulunamazsa kural kendiliğinden devre dışı kalır (eski kural asla sessizce cevap vermez)."""
import math                                                         # kuruş yuvarlama (yukarı)
import re                                                           # tarih ayıklama
from datetime import date, timedelta                                # pencere hesabı

import rag                                                          # _duz / alinti_belgede_mi (alıntı doğrulamasıyla aynı)
from mevzuat_hazirla import R_ZINCIR                                # R katsayısı kararının sürüm zinciri adı

MAL = "Mal Alımı İhaleleri Uygulama Yönetmeliği"                    # sürüm zinciri adları (mevzuat_belge.baslik)
HIZMET = "Hizmet Alımı İhaleleri Uygulama Yönetmeliği"
YAPIM = "Yapım İşleri İhaleleri Uygulama Yönetmeliği"
DANISMANLIK = "Danışmanlık Hizmet Alımı İhaleleri Uygulama Yönetmeliği"
KANUN = "4734 sayılı Kamu İhale Kanunu"
ORAN_6 = "teklif fiyatının sınır değere eşit veya üzerinde olması halinde teklif fiyatının % 6’sı"      # hizmet 55/2, yapım 56/2
ORAN_9 = "sınır değerin altında olması halinde ise yaklaşık maliyetin % 9’u oranında kesin teminat alınır"
MEKTUP_5 = "teklif geçerlilik süresinin bitiminden itibaren otuz günden az olmamak üzere"            # yönetmeliklerin (5). fıkrası

# konu, iş türü, değer, kabul türü, dayanak (zincir + madde + fıkra), kanıt ifadesi, kullanıcıya açıklama
KURALLAR = [
    {"id": "isd_mal_sure", "konu": "is_deneyimi_sure", "is_turu": "mal", "deger": 5, "birim": "yıl",
     "kabul_turu": "kesin kabul", "zincir": MAL, "madde": "37", "fikra": "(1)",
     "kanit": "son beş yıl içinde kesin kabul işlemleri tamamlanan mal alımlarıyla",
     "aciklama": "Mal alımında iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kesin kabulü yapılmış işe ait olmalı."},
    {"id": "isd_mal_ara", "konu": "is_deneyimi_ara", "is_turu": "mal", "deger": None, "birim": "",
     "kabul_turu": "kesin kabul", "zincir": MAL, "madde": "37", "fikra": "(2)",
     "kanit": "kesin kabul tarihi, ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında olan",
     "aciklama": "Kesin kabulü ilk ilan tarihi ile ihale tarihi arasında yapılan iş de sayılır."},
    {"id": "isd_mal_gecici", "konu": "is_deneyimi_eski_belge", "is_turu": "mal", "deger": None, "birim": "",
     "kabul_turu": "", "zincir": MAL, "madde": "Geçici 2", "fikra": "",
     "kanit": "bu Yönetmelikte öngörülen diğer şartları sağlaması halinde",
     "aciklama": "Eski tarihte düzenlenmiş belge diğer şartları sağlarsa kullanılabilir; bu hüküm süre şartını kaldırmaz."},
    {"id": "isd_hizmet_sure", "konu": "is_deneyimi_sure", "is_turu": "hizmet", "deger": 5, "birim": "yıl",
     "kabul_turu": "kabul", "zincir": HIZMET, "madde": "39", "fikra": "(1)",
     "kanit": "son beş yıl içinde kabul işlemleri tamamlanan hizmet alımlarıyla",
     "aciklama": "Hizmet alımında iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kabulü tamamlanmış işe ait olmalı."},
    {"id": "isd_hizmet_ara", "konu": "is_deneyimi_ara", "is_turu": "hizmet", "deger": None, "birim": "",
     "kabul_turu": "kabul", "zincir": HIZMET, "madde": "39", "fikra": "(2)",
     "kanit": "İlk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında kabul işlemleri tamamlanan hizmet işleri",
     "aciklama": "Kabulü ilk ilan tarihi ile ihale tarihi arasında tamamlanan iş de sayılır."},
    {"id": "isd_yapim_sure", "konu": "is_deneyimi_sure", "is_turu": "yapim", "deger": 15, "birim": "yıl",
     "kabul_turu": "geçici kabul", "zincir": YAPIM, "madde": "39", "fikra": "(2)",
     "kanit": "son onbeş yıl içinde geçici kabulü yapılan",
     "aciklama": "Yapım işinde iş deneyimi, ilk ilan tarihinden geriye son 15 yıl içinde geçici kabulü yapılmış işe ait olmalı."},
    {"id": "isd_yapim_ara", "konu": "is_deneyimi_ara", "is_turu": "yapim", "deger": None, "birim": "",
     "kabul_turu": "geçici kabul", "zincir": YAPIM, "madde": "39", "fikra": "(3)",
     "kanit": "Geçici kabul tarihi veya gerçekleşme oranının toplam sözleşme bedelinin en az % 80’ine ulaştığı tarihin, "
              "ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında",
     "aciklama": "Geçici kabulü ilk ilan tarihi ile ihale tarihi arasında yapılan iş de sayılır."},
    {"id": "isd_danismanlik_sure", "konu": "is_deneyimi_sure", "is_turu": "danismanlik", "deger": 5, "birim": "yıl",
     "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(1)",
     "kanit": "son beş yıl içinde kabul işlemleri tamamlanan danışmanlık hizmet alımlarıyla",
     "aciklama": "Danışmanlıkta iş deneyimi, ilk ilan tarihinden geriye son 5 yıl içinde kabulü tamamlanmış işe ait olmalı."},
    {"id": "isd_danismanlik_yapim_sure", "konu": "is_deneyimi_sure_yapimla_ilgili", "is_turu": "danismanlik", "deger": 15,
     "birim": "yıl", "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(1)",
     "kanit": "son onbeş yıl içinde kabul işlemleri tamamlanan yapımla ilgili danışmanlık hizmet işlerindeki",
     "aciklama": "Yapımla ilgili danışmanlık işlerinde süre son 15 yıldır."},
    {"id": "isd_danismanlik_ara", "konu": "is_deneyimi_ara", "is_turu": "danismanlik", "deger": None, "birim": "",
     "kabul_turu": "kabul", "zincir": DANISMANLIK, "madde": "38", "fikra": "(2)",
     "kanit": "ilk ilan veya davet tarihi ile ihale veya son başvuru tarihi arasında olan işler de birinci fıkra kapsamında",
     "aciklama": "Kabulü ilk ilan tarihi ile ihale tarihi arasında olan iş de sayılır."},
]

# ---------- teminatlar (2026-12-01) ----------
def _tem(id_, is_turu, deger, birim, zincir, madde, fikra, kanit, aciklama):
    """Teminat kuralı satırı (iş deneyimi satırlarıyla aynı biçim; kabul türü yok)."""
    return {"id": id_, "konu": "teminat", "is_turu": is_turu, "deger": deger, "birim": birim, "kabul_turu": "",
            "zincir": zincir, "madde": madde, "fikra": fikra, "kanit": kanit, "aciklama": aciklama}


KURALLAR += [
    _tem("tem_gecici", None, 3, "%", KANUN, "33", "", "teklif edilen bedelin % 3'ünden az olmamak üzere",
         "Geçici teminat, teklif edilen bedelin en az %3'üdür (tutarı istekli belirler, %3'ten az olamaz)."),
    _tem("tem_gecici_danismanlik", "danismanlik", None, "", KANUN, "33", "",
         "danışmanlık hizmeti ihalelerinde geçici teminat alınması zorunlu değildir",
         "Danışmanlık ihalelerinde, ihale dokümanında belirtilmişse geçici teminat alınması zorunlu değildir."),
    _tem("tem_kesin_kanun", None, 6, "%", KANUN, "43", "",
         "ihale bedeli üzerinden hesaplanmak suretiyle % 6 oranında kesin teminat alınır",
         "Kanuna göre kesin teminat, ihale bedelinin %6'sıdır."),
    _tem("tem_kesin_mal", "mal", 6, "%", MAL, "54", "(2)", "ihale bedelinin yüzde altısı oranında kesin teminat alınır",
         "Mal alımında kesin teminat, ihale bedelinin %6'sıdır."),
    _tem("tem_kesin_mal_istisna", "mal", None, "", MAL, "54", "(2)",
         "sözleşme yapılması ve kesin teminat alınması zorunlu değildir",
         "21/b, c ve f bentlerine göre yapılan mal alımlarında mal, sözleşme yapma süresi içinde teslim edilir ve idarece "
         "uygun bulunursa kesin teminat alınması zorunlu değildir."),
    _tem("tem_kesin_hizmet_ust", "hizmet", 6, "%", HIZMET, "55", "(2)", ORAN_6,
         "Hizmet alımında teklif sınır değere eşit veya üstündeyse kesin teminat teklif fiyatının %6'sıdır."),
    _tem("tem_kesin_hizmet_alt", "hizmet", 9, "%", HIZMET, "55", "(2)", ORAN_9,
         "Hizmet alımında teklif sınır değerin altındaysa kesin teminat yaklaşık maliyetin %9'udur."),
    _tem("tem_kesin_yapim_ust", "yapim", 6, "%", YAPIM, "56", "(2)", ORAN_6,
         "Yapım işinde teklif sınır değere eşit veya üstündeyse kesin teminat teklif fiyatının %6'sıdır."),
    _tem("tem_kesin_yapim_alt", "yapim", 9, "%", YAPIM, "56", "(2)", ORAN_9,
         "Yapım işinde teklif sınır değerin altındaysa kesin teminat yaklaşık maliyetin %9'udur."),
    _tem("tem_kesin_danismanlik", "danismanlik", 6, "%", DANISMANLIK, "58", "(2)",
         "ihale bedelinin yüzde altısı oranında kesin teminat alınır", "Danışmanlıkta kesin teminat, ihale bedelinin %6'sıdır."),
    _tem("tem_kesin_danismanlik_hakedis", "danismanlik", 6, "%", DANISMANLIK, "58", "(2)",
         "her hakedişten % 6 oranında kesinti yapılmak suretiyle",
         "Danışmanlıkta, ihale dokümanında belirtilmişse kesin teminat her hakedişten %6 kesintiyle de karşılanabilir."),
    _tem("tem_mektup_kanun", None, 30, "gün", KANUN, "35", "",
         "tekliflerin geçerlilik süresinden en az otuz gün fazla süreli olmak kaydıyla",
         "Geçici teminat mektubunun süresi, teklif geçerlilik süresinden en az 30 gün fazla olmalıdır."),
    _tem("tem_mektup_mal", "mal", 30, "gün", MAL, "54", "(5)", MEKTUP_5,
         "Mektubun geçerlilik tarihi, teklif geçerlilik süresinin bitiminden itibaren en az 30 gün sonrası olmalıdır."),
    _tem("tem_mektup_hizmet", "hizmet", 30, "gün", HIZMET, "55", "(5)", MEKTUP_5,
         "Mektubun geçerlilik tarihi, teklif geçerlilik süresinin bitiminden itibaren en az 30 gün sonrası olmalıdır."),
    _tem("tem_mektup_yapim", "yapim", 30, "gün", YAPIM, "56", "(5)", MEKTUP_5,
         "Mektubun geçerlilik tarihi, teklif geçerlilik süresinin bitiminden itibaren en az 30 gün sonrası olmalıdır."),
    _tem("tem_mektup_danismanlik", "danismanlik", 30, "gün", DANISMANLIK, "58", "(5)", MEKTUP_5,
         "Mektubun geçerlilik tarihi, teklif geçerlilik süresinin bitiminden itibaren en az 30 gün sonrası olmalıdır."),
]


# ---------- süreler (2026-12-01): hesabı sureler.py yapar ----------
TEBLIG = "İhalelere Yönelik Başvurular Hakkında Tebliğ"


def _sure(id_, deger, zincir, madde, fikra, kanit, aciklama):
    """Süre kuralı satırı (iş türünden bağımsız)."""
    return {"id": id_, "konu": "sure", "is_turu": None, "deger": deger, "birim": "gün" if deger else "",
            "kabul_turu": "", "zincir": zincir, "madde": madde, "fikra": fikra, "kanit": kanit, "aciklama": aciklama}


KURALLAR += [
    _sure("sure_sikayet", 10, KANUN, "55", "", "21 inci maddenin (b) ve (c) bentlerine göre yapılan ihalelerde beş gün, "
          "diğer hallerde ise on gün içinde ve sözleşmenin imzalanmasından önce",
          "Şikayet, farkına varma / bildirim tarihini izleyen günden itibaren 10 gün içinde (21/b ve 21/c ihalelerinde "
          "5 gün) ve sözleşme imzalanmadan önce idareye yapılır."),
    _sure("sure_sikayet_dokuman", 3, KANUN, "55", "",
          "en geç ihale veya son başvuru tarihinden üç iş günü öncesine kadar yapılabilir",
          "İlan ve dokümana yönelik şikayet, ayrıca en geç ihale tarihinden 3 iş günü öncesine kadar yapılır."),
    _sure("sure_idare_karar", 10, KANUN, "55", "", "on gün içinde gerekçeli bir karar alır",
          "İdare şikayet üzerine 10 gün içinde karar alır."),
    _sure("sure_itirazen", 10, KANUN, "55", "",
          "idarece alınan kararın bildirimini izleyen on gün içinde Kuruma itirazen şikayet başvurusunda bulunulabilir",
          "İtirazen şikayet, idare kararının bildirimini (karar alınmazsa karar süresinin bitimini) izleyen 10 gün "
          "içinde Kuruma yapılır."),
    _sure("sure_iptal_itirazen", 5, KANUN, "56", "", "bu kararlara karşı beş gün içinde doğrudan Kuruma başvuruda bulunulabilir",
          "Şikayet / itirazen şikayet üzerine alınan iptal kararına karşı 5 gün içinde doğrudan Kuruma başvurulur."),
    _sure("sure_bekleme", 10, KANUN, "41", "", "diğer hallerde ise on gün geçmedikçe sözleşme imzalanamaz",
          "İhale sonucunun bildiriminden itibaren 10 gün (21/b ve 21/c ihalelerinde 5 gün) geçmedikçe sözleşme "
          "imzalanamaz."),
    _sure("sure_davet", 10, KANUN, "42", "",
          "tebliğ tarihini izleyen on gün içinde kesin teminatı vermek suretiyle sözleşmeyi imzalaması",
          "Sözleşmeye davetin tebliğini izleyen 10 gün içinde kesin teminat verilip sözleşme imzalanır."),
    _sure("sure_davet_yabanci", 12, KANUN, "42", "", "Yabancı istekliler için bu süreye oniki gün ilave edilir",
          "Yabancı istekliler için bu süreye 12 gün eklenir."),
    _sure("sure_aciklama", 20, KANUN, "29", "",
          "son teklif verme gününden yirmi gün öncesine kadar yazılı olarak açıklama talep edebilir",
          "Açıklama talebi, son teklif verme gününden 20 gün öncesine kadar yazılı yapılır."),
    _sure("sure_baslangic", None, TEBLIG, "4", "(2)", "izleyen günden itibaren başlar",
          "Süreler, olayın (bildirim, ilan, doküman indirme, karar) tarihini izleyen günden başlar."),
    _sure("sure_tatil", None, TEBLIG, "4", "(5)",
          "sürenin son gününün tatil gününe rastlaması halinde süre, tatil gününü izleyen ilk iş gününün bitimine kadar uzar",
          "Son gün tatile rastlarsa süre ilk iş gününün bitimine kadar uzar."),
]


# ---------- eşik değerler / parasal limitler (2026-12-01): TUTARLAR tebliğden okunur (esik.py); bu satırlar kanun
# maddesinin ANLAMINI (hangi tutar neye uygulanır) kanıta bağlar; madde değişirse kural kapanır ----------
ESIK_TEBLIG = "Eşik Değerler ve Parasal Limitler Tebliği"


def _esik(id_, zincir, madde, kanit, aciklama):
    return {"id": id_, "konu": "esik", "is_turu": None, "deger": None, "birim": "", "kabul_turu": "", "zincir": zincir,
            "madde": madde, "fikra": "", "kanit": kanit, "aciklama": aciklama}


KURALLAR += [
    _esik("esik_8", KANUN, "8", "Bu Kanunun 13 ve 63 üncü maddelerinin uygulanmasında yaklaşık maliyet dikkate alınarak "
          "kullanılacak eşik değerler", "Eşik değerler yaklaşık maliyete göre; 8/a genel bütçe, 8/b diğer idareler, 8/c yapım."),
    _esik("esik_13", KANUN, "13", "Yaklaşık maliyeti 8 inci maddede yer alan eşik değerlere eşit veya bu değerleri aşan",
          "Eşik değere eşit veya aşan ihaleler eşik değer üstü sayılır."),
    _esik("esik_butce", ESIK_TEBLIG, "4", "yürürlüğe girmesinden önceki bütçe statüleri göz önünde bulundurulur",
          "İdarenin eşik değeri 5018 öncesi bütçe statüsüne göre belirlenir."),
    _esik("esik_21f", KANUN, "21", "kadar olan mamul mal, malzeme veya hizmet alımları",
          "21/f: yaklaşık maliyeti sınıra kadar olan mal ve hizmet alımları pazarlıkla yapılabilir."),
    _esik("esik_22d", KANUN, "22", "Büyükşehir belediyesi sınırları dahilinde bulunan idarelerin",
          "22/d: büyükşehir sınırları içi ve diğer idareler için ayrı doğrudan temin sınırı."),
    _esik("esik_53j1", KANUN, "53", "tahsil edilecek sözleşme bedelinin onbinde beşi",
          "Sınırı aşan sözleşmelerde KİK payı sözleşme bedelinin onbinde beşi."),
    _esik("esik_53j2", KANUN, "53", "tutarındaki itirazen şikâyet başvuru bedeli",
          "İtirazen şikayet başvuru bedeli yaklaşık maliyet dilimlerine göre."),
    _esik("esik_62h", KANUN, "62", "toplam süresi onbeş yılı geçmemek kaydıyla mezuniyetlerinden sonra geçen her yıl",
          "Deneyimsiz mühendis/mimar: mezuniyetten sonraki her yıl belirli tutar benzer iş sayılır, en çok 15 yıl."),
    _esik("esik_62h_deneyimli", KANUN, "62", "Bu süre iş deneyimi bulunan mimar ve mühendisler için uygulanmaz",
          "62/h iş deneyimi olanlara uygulanmaz."),
]

# ---------- sınır değer / aşırı düşük teklif (konu 5): formüller sinir.py'de, her sabit burada kanıta bağlı ----------
# Formül satırlarında "kanit" (rag._duz ile, operatörsüz) çevre cümleyi, "ham" ise formülün doğrusal metnini BİREBİR
# (işleç ve parantezleriyle; sadece boşluklar teke indirilir) bağlar: tek işleç değişse kural kapanır.
GENEL_TEBLIG = "Kamu İhale Genel Tebliği"


def _sd(id_, zincir, madde, fikra, kanit, aciklama, ham=None, is_turu=None, deger=None):
    """Sınır değer kuralı satırı (konu "sinir"); ham: formülün işleçli metni (str ya da hepsi geçmesi gereken tuple)."""
    k = {"id": id_, "konu": "sinir", "is_turu": is_turu, "deger": deger, "birim": "", "kabul_turu": "",
         "zincir": zincir, "madde": madde, "fikra": fikra, "kanit": kanit, "aciklama": aciklama}
    if ham is not None:                                             # sadece formül satırlarında
        k["ham"] = ham
    return k


KURALLAR += [
    _sd("sd_yapim_aralik", GENEL_TEBLIG, "45.1", "45.1.1",
        "Yaklaşık maliyetin % 120’sinin üzerindeki ve % 40’ının altındaki teklifler dikkate alınmaksızın",
        "Yapımda YM'nin %40'ının altındaki ve %120'sinin üzerindeki teklifler ortalamaya girmez (sinir.ALT_ORAN 0,40, "
        "sinir.UST_ORAN 1,20; uçlar dahil sayılır).", is_turu="yapim", deger="%40–%120"),
    _sd("sd_yapim_ort", GENEL_TEBLIG, "45.1", "45.1.1",
        "Geçerli tekliflerin standart sapması (σ = √((Σ((Tn-Tort1)^2))/(n-1)))",
        "Tort1 = aralıktaki tekliflerin ortalaması; σ = örneklem standart sapması (bölen n−1); Tort2 = Tort1 ± σ "
        "içindekilerin ortalaması; C = Tort2/YM.", is_turu="yapim",
        ham=("(Tort1 = (Σ(Tn))/(n)) σ : Geçerli tekliflerin standart sapması (σ = √((Σ((Tn-Tort1)^2))/(n-1)))",
             "{ Ti: (Tort1- σ ≤ Ti ≤ Tort1+ σ)} Tort2 : Standart sapma aralığında kalan tekliflerin (Ti) aritmetik "
             "ortalaması (Tort2= (Σ(Ti))/(n))",
             "C : Tort2/YM")),
    _sd("sd_yapim_k", GENEL_TEBLIG, "45.1", "45.1.1",
        "0,60 ≤ C ≤ 1,00 → K=(3,2 C-C^2-0,6)/(C+1)",
        "K: C < 0,60 → K = C; 0,60 ≤ C ≤ 1,00 → (3,2C − C² − 0,6)/(C + 1); C > 1,00 → (C² − 0,8C + 1,4)/(C + 1). "
        "Teklif öncesi üst sınırdaki 0,855 (sinir.YAPIM_UST_K) tebliğde yazmaz: C ≤ 1,20 iken bu K formülünün en büyük "
        "değerinden (0,8545…) kodun çıkardığı matematiksel sınırdır.", is_turu="yapim",
        ham="C < 0,60 → K=C 0,60 ≤ C ≤ 1,00 → K=(3,2 C-C^2-0,6)/(C+1) C > 1,00 → K=(C^2 -0,8 C+1,4)/(C+1)"),
    _sd("sd_yapim_formul", GENEL_TEBLIG, "45.1", "45.1.1", "SD (Sınır değer) = (K×Tort2)/(C×N)",
        "Yapım sınır değeri SD = (K × Tort2) / (C × N).", is_turu="yapim", ham="(K×Tort2)/(C×N)"),
    _sd("sd_yapim_n", GENEL_TEBLIG, "45.1", "45.1.1.1",
        "ile bu işlerle ilgili tamamlama, onarım, sondaj, yıkma, güçlendirme ve montaj işlerinde (1,00), diğer yapım "
        "işlerinde (1,20)’dir",
        "N: B (bina), C (sıhhi/mekanik tesisat), D (elektrik), E (elektronik/iletişim) grubu işler ve ilgili tamamlama, "
        "onarım vb. 1,00; diğer yapım işleri 1,20. Uygulanacak N ilan ve idari şartnamede yazar.", is_turu="yapim",
        ham="işlerinde (1,00), diğer yapım işlerinde (1,20)’dir", deger="1,00 / 1,20"),
    _sd("sd_yapim_tek", GENEL_TEBLIG, "45.1", "45.1.1.4",
        "tek geçerli teklif bulunması durumunda; “Tort2” değeri tek geçerli teklife eşittir … Yaklaşık maliyetin % 40-% "
        "120 aralığında geçerli teklif bulunmaması durumunda; sınır değer yaklaşık maliyetin % 40’ıdır … sınır değerin "
        "yaklaşık maliyetin % 40’ının altında çıkması durumunda sınır değer yaklaşık maliyetin % 40’ı olarak belirlenir",
        "Aralıkta tek teklif → Tort2 o teklif; aralıkta teklif yok → SD = YM × %40; hesap %40'ın altına düşerse SD = "
        "YM × %40.", is_turu="yapim"),
    _sd("sd_hizmet_personel", GENEL_TEBLIG, "79.1", "79.1.1",
        "Personel çalıştırılmasına dayalı hizmet alımı ihalelerinde kar hariç yaklaşık maliyet tutarı sınır değer olarak "
        "kabul edilir", "Personel çalıştırılmasına dayalı hizmette sınır değer = kâr hariç yaklaşık maliyet.",
        is_turu="hizmet"),
    _sd("sd_hizmet_formul", GENEL_TEBLIG, "79.1", "79.1.2",
        "teklif tutarı yaklaşık maliyetin yüzde 60’ından düşük ve yaklaşık maliyetten yüksek olanlar dışındaki "
        "isteklilerin teklif bedellerini",
        "Personele dayalı olmayan hizmet: SD = ((YM + T1 + … + Tn) / (n + 1)) × R; sayılan teklifler YM × 0,60 ile YM "
        "arası (sinir.HIZMET_ALT 0,60). Formül tebliğde resim; resmin parmak izi kanıta bağlı (resim değişirse kapanır).",
        is_turu="hizmet", ham="R: Sınır Değer Tespit Katsayısını [formül görseli sha256:bc06300b9e6d]"),
    _sd("sd_r", R_ZINCIR, "", "",
        "personel çalıştırılmasına dayalı olmayan hizmet alımı ihalelerinde sınır değer tespitinde ekte yer verilen R "
        "katsayılarının kullanılmasına",
        "R katsayıları KİK kararının ekindeki tablodan okunur (sinir.r_degerleri; yıl dönemi 1 Şubat–31 Ocak).",
        is_turu="hizmet"),
    _sd("sd_sonuc_hizmet", HIZMET, "59", "(2)",
        "Aşırı düşük teklif sınır değerinin altında teklif sunan isteklilerin teklifi açıklama istenmeksizin reddedilir",
        "Sınır değerin altındaki teklif: ilanda yazan seçeneğe göre (a) açıklama istenir ya da (b) açıklama istenmeden "
        "reddedilir.", is_turu="hizmet"),
    _sd("sd_sonuc_yapim", YAPIM, "60", "(2)",
        "Aşırı düşük teklif sınır değerinin altında teklif sunan isteklilerin teklifi açıklama istenmeksizin reddedilir",
        "Sınır değerin altındaki teklif: ilanda yazan seçeneğe göre (a) açıklama istenir ya da (b) açıklama istenmeden "
        "reddedilir.", is_turu="yapim"),
    _sd("sd_esik_yari_hizmet", HIZMET, "59", "(3)",
        "eşik değerin yarısına eşit veya bu değerin üzerinde olan ihalelerde, ikinci fıkranın (a) bendinin kullanılması "
        "zorunludur", "YM, eşik değerin yarısına eşit ya da üstündeyse açıklama istenmesi (a) zorunlu.",
        is_turu="hizmet"),
    _sd("sd_esik_yari_yapim", YAPIM, "60", "(3)",
        "yarısına eşit veya bu değerin üzerinde olan ihalelerde, ikinci fıkranın (a) bendinin kullanılması zorunludur",
        "YM, eşik değerin yarısına eşit ya da üstündeyse açıklama istenmesi (a) zorunlu.", is_turu="yapim"),
    _sd("sd_esik_alti_hizmet", HIZMET, "59", "(4)",
        "eşik değerin yarısına kadar olan ihalelerde ikinci fıkranın (a) veya (b) bendindeki seçeneklerden birisinin "
        "kullanılması zorunludur", "YM eşik değerin yarısının altındaysa ilanda yazan seçenek (a ya da b) uygulanır.",
        is_turu="hizmet"),
    _sd("sd_esik_alti_yapim", YAPIM, "60", "(4)",
        "yarısına kadar olan ihalelerde ikinci fıkranın (a) veya (b) bendindeki seçeneklerden birisinin kullanılması "
        "zorunludur", "YM eşik değerin yarısının altındaysa ilanda yazan seçenek (a ya da b) uygulanır.", is_turu="yapim"),
    _sd("sd_liste", HIZMET, "59", "(5)",
        "aşırı düşük teklif açıklama istenilmeksizin reddedilecek tekliflere ilişkin alımlar listesinde yer alan işlerin "
        "ihalelerinde ikinci fıkranın (b) bendinin kullanılması zorunludur",
        "Kurum listesindeki işlerde açıklama istenmeden ret (b) zorunlu; liste veritabanında yok, iş kontrol edilmeli.",
        is_turu="hizmet"),
    _sd("sd_liste_yapim", YAPIM, "60", "(5)",
        "aşırı düşük teklif açıklama istenilmeksizin reddedilecek tekliflere ilişkin alımlar listesinde yer alan işlerin "
        "ihalelerinde ikinci fıkranın (b) bendinin kullanılması zorunludur",
        "Kurum listesindeki işlerde açıklama istenmeden ret (b) zorunlu; liste veritabanında yok, iş kontrol edilmeli.",
        is_turu="yapim"),
    _sd("sd_mal_yok", MAL, "58", "(1)",
        "diğer tekliflere veya yaklaşık maliyete göre teklif fiyatı aşırı düşük olanları tespit eder",
        "Mal alımında sınır değer formülü yok: komisyon aşırı düşük teklifleri diğer tekliflere / YM'ye göre tespit eder.",
        is_turu="mal"),
]
KURAL = {k["id"]: k for k in KURALLAR}                              # id -> kural

_etkin = None                                                       # süreç başına önbellek: id -> bool


def madde_parcalari(kural, db):
    """Kuralın zincirindeki GÜNCEL belgede ilgili maddenin parçaları (sıra ile): [(etiket bilgisi, metin)]."""
    return db.execute("""SELECT b.ad, p.madde, p.fikra, p.metin, b.yururluk_bas, b.tur, b.guncel
                         FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
                         WHERE b.baslik = %s AND b.guncel AND p.madde = %s ORDER BY p.sira""",
                      (kural["zincir"], kural["madde"])).fetchall()


def _bosluk(metin):
    """Boşluk dizilerini (satır sonu, sekme dahil) teke indirir; işleç ve parantezlere DOKUNMAZ (ham formül karşılaştırması)."""
    return re.sub(r"\s+", " ", metin or "").strip()


def _ham_var(kural, metin):
    """Kuralın "ham" formül metni (yoksa koşul yok) parçanın ham metninde birebir geçiyor mu? tuple ise hepsi geçmeli."""
    ham = kural.get("ham")
    if ham is None:                                                 # eski satırlar: sadece kanıt kontrolü
        return True
    hamlar = ham if isinstance(ham, tuple) else (ham,)
    govde = _bosluk(metin)
    return all(_bosluk(h) and _bosluk(h) in govde for h in hamlar)  # boş ham hiçbir şeyi kanıtlamaz


def kural_durumu(kural, db):
    """Kanıt ifadesi güncel madde metninde birebir geçiyor mu (ve "ham" varsa aynı parçada işleçleriyle birebir)?
    Geçmiyorsa (metin değişti / madde yok) False."""
    return any(rag.alinti_belgede_mi(kural["kanit"], {"duz": rag._duz(r[3])}) and _ham_var(kural, r[3])
               for r in madde_parcalari(kural, db))


def etkin_kurallar(db, yenile=False):
    """id -> etkin mi. Süreç başına bir kez hesaplanır; mevzuat yeniden yüklenince yenile=True."""
    global _etkin
    if _etkin is None or yenile:
        _etkin = {k["id"]: kural_durumu(k, db) for k in KURALLAR}
        for kid, ok in _etkin.items():
            if not ok:                                              # terminale kayıt (ileride yönetim paneli)
                print(f"[kural] DEVRE DIŞI: {kid} — kanıt ifadesi güncel metinde bulunamadı")
    return _etkin


def uzman_sayfasi():
    """İhale uzmanının okuyup onaylayacağı tablo (Markdown)."""
    satir = ["# Kural motoru — kural tablosu", "", "Her kural, dayandığı maddenin güncel metninde 'kanıt' ifadesi "
             "birebir geçtiği sürece çalışır; geçmezse kendiliğinden devre dışı kalır.", "",
             "| Kural | İş türü | Değer | Dayanak | Kanıt ifadesi (metinde birebir) | Formül (işleçleriyle birebir) | Açıklama |",
             "|---|---|---|---|---|---|---|"]
    for k in KURALLAR:
        deger = f"{k['deger']} {k['birim']}".strip() if k["deger"] is not None else "-"
        ham = k.get("ham")                                          # formül satırları
        ham = " ; ".join(ham) if isinstance(ham, tuple) else (ham or "-")
        dayanak = f"{k['zincir']}, Madde {k['madde']} {k['fikra']}" if k["madde"] else f"{k['zincir']} {k['fikra']}"
        satir.append(f"| {k['id']} | {k['is_turu'] or 'hepsi'} | {deger} | {dayanak.strip()} | "
                     f"{k['kanit']} | {ham.replace('|', '¦')} | {k['aciklama']} |")
    return "\n".join(satir) + "\n"


# ---------- tarih ayıklama: sadece KULLANICININ kendi metninden (model tarih uyduramaz) ----------

TARIH_TAM = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")    # 15.03.2022
YIL = re.compile(r"(?<![\d./])((?:19|20)\d{2})(?![\d])(?![./]\d)")   # 2010 (tam tarihin parçası değil; 4734 değil)
CUMLE_AYIRICI = re.compile(r",\s|;|\?|!|\.\s|\n")                   # tarih noktaları bölünmesin diye ". " ile
ETIKET = {"ilan": re.compile(r"ilan|davet"),
          "ihale": re.compile(r"ihale(?:nin)? (?:tarihi|günü|saati)|ihale(?=\s*(?:tarihi\s*)?\d)"),   # "ihalesi için 2012" değil
          "kabul": re.compile(r"kabul"),
          "bitis": re.compile(r"bitirdi|bitti|tamamladı|tamamlanan|tamamlanmış|bitirilen"),   # bitiş: kabul ondan SONRA olabilir
          "belge": re.compile(r"belge|tarihli|aldı|düzenlen")}      # en yakın anahtar kelime tarihin türünü belirler


def _yakin_etiket(cumle, bas, son):
    """Tarihe en yakın anahtar kelimenin etiketi (aynı cümle parçası içinde); yoksa None."""
    en_iyi, mesafe = None, 10 ** 6
    for etiket, kalip in ETIKET.items():
        for m in kalip.finditer(cumle):
            d = bas - m.end() if m.end() <= bas else (m.start() - son if m.start() >= son else 0)
            if d < mesafe:
                en_iyi, mesafe = etiket, d
    return en_iyi if mesafe <= 40 else None


VAKA = {"belge", "kabul", "bitis"}                                  # bir "vaka"yı tanımlayan tarihler


def tarihleri_ayikla(metinler, bugun):
    """Kullanıcı metinlerinden (önce şimdiki mesaj, sonra öncekiler) belge / kabul / ilan / ihale tarihleri.
    Şimdiki mesaj kendi belge/kabul/bitiş tarihini veriyorsa YENİ bir sorudur: geçmiş kullanılmaz (önceki sorunun
    tarihleriyle karışmasın). Vermiyorsa ("mal", "ilan tarihi 10.11.2026") takip cevabıdır: geçmişle birleşir.
    Döner: {etiket: (date, sadece_yil)}; sadece yıl verilmişse tarih o yılın 31 Aralık'ıdır (çağıran varsayımı yazar)."""
    if not metinler:
        return {}
    simdiki = _ayikla(metinler[0], bugun)
    if VAKA & set(simdiki):
        return simdiki
    sonuc = dict(simdiki)
    for metin in metinler[1:]:
        for etiket, deger in _ayikla(metin, bugun).items():
            sonuc.setdefault(etiket, deger)                         # şimdiki mesaj önceliklidir
        if VAKA & set(sonuc):
            break                                                   # en yakın önceki soru bulundu; daha eskiye gitme
    return sonuc


def _ayikla(metin, bugun):
    """Tek bir mesajdan tarihler."""
    sonuc = {}
    for metin in [metin]:
        for cumle in CUMLE_AYIRICI.split(rag._kucuk(metin or "")):
            bulunan = []                                            # (başlangıç, bitiş, tarih, sadece_yil)
            for m in TARIH_TAM.finditer(cumle):
                try:
                    bulunan.append((m.start(), m.end(), date(int(m.group(3)), int(m.group(2)), int(m.group(1))), False))
                except ValueError:
                    pass                                            # 31.02 gibi geçersiz tarih
            for m in YIL.finditer(cumle):
                yil = int(m.group(1))
                if yil <= bugun.year + 1:
                    bulunan.append((m.start(), m.end(), date(yil, 12, 31), True))
            for bas, son, tarih, sadece_yil in bulunan:
                etiket = _yakin_etiket(cumle, bas, son)
                if etiket and etiket not in sonuc:                  # şimdiki mesaj önceliklidir
                    sonuc[etiket] = (tarih, sadece_yil)
    return sonuc


# ---------- iş deneyimi zaman hesabı (üç değerli: gecerli / gecersiz / belirsiz) ----------

SINIR_PAYI = 7                                                      # gün: sınıra bu kadar yakınsa kesin hüküm yok
TUR_ADI = {"mal": "Mal alımı", "hizmet": "Hizmet alımı", "yapim": "Yapım işi", "danismanlik": "Danışmanlık hizmet alımı"}
EN_ESKI = date(1900, 1, 1)                                          # "kabul belge tarihinden önce" senaryosunun alt ucu


def _yaz(t):
    """date -> '15.03.2022'."""
    return t.strftime("%d.%m.%Y")


def _yil_once(t, n):
    """t tarihinden n yıl önce (29 Şubat -> 28 Şubat)."""
    try:
        return t.replace(year=t.year - n)
    except ValueError:
        return t.replace(year=t.year - n, day=28)


def _tek(kabul, ilan, ihale, n, bugun):
    """Tek senaryo: (durum, pencere başı). durum: gecerli / gecerli_ara / gecersiz / gecersiz_sonra / sinir."""
    basi = _yil_once(ilan, n)
    ust = ihale or max(ilan, bugun)                                 # ilan ile ihale arası kabul de sayılır
    if kabul > ust:
        return "gecersiz_sonra", basi
    if abs((kabul - basi).days) < SINIR_PAYI:
        return "sinir", basi
    if kabul < basi:
        return "gecersiz", basi
    return ("gecerli_ara" if kabul > ilan else "gecerli"), basi


def is_deneyimi_zaman(is_turu, belge=None, kabul=None, ilan=None, ihale=None, bugun=None, yapimla_ilgili=False,
                      bitis=None):
    """İş deneyim belgesinin zaman şartı. Tarih girdileri (date, sadece_yil) ya da None.
    Döner: {"sonuc", "gerekce", "soru", "varsayimlar", "kurallar", "pencere"}."""
    bugun = bugun or date.today()
    sure_id = "isd_danismanlik_yapim_sure" if is_turu == "danismanlik" and yapimla_ilgili else f"isd_{is_turu}_sure"
    kural = KURAL[sure_id]
    n, kabul_turu = kural["deger"], kural["kabul_turu"]
    varsayimlar, kurallar_ = [], [sure_id]
    # kabul tarihinin olası uçları
    if kabul:
        d, yil = kabul
        kabul_adaylari = [date(d.year, 1, 1), date(d.year, 12, 31)] if yil else [d]
        if yil:
            varsayimlar.append(f"Kabul tarihi olarak sadece yıl ({d.year}) verildi.")
    elif belge:
        d, yil = belge
        kabul_adaylari = [d, EN_ESKI]                               # belge kabulden SONRA düzenlenir: kabul <= belge tarihi
        if yil:
            varsayimlar.append(f"Belge tarihi olarak sadece yıl verildi; en lehte olan {_yaz(d)} alındı.")
        varsayimlar.append(f"İş deneyim belgesi işin {kabul_turu}ünden sonra düzenlenir; bu yüzden {kabul_turu} en geç "
                           f"belge tarihindedir ({_yaz(d)}).")
    elif bitis:
        d, yil = bitis
        ilk = date(d.year, 1, 1) if yil else d
        kabul_adaylari = [ilk, bugun]                               # kabul işin bitişinden SONRA yapılır: bitiş <= kabul
        varsayimlar.append(f"İşin bitiş tarihi verildi ({d.year if yil else _yaz(d)}); {kabul_turu} bitişten sonra yapılır, "
                           "karar kabul tarihine göre verilir.")
    else:
        return {"sonuc": "belirsiz", "gerekce": "Belgenin ya da işin kabul tarihi bilinmeden süre şartı değerlendirilemez.",
                "soru": f"İş deneyim belgenizin tarihi ya da işin {kabul_turu} tarihi nedir?", "varsayimlar": [],
                "kurallar": kurallar_, "pencere": None}
    # ilk ilan tarihinin olası uçları
    if ilan:
        ilan_adaylari = [ilan[0]]
    else:
        ilan_adaylari = [bugun, _yil_once(bugun, 1)]
    ilan_varsayimi = (f"İlk ilan tarihi belirtilmediği için ilanın {_yaz(_yil_once(bugun, 1))} ile {_yaz(bugun)} arasında "
                      "yapıldığı varsayıldı; sonuç bu aralıktaki her tarih için aynı.") if not ilan else None
    ihale_t = ihale[0] if ihale else None
    sonuclar = {(k, i): _tek(k, i, ihale_t, n, bugun) for k in kabul_adaylari for i in ilan_adaylari}
    durumlar = {d for d, _ in sonuclar.values()}
    basi = min(b for _, b in sonuclar.values())
    pencere = f"{_yaz(basi)} ve sonrası"                         # en erken pencere başı
    tur = TUR_ADI.get(is_turu, is_turu)
    temel = f"{tur} ihalelerinde iş deneyimi, ilk ilan tarihinden geriye son {n} yıl içinde {kabul_turu}ü yapılmış işe ait olmalı."
    if ilan:                                                        # kullanıcının işine yarayan eşik cümlesi
        esik = (f" Yani işin {kabul_turu} tarihi {_yaz(_yil_once(ilan[0], n))} veya sonrasındaysa şartı sağlar, daha "
                "önceyse sağlamaz.")
    else:
        esik = (f" Yani işin {kabul_turu} tarihi, ilk ilan tarihinden geriye {n} yıllık süre içindeyse şartı sağlar, daha "
                f"önceyse sağlamaz (ilan bugün yapılmış olsaydı sınır {_yaz(_yil_once(bugun, n))} olurdu).")
    if ilan_varsayimi and len({d.startswith("gecerli") for d in durumlar}) == 1 and "sinir" not in durumlar:
        varsayimlar.append(ilan_varsayimi)                          # sadece sonuç ilan tarihinden bağımsızsa yazılır
    if "sinir" in durumlar:
        return {"sonuc": "belirsiz", "gerekce": temel + f" İşin {kabul_turu} tarihi bu {n} yıllık sınıra çok yakın; gün "
                "sayımı kararı değiştirebilir, ilan tarihini ve maddenin aslını kontrol edin.", "soru": None,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    if len(durumlar) > 1 and len({d.startswith("gecerli") for d in durumlar}) > 1:
        kabul_degisti = any(len({sonuclar[(k, i)][0].startswith("gecerli") for k in kabul_adaylari}) > 1
                            for i in ilan_adaylari)
        soru = (f"Belgedeki işin {kabul_turu} tarihi nedir (gün.ay.yıl)? Karar belge tarihine değil {kabul_turu} tarihine göre verilir."
                if kabul_degisti else "İhalenin ilk ilan (ya da davet) tarihi nedir?")
        return {"sonuc": "belirsiz", "gerekce": temel + " Verilen bilgilerle sonuç kesinleşmiyor." + esik, "soru": soru,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    durum = sorted(durumlar)[0]
    if durum.startswith("gecerli"):
        ara = ""
        if "gecerli_ara" in durumlar:
            kurallar_.append(f"isd_{is_turu}_ara")
            ara = f" {kabul_turu.capitalize()} ilk ilan tarihi ile ihale tarihi arasında yapılmış; bu da sayılır."
        return {"sonuc": "gecerli", "gerekce": temel + f" İşin {kabul_turu} tarihi bu süre içinde kalıyor." + ara, "soru": None,
                "varsayimlar": varsayimlar, "kurallar": kurallar_, "pencere": pencere}
    if durum == "gecersiz_sonra":
        gerekce = temel + f" Belirtilen {kabul_turu} tarihi ihale tarihinden sonra; bu iş deneyimi o ihalede kullanılamaz."
    else:
        en_gec = max(kabul_adaylari)
        gerekce = temel + f" İşin {kabul_turu} tarihi (en geç {_yaz(en_gec)}) bu sürenin dışında kalıyor (sınır: {_yaz(basi)})."
        if belge and is_turu == "mal":
            kurallar_.append("isd_mal_gecici")
            gerekce += (" Belgenin eski tarihte düzenlenmiş olması tek başına geçersiz kılmaz, ama geçici madde süre "
                        "şartını da kaldırmaz.")
    return {"sonuc": "gecersiz", "gerekce": gerekce, "soru": None, "varsayimlar": varsayimlar, "kurallar": kurallar_,
            "pencere": pencere}


# ---------- teminat: tutarlar SADECE kullanıcının metninden, hesabı kod yapar ----------

SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")                   # harf sayısı aynı kalır (konumlar korunur)


def sade(metin):
    """Türkçe harfsiz küçük yazım: 'Yaklaşık Maliyet' -> 'yaklasik maliyet' (karaktersiz yazan kullanıcı da eşleşsin)."""
    return rag._kucuk(metin or "").translate(SADE)


ARA_SAYI = (r"\d{1,3}(?:\.\d{3})+(?:,\d+)?"                          # 2.450.000 / 1.250.000,50
            r"|\d{1,3}(?: \d{3}){2,}"                               # 2 500 000 (boşluklu binlik)
            r"|\d+\.\d{1,2}(?=\s*(?:bucuk\s*)?(?:milyar|milyon|bin)\b)"   # 2.5 milyon (noktalı ondalık)
            r"|\d+(?:,\d+)?")                                       # 2,45 / 500 / 3200000
PARCA = re.compile(rf"(?<![\d.,/])({ARA_SAYI})(\s*bucuk)?(?:\s*(milyar|milyon)[a-z]*|\s*(bin)(?:lik|luk)?\b)?")   # "milyona" de
PARA = re.compile(r"\s*(?:tl\b|lira\b|try\b|₺)")
SIRA = {"milyar": 3, "milyon": 2, "bin": 1, None: 0}
TUR_ICINDE = {"hizmet": "Hizmet alımında", "yapim": "Yapım işinde"}
CARPAN = {"milyar": 10 ** 9, "milyon": 10 ** 6, "bin": 10 ** 3, None: 1}
TUTAR_ETIKET = {"teklif": re.compile(r"teklif\w*|ihale bedel\w*|sozlesme bedel\w*"),   # hepsi sade (Türkçe harfsiz)
                "ym": re.compile(r"yaklasik maliyet\w*|\bym\b|\byk\b|muhammen bedel\w*|kesif bedel\w*|tahmini bedel\w*"),
                "sinir": re.compile(r"sinir deger\w*")}
ETIKET_DEGIL = re.compile(r"\s+(?:alt|ust|uzer|esit|oran|gore|kadar|yuzde|gecerlilik|verme|mektub)")   # karşılaştırma
SINIR_ALT_UST = re.compile(r"sinir deger\w*\s+(?:(alt)|ust|uzer|esit)\w*")
SINIR_OLUMSUZ = re.compile(r"\s*(?:degil|kalmadik|kalmiyor|kalmadi|olmadi)")
SINIR_BELIRSIZ = re.compile(r"\s*(?:mi|mu|miyiz|miyim|misiniz)\b|.{0,25}(?:bilmiyor|emin degil|kalirsak|olursa|cikarsa)")
GECERLILIK = re.compile(r"gecerlilik[^\d]{0,30}?(\d{1,4})\s*(?:takvim\s*)?gun|(\d{1,4})\s*(?:takvim\s*)?gun[^\d]{0,30}?gecerli")


def _sayi(metin):
    """'2.450.000' / '1.250.000,50' / '2,45' / '2.5' / '2 500 000' -> float (nokta binlik, virgül ondalık)."""
    metin = metin.replace(" ", "")
    if re.fullmatch(r"\d+\.\d{1,2}", metin):
        return float(metin)                                         # 2.5 (milyon ile): noktalı ondalık
    return float(metin.replace(".", "").replace(",", "."))


def _birim(p):
    """PARCA eşleşmesinin birimi: milyar / milyon / bin / None."""
    return p.group(3) or p.group(4)


def tutarlari_bul(metin):
    """Metindeki para tutarları: [(başlangıç, bitiş, tutar)]. "1 milyar 200 milyon", "2 milyon 450 bin" tek tutardır.
    Yüzde, yıl, gün, tarih ve birimsiz kısa sayılar tutar sayılmaz."""
    k = TARIH_TAM.sub(lambda m: " " * len(m.group(0)), sade(metin))   # tarihler silinir (yerleri korunur)
    parcalar = list(PARCA.finditer(k))
    bulunan, i = [], 0
    while i < len(parcalar):
        m = parcalar[i]
        j, tutar = i, 0.0
        while True:                                                 # azalan birim zinciri: milyar > milyon > bin > (yok)
            p = parcalar[j]
            tutar += (_sayi(p.group(1)) + (0.5 if p.group(2) else 0)) * CARPAN[_birim(p)]
            if j + 1 < len(parcalar) and SIRA[_birim(p)] > 0 and not k[p.end():parcalar[j + 1].start()].strip() \
                    and SIRA[_birim(parcalar[j + 1])] < SIRA[_birim(p)]:
                j += 1
                continue
            break
        son = parcalar[j].end()
        para = PARA.match(k, son)
        if para:
            son = para.end()
        once = k[max(0, m.start() - 7):m.start()]
        birim = any(_birim(parcalar[x]) for x in range(i, j + 1))
        sayi = m.group(1)
        binlik = bool(re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,3}(?: \d{3}){2,}", sayi))
        uzun = bool(re.fullmatch(r"\d{5,}", sayi)) and bool(re.search(   # 3200000: sadece önünde tutar etiketi varsa
            r"(?:teklif\w*|bedel\w*|maliyet\w*|\bym\b|tutar\w*)\s*$", k[max(0, m.start() - 25):m.start()]))
        if not re.search(r"(%|yuzde)\s*$", once) and (birim or para or binlik or uzun) and tutar > 0:
            bulunan.append((m.start(), son, round(tutar, 2)))
        i = j + 1
    return bulunan, k


def _etiketler(k):
    """Geçerli etiket kelimeleri [(başlangıç, bitiş, ad)]; ardından karşılaştırma gelen ("yaklaşık maliyetin altında")
    etiket sayılmaz."""
    sonuc = []
    for ad, kalip in TUTAR_ETIKET.items():
        for m in kalip.finditer(k):
            if not ETIKET_DEGIL.match(k, m.end()):
                sonuc.append((m.start(), m.end(), ad))
    return sorted(sonuc)


def _etiket_ata(bulunan, etiketler, k):
    """Tutar -> etiket eşlemesi. İki okuma denenir: (A) etiket ÖNCE ("teklifimiz 3,8 milyon"), (B) etiket SONRA
    ("3,8 milyon teklif"); çelişmiyorlarsa ikisinin birleşimi de denenir ("750 bin teklif verdik … ym 900 bin").
    Puan: (eşleşmeyen tutar + kullanılmayan etiket, araya noktalama giren zayıf eşleşme). En iyi tek okuma seçilir;
    en iyi puanı farklı okumalar paylaşıyorsa None (tahmin yok, sorulur). Döner {tutar sırası: etiket adı} ya da None."""
    def engel(bas, son):                                            # arada başka etiket ya da tutar var mı
        return any(bas <= e < son for e, _, _ in etiketler) or any(bas <= b2 < son for b2, _, _ in bulunan)

    def oku(once):
        atanan, zayif = {}, set()                                   # tutar sırası -> (etiket adı, etiket başı)
        for eb, es, ad in etiketler:
            adaylar = [(i, tb, ts) for i, (tb, ts, _) in enumerate(bulunan) if (tb >= es if once else ts <= eb)]
            if not adaylar:
                continue
            i, tb, ts = adaylar[0] if once else adaylar[-1]
            ara_bas, ara_son = (es, tb) if once else (ts, eb)
            if i not in atanan and ara_son - ara_bas <= (30 if once else 20) and not engel(ara_bas, ara_son):
                atanan[i] = (ad, eb)
                if re.search(r"[^\w\s]", k[ara_bas:ara_son]):
                    zayif.add(i)                                    # araya virgül vb. girmiş: zayıf eşleşme
        return atanan, zayif

    def puan(atanan, zayif):
        kullanilan = {eb for _, eb in atanan.values()}
        return (len(bulunan) - len(atanan)) + (len(etiketler) - len(kullanilan)), len(zayif)
    a, za = oku(True)
    b_, zb = oku(False)
    secenekler = [(puan(a, za), a), (puan(b_, zb), b_)]
    birlesik = {**a, **b_}
    etiket_basi = [eb for _, eb in birlesik.values()]
    if all(a.get(i, b_.get(i)) == b_.get(i, a.get(i)) for i in birlesik) and len(etiket_basi) == len(set(etiket_basi)):
        secenekler.append((puan(birlesik, (za - set(b_)) | (zb - set(a)) | (za & zb)), birlesik))   # çelişmeyen birleşim
    en_iyi = min(p for p, _ in secenekler)
    if en_iyi[0] and len(bulunan) > 1 and any(len(x) < len(bulunan) and len({eb for _, eb in x.values()}) < len(etiketler)
                         for p, x in secenekler if p == en_iyi):
        return None                                                 # hem boşta tutar hem boşta etiket var: tahmin yok
    adaylar_ = [{i: ad for i, (ad, _) in x.items()} for p, x in secenekler if p == en_iyi]
    return adaylar_[0] if all(x == adaylar_[0] for x in adaylar_) else None


def teminat_bilgileri(metin, bugun=None):
    """Kullanıcı metninden teminat hesabı girdileri: teklif, ym (yaklaşık maliyet), sinir (sınır değer), tutar (etiketsiz),
    sinir_alti (True/False; olumsuz/belirsiz ifadede yok), ihale (tarih), gecerlilik_gun, _cakisma (aynı etikete farklı
    tutarlar: hesap yapılmaz, sorulur). Sadece bulunanlar döner."""
    bulunan, k = tutarlari_bul(metin)
    etiketler = _etiketler(k)
    atanan = _etiket_ata(bulunan, etiketler, k)
    atanan_ = atanan or {}
    sonuc, degerler = {}, {}
    for i, (tb, ts, tutar) in enumerate(bulunan):
        ad = atanan_.get(i, "tutar")
        degerler.setdefault(ad, [])
        if tutar not in degerler[ad]:
            degerler[ad].append(tutar)
        sonuc.setdefault(ad, tutar)
    cakisma = {ad: v for ad, v in degerler.items() if len(v) > 1}     # etiketsiz birden çok tutar da sorulur
    if atanan is None:                                              # iki okuma eşit derecede tutarlı: tahmin yok
        cakisma = {"etiket": [x[2] for x in bulunan]}
    if cakisma:
        sonuc["_cakisma"] = cakisma
    durumlar, belirsiz = set(), False                               # sınır değerin altında / üstünde
    for m in SINIR_ALT_UST.finditer(k):
        if SINIR_BELIRSIZ.match(k, m.end()):
            belirsiz = True
        else:
            alt = bool(m.group(1))
            durumlar.add(not alt if SINIR_OLUMSUZ.match(k, m.end()) else alt)
    if len(durumlar) == 1 and not belirsiz:
        sonuc["sinir_alti"] = durumlar.pop()
    t = _ayikla(metin, bugun or date.today())
    if "ihale" in t and not t["ihale"][1]:
        sonuc["ihale"] = t["ihale"][0]                              # sadece tam tarih (yıl tek başına hesaba yetmez)
    m = GECERLILIK.search(k)
    if m:
        sonuc["gecerlilik_gun"] = int(m.group(1) or m.group(2))
    return sonuc


def tl(x):
    """73500 -> '73.500,00 TL'."""
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def yukari(x):
    """Kuruşa YUKARI yuvarlar: 'en az' tutar hiçbir zaman eksik söylenmez (37.500,015 -> 37.500,02)."""
    return math.ceil(round(x * 100, 6)) / 100


def teminat_hesapla(tur, is_turu, b, istisna=False):
    """tur: gecici / kesin / mektup. b: teminat_bilgileri çıktısı. Döner {metin, soru, kurallar, varsayimlar}.
    Hesabı KOD yapar; eksik bilgi varsa hesaplanabilen kısmı yazar ve eksik olanı sorar."""
    metin, soru, idler, varsayim = [], None, [], []
    if b.get("_cakisma") and tur != "mektup":                       # aynı etikete iki farklı tutar: tahmin yok, sorulur
        ad_ = {"teklif": "teklif bedeli", "ym": "yaklaşık maliyet", "sinir": "sınır değer"}
        if "etiket" in b["_cakisma"]:                               # etiket önce mi sonra mı yazılmış, anlaşılmadı
            return {"metin": "Mesajdaki tutarların (" + ", ".join(tl(x) for x in b["_cakisma"]["etiket"]) + ") hangisinin "
                             "teklif, hangisinin yaklaşık maliyet olduğu kesin anlaşılamadı.",
                    "soru": "Teklif bedelinizi ve yaklaşık maliyeti ayrı ayrı yazar mısınız (ör. 'teklifimiz 3,8 milyon')?",
                    "kurallar": [], "varsayimlar": []}
        parca = [f"{ad_.get(a, a)}: {', '.join(tl(x) for x in v)}" for a, v in b["_cakisma"].items()]
        return {"metin": "Mesajınızda aynı kalem için birden çok tutar var (" + "; ".join(parca) + ").",
                "soru": "Hesap için hangisinin geçerli olduğunu yazar mısınız?", "kurallar": [], "varsayimlar": []}
    etiketli = [b[a] for a in ("teklif", "ym") if b.get(a) is not None]
    if tur != "mektup" and b.get("tutar") is not None and any(0.5 <= b["tutar"] / x <= 2 for x in etiketli if x):
        return {"metin": f"Mesajda etiketli tutarın yanında ne olduğu belli olmayan bir tutar daha var ({tl(b['tutar'])}).",
                "soru": "Hesap için teklif bedelinizi ve (gerekiyorsa) yaklaşık maliyeti açıkça yazar mısınız?",
                "kurallar": [], "varsayimlar": []}                  # "3,5 milyon idi, sonra 3,4 milyona indirdik"
    teklif = b.get("teklif")
    if teklif is None and b.get("tutar") is not None and tur != "mektup":
        teklif = b["tutar"]
        varsayim.append(f"Yazdığınız {tl(teklif)} tutarı teklif bedeliniz olarak alındı.")
    if tur == "gecici":
        idler.append("tem_gecici")
        if teklif:
            metin.append(f"Geçici teminat, teklif edilen bedelin en az %3'ü olmalı: {tl(teklif)} × %3 = "
                         f"**{tl(yukari(teklif * 0.03))}** (en az bu tutar; daha fazlası verilebilir, azı verilemez).")
        else:
            metin.append(KURAL["tem_gecici"]["aciklama"])
            soru = "Teklif bedelinizi yazarsanız tutarı hesaplarım."
        if is_turu == "danismanlik":
            idler.append("tem_gecici_danismanlik")
            metin.append(KURAL["tem_gecici_danismanlik"]["aciklama"] + " İhale dokümanına bakın.")
    elif tur == "kesin":
        if is_turu in ("mal", "danismanlik"):
            idler.append(f"tem_kesin_{is_turu}")
            if teklif:
                metin.append(f"Kesin teminat, ihale bedelinin %6'sı: {tl(teklif)} × %6 = **{tl(yukari(teklif * 0.06))}**.")
                varsayim.append("İhaleyi bu teklifle kazanırsanız ihale bedeli teklif bedelinizdir.")
            else:
                metin.append(KURAL[f"tem_kesin_{is_turu}"]["aciklama"])
                soru = "Teklif bedelinizi yazarsanız tutarı hesaplarım."
            if is_turu == "danismanlik":
                idler.append("tem_kesin_danismanlik_hakedis")
                metin.append(KURAL["tem_kesin_danismanlik_hakedis"]["aciklama"])
            if is_turu == "mal" and istisna:
                idler.append("tem_kesin_mal_istisna")
                metin.append(KURAL["tem_kesin_mal_istisna"]["aciklama"])
        elif is_turu in ("hizmet", "yapim"):
            ad = TUR_ADI[is_turu]
            alt = b.get("sinir_alti")
            if alt is None and teklif and b.get("sinir"):
                alt = teklif < b["sinir"]                           # sınır değer yazılmışsa karşılaştırma kodla
            ym = b.get("ym")
            if alt is not None and teklif and b.get("sinir") and (teklif < b["sinir"]) != alt:   # rakam ile söz çelişiyor
                yon = "altında" if teklif < b["sinir"] else "eşit veya üstünde"
                return {"metin": f"Yazdığınız bilgiler çelişiyor: teklifiniz ({tl(teklif)}) yazdığınız sınır değere "
                                 f"({tl(b['sinir'])}) göre {yon}, ama mesajda tersi söyleniyor.",
                        "soru": "Teklifiniz sınır değerin altında mı, üstünde mi? Sınır değeri kontrol edip yazar mısınız?",
                        "kurallar": [], "varsayimlar": []}
            ust_yazi = f"teklif fiyatının %6'sı" + (f": {tl(teklif)} × %6 = **{tl(yukari(teklif * 0.06))}**" if teklif else "")
            alt_yazi = f"yaklaşık maliyetin %9'u" + (f": {tl(ym)} × %9 = **{tl(yukari(ym * 0.09))}**" if ym else "")
            if alt is False:
                idler.append(f"tem_kesin_{is_turu}_ust")
                metin.append(f"{ad}: teklifiniz sınır değere eşit veya üstünde olduğu için kesin teminat {ust_yazi}.")
                if not teklif:
                    soru = "Teklif bedelinizi yazarsanız tutarı hesaplarım."
            elif alt is True:
                idler.append(f"tem_kesin_{is_turu}_alt")
                metin.append(f"{ad}: teklifiniz sınır değerin altında olduğu için kesin teminat {alt_yazi} "
                             "(teklifinizin değil, yaklaşık maliyetin).")
                if not ym:
                    soru = "Yaklaşık maliyeti yazarsanız tutarı hesaplarım (ihale dokümanında ya da EKAP'ta yazar)."
            else:
                idler += [f"tem_kesin_{is_turu}_ust", f"tem_kesin_{is_turu}_alt"]
                metin.append(f"{TUR_ICINDE[is_turu]} kesin teminat teklifinizin sınır değere göre durumuna bağlı:\n"
                             f"- Teklif sınır değere eşit veya üstündeyse: {ust_yazi}.\n"
                             f"- Teklif sınır değerin altındaysa: {alt_yazi}.")
                if teklif or ym:
                    soru = "Teklifiniz sınır değerin altında mı, üstünde mi?" + \
                           ("" if ym else " Altındaysa yaklaşık maliyeti de yazın.")
                else:                                               # genel soru: hesap için gerekenler
                    soru = ("Teklif bedelinizi, yaklaşık maliyeti ve teklifinizin sınır değerin altında mı üstünde mi "
                            "olduğunu yazarsanız tutarı hesaplarım.")
        else:                                                       # iş türü belli değil: genel kural
            idler += ["tem_kesin_kanun", "tem_kesin_mal", "tem_kesin_danismanlik", "tem_kesin_hizmet_ust",
                      "tem_kesin_hizmet_alt", "tem_kesin_yapim_ust", "tem_kesin_yapim_alt"]   # her cümlenin alıntısı
            metin.append("Kanuna göre kesin teminat ihale bedelinin %6'sıdır. Uygulama yönetmeliklerine göre:\n"
                         "- Mal alımı ve danışmanlıkta: ihale bedelinin %6'sı.\n"
                         "- Hizmet alımı ve yapım işinde: teklif sınır değere eşit veya üstündeyse teklif fiyatının %6'sı; "
                         "sınır değerin altındaysa yaklaşık maliyetin %9'u.")
            if teklif or b.get("ym"):
                soru = "İşin türünü (mal, hizmet, yapım, danışmanlık) yazarsanız tutarı hesaplarım."
    elif tur == "mektup":
        idler.append("tem_mektup_kanun")
        if is_turu:
            idler.append(f"tem_mektup_{is_turu}")
        ihale, gun = b.get("ihale"), b.get("gecerlilik_gun")
        if ihale and gun:
            bitis = ihale + timedelta(days=gun)
            mektup = bitis + timedelta(days=30)
            metin.append(f"Teklif geçerlilik süresi ihale tarihinden itibaren {gun} takvim günü: {_yaz(ihale)} + {gun} gün = "
                         f"{_yaz(bitis)}. Geçici teminat mektubunun süresi bundan en az 30 gün fazla olmalı: "
                         f"mektup en az **{_yaz(mektup)}** tarihine kadar geçerli olmalı.")
            varsayim.append("Gün sayımında ihale günü sayılmadı; gün sayımı tartışmasına düşmemek için bu tarihten "
                            "birkaç gün sonrası güvenli taraftır.")
        else:
            metin.append(KURAL["tem_mektup_kanun"]["aciklama"])
            soru = "İhale tarihini ve idari şartnamedeki teklif geçerlilik süresini (gün) yazarsanız tarihi hesaplarım."
    return {"metin": "\n\n".join(metin), "soru": soru, "kurallar": idler, "varsayimlar": varsayim}
