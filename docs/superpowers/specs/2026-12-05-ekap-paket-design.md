# EKAP ihale dokümanı paketini okuma — tasarım (2026-12-05)

## Neden
Kullanıcı EKAP'tan ihale dokümanını indirince elinde bir **zip** olur. İçinde EKAP'ın ürettiği idari şartname,
sözleşme tasarısı (uzantısı `.doc` ama içerik **HTML**, ISO-8859-9), bazen zeyilname fark belgesi ve idarenin
kendi teknik şartnamesi (pdf/docx/doc/rtf/rar/zip) var. Bugün uygulama sadece tek `.pdf/.docx` kabul ediyor: kullanıcı
indirdiğini yükleyemiyor ("çalışmıyor" der). Erdem: "hepsini birlikte okusun ama güvenlik ve maliyet olarak sıkıntı
çıkarmasın; iyi ve profesyonel olsun". Ayrıca: "arama maddeyi kaçırırsa müşteri memnun olmaz".

Kanıt (Erdem'in indirdiği 71 paket, 2023–2026, mal/hizmet/yapım/danışmanlık; açılmış kopya scratchpad'de, asıl
klasör `Desktop/ekap şartnameler`):
- 70 pakette `*_idari_sartname.doc` ve `*_sozlesme_tasarisi.doc` var; hepsi HTML (`<html xmlns:o=...`,
  `charset=iso-8859-9`). Zeyilname fark belgesi `ZFarkDok_ZeyilnameFarkDokumani.doc` (7 pakette) de HTML.
- Danışmanlıkta ek `*_onyeterlik_idari_sartname.doc` (HTML) var; iş deneyimi orada.
- Teknik şartname: ~55 PDF'in ~30'u taranmış (metin yok); 9 adet gerçek eski Word (.doc, OLE); .rtf (birim fiyat
  tarifi), .rar, .dwg, .xls, .kml, Thumbs.db.
- Birleşik metin (idari + sözleşme + metinli teknik + zeyilname): ortanca 107 bin karakter; 71 paketin 8'i
  250 bin karakteri (`rag.TAM_SINIR`) aşıyor (hepsi büyük teknik şartnameli).
- Yeni standart idari şartnamede (2025+) Madde 7 "Katılım ve yeterlik kriterleri", iş deneyimi 7.3.1; kodun mevcut
  tespiti 69 idari şartnamenin hepsinde Madde 7'yi buldu (danışmanlık hariç: orada "Madde 6 - İhaleye girebilmek
  için gereken belgeler").

## Hedefler
1. Kabul edilen yükleme türleri: `.pdf`, `.docx` (bugünkü gibi) + **`.zip` (EKAP paketi)** + **`.doc` yalnızca HTML
   içerikliyse** (EKAP'ın idari şartnamesini tek başına yükleyen kullanıcı için).
2. Zip içindeki okunabilir belgeler TEK belgeye birleşir; her bölümün etiketi belge adını taşır:
   "İdari Şartname Madde 7.3.1", "Sözleşme Tasarısı Madde 9", "Teknik Şartname (dosya.pdf), Sayfa 4",
   "Zeyilname Farkı", "Ön Yeterlik Şartnamesi Madde 7".
3. İhale kartı, "istenen belgeler" listesi ve iş deneyimi tespiti SADECE idari şartnameden (yoksa ön yeterlik
   şartnamesi, o da yoksa bugünkü gibi tüm belge). Kart maliyeti bugünkünden artmaz; sözleşmenin Madde 7'si
   karışmaz.
4. Karma bağlam (Erdem kararı, "A+"):
   - Birleşik metin `TAM_SINIR` (250 bin) altındaysa: her soruda belgenin TAMAMI modele gider (bugünkü tam yol).
   - Üstündeyse: idari, ön yeterlik, sözleşme ve zeyilname farkı TAM gider; teknik şartname(ler)den soruya göre
     seçilen bölümler (mevcut anahtar kelime + anlam araması) eklenir. Cevabın sonuna KOD bir not ekler:
     "Teknik şartname uzun olduğu için ilgili bölümlerine bakıldı: <etiketler>." Kullanıcı neye bakıldığını bilir.
5. Okunmayan dosyalar kullanıcıya açıkça listelenir (arayüzde yükleme altında; API'de belge yanıtında):
   "Okunmadı: X.rar (arşiv), Y.dwg (çizim), Z.pdf (taranmış, metin yok), W.doc (eski Word biçimi)".
6. Güvenlik (aşağıda) ve mevcut kural: alıntılar belgede birebir doğrulanır, madde etiketini kod koyar.

## Hedef dışı (bu adımda yok)
- Taranmış PDF için OCR (ayrı iş, sonraki adım; Tesseract ile kalite ölçülerek).
- Eski Word (.doc OLE) okuma: antiword/LibreOffice dışarıdan gelen ikili dosyayla çalışan harici program = saldırı
  yüzeyi; sonraki adımda yalıtılmış ortamda düşünülür. .rar/.7z açma (ek paket ve harici araç gerekir), .xls/.xlsx,
  .dwg, .rtf okuma.
- Danışmanlık standardında "istenen belgeler" tespitinin (Madde 6 + ön yeterlik) iş deneyimi kuralları: belge
  okunur ve sorulara cevap verilir; ama `istenen_belgeler`/`is_deneyim_durumu`'nun danışmanlık biçimine uyarlanması
  bu işte değil (bulamazsa bugünkü gibi liste yok; yanlış sonuç vermez).
- Zeyilname farkını kartta "değişen maddeler" olarak öne çıkarmak (fark belgesi okunur ve sorulabilir; özel gösterim yok).
- 10 MB yükleme sınırını büyütmek.

## Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Paketten gelen bir dosya adının/yolunun diske yazılması ya da çalıştırılması; zip bombasıyla işçinin/arayüzün
  bellek/disk taşırması.
- Sözleşme tasarısındaki Madde 7'nin "istenen belgeler" diye gösterilmesi ya da etiketin hangi belgeden geldiğini
  söylememesi.
- Büyük pakette teknik maddenin sessizce atlanması (not olmadan "bulunamadı").
- Okunmayan dosyanın sessizce yok sayılması.
- Mevcut tek dosya (.pdf/.docx) davranışının değişmesi (s01–s10: etiketler, istenen belgeler ve iş deneyimi sonuçları
  birebir aynı kalmalı; metindeki tek fark kişisel veri maskesi olabilir).

## Kısıtlar
- Maliyet: yeni model çağrısı YOK. Kart idari şartnameden (bugünkü boyut). Şartname sorusu girdisi küçük pakette
  ~1,8 kat (ilk soru tahmini ~$0,05 Terra; sonraki sorular önbellekten, tahmini ~$0,005 — ölçülmedi, önbelleğin
  ne kadar süre tuttuğu bilinmiyor). Büyük pakette üst sınır: tam giden kısım + seçilen teknik bölümler.
- Testler model çağırmadan (pytest + gerçek paket örnekleri). Şartname yolu değiştiği için ui_testi Luna (~$0,04),
  push öncesi Terra (~$0,3) — CLAUDE.md kuralı.
- Alt ajanla test zorunlu (zorlayıcı + kod inceleme), OpenAI'ye istek yok.
- Ortak önbellek (API): içerik sha256 ile ortak; zip'in sha'sı. Paket içi dosya adları içerikten gelir (aynı zip'i
  yükleyen herkeste aynı), kullanıcı dosya adı sızıntısı yaratmaz; ortak içerikte kullanıcının yüklediği zip adı
  bugünkü gibi nötr ("belge").
- Windows (geliştirme) + Ubuntu (sunucu): yalnızca saf Python (zipfile, html.parser, pypdf, python-docx). Yeni
  sistem paketi yok.

## Yaklaşımlar (değerlendirilen)
- **A. Hepsi tek belge, bugünkü TAM_SINIR kuralı:** basit; ama 250 bin üstü pakette TÜM belge (idari dahil) seçmeli
  aramaya düşer → idari maddesi kaçabilir.
- **B. İdari her zaman tam, diğerleri hep seçmeli:** ucuz; ama küçük pakette de teknik/sözleşme maddesi kaçabilir.
  Erdem: "arama maddeyi kaçırırsa müşteri memnun olmaz" → reddedildi.
- **C. Belge başına ayrı, model hangi belgeye bakacağını seçer:** her soruda ek model çağrısı, karmaşık, pahalı → elendi.
- **Seçilen: A+ (karma)** — 250 bin altı her şey tam (71'de 63 paket; kaçırma riski yok), üstünde yalnız teknik
  şartname seçmeli ve bu kullanıcıya kodla söylenir. Önbellek tekrar soruları ucuzlatır.

## Tasarım

### 1) Paket okuma (yeni modül `paket.py`, saf, modelsiz)
`paket_oku(bayt, ad) -> {"belgeler": [ {"tur", "ad", "metin_sayfalari"} ...], "okunmayanlar": [ {"ad", "neden"} ]}`
- Girdi türü içerik imzasından: `PK\x03\x04` + `word/document.xml` → docx; `PK\x03\x04` → zip; `%PDF` → pdf;
  `<html` (baştaki boşluk/BOM atlanarak, ilk 1 KB'ta) → EKAP HTML; diğerleri red ("desteklenmeyen dosya").
  Uzantı ile imza çelişirse imza esas (ör. `.doc` uzantılı HTML kabul; `.doc` uzantılı OLE red: "eski Word biçimi
  okunamıyor, PDF ya da .docx olarak kaydedip yükleyin").
- Zip, YALNIZ bellekte açılır (`zipfile`, dosyaya çıkarma yok). Sınırlar (sabitler, testli):
  en çok 300 girdi; açılmış toplam en çok 100 MB; tek girdi en çok 40 MB; sıkıştırma oranı > 100 ve 1 MB üstü
  girdi → bomba şüphesi, paket reddedilir; iç içe zip derinliği en çok 2 (EKAP paketi: dış zip → `*_IhaleDokumani.zip`
  → belge; idare teknik şartnameyi de zipleyebiliyor); şifreli girdi atlanır (okunmayan: "şifreli"); dizin ve
  sıfır baytlık girdi atlanır. Sınır aşımı → sade Türkçe hata, kısmi işlem yok.
- Dosya adları: zip UTF-8 bayrağı yoksa cp437→cp857 çözümü (Türkçe adlar), yalnız `basename` kullanılır (yol
  kaçışı imkânsız; ad sadece etikette/okunmayan listesinde görünür, diske yazılmaz). Ad 120 karakterde kesilir.
- Belge türü tanıma (dosya adından, büyük/küçük harf duyarsız):
  `*idari_sartname*` (onyeterlik içermeyen) → "İdari Şartname"; `*onyeterlik_idari_sartname*` → "Ön Yeterlik
  Şartnamesi"; `*sozlesme_tasarisi*` → "Sözleşme Tasarısı"; `ZFarkDok*` → "Zeyilname Farkı";
  EKAP form dosyaları (`*IhaleyeKatilimBelgesi.html`, `*Teklif_Cetveli*`, `*_KIK0*`, `*KIK015*`, `*KIK037*`,
  teklif mektubu/teminat formları) → okunmaz, listelenmez de (standart boş formlar; "okunmadı" listesini kirletmesin).
  Diğer okunabilir dosyalar (.pdf/.docx/HTML) → "Teknik Şartname" ya da adında teknik/şartname geçmiyorsa
  "Ek Belge" (ör. "Mahal_Listesi.pdf", "Gizlilik Sözleşmesi"). Etikette dosya adı parantezle: "Teknik Şartname
  (Teknik_Şartname.pdf)".
- Birden çok idari şartname (ör. hem asıl hem zeyilname klasörü): klasör adında "zeyilname" geçen ve tarihi en yeni
  olan seçilir, diğeri okunmayan listesine "eski sürüm (zeyilname öncesi)" diye girer. Örneklerde rastlanmadı;
  testli sentetik örnekle.
- Okuma: HTML → metin (`html.parser`, `<style>/<script>/<head>` atlanır, `td` → " | ", blok etiketleri satır sonu,
  belgedeki `charset` ile çözülür, yoksa utf-8 → cp1254). PDF ve docx bugünkü `rag.sayfalari_oku` mantığıyla.
  Taranmış PDF (sayfa başına ortalama < 200 karakter) → okunmayan "taranmış (metin yok)". PDF sayfa sınırı
  dosya başına 150 (bugünkü), aşan PDF okunmayan "150 sayfadan uzun". Paketteki toplam metin `MAKS_METIN`
  (3 milyon karakter) üstündeyse en sondaki ek belgelerden başlayarak okunmayanlara alınır (idari/sözleşme hiç).
- Okunmayan nedenleri: "arşiv (.rar/.7z) açılamıyor", "çizim (.dwg)", "tablo (.xls/.xlsx)", "eski Word (.doc)",
  "RTF", "taranmış (metin yok)", "şifreli", "150 sayfadan uzun", "eski sürüm", "desteklenmeyen tür".
  Thumbs.db / `.kml` gibi sistem/harita dosyaları listelenmez (gürültü) — builder'a: liste `SESSIZ_ATLA`.
- İçinde hiç okunabilir belge olmayan paket → hata: "Pakette okunabilir şartname bulunamadı" + okunmayanlar.

### 2) Birleştirme (`rag._metin_ve_bolumler` genişler)
- Her belge AYRI ayrı `maddeleri_bul` ile bölünür (madde numaraları belgeler arasında karışmaz), sonra uç uca
  eklenir; tam metin belgeler arasına "=== <Belge türü> ===" başlığı konarak birleştirilir.
- Bölüm sözlüğüne `"belge"` (tür etiketi, örn. "İdari Şartname") alanı eklenir; `etiket` = `"<belge> <bugünkü etiket>"`
  ("İdari Şartname Madde 7 - Katılım ve yeterlik kriterleri"). Tek dosya yüklemesinde (.pdf/.docx) `belge` alanı boş,
  etiket BİREBİR bugünkü gibi (s01–s10 değişmez). Tek HTML .doc yüklemesinde tür adından tanınır (idari şartname →
  "İdari Şartname" önekli).
- Sayfa: PDF belgelerinde sayfa numarası o PDF'in kendi sayfası.
- `istenen_belgeler` ve kart: idari şartname bölümleri varsa sadece onlar; yoksa ön yeterlik; yoksa hepsi (bugünkü).
  `belge["istenen"]` bu kurala göre. `ajan.deneyim_tamamla` ve `liste_ozeti` değişmeden çalışır (etiket önekli gelir).
- `belge` sözlüğüne yeni alanlar: `"okunmayanlar"` (liste) ve `"belgeler"` (tür + ad + bölüm sayısı özeti);
  `KAYIT_ANAHTARLARI`'na eklenir (API JSON kaydı). Eski kayıtlarda yoksa boş kabul edilir (geri uyum).

### 3) Karma bağlam (`rag._baglam`)
- `belge["tam"]` = toplam metin <= TAM_SINIR (bugünkü gibi) → tamamı.
- Değilse ve belge paketse: idari + ön yeterlik + sözleşme + zeyilname bölümleri TAM; teknik/ek bölümlerden mevcut
  `_anahtar_kelimeyle_bul` + vektör araması (sadece teknik/ek bölümler arasından) ile `SECILEN_BOLUM` kadar. Tam giden
  kısım tek başına TAM_SINIR'ı aşarsa (örneklerde yok: en büyük idari+sözleşme ~150 bin) bugünkü genel seçmeli yola
  düşülür.
- Tek dosyalı büyük belgede bugünkü davranış aynen.
- `sartname_cevapla` sonucu `okunan` alanına karma durumda seçilen teknik etiketleri koyar; `ajan` bu durumda
  cevabın sonuna not ekler: "Not: Teknik şartname uzun olduğu için yalnızca şu bölümlerine bakıldı: …" (en çok 6
  etiket, fazlası "ve N bölüm daha").
- Vektör: Streamlit'te Chroma yalnız gerektiğinde (bugünkü gibi); API'de pgvector `PgArama` parçaları tüm bölümler
  için yazılır, karma seçimde sonuçlar teknik/ek bölümlere süzülür (bölüm sırası metadata'dan).

### 4) Arayüz ve API
- `app.py`: `type=["pdf", "docx", "doc", "zip"]`; metin "PDF, Word ya da EKAP ihale dokümanı (.zip), en fazla 10 MB".
  10 MB üstü zip için mesaj: "Dosya 10 MB'tan büyük. EKAP paketindeki proje/çizim dosyaları büyütüyor olabilir:
  paketin içinden idari şartnameyi (…_idari_sartname.doc) ve teknik şartnameyi ayrı yükleyebilirsiniz." Yükleme
  sonrası "Okunan belgeler" ve "Okunmayan dosyalar" kısa listesi.
- API `isleme.dosya_dogrula`: aynı imza kuralları ve zip sınırları `paket.py`'den (tek kaynak); `BelgeIcerik.uzanti`
  ".zip"/".doc" alır (alan 5 karakter, yeter). `sayfa` zip'te boş. Belge yanıtına `okunmayanlar` ve `belgeler` özeti.
  Kota/sha/ortak önbellek akışı değişmez.

### 4b) Kişisel veri maskeleme (KVKK; Erdem onayı 2026-12-05)
Neden: yüklenen şartname OpenAI'ye (ABD) gidiyor; EKAP idari şartnamesinin Madde 1.1 e) bendinde "İlgili personelinin
adı, soyadı ve unvanı" (gerçek kişi) yazıyor (örnekler: 1942505, 990011). Kişisel veri modele gitmesin.
- Nerede: metin okunduktan HEMEN sonra, maddelere bölmeden ve modele/vektöre/veritabanına gitmeden önce; TÜM
  yüklemelerde (tek .pdf/.docx dahil, paket içindeki her belgede). Saklanan metin de maskeli olur (alıntı doğrulama
  maskeli metne göre tutarlı kalır).
- Ne maskelenir → "[kişisel veri gizlendi]":
  1. EKAP standart satırı: "İlgili personel(in)in adı, soyadı ve unvanı:" (ve ön yeterlikteki eşi) satırının değeri
     (satır sonuna kadar; satır boşsa dokunulmaz).
  2. TC kimlik numarası: 11 hane, ilk hane 0 değil, resmî kontrol hanesi algoritması tutuyor (rastgele 11 haneli sayı
     — İKN, vergi no, tutar — maskelenmez).
  3. Cep telefonu: 05xx / +90 5xx / 0 (5xx) biçimleri (boşluk, tire, nokta ayraçlı). Sabit hat (idarenin kurumsal
     telefonu, 0 312 …) maskelenmez.
  4. E-posta adresleri: hepsi (kurum adresinin kişi adı içerip içermediği güvenilir anlaşılamıyor; cevaplara etkisi
     yok).
- Maskelenmez: idare adı, adresi, kurumsal sabit telefon/faks, firma unvanları, İKN, tutarlar, tarihler.
- Kart alanları bu verileri kullanmıyor (İKN, iş adı, idare, tarih, süre, teminat …) → kart etkilenmez.
- Kapsam dışı (ayrı iş): bülten verisi (şahıs firması unvanı = ürünün kendisi; hukuki dayanak avukata), sohbet
  mesajlarındaki kişisel veri uyarısı/filtresi, imza bloklarındaki serbest yazılmış ad-soyadlar (biçimi belirsiz;
  yanlış pozitif riski).
- Testler: her desen için olumlu ve olumsuz örnek (İKN "2026/2252202", 11 haneli tutar, vergi no, sabit hat
  maskelenmemeli); gerçek 70 idari şartnamede Madde 1.1 e) değerinin maskelendiği, s01–s10 iş deneyimi sonuçlarının
  değişmediği.

### 5) Testler (ücretsiz)
- `testler/test_paket.py`: sentetik zip'lerle (bellekte üretilir) — iç içe zip, Türkçe cp857 ad, `../` yollu ad,
  şifreli girdi, bomba (yüksek oran), 301 girdi, derinlik 3, boş paket, `.doc` OLE imzası red, HTML charset çözümü,
  birden çok idari şartname seçimi, etiket önekleri, `istenen` sadece idariden, karma bağlam seçimi ve not,
  tek dosya geri uyumu (s01–s10 `toplu_kontrol` çıktısı birebir aynı).
- Gerçek örnekler: Erdem'in paketlerinden küçük bir alt küme (< 1 MB, mal/hizmet/yapım/danışmanlık/zeyilnameli/
  taranmış teknikli) `belgeler/ekap_paketleri/` altına, git DIŞI (.gitignore); yoksa testler atlanır. Bu örneklerde
  beklenen iş deneyimi sonucu tabloya yazılır (s11+ seti).
- `toplu_kontrol.py` zip ve .doc da okur.
- API testleri: zip yükleme kabul/red, okunmayanlar yanıtta.
- Model: ui_testi Luna (~$0,04) geliştirmede; push öncesi Terra (~$0,3).

## Kurucuya bırakılanlar
Fonksiyon adları/dosya düzeni (yukarıdaki adlar öneri), HTML çeviricinin ayrıntıları, okunmayan listesinin arayüzde
tam görünümü, sabitlerin kesin değerleri (yukarıdakiler başlangıç; testle gerekçelendirilir), karma notun tam
cümlesi.

## Kurucu kontrolünden çıkan cevaplar (2026-12-05)
- **Zeyilnameli pakette idari şartname GÜNCEL hâldir (doğrulandı).** 2371347: zeyilnamedeki yeni benzer iş ("ARAÇ
  VE/VEYA İŞ MAKİNESİ") idari şartnamede var; 990011: yeni ihale tarihi 29.08.2025 ve teminat tarihi 25.01.2026
  idari şartnamede var, eskileri (21.08.2025, 17.01.2026) yok; 1716117: sözleşme tasarısında yeni ödenek yılları var.
  Yani kart/iş deneyimi güncel metinden çıkar; fark belgesi yalnız "neler değişti" sorusu için ek bilgidir. Fark
  belgesinin "Zeyilname Öncesi" sütunundaki ESKİ değerler modele giderse karışabilir: talimata ve bölüm başına kod
  notu: "Bu belge zeyilnamede neyin değiştiğini gösterir; güncel hüküm ilgili belgededir" (kurucu kararı).
- **Danışmanlık** (kurucu kararı): ön yeterlik şartnamesi varsa `istenen` ÖNCE ondan; bulunamazsa idariden; ikisinde
  de bulunamazsa liste yok. Gerçek örnekte (1942505) kodun hangi maddeyi seçtiği testle sabitlenir; idarinin Madde 6'sı
  ya da başka bir madde "yeterlik maddesi" diye seçilir ve iş deneyimi "istenmiyor" çıkarsa danışmanlıkta iş deneyimi
  tespiti KAPATILIR (yanlış "istenmiyor" vermektense hiç vermemek; CLAUDE.md "emin değilsen hesaplama").
- **Karma not** (kurucu kararı): karma moddaki HER şartname cevabının sonuna kısa not (sadece 250 bin üstü pakette,
  71'de 8): "Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı (…)". Not KOD ekler; modelin
  "okunandan bahsetme" talimatı değişmez. Bulunamadı cevabında da aynı not.
- **Belge türü tanıma İÇERİKTEN** (kurucu kararı; API'de ortak önbellek dosya adını tutmuyor): EKAP HTML belgesinin ilk
  ~1500 karakterindeki başlık satırı ("… UYGULANACAK İDARİ ŞARTNAME", "ÖN YETERLİK ŞARTNAMESİ", "SÖZLEŞME TASARISI",
  fark belgesi "Zeyilname Öncesi/Zeyilname Sonrası" tablosu) esas; dosya adı yalnız yedek. Böylece aynı içerik kim
  yüklerse yüklesin aynı etiketi alır. Teknik/ek ayrımı dosya adından (içerikte güvenilir işaret yok); zip içindeki
  adlar içeriğin parçası olduğundan tutarlıdır.
- **Beklenen iş deneyimi değerleri** (kurucu kararı): kodun çıktısından KOPYALANMAZ. Kurucu her örnek idari şartnamenin
  Madde 7.3.1'ini (eski biçimde 7.5.1) elle okuyup beklenen değeri yazar; bağımsız zorlayıcı test ajanı aynı tabloyu
  kodu çalıştırmadan ayrıca çıkarır; uyuşmayan satır Erdem'e sorulur.
- **İki belgede geçen alıntı** (kurucu kararı): `gercek_etiket` önce modelin verdiği etiketteki belge önekine ait
  bölümlerde arar; alıntı orada geçiyorsa o belge, geçmiyorsa bugünkü gibi ilk eşleşme. Testli.

## Kurucunun kararları (Erdem onayına sunulur)
- `.doc` OLE ve `.rtf` bu adımda okunmaz (güvenlik/harici araç); kullanıcıya söylenir.
- EKAP boş form dosyaları (teklif mektubu, teminat formları, katılım belgesi) okunmaz ve listelenmez.
- Gerçek paket örnekleri git dışı.
- Yukarıdaki "Kurucu kontrolünden çıkan cevaplar" içindeki kurucu kararları.
