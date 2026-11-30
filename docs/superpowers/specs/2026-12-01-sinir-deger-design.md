# Kural motoru konu 5: Sınır değer / aşırı düşük teklif — tasarım

Tarih: 2026-12-01. Durum: Erdem onayladı (2026-12-01).
Üst tasarım: `2026-12-01-kural-motoru-design.md` (Yaklaşım B: değer tabloda, mantık küçük fonksiyonda, her değer
kanıtla metne bağlı; metin değişince kural kendiliğinden kapanır). Bu belge yalnızca konu 5'e özgü olanı yazar;
CLAUDE.md'deki "Ortak koruma kuralları" aynen geçerlidir.

## 1. Amaç ve neden
Kullanıcı (istekli firma) "sınır değer ne çıkar, teklifim aşırı düşük sayılır mı, açıklama istenir mi?" diye
sorar. Bu sorunun yanlış cevabı doğrudan para kaybettirir (teklif reddi ya da gereksiz düşük fiyat). Erdem'in şartı:
"insanlar bu cevaplarla ihaleye girecek, mantık hatası ~0". Bu yüzden sonucu MODEL değil KOD hesaplar.

Kullanıcı iki anda sorabilir (Erdem: "iki şekilde de sorabilir"):
- **Oturum sonrası** — teklifler açıklanmış: YM + teklif listesi verir → kesin SD + hangi teklifler altında.
- **Teklif öncesi** — rakiplerin teklifi bilinmiyor → kesin SD yok; kod yalnızca KESİN olanı söyler (aşağıda §5.4)
  ve "tahmini rakip tekliflerini yazarsanız hesaplarım" der. Rakip teklifi verilirse aynı hesap "tahmini" etiketiyle.

## 2. Hedefler / hedef olmayanlar / anti-hedefler
Hedefler
- Yapım (Tebliğ 45.1) ve hizmet (79.1.1 personele dayalı, 79.1.2 diğer) sınır değerini tebliğin kendi
  yuvarlama kurallarıyla hesaplamak; tebliğin 45.2 rakamlı örneğini birebir (SD = 52.281,00 TL) tutturmak.
- Sınır değerin altında kalan teklife ne olacağını (açıklama istenir / açıklama istenmeden ret) yönetmelikten söylemek.
- R katsayısını KİK kararından okumak (koda yazmamak); dönemi bitince rakam vermemek.
- Bütün kural yollarındaki korumalar: tutar sadece kullanıcının mesajından, emin değilsen sor, takip, yanlış öncül.

Hedef olmayanlar (bu iş değil)
- Mal alımı: formül yok (Mal Yön. 58: komisyon diğer tekliflere / YM'ye göre takdir eder). Kod hesaplamaz;
  bunu açıkça söyler ("mal alımında Kurum'un belirlediği bir sınır değer formülü yok") + Mal Yön. 58 alıntısı.
- Danışmanlık: aynı biçimde hesaplanmaz (tebliğde formül yok); model yoluna değil, "formül yok" cevabına gider.
  (Builder: danışmanlık için Tebliğ'de ayrı hüküm var mı diye DB'de bir kez ara; varsa bu madde güncellenir.)
- Aşırı düşük teklif AÇIKLAMASININ içeriği (79.2 yöntemleri, 45.1.2 %80 iş kalemleri, analiz, tutanaklar): model yolu.
- Geçmiş verilerden "rakipler kaça girer" tahmini (yol haritası 4. madde, teklif yardımcısı) — ayrı iş.
- Kesin teminat ile otomatik bağlantı (SD altıysa YM'nin %9'u): bu sürümde YOK. Teminat yolu bugünkü gibi
  kullanıcıya sınır değeri sorar. (İleride: aynı mesajda teklif listesi varsa teminat yolu hesaplanan SD'yi kullanır.)
- Geçmiş dönem R katsayıları (2025 ve öncesi kararlar yüklü değil).
- Streamlit'e teklif girme formu.

Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Emin dille yanlış SD ya da yanlış "altındasınız/üstündesiniz".
- Teklifleri yanlış okuyup (bir tutarı YM sanmak, kullanıcının kendi teklifini iki kez saymak) hesap yapmak.
- Eski / doğrulanmamış R ile sessizce hesaplamak.
- Kullanıcının sormadığı varsayımı (geçerli teklif, N, R grubu) söylemeden kullanmak.

## 3. Mevzuat dayanağı (DB ve asıl belgeden doğrulandı, 2026-12-01)
Kamu İhale Genel Tebliği, güncel sürüm (kik_id 1571, yürürlük 15.11.2026):

**Yapım — 45.1.1** (formüller asıl .docx'te Word denklemi; DB metninde BOŞ, bkz. §6.1)
1. Geçerli teklifler: ilk oturumda teklif mektubu ve geçici teminatı usulüne uygun olanlar (45.1.1.5).
2. YM'nin %120'sinin üzerindeki ve %40'ının altındaki teklifler hesaba alınmaz.
3. Tort1 = ΣTn / n ; σ = √( Σ(Tn − Tort1)² / (n − 1) )  (örneklem sapması, bölen n−1).
4. Tort1 − σ ≤ Ti ≤ Tort1 + σ olanların ortalaması = Tort2.
5. C = Tort2 / YM.
6. C < 0,60 → K = C ; 0,60 ≤ C ≤ 1,00 → K = (3,2C − C² − 0,6) / (C + 1) ; C > 1,00 → K = (C² − 0,8C + 1,4) / (C + 1).
7. SD = (K × Tort2) / (C × N).
8. 45.1.1.4: %40–%120 aralığında tek geçerli teklif → Tort2 = o teklif. Aralıkta hiç teklif yok → SD = YM × %40.
   Hesaplanan SD < YM × %40 → SD = YM × %40.
9. N (45.1.1.1): Yapım İşlerinde Benzer İş Grupları Tebliği B (Üstyapı/Bina), C (Sıhhi/Mekanik Tesisat),
   D (Elektrik), E (Elektronik ve İletişim) grubu işler ve bunlarla ilgili tamamlama, onarım, sondaj, yıkma,
   güçlendirme, montaj → 1,00; diğer yapım işleri → 1,20. Farklı kısımlar → YM'de ağırlığı en fazla olanın N'si.
   45.1.1.2: bakanlıklar / ÇŞB 1,00–1,20 (ön projede 0,90–1,10) arası farklı N belirleyip RG'de ilan edebilir.
   45.1.1.3: uygulanacak N ilan/davet ve idari şartnamenin "Diğer hususlar" bölümünde yazar.
10. Yuvarlama (45.2 örneğinden): Tort1, σ, Tort2 → 2 ondalık; C, K → 3 ondalık; SD → 2 ondalık (kuruş).
    Örnek: YM 100.000; 12 geçerli teklif; N 1,20 → Tort1 66.270,00; σ 20.317,05; Tort2 63.237,50; C 0,632;
    K 0,627; SD 52.281,00 TL; altında kalan 4 teklif (38.700 / 44.000 / 48.000 / 49.500).

**Hizmet — 79.1**
- 79.1.1 Personel çalıştırılmasına dayalı: SD = kâr hariç yaklaşık maliyet.
- 79.1.2 Personele dayalı olmayan: SD = ((YM + T1 + … + Tn) / (n + 1)) × R
  (formül asıl .docx'te RESİM, image5.wmf; DB'de yok). Tn: ilk oturumda teklif mektubu ve geçici teminatı usulüne
  uygun ve teklifi YM'nin %60'ından düşük ve YM'den yüksek OLMAYAN teklifler. Yani YM × 0,60 ≤ T ≤ YM sayılır.
  Dikkat: bazı ikincil siteler formülü YM'siz "(ΣT/n) × R" yazıyor — YANLIŞ; tebliğdeki kullanılır.
  Tebliğde hizmet için yuvarlama yazmıyor → tam hassasiyetle hesapla, SD'yi kuruşa yuvarla (yarım kuruş yukarı)
  ve bunu varsayım olarak yaz. Teklif SD'ye 1 kuruştan yakınsa "sınırda" de, altında/üstünde deme.
- 79.1.3: R her yıl 1 Şubat'tan geçerli olmak üzere Kurum'ca ilan edilir; konuya göre farklı R olabilir.

**R katsayıları 2026** — KİK Kurul Kararı 21.01.2026, 2026/DK.D-25 (resmi .doc, Erdem EKAP'tan indirdi;
`belgeler/mevzuat/r_katsayisi/2026/karar.doc` + Word ile çevrilmiş `karar.docx`, git dışı). İlanı veya duyurusu
1/2/2026 ve sonrasında yapılan personele dayalı olmayan hizmet ihalelerinde:
Araç Kiralama 0,77 · Bilgisayar Sistemlerine Yönelik 0,87 · Malzemeli Yemek 0,77 · Mühendislik 0,72 ·
Sigorta 0,74 · Personel/Öğrenci Taşıma 0,78 · Diğer Hizmetler 0,78. Birden çok konu → YM'de ağırlıklı olanın R'si.
(Dört ikincil site aynı değerleri veriyor; resmi metinle birebir.)

**Sınır değerin altındaki teklife ne olur** — Hizmet Yön. 59 / Yapım Yön. 60:
(2) ilan ve dokümanda belirtilen seçenek: a) açıklama istenir, yeterli değilse ret; b) açıklama istenmeden ret.
(3) YM ≥ eşik değerin YARISI → (a) zorunlu. (4) YM < eşik yarısı → (a) ya da (b), ilanda hangisi yazıyorsa.
(5) Kurum'un "açıklama istenmeksizin reddedilecek" alımlar listesindeki işler → (b) zorunlu.
Eşik değer `esik.degerler` ile (yapım 8/c tek; hizmet 8/a genel-katma bütçe ya da 8/b diğer — idare türü
bilinmiyorsa iki eşiğin yarısı da gösterilir + soru; bkz. esik.idare_turu).
Kanun 38: genel çerçeve (alıntı için).

## 4. Yaklaşım seçimi
Değerlendirilenler:
- **A — Mevcut kural motoruna yeni yol (SEÇİLDİ, Erdem 2026-12-01).** `sinir_cevabi`, teminat/süre/eşik yolları
  gibi `mevzuat_cevapla` adım 4'e eklenir. Korumalar hazır gelir; tek risk sohbetten çok tutarlı liste okumak →
  okunamazsa sorar.
- B — A + bülten verisinden "benzer ihalelerde kazanan oran" tahmini. Ertelendi: teklif yardımcısı işi; veride
  sadece kazanan teklif var, SD tahmini için zayıf.
- C — Streamlit'e teklif girme tablosu. Reddedildi: arayüz API/web'e taşınacak, Streamlit'e yatırım yok.

## 5. Davranış

### 5.1 Ne zaman bu yol çalışır (`sinir_sorusu(metinler, bugun)`)
NİYET (sade metinde): "sinir deger", "asiri dusuk", "sd ne", "sınırın altında/üstünde mi", "açıklama istenir mi"
+ teklif/YM bağlamı. Aynı mesajda teminat da soruluyorsa ("sınır değerin altındayız kesin teminat ne") → teminat
yolu çalışır; sınır değer yolu ancak teklif listesi ya da SD hesabı isteği varsa ayrıca çalışır (`_birlestir`).
KAPSAM_DISI → model yolu: açıklama nasıl yapılır / hangi belgeler / tutanak / analiz / %80 iş kalemi / 3 iş günü
süresi (süre yolu zaten var) / "sınır değer tespit katsayısı nedir" gibi tanım (model yolu da yeterli ama R
tablosu için kural yolu cevap verebilir — builder'a bırakıldı) / geçmiş yıl.
Takip: diğer yollardaki gibi (en çok 12 kelime, 3 tur; "teklifler 4,1 4,3 4,5 milyon" gibi kısa cevap önceki sınır
değer sorusuna bağlanır; ama teklif listesi 12 kelimeyi aşabilir → liste-ağırlıklı mesaj için kelime sınırı yerine
"mesajın çoğu tutar" ölçütü; builder belirler, testle).

### 5.2 Girdiler (sadece kullanıcının kendi mesajlarından)
- İş türü: yapım / hizmet (mal, danışmanlık → §2). Yoksa SOR.
- Hizmette: personele dayalı mı? ("personel çalıştırılmasına dayalı", temizlik/güvenlik/yemek personeli ipuçları
  → SOR, varsayma: temizlik ihalesi personele dayalı OLMAYABİLİR). Personele dayalıysa kâr hariç YM gerekir;
  kullanıcı sadece "YM" verdiyse kâr dahil mi bilinmez → SOR (yaklaşık maliyet genelde kâr dahil verilir).
- Hizmette R grubu: 7 grup anahtar kelimeyle (araç kiralama; bilgisayar/yazılım/bilişim sistemleri; malzemeli yemek;
  mühendislik; sigorta; personel/öğrenci taşıma, servis; diğer). Belirsizse — özellikle "yemek" (malzemeli mi?),
  "temizlik" (diğer), birden çok konu — sorulur ya da "Diğer Hizmetler varsayıldı" DEĞİL: R grubu sonucu
  değiştiriyorsa SOR. (İki R aynıysa — Diğer 0,78 = Taşıma 0,78 — soru gerekmez, varsayım yazılır.)
- Yapımda N: kullanıcı "N 1,00 / sınır değer katsayısı 1,2" yazdıysa o. Yoksa iş türünden (bina, okul, hastane
  binası, tesisat, elektrik… → 1,00; yol, köprü, baraj, altyapı, kanal, içme suyu hattı… → 1,20) çıkarılırsa
  VARSAYIM olarak yazılır + "N ilanda/idari şartnamede yazar, kontrol edin". Belirsizse iki N ile iki sonuç + soru.
- YM: etiketli tutar (kurallar._etiket_ata ym etiketleri). Yoksa SOR. (Teklif öncesi modda zorunlu.)
- Teklif listesi: etiketsiz tutarlar dizisi ya da "teklifler: …". "Benim teklifim / bizim teklif" etiketli tutar
  kullanıcının teklifi; listede de geçiyorsa iki kez sayılmaz (aynı tutar bir kez). Kullanıcının teklifi listede
  yoksa listeye EKLENİR mi? → SOR değil, kural: "teklifler" listesi verildiyse kullanıcının teklifi listede yoksa
  eklenir ve varsayım olarak yazılır (builder: testle doğrula, şüpheliyse sor).
- İlan tarihi: R yılı için. Yoksa: bugün R dönemindeyse varsayım "ilan 1.2.2026 ve sonrası varsayıldı"; ilan
  tarihi 1.2.2026'dan önceyse → rakam yok (o yılın R'si yüklü değil).
- Geçerlilik: kullanıcı aksini söylemedikçe verilen tekliflerin hepsi geçerli (usulüne uygun) varsayılır ve YAZILIR.
  "X geçersiz / elendi / teminatı eksik" denirse o teklif çıkarılır; hangisi olduğu çözülemezse SOR.

### 5.3 Oturum sonrası hesap (teklifler belli)
Çıktı (kod yazar):
1. Sonuç satırı: "Sınır değer: 52.281,00 TL." + kullanıcının teklifi varsa "Teklifiniz (X TL) sınır değerin
   ALTINDA / ÜSTÜNDE / sınıra eşit (altında sayılmaz)".
2. Hesap adımları kısaca (hangi teklifler aralık dışı kaldı, Tort1, σ, Tort2, C, K, N / R) — tebliğ örneği gibi.
3. Sınır değerin altında kalan teklifler listesi.
4. Altında kalırsa ne olur: YM ≥ eşik/2 → açıklama istenmesi zorunlu (59/60 (3)); YM < eşik/2 → ilanda hangi
   seçenek yazıyorsa (açıklama istenir ya da açıklama istenmeden ret) + Kurum listesindeki işlerde (b) zorunlu.
5. Varsayımlar (geçerlilik, N/R grubu, ilan tarihi, hizmette yuvarlama), soru (varsa), SON_NOT.
6. Kaynaklar: kanıt satırlarının BİREBİR alıntısı (45.1.1 adımları, 45.1.1.1 N cümlesi, 45.1.1.4 %40 cümlesi,
   79.1.2 tanımları, R kararındaki tablo satırı, Yön. 59/60 (2)(3)(4)).

### 5.4 Teklif öncesi (teklif listesi yok)
Kesin olan söylenir, uydurma aralık yok:
- Hizmet, personele dayalı: SD = kâr hariç YM (verildiyse rakam). Teklif < kâr hariç YM → aşırı düşük.
- Hizmet, diğer: formülden kesin sınırlar: sayılan teklifler YM×0,60 ile YM arasında olduğundan
  SD > YM × 0,60 × R ve SD ≤ YM × R. Rakamla: "Diğer Hizmetler (R 0,78), YM 1.000.000 → SD 468.000 TL'den büyük,
  780.000 TL'yi geçemez." Bu sınırlar matematiksel olarak kesin; tebliğ değil kod çıkarımı olduğu yazılır.
- Yapım: SD ≥ YM × %40 (45.1.1.4, kesin). Üst sınır: Tort2 ≤ YM × 1,20 → C ≤ 1,20 → K ≤ (1,44 − 0,96 + 1,4)/2,2
  = 0,854… → SD ≤ YM × K/N. (Builder: üst sınırı yuvarlama dahil sayısal olarak doğrula; şüpheliyse sadece alt
  sınırı ver.)
- Sonra: "Rakiplerin tahmini tekliflerini yazarsanız hesaplarım" — verilirse §5.3 hesabı "TAHMİNİ (gerçek teklifler
  açıklanınca değişir)" başlığıyla.

### 5.5 Emin değilsen hesaplama, sor (konu 5'e özgü ekler)
- İş türü yok; hizmette personele dayalı olup olmadığı belirsiz; R grubu sonucu değiştiriyor; N iki türlü olabilir
  ve iki sonuç farklı tarafa düşüyor; YM yok; tutarlardan hangisinin YM olduğu çözülemiyor; aynı tutar iki kez
  (iki ayrı istekli mi, tekrar mı?) — "aynı teklifi veren iki firma mı?" sorulur; liste 1 teklifse (yapımda tek
  teklif kuralı var, hizmette n=1 de hesaplanır) sorun yok.
- Olumsuzluk/belirsizlik ("geçerli mi bilmiyoruz", "elenmiş olabilir") → hesap yapılır ama o teklifle ve onsuz iki
  sonuç; sonuç değişiyorsa soru.
- Yanlış öncül düzeltilir: "sınır değer yaklaşık maliyetin %80'i değil mi" / "hizmette de standart sapmayla mı" /
  "R 0,80 değil mi" (2025 değeri) → "Dikkat: …".
- Mal alımı / danışmanlık → "formül yok" + Mal Yön. 58 alıntısı (hesap yok).

## 6. Mimari

### 6.1 Formüllerin metne bağlanması (kanıt sorunu)
Sorun: DB metninde formüllerin kendisi yok (Word denklemi + WMF resmi, `mevzuat_indir._metin` python-docx ile
bunları atlıyor). Kanıt sadece çevre cümleye bağlanırsa formül değişince kural KAPANMAZ (Erdem'in "eski kural
sessizce cevap vermez" şartına aykırı). Çözüm:
1. `mevzuat_indir._metin`: Word denklemlerini (OMML, `m:oMath`) doğrusal metne çevirir (ör.
   "K=(3,2C−C²−0,6)/(C+1)", "SD=K×Tort2/(C×N)"); paragraf içindeki resim/denklem nesnesi yerine
   "[formül görseli sha256:<ilk 12 hane>]" yazar. Böylece formül değişirse metin değişir, kanıt tutmaz, kural kapanır.
2. Metin yenileme: `python mevzuat_indir.py --metin-yenile` → `python mevzuat_yukle.py --sadece-metin` (maliyeti
   ölç; sadece metni değişen parçalar yeniden vektörlenir, beklenen < $0,01) → `python mevzuat_yukle.py`.
   Diğer belgelerin parçaları da değişebilir (başka belgelerde de denklem/resim var) → değişen parça sayısı ölçülür,
   maliyet Erdem'e söylenir. Sonra mevcut bütün ücretsiz testler (kural_testi_yerel, mevzuat_testi_yerel) yeşil olmalı
   (madde metinleri değiştiği için başka kuralların kanıtı bozulabilir — bozulursa kanıt güncellenir).
3. Kanıt ifadeleri: yapım satırları denklemin doğrusal metnini içerir; hizmet 79.1.2 satırı resim parmak izini +
   tanım cümlelerini ("yüzde 60’ından düşük ve yaklaşık maliyetten yüksek olanlar dışındaki") içerir.

### 6.2 R kararının yüklenmesi
- R kararı mevzuat DB'sine ayrı belge olarak yüklenir (tür: kurul kararı; sürüm zinciri başlığı örn.
  "Sınır Değer Tespit Katsayısı Kararı"; yürürlük_bas 01.02.2026). Gerekçe: kanıt ve birebir alıntı mekanizması
  aynı kalır; model yolu da "R katsayısı kaç" sorusunda bulur. Parçalama mevzuat_hazirla ile (tablo satırları
  "Araç Kiralama Hizmetleri | 0,77" biçiminde, esik.py'deki Ek tablo okuma gibi).
- `sinir.py` (yeni, esik.py benzeri): `r_degerleri(db, bugun, yenile=False)` → {grup: R, "_bas", "_son", "_karar"}.
  Okuma 7 satır + "1/2/2026 ve sonrasında" cümlesi + karar no; satır sayısı/sıra/değer aralığı (0,5 < R < 1)
  tutmazsa okuma reddedilir. Dönem: _bas = 01.02.YYYY, _son = 31.01.(YYYY+1). İlan tarihi dönem dışıysa rakam yok
  ("o dönemin R katsayısı yüklü değil" / "1 Şubat'ta yeni R ilan edilecek, henüz yüklü değil").
- Yeni yıl: Erdem EKAP'tan kararı indirir (EKAP otomatik taranmaz — CLAUDE.md kararı), dosya
  `belgeler/mevzuat/r_katsayisi/<yıl>/` altına konur, yükleme betiği çalışır, kod değişmeden yeni R okunur.
  (Günlük güncelleme hattı geldiğinde: 1 Şubat'tan sonra yeni karar yüklenmemişse Erdem'e haber.)
- Yükleme yolu: mevzuat_indir/mevzuat_yukle'ye "yerel belge ekle" seçeneği ya da küçük ayrı betik — builder seçer,
  ama sonuç aynı tablolara yazılmalı ve `mevzuat_yukle` tekrar çalıştırılabilir kalmalı.

### 6.3 Kod parçaları
- `kurallar.py` KURALLAR: `sd_*` satırları (her biri zincir/madde/fıkra/kanıt/açıklama):
  sd_yapim_aralik (%40/%120), sd_yapim_ort (Tort1/σ/Tort2 denklemleri), sd_yapim_k (K denklemleri),
  sd_yapim_formul (SD denklemi), sd_yapim_n (N 1,00/1,20 cümlesi), sd_yapim_tek (45.1.1.4 tek teklif / %40),
  sd_hizmet_personel (79.1.1), sd_hizmet_formul (79.1.2 tanımlar + resim izi), sd_r (karar tablosu),
  sd_sonuc_a_b (Yön. 59(2)/60(2)), sd_sonuc_esik_yari (59(3)(4)/60(3)(4)), sd_mal_yok (Mal Yön. 58 — "formül yok"
  cevabının dayanağı). `docs/kurallar.md` yeniden üretilir.
- `sinir.py`: saf hesap fonksiyonları (yapim_sd, hizmet_sd, sinirlar_teklifsiz), R okuma, girdi tespiti
  (sinir_turu, r_grubu, n_bul, personel_mi, teklif listesi ayırma). Model çağırmaz, DB'ye sadece R/kanıt için gider.
  Hesapta `Decimal` (float yuvarlama hatası 52.281,00'i bozabilir).
- `mevzuat.py`: `sinir_sorusu`, `sinir_cevabi(is_turu, metinler, bugun, db)` → diğer yollarla aynı sözleşme
  ({bulundu, cevap, sonuc, kaynaklar, soru_sor, kural} ya da {kural_notu} ya da None); `mevzuat_cevapla` adım 4'te
  `adaylar` listesine eklenir; adım 2'deki TUR_SORUSU atlama listesine eklenir (iş türünü kendi sorar).
  `kural_konusu_mu` sınır değer sorusunu da tanır (`belge_gerekli_mi`: "bu ihalede teklifler şunlar…" belge istemez).
- Testler: `kural_testi_yerel.py` yeni bölüm `sinir` (ücretsiz): tebliğ 45.2 örneği birebir; hizmet elle hesaplanmış
  örnekler; %40 tabanı; tek teklif; aralıkta teklif yok; personele dayalı; teklif öncesi sınırlar; R dönem dışı;
  kanıt bozulunca kapanma (sahte metinle); takip; yanlış öncül; mal/danışmanlık. `mevzuat_testi.py`'ye ~10 uçtan uca
  soru (ücretli, Luna, ~$0,01; `--son 10`).

## 7. Kısıtlar
- Maliyet: geliştirme ücretsiz testlerle. Ücretli olanlar: metin yenilemede değişen parçaların vektörü (ölçülüp
  söylenecek), mevzuat_testi son ~10 soru (~$0,01). Push öncesi Terra ui_testi yalnızca şartname yolu değişirse.
- Alt ajanla test ZORUNLU (CLAUDE.md "Alt ajanla test"): zorlayıcı test ajanı (45+ soru, beklenen SD'yi kendisi
  tebliğden hesaplar) + kod inceleme ajanı; bulgular önce başarısız teste, sonra düzeltme.
- `.env`, `*.db`, `belgeler/` commit edilmez.
- Uydurma yok: R, N, eşik yalnızca yüklü metinden.

## 8. Builder kontrolünden sonra verilen kararlar (Claude'un kararı; Erdem onayına sunuldu)
1. Formül sürümü: 45.1.1 ve alt maddelerinin son değişikliği 2010/2011/2013/2017, 79.1'in 2017 (79.1.3'te 2024 ibare
   değişikliği, formüle dokunmuyor). 15.11.2026 güncellemesi formüllere dokunmamış → 2017 sonrası ilanlar için güncel
   metin doğru. R zaten 1.2.2026 öncesi ilanda rakam vermiyor; yapımda ilan tarihi 25.01.2017 öncesiyse rakam yok
   (pratikte yok denecek kadar az). Kanıt yine güncel metne bağlı; ileride formül değişirse kural kapanır.
2. Yuvarlama: yapımda iki hesap yapılır — (a) tebliğ örneğindeki ara yuvarlamalarla (yarım yukarı, ROUND_HALF_UP),
   (b) tam hassasiyetle. Cevaptaki SD (a)'dır. Kullanıcının teklifi iki hesapta farklı tarafa düşüyorsa ya da SD'ye
   1 kuruştan yakınsa "sınırda — kesin sonuç için ihale komisyonunun hesabına bakın" denir, altında/üstünde denmez.
   Hizmette aynı bant (§3).
3. `_metin` değişikliği SADECE açık listedeki belgelere uygulanır (başlangıçta: Kamu İhale Genel Tebliği). Diğer
   belgelerin metni değişmez, başka kuralların kanıtı bozulmaz. Yeniden vektörleme öncesi `--sadece-metin` ile değişen
   parça sayısı + tahmini maliyet ölçülür ve Erdem'e söylenir (DURMA NOKTASI; onaysız ücretli adım yok).
4. "Açıklama istenilmeksizin reddedilecek alımlar listesi" DB'de YOK; yalnızca Yön. 59(5)/60(5) fıkrası var. Cevap
   fıkrayı birebir alıntılar ve "işinizin bu listede olup olmadığını ilan/dokümandan ya da Kurum listesinden kontrol
   edin" der; belirli bir işin listede olduğunu ya da olmadığını SÖYLEMEZ. Listenin yüklenmesi ayrı iş.
5. Kullanıcının teklifi listede yoksa eklenmesi ve teklif öncesi alt/üst sınırlar bu belgenin onayıyla onaylanmış
   sayılır; plan bunları ayrıca işaretler, testle doğrular.

## 9. Builder'a bırakılanlar
- Teklif listesi ayrıştırmanın ayrıntısı (satır satır liste, "1) 4.100.000", "4,1 / 4,3 / 4,5 milyon", "850 bin"
  — `tutarlari_bul` bunları okuyor mu, gerekirse genişlet) ve listedeki tutar sayısının üst sınırı.
- R grubu anahtar kelime listesi ve N için iş türü kelime listesi (belirsizde SOR kuralı korunarak).
- Takipte liste mesajının nasıl tanınacağı (§5.1).
- R kararını DB'ye yükleme betiğinin biçimi (§6.2).
- Cevap metninin tam dili (diğer kural cevaplarının üslubunda).
