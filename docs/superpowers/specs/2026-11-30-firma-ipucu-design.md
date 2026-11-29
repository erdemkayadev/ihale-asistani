# Firma aramasında il / iş ipucu ve onay açığı — kısa tasarım (2026-11-30)

## Sorun (Erdem'in canlı denemesi)
"özkan tekirdağda bir firma adını tam hatırlamıyorum nasıl bir firma" → sormadan "Özkan Asbaş" profili açıldı.
- Model, önceki aday listesinde "Özkan Asbaş · Tekirdağ" gördüğü için o adı tahmin etti; onay kuralı adı geçmişte
  bulduğu için sormadı.
- Veride Tekirdağ'da en çok kazanan 3 Özkan firması var (Özkan Asbaş 32, Musa Özkan 3, Mehmet Özkan Yılmaz 2);
  diğer ikisi 113'lük listede 40. ve 53. sıradaydı.
Kullanıcı rakibini çoğu zaman "şu ildeki, şu işi yapan Özkan" diye tanır.

## Hedefler
- İl / konu / tür ipucu verilince ona uyan firmalar önce ve açıkça ("Tekirdağ'da kazanmış 3 firma").
- Kullanıcının seçmediği firma sormadan açılmaz (önceki listeden tahmin dahil).
- Firma kesin belliyse aynı parametreler profili süzer ("Özkan Asbaş'ın Tekirdağ'daki ihaleleri").

## Yaklaşım (tek makul yol)
Modele yeni parametre kavramı öğretilmez: mevcut `il`, `konu`, `tur` parametreleri `firma_profili`'ne eklenir;
anlamını KOD seçer. Alternatif (ayrı "ipucu" parametreleri) modelin ipucu/süzgeç ayrımını yapmasını gerektirir: hata
yeri. Reddedildi.

## Tasarım
1. `firma.ad_tablosu`: her firma için il → ihale ve tür → ihale sayıları da tutulur (bir kez).
2. `firma_profili(firma, il, konu, tur, ...)`:
   - Eşleşme "tek" ve onay gerekmiyorsa: il/konu/tür profili süzer (il kuralı araclar ile aynı: alt sınır).
   - Değilse (aday / öneri / onay): ipucu. Uyan = verilen HER ipucunda en az bir kazanılmış ihale (il: o ilde;
     tür: o türde; konu: konusu eşleşen ihale). Uyanlar önce (ihale sayısına göre), sonra diğerleri.
     Etikette il yerine ipucu ili ve o ildeki ihale sayısı ("Tekirdağ'da 3 ihale").
   - Uyan tek firma: yine sorulur ("Tekirdağ'da kazanmış tek 'özkan' firması bu. Bunu mu kastettiniz?").
   - Uyan yoksa açıkça: "Tekirdağ'da kazanmış 'özkan' firması bulamadım; tüm 'özkan' firmaları:".
3. Onay kuralı (`yazilmis_mi(ad, soru, gecmis)`): modelin verdiği adın ayırt edici kelimelerinden biri ŞU ANKİ soruda
   geçiyorsa hepsi soruda geçmeli (kullanıcı yeni ad yazıyor; listeden tahmin yok). Hiçbiri geçmiyorsa ("2",
   "ikincisi", "o firma") geçmişe bakılır (listeden seçim).
4. Talimat / araç açıklaması: "firma'ya kullanıcının yazdığı adı ver; il, iş, tür ipuçlarını il/konu/tur'a yaz;
   önceki listeden tahminle ad tamamlama".

## Test
- Yerel (ücretsiz): Tekirdağ senaryosu (3 firma önce, Özkan Asbaş ilk), tam ad + il → süzülmüş profil, uyan tek
  firma → onay, uyan yok → açık mesaj, onay kuralı (yeni ad vs "2"), arayüz etiketi.
- Ücretli: veri_testi'ne Erdem'in sorusu, önceki liste geçmişiyle (~$0,02 toplam test).

## Kararlar
- Erdem: ipucuyla bulma; hatasız ve en iyi kullanıcı deneyimi; firma belliyse il süzgeç.
- Benim: mevcut parametreleri kullanmak; uyan tek firmada da onay; etikette ipucu ili.
