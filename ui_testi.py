"""Arayüzde elle yapılan şartname testlerini otomatik yapar: ekran görüntüsü gerekmez.
Arayüzle aynı yolu izler (belge_hazirla -> ihale_karti -> ajan.sor, sohbet geçmişi dahil) ve her cevabı kurallarla
kontrol eder. Gerçek modeli çağırır (token harcar); arayüzde aynı soruları elle sormakla aynı maliyet.
Kullanım: python ui_testi.py            (tüm testler)
          python ui_testi.py s10        (sadece adı s10 ile başlayan belgenin testleri)"""
import sys                                                          # komut satırından belge filtresi almak için
from pathlib import Path                                            # şartname klasöründe dosya aramak için
import ajan                                                         # arayüzün kullandığı ajan
import rag                                                          # belge okuma ve ihale kartı

KLASOR = Path("belgeler/sartnameler")                               # toplu_kontrol.py ile aynı klasör
RAPOR = Path("ui_testi_sonuc.txt")                                  # tüm cevaplar buraya yazılır (gerekirse bakılır)

# Her test: belge öneki, sırayla sorulacak sorular (sonuncusu kontrol edilir) ve beklentiler.
#   var:   cevapta geçmesi gereken ifadeler (hepsi)
#   yok:   cevapta geçmemesi gereken ifadeler
#   tablo: True = belge tablosu açılmalı, False = açılmamalı
#   alinti_yok: hiçbir alıntıda geçmemesi gereken ifade
# Her testte ayrıca: şartname aracı çağrılmalı, bir alıntı başka bir alıntının içinde aynen geçmemeli.
YOK = ["1 ihale", "fark etmez", "Haziran 2024", "Haziran–"]   # şartname cevabında dönem / ihale sayısı olmamalı
TESTLER = [
    ("s10", ["İş deneyimi isteniyor mu?"], {"var": ["80", "7.5.1"], "yok": YOK, "tablo": False}),
    ("s10", ["Benzer iş nedir?", "detay ver"], {"var": ["sondaj"], "yok": YOK, "tablo": False}),
    ("s02", ["İş deneyimi isteniyor mu?"], {"var": ["7.3.8", "50", "2500"], "yok": YOK, "tablo": False}),
    ("s02", ["Hangi belgeler isteniyor?"], {"var": ["7.3.8", "2500"], "tablo": True}),
    ("s04", ["Kısmi teklif verilebilir mi?"], {"var": ["20.1"], "yok": YOK, "tablo": False,
                                                "alinti_yok": "boş bırakılmıştır"}),
    ("s04", ["İş deneyimi isteniyor mu?"], {"var": ["istenm"], "yok": YOK, "tablo": False}),
    ("s03", ["Geçici teminat ne kadar?"], {"var": ["3", "26"], "yok": YOK, "tablo": False}),
    ("s03", ["İş deneyimi isteniyor mu?"], {"var": ["70"], "yok": YOK, "tablo": False}),
    ("s08", ["İş deneyimi isteniyor mu?"], {"var": ["70", "7.5.1"], "yok": YOK, "tablo": False}),
    ("s08", ["Benzer iş nedir?"], {"var": ["BİNA"], "yok": YOK, "tablo": False}),
]
HER_CEVAPTA_YOK = ["İstersen", "Dilersen", "veri_yok", "araç çıktısı"]   # hiçbir cevapta olmamalı ("İsterseniz" de yakalanır)


def _kucuk(metin):
    """Türkçe küçük harf: büyük/küçük harf farkı kontrolü bozmasın."""
    return rag._kucuk(metin)


def kontrol_et(sonuc, beklenen):
    """Cevabı beklentilerle karşılaştırır. Döner: bulunan hataların listesi (boşsa test geçti)."""
    cevap, hatalar = _kucuk(sonuc["cevap"]), []
    if "sartname_sor" not in [ad for ad, _ in sonuc["araclar"]]:    # belgeye hiç bakmadan cevaplamış
        hatalar.append("şartname aracı çağrılmadı")
    for ifade in beklenen.get("var", []):
        if _kucuk(ifade) not in cevap and _kucuk(ifade) not in cevap.replace(".", ""):   # "2.500" de "2500" sayılır
            hatalar.append(f"cevapta yok: '{ifade}'")
    for ifade in beklenen.get("yok", []) + HER_CEVAPTA_YOK:
        if _kucuk(ifade) in cevap:
            hatalar.append(f"cevapta olmamalı: '{ifade}'")
    tablo_var = "sartname_sor" in sonuc["tablolar"]
    if "tablo" in beklenen and tablo_var != beklenen["tablo"]:
        hatalar.append("belge tablosu açıldı (açılmamalıydı)" if tablo_var else "belge tablosu açılmadı")
    yasak = beklenen.get("alinti_yok")
    if yasak and any(_kucuk(yasak) in _kucuk(k["alinti"]) for k in sonuc["kaynaklar"]):
        hatalar.append(f"alıntılarda olmamalı: '{yasak}'")
    duz = [rag._duz(k["alinti"]).strip() for k in sonuc["kaynaklar"]]   # harf/boşluk farkını yok sayan biçim
    if any(i != j and a in b for i, a in enumerate(duz) for j, b in enumerate(duz)):   # biri diğerinin içinde aynen var
        hatalar.append("tekrar eden alıntı var")
    if sonuc["dogrulanmayan"]:
        hatalar.append(f"doğrulanamayan sayı: {sonuc['dogrulanmayan']}")
    return hatalar


def belgeyi_yukle(onek, onbellek):
    """Arayüzdeki yükleme: belgeyi okur, ihale kartını çıkarır. Aynı belge iki kez okunmasın diye önbellekte tutar."""
    if onek not in onbellek:
        yol = next(iter(sorted(KLASOR.glob(f"{onek}_*"))), None)
        if yol is None:
            onbellek[onek] = None
        else:
            belge = rag.belge_hazirla(str(yol), yol.name)
            if belge is not None:
                rag.ihale_karti(belge)                              # arayüz de yüklemede kartı çıkarır
            onbellek[onek] = belge
    return onbellek[onek]


def main():
    filtre = sys.argv[1] if len(sys.argv) > 1 else ""
    onbellek, gecen, toplam = {}, 0, 0
    with RAPOR.open("w", encoding="utf-8") as rapor:
        for onek, sorular, beklenen in TESTLER:
            if not onek.startswith(filtre):
                continue
            belge = belgeyi_yukle(onek, onbellek)
            if belge is None:
                print(f"[YOK ] {onek}: {KLASOR}/{onek}_*.pdf bulunamadı ya da okunamadı")
                continue
            toplam += 1
            gecmis = []                                             # her test temiz sohbetle başlar (arayüzde yeni sohbet gibi)
            for soru in sorular:
                sonuc = ajan.sor(soru, gecmis, belge)
                gecmis += [{"role": "user", "content": soru},       # arayüzün geçmişe yazdığı biçimde
                           {"role": "assistant", "content": sonuc["cevap"] + ajan.gecmis_notu(sonuc)}]
            hatalar = kontrol_et(sonuc, beklenen)
            baslik = f"{onek} | {' → '.join(sorular)}"
            rapor.write(f"{'=' * 90}\n{baslik}\nARAÇLAR: {sonuc['araclar']}\nCEVAP:\n{sonuc['cevap']}\n"
                        + "".join(f"ALINTI [{k['etiket']}]: {k['alinti'][:200]}\n" for k in sonuc["kaynaklar"])
                        + (f"HATALAR: {hatalar}\n" if hatalar else "GEÇTİ\n"))
            if hatalar:
                print(f"[HATA] {baslik}")
                for h in hatalar:
                    print(f"         - {h}")
                print(f"         cevap: {sonuc['cevap'][:300].replace(chr(10), ' ')}")
            else:
                gecen += 1
                print(f"[ OK ] {baslik}")
    print(f"\n{gecen}/{toplam} test geçti. Tüm cevaplar: {RAPOR}")


if __name__ == "__main__":
    main()