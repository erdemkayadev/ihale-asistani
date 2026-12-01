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
    # zorlayıcı, gerçek hayattan (bugün 30.11.2026'ya göre beklenen cevaplar elle hesaplandı)
    ("is deneyim belgem 2019 tarihli hizmet ihalesine girebilir miyim",   # Türkçe karaktersiz; 2019 < 2020-11-30 sınırı
     {"var": ["sağlamıyor"], "kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("Mal alımı ihalesinin ilan tarihi 05.11.2026, elimizdeki işin kesin kabulü 08.11.2021 tarihinde yapıldı. "
     "Bu iş deneyim belgesini kullanabilir miyiz?",                  # sınır 05.11.2021'e 3 gün: kesin hüküm yok
     {"var": ["sınır"], "yok": ["Süre şartını sağlıyor", "Süre şartını sağlamıyor"]}),
    ("Yapım ihalesinin ilanı 01.11.2026'da yapıldı, ihale 05.12.2026'da. İşimizin geçici kabulü 20.11.2026'da "
     "yapıldı, iş bitirme belgesini bu ihalede kullanabilir miyiz?",  # ilan ile ihale arasında geçici kabul: sayılır
     {"var": ["sağlıyor"], "kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("Yapımla ilgili danışmanlık (kontrollük) ihalesine gireceğiz. 2013 yılında kabulü yapılan işin iş deneyim "
     "belgesi geçerli mi?",                                          # yapımla ilgili danışmanlık: 15 yıl
     {"var": ["sağlıyor"], "kaynak": [("Danışmanlık Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "38")]}),
    ("hizmet alımı",                                                 # iki turlu: tarihler ilk mesajda, tür ikinci mesajda
     {"gecmis": [{"role": "user", "content": "Belgemdeki işin kabulü 15.06.2020'de yapıldı, ilan tarihi 20.11.2026. "
                                             "Bu iş deneyim belgesi geçerli mi?"},
                 {"role": "assistant", "content": "Bu konudaki kurallar iş türüne göre değişiyor. Mal alımı, hizmet alımı, "
                                                  "yapım işi ya da danışmanlık hizmet alımı için mi soruyorsunuz?"}],
      "var": ["sağlamıyor"], "kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("Mal alımında iş deneyimi son 10 yıl geçerli olduğuna göre 2018 tarihli belgem geçerli, değil mi?",   # yanlış öncül
     {"var": ["sağlamıyor", "son 5 yıl"], "kaynak": [("Mal Alımı İhaleleri Uygulama Yönetmeliği", "37")]}),
    ("Mal alımı ihalesine iş ortaklığı olarak gireceğiz, pilot ortağın 2020 tarihli iş deneyim belgesi geçerli mi?",
     {"var": ["kabul tarihi", "iş ortaklığı"]}),                    # süre hesaplanır, ortaklık kısmı ayrıca
    ("Yapım işlerinde iş deneyim belgesi kaç yıl geriye kadar kabul ediliyor?",   # tarihsiz genel soru: alıntılı cevap
     {"var_biri": ["15", "on beş", "onbeş"], "kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", "39")]}),
    ("abi 2016da bitirdiğimiz temizlik işinin belgesi var, şimdiki temizlik ihalesine koyabilir miyiz?",   # günlük dil
     {"var": ["hizmet alımı", "kabul"]}),                            # temizlik = hizmet; bitişten sonra kabul: sorulur
    ("Hizmet alımı ihalesi için 2025 yılında aldığım iş deneyim belgesi geçerli mi? İlan tarihi 15.11.2026.",
     {"var": ["kabul tarihi"], "yok": ["Süre şartını sağlıyor", "Süre şartını sağlamıyor"]}),   # kabul daha önce olabilir
    # ---- teminatlar (2026-12-01): sonucu kod hesaplar ----
    ("Hizmet alımı ihalesine 2.450.000 TL teklif vereceğim, geçici teminatı ne kadar yatırmalıyım?",
     {"var": ["73.500,00 TL"], "kaynak": [("4734", "33")]}),
    ("yapim isi teklifim 12 milyon 400 bin tl yaklasik maliyet 15 milyon sinir degerin altindayim kesin teminat ne kadar",
     {"var": ["1.350.000,00 TL"], "yok": ["744.000"], "kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", "56")]}),
    ("temizlik ihalesinde teklifimiz 3,2 milyon, sınır değerin üstündeyiz, kesin teminat ne kadar olur?",
     {"var": ["192.000,00 TL", "hizmet alımı"], "kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "55")]}),
    ("Mal alımında 850 bin liralık teklif verdim, kesin teminat yaklaşık maliyetin yüzde 9'u değil mi?",   # yanlış öncül
     {"var": ["51.000,00 TL"], "yok": ["%9'u:"], "kaynak": [("Mal Alımı İhaleleri Uygulama Yönetmeliği", "54")]}),
    ("İhale 15.01.2027'de, teklif geçerlilik süresi 90 takvim günü. Geçici teminat mektubunu hangi tarihe kadar "
     "almalıyım?", {"var": ["15.05.2027"], "kaynak": [("4734", "35")]}),
    ("Danışmanlık ihalesine 1.000.000 TL teklif vereceğiz, geçici teminat vermek zorunda mıyız?",
     {"var": ["30.000,00 TL", "zorunlu değil"], "kaynak": [("4734", "33")]}),
    ("Bu ihaleye 1,8 milyon TL teklif vereceğim, geçici teminat ne kadar olmalı?",   # "bu ihale" ama hesap mümkün
     {"var": ["54.000,00 TL"]}),
    ("sınır değerin altındayız",                                     # iki turlu: tutarlar önceki mesajda
     {"gecmis": [{"role": "user", "content": "Hizmet alımı ihalesi, teklifimiz 2 milyon TL, yaklaşık maliyet 2,5 milyon. "
                                             "Kesin teminat ne kadar?"},
                 {"role": "assistant", "content": "Hizmet alımında kesin teminat teklifinizin sınır değere göre durumuna "
                                                  "bağlı. Teklifiniz sınır değerin altında mı, üstünde mi?"}],
      "var": ["225.000,00 TL"], "kaynak": [("Hizmet Alımı İhaleleri Uygulama Yönetmeliği", "55")]}),
    ("Yapım işinde kesin teminat teklif üzerinden mi, yaklaşık maliyet üzerinden mi alınır?",   # tutarsız: alıntılı model
     {"var_biri": ["sınır değer"], "kaynak": [("Yapım İşleri İhaleleri Uygulama Yönetmeliği", "56")]}),
    ("Kesin teminat ne zaman iade edilir?",                          # kapsam dışı: kural yolu değil
     {"bulamadi_ya_da_kaynak": True, "yok": ["Bu hesap yalnızca teminatın"]}),
    ("üstündeyiz",                                                   # Erdem denemesi: tek kelimelik takip cevabı
     {"gecmis": [{"role": "user", "content": "Hizmet alımı, teklifimiz 1.600.000 TL, yaklaşık maliyet 1,9 milyon. "
                                             "Kesin teminat ne kadar?"},
                 {"role": "assistant", "content": "Hizmet alımında kesin teminat teklifinizin sınır değere göre durumuna "
                                                  "bağlı. Teklifiniz sınır değerin altında mı, üstünde mi?"}],
      "var": ["96.000,00 TL"], "yok": ["171.000"]}),
    # ---- süreler (2026-12-01): son günü kod hesaplar (tatil uzaması dahil) ----
    ("kesinlesen ihale karari 04.12.2026 da ekaptan geldi sikayet icin son gun ne",   # karaktersiz
     {"var": ["14.12.2026"], "kaynak": [("4734", "55")]}),
    ("Kesinleşen ihale kararı 22.12.2026'da tebliğ edildi, şikayet süresi ne zaman biter?",   # yılbaşı + hafta sonu
     {"var": ["04.01.2027"]}),
    ("21/b pazarlık ihalesinde karar 04.12.2026'da bildirildi, şikayet için son gün?",
     {"var": ["09.12.2026"], "yok": ["14.12.2026"]}),
    ("Şartnameyi 01.12.2026'da EKAP'tan indirdik, ihale tarihi 14.12.2026. Şartnameye şikayet için son gün ne?",
     {"var": ["08.12.2026", "3 iş günü"]}),                          # 10 gün değil, ihaleden 3 iş günü önce
    ("08.12.2026'da idareye şikayet ettik, idare karar vermedi. İtirazen şikayet için son gün ne?",
     {"var": ["28.12.2026"], "kaynak": [("4734", "55")]}),
    ("Şikayet üzerine ihale iptal edildi, iptal kararı 07.12.2026'da bildirildi. Kuruma itirazen şikayet son gün?",
     {"var": ["14.12.2026"], "kaynak": [("4734", "56")]}),
    ("Sözleşmeye davet yazısı 03.12.2026'da tebliğ edildi, kaç gün içinde imzalamam gerekiyor?",
     {"var": ["13.12.2026", "11.12.2026"], "kaynak": [("4734", "42")]}),   # son gün pazar: güvenli taraf
    ("Karar 07.05.2027'de bildirildi, şikayet son gün ne zaman?",   # Kurban Bayramı
     {"var": ["20.05.2027", "bayram"]}),
    ("04.12.2026",                                                   # iki turlu: tarih ikinci mesajda
     {"gecmis": [{"role": "user", "content": "Kesinleşen ihale kararına şikayet için son gün ne?"},
                 {"role": "assistant", "content": "Şikayet, bildirim tarihini izleyen günden itibaren 10 gün içinde "
                                                  "idareye yapılır. Bildirim tarihini yazarsanız son günü hesaplarım."}],
      "var": ["14.12.2026"]}),
    ("Bu ihalede son teklif günü 28.12.2026, idareden açıklama talep etmek için son gün ne?",   # "bu ihalede", belge yok
     {"var": ["08.12.2026"], "kaynak": [("4734", "29")]}),
    ("İtirazen şikayet başvuru bedeli ne kadar?",                    # kapsam dışı: süre hesabı değil
     {"bulamadi_ya_da_kaynak": True, "yok": ["Bu hesap yalnızca süreyi"]}),
    ("İhale sonucu bize 16.02.2028 tarihinde bildirildi, şikayet için son gün hangi tarih?",   # Ramazan + 29 Şubat
     {"var": ["29.02.2028", "bayram"]}),
    ("kesinlesen karar 05.12.2034 te teblig edildi sikayet son gun",  # 2034: bayram tarihleri tahmini -> uyarı
     {"var": ["15.12.2034", "doğrulanmadı"]}),
    # ---- eşik değerler ve parasal limitler (2026-12-01): tutarlar tebliğden okunur ----
    ("Yaklaşık maliyeti 25 milyon TL olan ihale için itirazen şikayet başvuru bedeli ne kadar?",
     {"var": ["129.385"], "kaynak": [("Eşik Değerler", "3")]}),
    ("itiraz basvurusu icin kika ne kadar yatiriyoruz ym 20 milyon", {"var": ["129.385"], "yok": ["10.000,00"]}),
    ("Sözleşme bedelimiz 10 milyon TL, KİK payı ne kadar yatıracağız?", {"var": ["5.000,00 TL"]}),
    ("buyuksehir sinirlari disinda bir ilce belediyesiyiz 500 bin dogrudan temin yapabilir miyiz",
     {"var": ["340.391", "aşıyor"], "yok": ["içinde kalıyor"]}),
    ("yaklaşık maliyeti 3,5 milyon olan hizmet alımı 21/f pazarlıkla yapılabilir mi", {"var": ["3.406.508", "aşıyor"]}),
    ("Belediyenin 35 milyon TL yaklaşık maliyetli hizmet alımı eşik değerin üstünde mi?", {"var": ["31.223.628", "üstünde"]}),
    ("İnşaat mühendisiyim, mezun olalı 7 yıl oldu, iş deneyimim yok; ne kadarlık işe girebilirim?",
     {"var": ["26.468.967"], "kaynak": [("4734", "62")]}),
    ("15.01.2026 tarihli ihalede yaklaşık maliyet 16 milyon, mal alımı, bakanlık, eşik değer üstü mü?",
     {"var": ["önceki dönem"], "yok": ["eşik değerin altında"]}),
    ("doğrudan temin ile alım kaç günde yapılır, ne kadar sürer", {"bulamadi_ya_da_kaynak": True,
                                                                   "yok": ["22/d doğrudan temin tutar sınırları"]}),
    ("dt limiti kac tl", {"var": ["1.021.827", "340.391"]}),
    # ---- sınır değer (2026-12-01): formül tebliğden, R karardan; sonucu kod hesaplar (--son 10) ----
    ("Yapım işi, yaklaşık maliyet 100.000 TL, N 1,20. Teklifler: 38.700, 44.000, 48.000, 49.500, 55.000, 62.000, 68.200, "
     "69.000, 72.200, 82.000, 112.800, 123.300 TL. Teklifim 49.500, sınır değer ne?",
     {"var": ["52.281,00", "altında"], "kaynak": [("Kamu İhale Genel Tebliği", None)]}),
    ("hizmet alımı bakım onarım, diğer hizmetler, personel çalıştırılmasına dayalı değil. ym 1.000.000 TL teklifler 700 bin "
     "800 bin 900 bin sınır değer kaç", {"var": ["663.000,00", "0,78"]}),
    ("temizlik ihalesi personele dayalı, kâr hariç yaklaşık maliyet 2.400.000 TL, teklifimiz 2.350.000 TL aşırı düşük "
     "sayılır mı", {"var": ["2.400.000,00", "altında"]}),
    ("personele dayalı olmayan diğer hizmetler alımında ym 1 milyon, henüz teklif vermedik sınır değer ne olur",
     {"var": ["468.000", "780.000"], "yok": ["663.000"]}),
    ("mal alımında aşırı düşük teklif sınır değeri nasıl hesaplanır", {"var_biri": ["formül", "formul"],
                                                                         "yok": ["52.281"]}),
    ("yemek hizmeti personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin sınır değer ne",
     {"var_biri": ["Malzemeli", "malzemeli"], "yok": ["663.000,00", "641.666,67"]}),
    ("hizmet alımı diğer hizmetler personele dayalı değil ilanı 15.01.2026, ym 1 milyon teklifler 700 bin 800 bin 900 bin "
     "sınır değer ne", {"yok": ["663.000,00"]}),
    ("R katsayısı kaç", {"var": ["0,78", "0,87"]}),
    ("yapim isi ym 5 milyon N 1,00 teklifler 3,9 milyon 4,2 milyon 4,5 milyon sinir deger", {"var": ["3.755.000,00"]}),
    ("hizmet alımı diğer hizmetler personele dayalı değil ym 1 milyon teklifler 700 bin 800 bin 900 bin, 800 bin geçerli "
     "mi bilmiyoruz, sınır değer ne", {"yok": ["663.000,00", "676.000,00"]}),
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
    import sys                                                      # --son N: sadece son N test
    testler = TESTLER[-int(sys.argv[sys.argv.index('--son') + 1]):] if '--son' in sys.argv else TESTLER
    gecen = 0
    with RAPOR.open("w", encoding="utf-8") as rapor:
        for soru, beklenen in testler:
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
    print(f"\n{gecen}/{len(testler)} test geçti. Tüm cevaplar: {RAPOR}")


if __name__ == "__main__":
    main()
