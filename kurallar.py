"""Kural motoru: kritik mevzuat sorularında sonucu KOD hesaplar (tasarım: docs/superpowers/specs/2026-12-01-kural-motoru-design.md).
Değerler aşağıdaki tabloda, her satır dayandığı maddeyi ve o maddede birebir geçmesi gereken ifadeyi (kanit) taşır.
Kanıt güncel metinde bulunamazsa kural kendiliğinden devre dışı kalır (eski kural asla sessizce cevap vermez)."""
import re                                                           # tarih ayıklama
from datetime import date, timedelta                                # pencere hesabı

import rag                                                          # _duz / alinti_belgede_mi (alıntı doğrulamasıyla aynı)

MAL = "Mal Alımı İhaleleri Uygulama Yönetmeliği"                    # sürüm zinciri adları (mevzuat_belge.baslik)
HIZMET = "Hizmet Alımı İhaleleri Uygulama Yönetmeliği"
YAPIM = "Yapım İşleri İhaleleri Uygulama Yönetmeliği"
DANISMANLIK = "Danışmanlık Hizmet Alımı İhaleleri Uygulama Yönetmeliği"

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
KURAL = {k["id"]: k for k in KURALLAR}                              # id -> kural

_etkin = None                                                       # süreç başına önbellek: id -> bool


def madde_parcalari(kural, db):
    """Kuralın zincirindeki GÜNCEL belgede ilgili maddenin parçaları (sıra ile): [(etiket bilgisi, metin)]."""
    return db.execute("""SELECT b.ad, p.madde, p.fikra, p.metin, b.yururluk_bas, b.tur, b.guncel
                         FROM mevzuat_parca p JOIN mevzuat_belge b ON b.id = p.belge_id
                         WHERE b.baslik = %s AND b.guncel AND p.madde = %s ORDER BY p.sira""",
                      (kural["zincir"], kural["madde"])).fetchall()


def kural_durumu(kural, db):
    """Kanıt ifadesi güncel madde metninde birebir geçiyor mu? Geçmiyorsa (metin değişti / madde yok) False."""
    return any(rag.alinti_belgede_mi(kural["kanit"], {"duz": rag._duz(r[3])}) for r in madde_parcalari(kural, db))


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
             "| Kural | İş türü | Değer | Dayanak | Kanıt ifadesi (metinde birebir) | Açıklama |", "|---|---|---|---|---|---|"]
    for k in KURALLAR:
        deger = f"{k['deger']} {k['birim']}".strip() if k["deger"] is not None else "-"
        satir.append(f"| {k['id']} | {k['is_turu']} | {deger} | {k['zincir']}, Madde {k['madde']} {k['fikra']} | "
                     f"{k['kanit']} | {k['aciklama']} |")
    return "\n".join(satir) + "\n"
