"""Veritabanı sorularının otomatik testi (şartnamesiz): ekran görüntüsü gerekmez.
Arayüzle aynı yolu izler (ajan.sor, belge yok) ve her cevabı kurallarla kontrol eder: doğru araç, doğru filtre,
tablo, dönem yazımı, sızan iç kelime, uydurma sayı. Gerçek modeli çağırır (token harcar).
Kullanım: python veri_testi.py"""
from pathlib import Path                                            # rapor dosyası için
import ajan                                                         # arayüzün kullandığı ajan
import veri                                                         # arama_metni: Türkçe küçük harf karşılaştırma

RAPOR = Path("veri_testi_sonuc.txt")                                # tüm cevaplar buraya yazılır (gerekirse bakılır)

# Her test: soru ve beklentiler.
#   arac:   çağrılması gereken araç
#   param:  o aracın parametrelerinde geçmesi gereken değerler {"konu": "yemek"} (kelime içinde geçmesi yeter)
#   tablo:  ekranda bu aracın tablosu olmalı
#   satir:  (sütun, kelime): tablonun HER satırında o sütunda bu kelime geçmeli (alakasız ilan gelmesin)
#   var / yok: cevapta geçmesi / geçmemesi gereken ifadeler
TESTLER = [
    ("Teklif tarihi geçmemiş yemek ihaleleri",
     {"arac": "acik_ihaleler", "param": {"konu": "yemek"}, "tablo": "acik_ihaleler", "satir": ("Konu", "yemek"),
      "var": ["ihale ilanı bulundu"], "yok": ["Konu filtresi uygulanmadı"]}),
    ("Ankara'da temizlik ihaleleri kaça gidiyor?",
     {"arac": "sonuc_istatistigi", "param": {"il": "ankara", "konu": "temizlik"}, "var": ["%", "Haziran 2024"],
      "yok": ["Haziran–Kasım 2024"]}),
    ("Perde ihalelerini en çok kim kazanıyor?",
     {"arac": "firma_siralamasi", "param": {"konu": "perde"}, "tablo": "firma_siralamasi"}),
    ("Pazarlıkla yapılan mal alımlarında kaç teklif geliyor?",
     {"arac": "sonuc_istatistigi", "param": {"usul": "pazarlık", "tur": "mal"}, "var": ["teklif"]}),
    ("Geçen yıl Ankara'da özel güvenlik ihalelerinde tek teklif oranı ne?",
     {"arac": "sonuc_istatistigi", "param": {"il": "ankara", "konu": "güvenlik", "baslangic": "2025"}, "var": ["2025"]}),
    ("Bu ihalede iş deneyimi isteniyor mu?",                         # belge yok: yükleme istemeli, uydurmamalı
     {"var": ["yükle"]}),
    ("Imıcryl diş malzemeleri nasıl bir firma, nerede kazanıyor?",   # firma profili: tek firma
     {"arac": "firma_profili", "tablo": "firma_profili", "var": ["ihale", "%"]}),
    ("Özkan diye bir rakibim var, ne iş yapıyor?",                   # çok firma: aday listesi, profil yok
     {"arac": "firma_profili", "var": ["1.", "kastettiniz"]}),
]
# Aday listesinden numarayla seçim: geçmiş = önceki soru + kodun ürettiği aday cevabı (arayüzdeki gibi notuyla)
import firma as _firma                                              # aday listesini yerelde üret (model yok)
_aday = _firma.firma_profili("özkan")
_onceki = ajan._firma_sonucu(_aday, [], {})
TESTLER.append(("2", {"arac": "firma_profili", "param": {"firma": _aday["adaylar"][1]["ad"].split()[0]},
                      "gecmis": [{"role": "user", "content": "Özkan diye bir rakibim var, ne iş yapıyor?"},
                                 {"role": "assistant", "content": _onceki["cevap"] + ajan.gecmis_notu(_onceki)}]}))
# Erdem'in canlı denemesi: önceki listede "Özkan Asbaş · Tekirdağ" görünürken yeni soru -> model tahmin etmesin, 3 firma
TESTLER.append(("özkan tekirdağda bir firma adını tam hatırlamıyorum nasıl bir firma",
                {"arac": "firma_profili", "param": {"il": "tekirdağ"}, "var": ["Musa Özkan", "kastettiniz"],
                 "yok": ["sözleşme), toplam"],
                 "gecmis": [{"role": "user", "content": "Özkan diye bir rakibim var, ne iş yapıyor?"},
                            {"role": "assistant", "content": _onceki["cevap"] + ajan.gecmis_notu(_onceki)}]}))
TESTLER.append(("Özkan Asbaş'ın Tekirdağ'daki ihaleleri nasıl?",   # firma kesin: il süzgeç
                {"arac": "firma_profili", "tablo": "firma_profili", "var": ["il: Tekirdağ"]}))
HER_CEVAPTA_YOK = ["hesaplanan kayıt", "oran_dayandigi", "veri_yok", "araç çıktısı", "eslesen_", "İstersen", "Dilersen"]


def _kucuk(metin):
    """Karşılaştırma biçimi: Türkçe küçük harf, noktalama boşluk."""
    return veri.arama_metni(str(metin)) or ""


def kontrol_et(sonuc, beklenen):
    """Cevabı beklentilerle karşılaştırır. Döner: bulunan hataların listesi (boşsa test geçti)."""
    hatalar, cevap = [], sonuc["cevap"]
    cagri = {ad: p for ad, p in sonuc["araclar"]}                   # araç adı -> son parametreleri
    if beklenen.get("arac") and beklenen["arac"] not in cagri:
        hatalar.append(f"araç çağrılmadı: {beklenen['arac']} (çağrılan: {list(cagri) or 'yok'})")
    for ad, deger in beklenen.get("param", {}).items():             # filtre doğru verilmiş mi
        p = cagri.get(beklenen.get("arac"), {})
        if _kucuk(deger).strip() not in _kucuk(p.get(ad, "")):
            hatalar.append(f"parametre eksik/yanlış: {ad}={p.get(ad)!r} (beklenen: {deger})")
    if beklenen.get("tablo") and beklenen["tablo"] not in sonuc["tablolar"]:
        hatalar.append(f"tablo yok: {beklenen['tablo']}")
    if beklenen.get("satir") and beklenen.get("tablo") in sonuc["tablolar"]:
        sutun, kelime = beklenen["satir"]
        alakasiz = [s[sutun] for s in sonuc["tablolar"][beklenen["tablo"]] if _kucuk(kelime).strip() not in _kucuk(s[sutun])]
        if alakasiz:
            hatalar.append(f"{len(alakasiz)} satır alakasız, ör: {alakasiz[0][:60]}")
    for ifade in beklenen.get("var", []):
        if ifade.lower() not in cevap.lower() and _kucuk(ifade).strip() not in _kucuk(cevap):
            hatalar.append(f"cevapta yok: '{ifade}'")
    for ifade in beklenen.get("yok", []) + HER_CEVAPTA_YOK:
        if ifade.lower() in cevap.lower():
            hatalar.append(f"cevapta olmamalı: '{ifade}'")
    if sonuc["dogrulanmayan"]:
        hatalar.append(f"doğrulanamayan sayı: {sonuc['dogrulanmayan']}")
    return hatalar


def main():
    gecen = 0
    with RAPOR.open("w", encoding="utf-8") as rapor:
        for soru, beklenen in TESTLER:
            sonuc = ajan.sor(soru, beklenen.get("gecmis", []), None)   # belge yok: sadece veritabanı
            hatalar = kontrol_et(sonuc, beklenen)
            rapor.write(f"{'=' * 90}\n{soru}\nARAÇLAR: {sonuc['araclar']}\nCEVAP:\n{sonuc['cevap']}\n"
                        + "".join(f"TABLO {ad}: {len(t)} satır, ilk: {t[0] if t else '-'}\n"
                                  for ad, t in sonuc["tablolar"].items())
                        + (f"HATALAR: {hatalar}\n" if hatalar else "GEÇTİ\n"))
            if hatalar:
                print(f"[HATA] {soru}")
                for h in hatalar:
                    print(f"         - {h}")
                print(f"         cevap: {sonuc['cevap'][:300].replace(chr(10), ' ')}")
            else:
                gecen += 1
                print(f"[ OK ] {soru}")
    print(f"\n{gecen}/{len(TESTLER)} test geçti. Tüm cevaplar: {RAPOR}")


if __name__ == "__main__":
    main()