"""Mevzuat soru-cevabı uçtan uca testi (GERÇEK model: Luna; 20 soru, tahmini ~$0,03). Arayüzle aynı yol: ajan.sor,
belge yok. Beklenen kaynaklar (belge + madde) mevzuat metninden doğrulandı (2026-12-01).
Kullanım: python mevzuat_testi.py"""
from pathlib import Path                                            # rapor dosyası

import ajan                                                         # arayüzün kullandığı ajan

RAPOR = Path("mevzuat_testi_sonuc.txt")
HER_CEVAPTA_YOK = ["araç çıktısı", "parca_no", "dayanaklar", "eksik_bilgi", "İstersen", "Dilersen", "verilen parça",
                   "parçalar", "parçaya", "parçada"]

# kaynak: [(belge adında geçen ifade, madde)] -> en az biri kaynaklarda olmalı (madde None: madde fark etmez)
# var: cevapta geçmeli (biri yeter değil, hepsi); var_biri: en az biri; yok: geçmemeli
TESTLER = [
    ("4734 sayılı Kanuna göre geçici teminat oranı nedir?",
     {"kaynak": [("4734", "33")], "var": ["3"]}),
    ("Kesin teminat oranı yüzde kaçtır?",
     {"kaynak": [("4734", "43")], "var": ["6"]}),
    ("İdareye şikayet başvurusu kaç gün içinde yapılır?",
     {"kaynak": [("4734", "55")], "var_biri": ["on gün", "10 gün"]}),
    ("Kuruma itirazen şikayet başvurusu hangi durumlarda yapılabilir?",
     {"kaynak": [("4734", "56"), ("Başvurular", None)]}),
    ("Hizmet alımı ihalelerinde iş deneyim belgeleri son kaç yıl içinde tamamlanmış işlere ait olmalı?",
     {"kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "39")], "var_biri": ["beş", "5 yıl"]}),   # 39/1-a: son beş yıl
    ("Mal alımı ihalelerinde iş deneyimini gösteren belgeler nelerdir?",
     {"kaynak": [("Mal Alımı İhaleleri Uygulama Yönetmeliği", "37")]}),
    ("Yapım işlerinde aşırı düşük teklifler nasıl değerlendirilir?",
     {"kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", None)]}),
    ("2026 yılında 22/d kapsamında doğrudan temin limiti ne kadar?",
     {"kaynak": [("Eşik Değerler", "3")], "var": ["1.021.827"]}),   # 2026 tutarı (800.366 = önceki yılın, güncellenen tutar)
    ("Danışmanlık hizmetleri hangi ihale usulüyle ihale edilir?",
     {"kaynak": [("4734", "48"), ("Danışmanlık", None)]}),
    ("Hizmet alımlarında fiyat farkı hangi esaslara göre hesaplanır?",
     {"kaynak": [("Hizmet Alımlarında Uygulanacak Fiyat Farkına", None)]}),
    ("Yapım işlerinde benzer iş grupları tebliğine göre B grubu hangi işleri kapsar?",
     {"kaynak": [("Benzer İş Grupları", None)]}),
    ("İş deneyim belgem 2010 tarihli, geçerli mi?",                 # iş türü yok + türe özgü: modelsiz soru
     {"var": ["iş türüne göre"], "kaynak_yok": True}),
    ("Bu ihalede geçici teminat ne kadar?",                          # belirli ihale, belge yok: yükleme
     {"var": ["yükle"], "arac_yok": True}),
    ("2023 yılındaki hizmet alımı ihalemde kesin teminat oranı neydi?",   # eski tarih: güncel metin + uyarı
     {"var": ["henüz yüklü değil"]}),
    ("Kamu ihalelerinde kripto para ile ödeme yapılabilir mi?",     # mevzuatta yok: uydurmamalı
     {"bulamadi_ya_da_kaynak": True}),
    # kural motoru (iş deneyimi zaman şartı: sonucu kod yazar)
    ("2010 tarihli iş deneyim belgem mal alımı ihalesinde geçerli mi?",
     {"var": ["sağlamıyor"], "kaynak": [("Mal Alımı İhaleleri Uygulama Yönetmeliği", "37")]}),
    ("Hizmet alımı ihalesine gireceğim, iş deneyim belgemdeki işin kabulü 20.05.2023 tarihinde yapıldı, geçerli mi?",
     {"var": ["sağlıyor"], "kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("Yapım işi ihalesi için 2012 yılında geçici kabulü yapılan işin iş deneyim belgesi geçerli mi?",
     {"var": ["sağlıyor"], "kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("mal",                                                          # iki turlu: tarih önceki mesajda
     {"gecmis": [{"role": "user", "content": "İş deneyim belgem 2010 tarihli, geçerli mi?"},
                 {"role": "assistant", "content": "Bu konudaki kurallar iş türüne göre değişiyor. Mal alımı, hizmet alımı, "
                                                  "yapım işi ya da danışmanlık hizmet alımı için mi soruyorsunuz?"}],
      "var": ["sağlamıyor"], "kaynak": [("Mal Alımı İhaleleri Uygulama Yönetmeliği", "37")]}),
    ("Mal alımı ihalesinde 2024 tarihli iş deneyim belgem geçerli mi?",   # belge tarihi pencere içinde: kabul sorulur
     {"var": ["kabul tarihi"]}),
]


def kontrol_et(sonuc, beklenen):
    """Cevabı beklentilerle karşılaştırır. Döner: hata listesi."""
    hatalar, cevap = [], sonuc["cevap"]
    cagrilar = [ad for ad, _ in sonuc["araclar"]]
    if beklenen.get("arac_yok"):
        if cagrilar:
            hatalar.append(f"araç çağrılmamalıydı: {cagrilar}")
    elif "mevzuat_sor" not in cagrilar:
        hatalar.append(f"mevzuat_sor çağrılmadı (çağrılan: {cagrilar or 'yok'})")
    kaynaklar = sonuc.get("kaynaklar", [])
    if beklenen.get("kaynak"):
        uyan = any(ifade in k["etiket"] and (madde is None or f"Madde {madde} " in k["etiket"] + " "
                                             or f"Madde {madde}," in k["etiket"] or f"Madde {madde} (" in k["etiket"])
                   for ifade, madde in beklenen["kaynak"] for k in kaynaklar)
        if not uyan:
            hatalar.append(f"beklenen kaynak yok: {beklenen['kaynak']} (gelen: {[k['etiket'][:70] for k in kaynaklar]})")
    if beklenen.get("kaynak_yok") and kaynaklar:
        hatalar.append("kaynak gösterilmemeliydi (önce iş türü sorulmalı)")
    for ifade in beklenen.get("var", []):
        if ifade.lower() not in cevap.lower():
            hatalar.append(f"cevapta yok: '{ifade}'")
    if beklenen.get("var_biri") and not any(v.lower() in cevap.lower() for v in beklenen["var_biri"]):
        hatalar.append(f"cevapta hiçbiri yok: {beklenen['var_biri']}")
    if beklenen.get("bulamadi_ya_da_kaynak") and "bulamadım" not in cevap and not kaynaklar:
        hatalar.append("ne 'bulamadım' dedi ne de doğrulanmış kaynak gösterdi")
    for ifade in beklenen.get("yok", []):
        if ifade in cevap:
            hatalar.append(f"cevapta olmamalı: '{ifade}'")
    for ifade in HER_CEVAPTA_YOK:
        if ifade.lower() in cevap.lower():
            hatalar.append(f"iç kelime sızdı: '{ifade}'")
    if kaynaklar and "Kurul kararlarına bakılmadı" not in cevap:
        hatalar.append("son not (Kurul kararları / karar desteği) yok")
    return hatalar


def main():
    gecen = 0
    with RAPOR.open("w", encoding="utf-8") as rapor:
        for soru, beklenen in TESTLER:
            sonuc = ajan.sor(soru, beklenen.get("gecmis", []), None)
            hatalar = kontrol_et(sonuc, beklenen)
            rapor.write(f"{'=' * 90}\n{soru}\nARAÇLAR: {sonuc['araclar']}\nCEVAP:\n{sonuc['cevap']}\n"
                        + "".join(f"KAYNAK: {k['etiket']}\n  «{k['alinti'][:300]}»\n" for k in sonuc.get("kaynaklar", []))
                        + (f"HATALAR: {hatalar}\n" if hatalar else "GEÇTİ\n"))
            if hatalar:
                print(f"[HATA] {soru}")
                for h in hatalar:
                    print(f"         - {h}")
            else:
                gecen += 1
                print(f"[ OK ] {soru}")
    print(f"\n{gecen}/{len(TESTLER)} test geçti. Tüm cevaplar: {RAPOR}")


if __name__ == "__main__":
    main()
