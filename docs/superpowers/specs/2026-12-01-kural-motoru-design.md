# Kural motoru (ilk konu: iş deneyim belgesinin zaman şartı) — tasarım

Tarih: 2026-12-01. Durum: Erdem'in onayını bekliyor.

## Neden
Mevzuat soru-cevabında alıntılar doğru olsa da model çok adımlı hukuki çıkarımda hata yapabiliyor. Erdem'in
denemesi: "İş deneyim belgem 2010 tarihli, mal ihalesinde geçerli mi?" sorusunda model, Mal Alımı Yönetmeliği
Geçici Madde 2/14'ü (eski düzenlenmiş belgeler kullanılabilir) 37/1'deki "son beş yıl" şartının istisnası sandı.
Kullanıcılar bu cevaplarla ihaleye girecek; Erdem'in hedefi mantık hatasının sıfıra yakın olması. Bir dil modeliyle
bu garanti edilemez. Bu yüzden en sık ve en riskli soru türlerinde SONUCU KOD verir.

## Hedefler
- Kritik soru türlerinde sonuç cümlesini kod hesaplar ve yazar; model sonucu değiştiremez.
- Her kural, dayandığı maddenin GÜNCEL metnine bağlıdır. Metin değişirse kural kendiliğinden devre dışı kalır,
  o konudaki sorular bugünkü alıntılı "yorum" cevabına düşer, kullanıcı uyarılır. Eski kural asla sessizce
  cevap vermez (Erdem şartı: sistem her gün güncel kalmalı; günlük güncelleme hattı ayrı bir iş, bu tasarım ona
  hazırdır).
- Kurallar tek sayfada okunabilir olmalı: satış öncesi bir ihale uzmanı onaylayabilsin.
- İlk konu: iş deneyim belgesinin ZAMAN ŞARTI, dört iş türü için. Sonraki konular (teminatlar, süreler, eşik ve
  limitler, sınır değer) aynı çatıya ayrı küçük işler olarak eklenir.

## Hedef dışı (bu işte yok)
- Günlük otomatik güncelleme hattı (sunucu ile birlikte, ayrı iş).
- Şartname denetimi (2. yön, ayrı iş).
- İş deneyiminin diğer yanları: tutar güncellemesi (ÜFE katsayısı), benzer iş tanımı, iş ortaklığı/pilot ortak
  oranları, teknolojik ürün deneyim belgesi, alt yüklenici belgeleri, ortaklık tespit belgesi. Bu sorular kural
  motoruna girmez, bugünkü alıntılı cevaba gider.

## Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Kodun emin olmadığı bir durumda kesin hüküm vermesi. Belirsiz durumda kural "belirsiz" der ve eksik bilgiyi sorar.
- Değeri madde metninde bulunamayan bir kuralın cevap vermesi.
- Model çağrısı sayısının artması (maliyet). Kural yolu cevap için model çağırmaz.

## Mevzuattan doğrulanan kurallar (veritabanındaki güncel metinden okundu, 2026-12-01)
| İş türü | Madde | Kural (metindeki ifade) | Hangi kabul |
|---|---|---|---|
| Mal | Mal Alımı Yön. 37/1-a, 37/2, 47/1 | "İlk ilan veya davet tarihinden geriye doğru son beş yıl içinde kesin kabul işlemleri tamamlanan"; ilk ilan ile ihale tarihi arasında kesin kabul de sayılır | kesin kabul |
| Hizmet | Hizmet Alımı Yön. 39/1-a, 39/2 | "son beş yıl içinde kabul işlemleri tamamlanan"; ilk ilan ile ihale tarihi arası da sayılır | kabul |
| Yapım | Yapım İşleri Yön. 39/2-a, 39/3 | "son onbeş yıl içinde geçici kabulü yapılan"; ilk ilan ile ihale tarihi arası da sayılır | geçici kabul |
| Danışmanlık | Danışmanlık Yön. 38/1-a, 38/1-b, 38/2 | genel: "son beş yıl"; yapımla ilgili danışmanlık: "son onbeş yıl" | kabul |
| Mal, hizmet | 37/1-b, 39/1-b | devredilen işte ilk sözleşme bedelinin en az % 80'i | — |
| Mal | Geçici 2 ve 14 | eski tarihte DÜZENLENMİŞ belge diğer şartları sağlarsa kullanılabilir; süre şartını kaldırmaz | — |

Önemli çıkarım (Erdem'in denemesindeki hatanın kaynağı): bir iş deneyim belgesi, işin kabulünden SONRA
düzenlenir. Bu yüzden belge tarihi biliniyorsa kabul tarihi en geç belge tarihidir.

## Yaklaşımlar
- **A) Kurallar doğrudan Python kodunda.** En basit yol. Mevzuat değişince kodu değiştirmek gerekir; uzman okuyamaz.
- **B) Değerler tabloda, mantık kodda (SEÇİLDİ, Erdem 2026-12-01).** Her tablo satırı değeri ve dayandığı maddeyi
  taşır; otomatik test değerin maddede geçtiğini doğrular. Uzman tabloyu okuyup onaylayabilir; yeni yıl tebliği
  için sadece bir satır eklenir.
- **C) Kod yok, model + ayrıntılı kontrol listesi.** Bugünkü hatayı üreten yol; elendi.

## Tasarım

### 1. Kural tablosu (`kurallar.py`)
Her satır: `id`, `konu`, `is_turu`, `deger` (ör. 5), `birim` (yıl / yüzde / TL), `kabul_turu` (kesin kabul / kabul /
geçici kabul), `zincir` (mevzuat_belge.baslik, sürüm zinciri), `madde`, `fikra`, `kanit` (madde metninde birebir
geçmesi gereken ifade, ör. "son beş yıl içinde kesin kabul işlemleri tamamlanan"), `aciklama` (kullanıcıya
gösterilecek tek cümle). Satırlar düz Python verisi (yeni bağımlılık yok). Kod, tablodan uzmanın okuyacağı bir
Markdown sayfası üretir (`docs/kurallar.md`).

### 2. Kendini doğrulama ve otomatik devre dışı
`kural_durumu(kural, db)`: kuralın zincirindeki GÜNCEL belgenin ilgili madde/fıkra parçasını bulur ve `kanit`
ifadesinin metinde (rag._duz ile normalize) geçtiğini kontrol eder. Geçmiyorsa ya da parça yoksa kural
"devre dışı" olur. Kontrol süreç başına bir kez yapılır ve önbelleğe alınır (her soruda veritabanı sorgusu yok);
mevzuat yeniden yüklenince önbellek boşaltılır. Devre dışı kural:
- cevap vermez; soru bugünkü alıntılı mevzuat cevabına gider;
- cevabın sonuna "Bu konudaki kural güncellenen mevzuata göre yeniden kontrol ediliyor; cevabı maddenin aslından
  doğrulayın." notu eklenir;
- terminale ve (ileride) yönetim paneline kayıt düşer.

### 3. İş deneyimi zaman hesabı (`is_deneyimi_zaman(...)`)
Girdi: iş türü, (yapımla ilgili danışmanlık mı), belge tarihi ve/veya kabul tarihi, ilk ilan tarihi, ihale tarihi,
devredilen iş mi. Çıktı üç değerli: **geçerli / geçersiz / belirsiz**, gerekçe cümlesi, eksikse sorulacak tek soru,
dayanak kurallar.
- Pencere: [ilk ilan − N yıl, ihale tarihi] (N: tablodan; ilan ile ihale arası kabul de sayılır).
- Sadece belge tarihi biliniyorsa: kabul en geç belge tarihidir. Belge tarihi pencerenin başından önceyse
  **geçersiz** (kesin). Pencerenin içindeyse kabul daha önce olabilir → **belirsiz**, kabul tarihi sorulur.
- Sınır payı: kabul tarihi pencere başına 7 günden yakınsa **belirsiz** ("sınırda; günü günü sayım ve tebliğ
  yorumu için aslından doğrulayın"). Benim kararım: gün hesabındaki yorum farkı kullanıcıyı yanıltmasın.
- İlk ilan tarihi verilmemişse: hesap hem "bugün" hem "bir yıl önce" ilan tarihleri için yapılır; iki sonuç
  aynıysa o sonuç verilir ve varsayım açıkça yazılır; farklıysa ilan tarihi sorulur. Benim kararım.
- Teknolojik ürün deneyim belgesi, alt yüklenici, iş ortaklığı söz konusuysa kural cevap vermez (hedef dışı).
- Geçici madde notu: kullanıcı belgenin eski tarihli olduğunu vurgularsa sonuçla birlikte "eski tarihte düzenlenmiş
  olması tek başına geçersiz kılmaz, ama süre şartını da kaldırmaz (Geçici Madde 2/14)" cümlesi eklenir.

### 4. Bilgilerin sorudan alınması
Yönlendiren model `mevzuat_sor` aracına ek parametreler verir: `belge_tarihi`, `kabul_tarihi`, `ilan_tarihi`,
`ihale_tarihi`, `devredilen`. Var olan kural uygulanır: tarih ya da yıl kullanıcının metninde geçmiyorsa atılır
(model tarih uyduramaz). Sadece yıl verilmişse ("2010 tarihli") belge tarihi o yılın 31 Aralık'ı alınır (en
lehte varsayım: kabul en geç o yıl sonu); bu varsayım cevapta yazılır. İş türü yoksa bugünkü kural geçerli:
model çağrılmadan iş türü sorulur.

### 5. Cevabın oluşması
Soru iş deneyimi zaman konusuna giriyorsa ve kural etkinse cevabı TAMAMEN kod yazar; cevap için model çağrılmaz
(maliyet ve çelişki sıfır). Biçim: sonuç cümlesi (kalın), 1-2 cümle gerekçe, varsayımlar, ardından dayanak
maddelerin veritabanından birebir alıntısı ve bugünkü son not. "Belirsiz" ise gerekçe + tek soru.
Konuya girmiyorsa ya da kural devre dışıysa bugünkü `mevzuat_cevapla` yolu aynen çalışır.

### 6. Testler
- Ücretsiz (`kural_testi_yerel.py`): her tablo satırının kanıtı güncel metinde geçer; Erdem'in örneği (mal, 2010
  → geçersiz, 37/1 alıntılı); dört iş türü için pencere içi/dışı; sınır payı; ilan tarihi yokken iki sonuç
  aynı/farklı; sadece yıl verilmesi; belge tarihi pencere içinde → belirsiz + kabul tarihi sorusu; danışmanlıkta
  yapımla ilgili 15 yıl; kanıt ifadesi değiştirilmiş sahte metinle kuralın devre dışı kalıp yorum cevabına düşmesi
  ve uyarı notu; tarih uydurma koruması.
- Ücretli (mevcut `mevzuat_testi.py`'ye ~5 soru, Luna, ~$0,01): yönlendirmenin parametreleri doğru çıkardığını
  uçtan uca doğrular. Koşmadan önce Erdem'e söylenir.

## Kısıtlar
- Sonuç cümlesi ve tarih hesabı her zaman kod; model sadece parametre ayıklar.
- Kural değerleri sadece güncel mevzuat metninden; sunum, makale, tez rakamı kullanılmaz.
- Kodda her satıra kısa Türkçe yorum; test önce başarısız görülür.

## Builder'a bırakılanlar
Fonksiyon ve modül adları, önbelleğin tutulma şekli, uzman sayfasının biçimi, regex ile konu tespitinin ayrıntısı.
