# Firma / rakip profili — tasarım (2026-11-30)

## Amaç ve neden
Kullanıcı (ihaleye girecek firma) rakibini tanımak istiyor: rakip nerede, hangi işte, ne kadar indirimle, ne sıklıkla
kazanıyor. EKAP'ta yok; bizde bülten sonuç verisiyle var. Satışta farkımızın parçası.

Kullanıcı rakibe iki yoldan gelir (Erdem: "ikisi de"):
1. Adını bilir ve yazar, ama eksik ya da yanlış yazabilir, tam adı hatırlamayabilir.
2. Adını bilmez: "Ankara Büyükşehir temizlik ihalelerini kim alıyor?" (mevcut firma sıralaması), listeden seçer.

## Hedefler
- Tek firma için kodun hesapladığı profil (aşağıda).
- Eksik/hatalı yazımda bile doğru firmayı bulmak; birden çok aday varsa tıklanabilir seçim.
- Sıralama tablosundan tek tıkla profile geçiş.
- Sohbette tabloya dönük atıf ("2. kim", "o firma", "ilkinin profili") anlaşılsın.

## Hedef dışı
- Kaybedilen teklifler: bültende sadece kazanan var, veri yok.
- Kalıcı sohbetler / kullanıcı hesapları: ayrı proje, bundan sonra (Erdem onayladı).
- Firma sıralamasının kendi yazım birleştirmesini değiştirmek (ayrı iş).
- Cevap metnindeki İKN'leri bağlantı yapmak (Erdem: gerek yok).

## Anti-hedefler (çalışsa bile başarısızlık)
- Farklı iki şirketi tek firma saymak (ör. "Özkan Temizlik Ltd. Şti." ile "Özkan Temizlik A.Ş."). Yanlış rakam en kötü sonuç.
- Kullanıcının kastetmediği firmayı sormadan göstermek.
- Profil rakamlarını modelin yazması (kural: kritik çıktıyı kod üretir).

## Veri gerçekleri (2026-11-30 ölçüldü)
- Asıl sonuçlarda 60.931 farklı firma yazımı. Şirket ekleri kısaltılınca birden çok yazımı olan ~3.208 firma
  (ör. "Imıcryl ... Anonim Şirketi" / "A.Ş" / "IMICRYL ... A.Ş"). Bu ölçümde ekler SİLİNMİŞTİ; tasarımda silinmez,
  tek biçime çevrilir. Gerçek birleşme sayısı uygulamada yeniden ölçülecek.
- 5.456 ad iş ortaklığı ("X, Y İş Ortaklığı").
- Sonuç ilanında il yok; il, ilan İKN'si ya da tek ilde görünen idareden bulunur (alt sınır).

## Yaklaşımlar
- A) Yeni `firma_profili` aracı, ad eşleştirmesi soru anında, profili kod yazar (SEÇİLDİ). Veritabanı değişmez.
- B) Veritabanına temizlenmiş "firma kökü" sütunu: hızlı, sıralamayı da düzeltir; ama veritabanı göçü + bülten okuyucu
  işi. A yavaş kalırsa sonra.
- C) Mevcut araçlara firma süzgeci, profili model birleştirsin: en az kod ama model birden çok araç çağırır; pahalı,
  güvenilmez, kurala ters.
- Arayüzde ayrıca: ayrı "firma ara" kutusu (60 bin adlık açılır liste) düşünüldü, reddedildi: ürün sohbet, ağır.

## Tasarım

### 1. Ad eşleştirme
- Biçimleme: `veri.arama_metni` (küçük harf, noktalama yok) + kısaltmaları TEK BİÇİME çevirme (silme yok):
  "a ş"/"as" → "anonim şirketi", "ltd şti" → "limited şirketi", "san" → "sanayi", "tic" → "ticaret", "koop" →
  "kooperatif" vb. Aynı biçime düşen yazımlar tek firma; Ltd. ile A.Ş. ayrı kalır; hiçbir kelime atılmaz.
- Eşleşme: yazılan her kelime, firma adındaki bir kelimenin BAŞI olmalı (sıra önemsiz): "özkan tem" → "Özkan Temizlik…".
  Şirket türü kelimeleri yazılmışsa onlar da aranır ("özkan a.ş." sadece A.Ş.'yi bulur).
- Hiç eşleşme yoksa: 5+ harfli kelimelerde tek yazım farkı (mevcut `_bir_harf_farkli` kuralı) ile yeniden dene;
  bulunanlar "Bunu mu demek istediniz?" diye aday olarak sunulur (doğrudan profil açılmaz).
- İş ortaklıkları ("iş ortaklığı" / "ortak girişim" geçen adlar) aday listesine ayrı firma olarak girmez; firmanın
  profilinde "ortaklıkla kazandığı" ayrı sayı olarak gösterilir.
- Sonuç: tek firma → profil. Birden çok → aday listesi (kazandığı ihale sayısına göre, en çok 8; fazlası varsa
  "adı biraz daha yazın" notu). Hiç → "bulunamadı" + yazım önerisi yoksa bunu söyler.

### 2. Profil (kod hesaplar, kod yazar)
Seçilen dönemde (varsayılan tüm tam aylar) ve isteğe bağlı konu süzgeciyle:
- Kazandığı ihale (kısımlı ihale bir kez) ve sözleşme sayısı; toplam sözleşme bedeli (sadece TL); son 6 ayda ihale sayısı.
- Oran: kazanan teklif / yaklaşık maliyet ortancası ve indirim (mevcut `_oran` kuralları), kaç sözleşmeye dayandığı.
- Kazandığı ihalelerin kaçında tek teklif vardı.
- En çok kazandığı 5 idare; en çok kazandığı iller (alt sınır notuyla).
- İş türü dağılımı (Mal / Hizmet / Yapım / Danışmanlık).
- Ortaklıkla kazandığı ihale sayısı (varsa).
- Tablo: son kazandığı 20 sözleşme (sonuç listesi sütunları, İKN EKAP bağlantılı).
- Cevap metnini `ajan` içinde kod yazar (açık ilan özeti gibi), model sadece aracı seçer. Az veri (<5 oran) uyarısı.

### 3. Arayüz: tıklanabilir seçim
- Aday listesi cevabın altında düğmeler: "Ad · N ihale". Tıklanınca MODEL ÇAĞRILMADAN kod profili hesaplar ve
  sohbete yeni mesaj olarak ekler (soru metni: "<tam ad> profili"). Maliyet sıfır.
- Firma sıralaması tablosunda satır seçilince "Profili göster" düğmesi; aynı doğrudan yol.
- Eski mesajlardaki düğmeler sayfa yenilense de çalışır (benzersiz anahtar: mesaj sırası + aday sırası).

### 4. Sohbette atıf ("2. kim", "o firma")
- Modelin gördüğü geçmiş notu (`gecmis_notu`) tabloların kısa özetini de içerir: firma sıralaması → "1. Ad; 2. Ad; …",
  aday listesi → numaralı adlar, sonuç/profil listesi → ilk satırların İKN + kazanan. (Soru başına birkaç yüz token,
  Luna'da ihmal edilebilir.)
- Uydurma süzgeç koruması: firma adı soruda geçmiyorsa SON GEÇMİŞTE (modelin gördüğü notlar dahil) geçiyorsa da kabul
  edilir; yoksa yine silinir.

### 5. Test
- Yerel, ücretsiz: biçimleme (A.Ş. = Anonim Şirketi, Ltd ≠ A.Ş.), kelime başı eşleşme, yazım hatası adayları, ortaklık
  ayrımı, profil sayılarının doğrudan SQL ile aynı çıkması, geçmiş notu, süzgeç korumasının geçmişteki adı kabul etmesi,
  arayüz düğmesi (Streamlit AppTest).
- Ücretli: `veri_testi`'ne 2 firma sorusu (biri tek eşleşme, biri aday listesi). Tüm veri testi ~$0,01.
- Hız: eşleştirme 60 bin ad üzerinde; ad tablosu bir kez hazırlanıp bellekte tutulur. Hedef < 1 sn (ölçülecek).

## Kararları kimin verdiği
- Erdem: rakip tanıma amacı; iki giriş yolu; tam ad beklenmez; Ltd/A.Ş. ayrı; tıklanabilir seçim; atıf anlama;
  hesaplar/kalıcı sohbet sonra.
- Benim kararım (düzeltilebilir): profili kodun yazması; ortaklıkların ayrı sayılması; en çok 8 aday; son 20 sözleşme
  tablosu; "sık konular" yerine iş türü dağılımı (konu kelime sıklığı güvenilir değil); varsayılan dönem tüm veri.
