# Mevzuat soru-cevabı (mevzuat_sor) — tasarım (2026-12-01)

## Amaç ve neden
Kullanıcı teklif hazırlarken mevzuat sorar: "aşırı düşük teklif açıklaması nasıl yapılır", "iş deneyim belgem
geçerli mi", "2023'teki ihalemde fiyat farkı hangi esasa göre". İleride "teklif verici" aracının içinde de kullanılacak.
Cevap uydurmasız olmalı: ilgili maddenin aynen alıntısı + "şu tarihli metne göre". Veri KİK'in resmî mevzuatı
(mevzuat_indir.py, 987 belge, sürümleriyle); hata veriden değil kullanımdan çıkar (aşağıda 5 koruma).

## Hedefler
- Doğru belge (iş türüne göre yönetmelik), doğru sürüm (tarihe göre), doğru madde; alıntı belgede birebir.
- Kullanıcı kendi durumunu sorarsa (Erdem: seçenek b) kurala dayalı açık sonuç; sonuç SADECE alıntılanan
  maddeden çıkıyorsa. Bilgi eksikse önce sorar.
- Her cevapta: madde etiketi + "dd.mm.yyyy tarihli metne göre" + "karar desteğidir, EKAP/uzmanla doğrulayın" (kod yazar).

## Hedef dışı (şimdilik)
- Kurul kararları (EKAP v2'de; ayrı iş). Cevapta "Kurul kararlarına bakılmadı" notu.
- Hesaplamalar (sınır değer, iş deneyim güncelleme, işçilik): ayrı araç, formül tebliğden, kodla.
- 2022 öncesi sürümler ve "değişiklik yapılmasına dair" belgeleri (içerikleri tam metinlere işlenmiş).

## Anti-hedefler
- Eski sürümü güncel diye vermek. Başka iş türünün yönetmeliğinden cevap vermek. Alıntısız hüküm. Eksik bilgiyle kesin
  "evet/hayır".

## Kapsam (Erdem kararı)
- A (önce): her belgenin GÜNCEL sürümü. Kural: başlık başına adında "Güncel" geçenlerin en yeni RG tarihlisi; yoksa
  başlığın en yeni RG tarihli tam metni. Kanunlar: 4734, 4735 (dosyalar.kik.gov.tr güncel metinleri). Yönetmelik
  ekleri (tip idari şartname, tip sözleşme, standart formlar) dahil (.doc'tan çevrildi). Ölçüm: ~0,6-1 M token,
  dizinleme ~$0,01-0,02 (text-embedding-3-small, liste fiyatı $0,02/1M; OpenAI sayfasından doğrulanmalı).
- B (A test edilince): 2022 ve sonrası eski tam metin sürümleri, ~6,6 M token, ~$0,13.

## Yaklaşım
Tek makul yol (C seçeneği kararı): PostgreSQL + pgvector (Docker `ihale-pg`), şartname sisteminin parçaları yeniden
kullanılır (madde bulucu `rag.BASLIK`/`maddeleri_bul`, `alinti_belgede_mi`, `gercek_etiket`). Chroma: reddedildi (çift
iş, tarih süzgeci zayıf). Sadece vektör araması: reddedildi (madde numarası, "4734/10" gibi birebir terimleri kaçırır).

## Tasarım

### 1. Tablolar (PostgreSQL)
- `mevzuat_belge`: id (KİK DokumanID), baslik, ad, tur (kanun / yonetmelik / teblig / esas / karar / ek), is_turu
  (mal / hizmet / yapim / danismanlik / ortak), yururluk_bas, yururluk_son (sonraki sürümün başlangıcı; güncelde NULL),
  rg_tarih, rg_sayi, guncel (bool), kaynak_url, dosya.
- `mevzuat_parca`: id, belge_id, madde (ör. "38", "Geçici 5", Genel Tebliğde "38.1.2"), fikra, bolum, metin,
  arama (tsvector 'turkish', üretilmiş sütun), embedding vector(1536), atiflar (text[]: metindeki "… sayılı Kanunun
  38 inci maddesi" gibi atıfların çözülmüş hâli).
- İndeksler: embedding HNSW (cosine), arama GIN, (is_turu, yururluk_bas, yururluk_son) btree.
- Yürürlük: addaki "Yürürlük Tarihi: dd.mm.yyyy" varsa o; yoksa RG tarihi. Aynı başlığın sürümleri tarih sırasına göre
  zincirlenir (yururluk_son = sonrakinin yururluk_bas).

### 2. Parçalama
Madde düzeyi (rag.maddeleri_bul; "MADDE 1 –" ve Genel Tebliğ "Madde 1-" biçimleri). Uzun madde fıkralara ((1), (2) /
Genel Tebliğde 38.1, 38.2) bölünür; her parçanın başına belge adı + madde başlığı eklenir (aramada bağlam kaybolmasın).
Ekler (tip şartname vb.) kendi madde yapılarıyla.

### 3. Arama (kod)
1) İş türü: soru / sohbet / yüklü şartnameden (mal, hizmet, yapım, danışmanlık sözcükleri, şartname türü). Belirsiz ve
   soru türe özgüyse model çağrılmadan "Bu soru hangi iş türü için: mal, hizmet, yapım, danışmanlık?" sorulur.
   Süzgeç: is_turu = o tür OR ortak.
2) Tarih: sorudaki tarih ("2023'teki", "15.03.2024 tarihli ihale") yoksa bugün; yururluk_bas <= tarih <
   COALESCE(yururluk_son, sonsuz). A aşamasında sadece güncel var; tarih bugünden eskiyse "bu tarih için eski sürüm
   henüz yüklü değil" notu (B'de kalkar).
3) Karma arama: vektör (ilk 20) + Türkçe metin (ilk 20), sıralar birleştirilir (reciprocal rank fusion). Soruda madde
   numarası geçiyorsa ("38. madde") o madde doğrudan eklenir.
4) Atıf takibi: seçilen parçaların atıfları (bir kademe) ve Genel Tebliğ'in aynı Kanun maddesine ait açıklaması eklenir.
5) Modele en çok ~8 parça gider (maliyet sınırı).

### 4. Cevap (model + kod kontrolü)
Model JSON döner: {"cevap": "...", "sonuc": "..." | null, "dayanaklar": [{"alinti": "...", "parca_id": ...}],
"eksik_bilgi": "..." | null}. Kod:
- Her alıntıyı parça metninde birebir doğrular (alinti_belgede_mi); doğrulanmayan alıntı atılır.
- Etiketi kod koyar: "Mal Alımı İhaleleri Uygulama Yönetmeliği, Madde 38 (09.05.2026 tarihli metin)".
- sonuc varsa: en az bir doğrulanmış dayanak şart; sonuçtaki sayılar dayanaklarda geçmeli (mevcut sayı kontrolü).
  Değilse sonuc gösterilmez, sadece maddeler gösterilir.
- eksik_bilgi varsa önce o sorulur (sonuç verilmez).
- Hiç doğrulanmış dayanak yoksa: "Bu sorunun cevabını yüklü mevzuatta bulamadım." (uydurma yok).
- Sona kod notu: tarih, "Kurul kararlarına bakılmadı", "karar desteğidir".
Model: Luna (ucuz); şartname testindeki gibi Terra ile karşılaştırma gerekirse sonra.

### 5. Ajan entegrasyonu
Yeni araç `mevzuat_sor(soru, is_turu?, tarih?)`. Şartname yüklüyken "şartnamede" sorusu sartname_sor'a, "mevzuatta /
kanunda / yönetmelikte" ya da genel kural sorusu mevzuat_sor'a. Belge yüklü değilken mevzuat sorusu artık "şartname
yükleyin" mesajına düşmemeli (SARTNAME_SORUSU ile ayrım; test edilir).

### 6. Test
- Yerel (ücretsiz): sürüm seçimi (güncel kuralı, iki "Güncel" olan başlık), yürürlük zinciri, parçalama (madde
  sayıları bilinen bir yönetmelikte), iş türü tespiti, tarih yakalama, atıf çözümü, alıntı doğrulama.
- Ücretli: mevzuat_testi.py, cevabı bilinen 15-20 soru (her iş türünden, tarihli soru, eksik bilgi, mevzuatta olmayan
  soru, iş türü belirsiz soru). Beklenen madde numarası ve "uydurmadı" kontrolü kodla. Luna ile ~birkaç sent.

## Kararlar
- Erdem: amaç (teklif verirken güncel/eski mevzuat, uydurmasız); seçenek b (kurala dayalı sonuç); A sonra B;
  PostgreSQL + pgvector (C seçeneği); hataları kodla önlemek.
- Benim (düzeltilebilir): madde/fıkra düzeyi parça; karma arama + RRF; en çok 8 parça; JSON cevap biçimi; Kurul
  kararları ve hesaplar kapsam dışı; iş türü belirsizse modelsiz soru; değişiklik belgeleri dizinlenmez.
