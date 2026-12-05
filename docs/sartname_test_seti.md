# Şartname test seti: elle indirilecek 50 ihale dokümanı (2026-12-04)

Amaç: şartname okuyucusunu (iş deneyimi tespiti, belge listesi, alıntı, ihale kartı) 10 örnekten ~60 örneğe
çıkarıp doğruluğu ölçmek. Toplu/otomatik indirme YOK (EKAP insan doğrulaması); Erdem tarayıcıdan elle indirir.

## Nasıl indirilir

1. https://ekapv2.kik.gov.tr/ekap/search → aşağıdaki satıra uyan bir ihale bul (süzgeçler: tür, usul, il, idare).
2. Doküman indir (teknik şartnamesiz indirme yeterli değilse tam doküman). Gelen dosyayı (PDF / ZIP / DOCX)
   olduğu gibi `belgeler/sartnameler/` klasörüne koy, adını değiştir: `s11_<kisa_konu>.<uzantı>` (s11, s12, ...).
   ZIP'i açma, ben açarım.
3. Aşağıdaki tabloya İKN'yi yaz (sonuçla eşleştirmek için). Mümkünse ihale tarihi GEÇMİŞ ve 2024-06 sonrası
   ihaleler seç (sonucu veritabanımızda var); kapalı ihalede doküman inmiyorsa açık ihale de olur.
4. Bir oturumda hepsini indirmek gerekmez; 10'ar 10'ar yeterli.

## Dağılım (50)

Tür: mal 15, hizmet 20, yapım 12, danışmanlık 3. İdare çeşitliliği: belediye, üniversite, hastane / il sağlık,
bakanlık taşra, KİT / genel müdürlük, il özel idaresi / su idaresi. En az 10 tanesinde iş deneyimi İSTENMEYEN
(mal alımlarında sık) ihale olsun: kodun "istenmiyor" tespiti de test edilmeli.

| # | Tür | Konu | Özellik (varsa) | İKN |
|---|---|---|---|---|
| s11 | Hizmet | Temizlik (personel çalıştırmaya dayalı) | belediye | |
| s12 | Hizmet | Temizlik | hastane | |
| s13 | Hizmet | Yemek (pişirip taşıma) | üniversite | |
| s14 | Hizmet | Özel güvenlik | KİT | |
| s15 | Hizmet | Personel / öğrenci taşıma | il milli eğitim | |
| s16 | Hizmet | Araç kiralama (şoförlü) | | |
| s17 | Hizmet | Bakım-onarım (asansör, klima vb.) | | |
| s18 | Hizmet | Yazılım / bilişim hizmeti | | |
| s19 | Hizmet | Çağrı merkezi ya da veri girişi | | |
| s20 | Hizmet | Haşere ilaçlama / çevre düzenleme | belediye | |
| s21 | Hizmet | Tıbbi cihaz bakım ya da laboratuvar hizmeti | hastane | |
| s22 | Hizmet | Sigorta ya da danışmanlık dışı mesleki hizmet | | |
| s23 | Hizmet | Herhangi biri | pazarlık 21/b ya da 21/f | |
| s24 | Hizmet | Herhangi biri | kısmi teklif verilebilir | |
| s25 | Hizmet | Herhangi biri | e-eksiltme var | |
| s26 | Hizmet | Herhangi biri | iş ortaklığı / konsorsiyum açık | |
| s27 | Hizmet | Herhangi biri | fiyat farkı verilecek | |
| s28 | Hizmet | Herhangi biri | yerli istekliye fiyat avantajı | |
| s29 | Hizmet | Herhangi biri | çok büyük yaklaşık maliyet | |
| s30 | Hizmet | Herhangi biri | çerçeve anlaşma | |
| s31 | Mal | İlaç ya da tıbbi sarf | hastane | |
| s32 | Mal | Akaryakıt | iş deneyimi muhtemelen yok | |
| s33 | Mal | Gıda / et / süt | | |
| s34 | Mal | Kırtasiye / temizlik malzemesi | iş deneyimi muhtemelen yok | |
| s35 | Mal | Bilgisayar / donanım | | |
| s36 | Mal | Araç / iş makinesi | | |
| s37 | Mal | Mobilya | | |
| s38 | Mal | Tıbbi cihaz | | |
| s39 | Mal | Elektrik malzemesi / kablo | | |
| s40 | Mal | Doğalgaz ya da elektrik enerjisi | | |
| s41 | Mal | Asfalt / beton / çimento | belediye | |
| s42 | Mal | Kıyafet / tekstil | | |
| s43 | Mal | Herhangi biri | kısmi teklif, çok kalem | |
| s44 | Mal | Herhangi biri | yerli malı şartı | |
| s45 | Mal | Herhangi biri | DMO dışı, küçük tutar | |
| s46 | Yapım | Bina (okul, hastane, lojman) | | |
| s47 | Yapım | Yol / asfalt / köprü | | |
| s48 | Yapım | Altyapı (içme suyu, kanalizasyon) | | |
| s49 | Yapım | Restorasyon | | |
| s50 | Yapım | Elektrik / mekanik tesisat | | |
| s51 | Yapım | Peyzaj / park | belediye | |
| s52 | Yapım | Herhangi biri | anahtar teslim götürü bedel | |
| s53 | Yapım | Herhangi biri | birim fiyat | |
| s54 | Yapım | Herhangi biri | iş ortaklığı açık | |
| s55 | Yapım | Herhangi biri | büyük (eşik üstü) | |
| s56 | Yapım | Herhangi biri | küçük, pazarlık | |
| s57 | Yapım | Herhangi biri | mühendis/mimar (62/h) şartı | |
| s58 | Danışmanlık | Proje / etüt | | |
| s59 | Danışmanlık | Kontrollük / müşavirlik | | |
| s60 | Danışmanlık | Herhangi biri | | |

## Sonra (ben, $0 ile başlar)

1. `toplu_kontrol.py` (model yok): her belgede kodun iş deneyimi tespiti. Beklenen sonucu ben belgeden elle okurum,
   CLAUDE.md'deki "Beklenen iş deneyimi tespitleri" listesine eklerim.
2. Belge listesi (`rag.liste_ozeti`, model yok) kontrolü.
3. Model gereken testler (ihale kartı, sorular) Luna ile; tahmini maliyet koşmadan önce söylenir.

## s11+ : gerçek EKAP paketleri (2026-12-06)
- Erdem'in indirdiği 71 EKAP paketinden 12'si (`Desktop/ekap şartnameler`), `belgeler/ekap_paketleri/` klasöründe
  (git DIŞI: kişisel veri ve telif). Beklenen değerler `testler/veri/ekap_beklenen.json` (idari / ön yeterlik ham
  metninden ELLE okundu); test `testler/test_ekap_gercek.py` (ücretsiz; klasör yoksa atlanır).
- Çeşit: eski biçim hizmet (2023_1518913 istenmiyor, 2025_990011 %25 + zeyilname), hizmet %25/%15 (1140182, 2207639,
  2371347 zeyilname, 2396948), yapım %70/%75 (1716117, 2299867), mal %20 (1824919), mal istenmiyor (2252202, 2399122),
  danışmanlık ön yeterlik 200.000.000 TRY (1942505).
- Kontrol edilenler: iş deneyimi durumu, dayanak madde, oran/tutar, istenen belgelerin kaynağı (idari / ön yeterlik),
  okunmayan dosya sayısı, "İlgili personel" satırının maskesi, zeyilnameli idari şartnamenin güncel hâli.
