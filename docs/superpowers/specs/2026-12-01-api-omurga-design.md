# API omurgası (Django) — tasarım

Tarih: 2026-12-01. Durum: Erdem onayladı (2026-12-01).
İlgili: CLAUDE.md "Veritabanı ve altyapı" (C seçeneği, adım 3 ve 5), "Ürün / API / yasal notlar", "YOL HARİTASI".

## 1. Amaç ve neden
Ürün web sitesi + mobil uygulama olarak satılacak (abonelik). Streamlit sadece geliştirme/test ekranı.
Web ve mobilin ortak arka ucu olacak **API omurgası** şimdi kurulur; arayüz bu işte YOK, pilot en sonda.
Erdem'in şartı: "altyapı şimdi ve gelecek için her şeyi düşünülmüş, profesyonel, modern ve hatasız olsun;
sonradan değiştirmek bela." Bu yüzden sonradan değiştirmesi en zor olanlar (veri yapısı, hesap, çekirdek–API
sözleşmesi, iş kuyruğu, kullanım kaydı) bu işte kurulur; özellikler üstüne sonra eklenir.

Ürün konumu (Erdem, 2026-12-01): "Cebinizdeki ihale uzmanı" — bildirim firmalarıyla yarışmıyoruz; farkımız
SOHBETLE net, kaynaklı, halüsinasyonsuz cevap (kod hesabı + doğrulanmış alıntı + bülten verisi). Bildirimler
sadece kullanıcıyı sohbete geri getiren kanca olarak, sohbet içinde yer alır (aşamalı, §9).
Müşteri: küçük ve orta firmalar. Erdem: "ekip/rol/davet yapısı uygulamayı çok karıştırır" -> TEK HESAP modeli.

## 2. Hedefler / hedef olmayanlar / anti-hedefler
Hedefler
- Django + Django Ninja ile sürümlü JSON API (`/api/v1/`), otomatik OpenAPI belgesi.
- Hesap: e-posta + şifre, e-posta doğrulama, şifre sıfırlama (6 haneli kod), giriş/çıkış, hesap silme (KVKK).
  Web ve mobil aynı API. Bir firmada birden çok kişi aynı hesapla girebilir; hepsi aynı sohbetleri görür.
- Kayıtlı sohbet + mesaj; cevabın tüm parçaları (tablo, kaynak, seçenek, araç, not) ve **güven izi** saklanır.
- Şartname sunucuda saklanır; işlenmiş içerik (maddeler, kart, vektörler) dosya içeriğine (sha256) göre ORTAK
  önbellekte: aynı dosya bir kez işlenir, başka hesap yüklese de tekrar para ödenmez (Erdem: S1 = A).
- Arka plan iş kuyruğu (soru, şartname işleme, zamanlanmış işler).
- Kullanım ve maliyet kaydı (her model çağrısı), hesap başına aylık sınır.
- Bildirim sisteminin tabloları (Takip / Olay / Bildirim) — yer hazır, özellik sonra.
- Yönetim paneli (Django admin), Docker ile çalıştırma, OpenAI'ye istek atmayan otomatik testler.

Hedef olmayanlar (bu iş değil)
- Ekip / çalışma alanı / rol / davet / sohbet paylaşımı (Erdem kararı; ileride gerekirse her hesap tek kişilik
  ekibe dönüştürülerek eklenebilir — bugünkü yapı bunu kilitlemez).
- Web ve mobil ekranlar; ödeme / abonelik paketleri; aynı anda açık cihaz sınırı (sonra); bildirim GÖNDERİMİ
  (doğrulama/şifre e-postası hariç).
- Bülten verisinin (ihaleler.db) PostgreSQL'e taşınması (C seçeneği adım 4) — SQLite salt okunur kalır.
- Günlük bülten/mevzuat güncelleme hattı (ayrı tasarım; bu iş sadece zamanlayıcı altyapısını kurar).
- Cevabın kelime kelime akması (streaming). Tasarım buna engel olmaz (§6.3).
- Google/Apple ile giriş (seçilen kütüphane destekliyor; sonra açılır).

Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Çekirdeğin davranışının değişmesi: aynı soru + aynı geçmiş + aynı belge -> Streamlit ile API AYNI cevabı verir.
  Mevcut ücretsiz testlerin hepsi değişmeden geçmeli.
- Bir hesabın verisinin (sohbet, yüklediği belge listesi, kullanım) başka bir hesaba görünmesi. Ortak önbellek
  bunu bozmaz: bir hesap sadece KENDİ yüklediği dosyanın içeriğine erişir; kimin yüklediği hiçbir yerde görünmez.
- Aynı dosya içeriği için ikinci kez OpenAI'ye para ödenmesi (kart, vektör).
- Kullanıcının sorusunun ya da cevabının kaybolması (bağlantı kopsa bile cevap DB'de bekler).
- `.env`, şifre, token ya da OpenAI anahtarının loglara / yanıtlara / commit'e girmesi.

## 3. Kısıtlar
- Windows'ta geliştirme; sunucu Erdem'in Türk firmasındaki sunucusu (özellikleri bilinmiyor; Docker ile taşınır).
- PostgreSQL 18 + pgvector Docker'da (`ihale-pg`, 127.0.0.1:5433). API verisi aynı sunucuda ayrı DB (`ihale_api`);
  mevzuat tabloları olduğu yerde kalır.
- Python 3.13 (.venv). Testler modelsiz; para harcayan her deneme önceden söylenir.
- Çekirdek dosyalar (ajan.py, rag.py, mevzuat.py, kurallar.py, araclar.py, firma.py …) YERİNDE kalır;
  Streamlit ve mevcut testler bozulmaz.
- Kodda her satıra kısa Türkçe açıklama (proje kuralı). Kod tanımlayıcıları mevcut proje gibi Türkçe.

## 4. Yaklaşımlar (değerlendirilen ve seçilen)
- Çatı: FastAPI vs Django. **Seçilen: Django + Django Ninja** (Erdem). Hesap, yönetim paneli, migration, yetki hazır
  ve denenmiş; Ninja FastAPI tarzı yazım + OpenAPI verir. Hız farkı önemsiz (zamanın çoğu OpenAI beklemesi).
- Zamanlama: "sistemi bitirip sonra taşı" vs **"omurga şimdi, özellikler üstüne" (seçilen, Erdem)**. Sonradan büyük
  taşıma en çok hata çıkaran iş; hesap isteyen özellikler (takip, bildirim) Streamlit'te iki kez yazılırdı.
- Hesap modeli: çalışma alanı + roller (önce önerildi) vs **tek hesap (seçilen, Erdem)**: hedef müşteri küçük firma,
  sadelik öncelikli. Ekip ihtiyacı doğarsa her hesap tek kişilik ekibe dönüştürülür (1:1, kayıpsız).
- Şartname saklama: **sha256'ya göre ortak işlenmiş içerik + hesap başına yükleme kaydı + pgvector (seçilen)** vs
  hesap başına ayrı işleme (aynı dosyaya tekrar para) vs her açılışta yeniden işleme (sürekli embedding parası).
- İş kuyruğu: **Procrastinate (PostgreSQL tabanlı; seçilen)** vs Celery + Redis. Ek servis yok, zamanlanmış iş ve
  tekrar deneme var, hacmimize fazlasıyla yeter. İşler ince sarmalayıcı; ileride Celery'ye geçiş kolay.
- Soru akışı: **soru arka plan işine gider, istemci durumu izler (seçilen)** vs istek cevap gelene kadar açık bekler
  (mobilde bağlantı koparsa cevap ve para kaybolur).

## 5. Kararlaştırılan yapı

### 5.1 Kod yerleşimi
```
ihale-asistani/
  ajan.py rag.py mevzuat.py ... (çekirdek, yerinde)
  kullanim.py                    (YENİ çekirdek modülü: model çağrısı sayacı, §7.1)
  sunucu/                        (YENİ Django projesi)
    manage.py
    ayarlar/ (settings: taban, gelistirme, uretim; .env'den okur)
    hesaplar/      (kullanıcı)
    sohbet/        (sohbet, mesaj, çekirdeğe köprü)
    belgeler/      (ortak içerik, yükleme kaydı, parçalar, pgvector)
    kullanim/      (kullanım kaydı, kota, model fiyatları)
    bildirim/      (takip, olay, bildirim — sadece modeller)
    api.py         (Ninja: /api/v1 yönlendiricileri)
    isler.py       (Procrastinate görevleri)
    testler/
  docker/ (Dockerfile, compose)
```
Django, proje kökünü `sys.path`'e ekleyerek çekirdeği import eder. Çekirdek Django'yu bilmez (bağımlılık tek yönlü).

### 5.2 Sürümler ve kütüphaneler
Django **5.2 LTS** (uzun destekli, kararlılık), django-ninja, django-allauth (headless mod: kayıt, giriş, kodla
e-posta doğrulama ve şifre sıfırlama, oturum tokenları, ileride Google/Apple), procrastinate[django], psycopg 3,
pgvector, django-environ, argon2-cffi, pytest-django. Kesin sürümler `sunucu/requirements.txt`'te sabitlenir.

### 5.3 Veri modeli (PostgreSQL, DB `ihale_api`)
Her tabloda `id` (UUID; tahmin edilemez), `olusturma`, `guncelleme`.

Hesap
- **Kullanici** (özel kullanıcı modeli — İLK migration'dan önce; sonradan değiştirilemez): e-posta (giriş adı,
  benzersiz, küçük harfe çevrilmiş), ad, firma_adi (isteğe bağlı, sadece gösterim), e-posta_dogrulandi, aktif.

Sohbet
- **Sohbet**: kullanici, baslik (ilk sorudan kısaltılır, değiştirilebilir), belge (BelgeYukleme, nullable),
  silindi (yumuşak silme; 30 gün sonra kalıcı temizlik işi).
- **Mesaj**: sohbet, rol (user | assistant), metin, durum (bekliyor | isleniyor | tamam | hata), veri (JSON: araclar,
  tablolar, kaynaklar, secenekler, gosterilen, dogrulanmayan, hata, not), iz (JSON, §5.5), hata_kodu, sure_ms.
  Asistan mesajı, kullanıcı mesajıyla birlikte "bekliyor" olarak hemen oluşturulur.
  DİKKAT: `ajan.sor` `not` anahtarını DÖNDÜRMEZ; işçi app.py gibi `ajan.gecmis_notu(sonuc)` çağırıp ekler. `sor`
  hata hâlinde ek `hata` anahtarı döndürebilir (ajan.py:539) — saklanır.

Belgeler (ortak önbellek + hesap başına kayıt)
- **BelgeIcerik** (ortak, hesaba bağlı DEĞİL): sha256 (BENZERSİZ), dosya (özel depolama, sha256 adıyla; web'den
  doğrudan erişilmez), boyut, sayfa, uzanti, durum (isleniyor | hazir | hata), hata_mesaji, metin, duz, bolumler
  (JSON, `kokler` hariç — yüklemede yeniden hesaplanır), istenen (JSON), kart (JSON), kart_hatasi, tam (bool).
- **BelgeParca**: icerik, sira, metin (ilk 6000 karakter — bugünkü Chroma ile aynı), embedding vector(1536).
  SADECE büyük belgede (`tam` = False, metin > `rag.TAM_SINIR` = 250.000 karakter) oluşturulur — bugün de küçük
  belgede embedding yok; API yeni maliyet EKLEMEZ.
- **BelgeYukleme** (hesabın gördüğü): kullanici, icerik, ad (kullanıcının dosya adı), silindi. (kullanici, icerik)
  benzersiz. Kullanıcı sadece kendi BelgeYukleme kayıtlarını görür; başka hesabın aynı dosyayı yüklediği hiçbir
  yanıttan anlaşılmaz (yanıt biçimi ve alanlar iki durumda aynı).
- İşleme: yükleme geldiğinde sha256 hesaplanır; içerik yoksa oluşturulur (benzersiz kısıt + `select_for_update`
  ile aynı anda iki yükleme tek iş başlatır) ve `belge` işi kuyruğa girer; içerik varsa ("isleniyor" ya da "hazir")
  sadece BelgeYukleme eklenir. "hata" durumundaki içerik yeni yüklemede bir kez yeniden denenir.
- Kart hatası API/kota kaynaklıysa (`kart_hatasi`), içerik "hazir" ama kartsız kalır; sonraki yüklemede kart yeniden
  denenir (para tek sefer ödenir çünkü başarılı kart saklanır).
- İçerik, hiçbir BelgeYukleme kalmayınca (hepsi silindi) 30 gün sonra dosyasıyla birlikte silinir (temizlik işi).

Kullanım
- **ModelFiyati**: model, giris_usd_1m, cikis_usd_1m, onbellek_okuma_usd_1m (nullable), gecerli_bas.
- **Kullanim**: kullanici (nullable — hesap silinince bağ kalkar, toplam maliyet istatistiği kalır), mesaj (nullable),
  icerik (nullable), is (soru | kart | embedding | diger), model, girdi_token, onbellek_token, cikti_token,
  maliyet_usd (nullable), zaman. Ortak içeriğin işleme maliyeti İLK yükleyenin kaydına yazılır, sonrakilere 0.
- **Kota**: kullanici, aylik_soru, aylik_belge, aylik_maliyet_usd (nullable = sınırsız). Kayıt yoksa ayardaki
  varsayılan (ilk değerler: 300 soru, 30 belge, maliyet sınırı yok — ödeme gelince paketler buraya yazar).
  Sayım: her `mesajlar` ve `secim` POST'u 1 soru (Streamlit'teki `soru_hakki_var` gibi; modelsiz cevaplar da sayılır —
  basit kural). "hata" biten mesaj hakkı GERİ verir. Belge yükleme ayrı sayılır; aynı hesabın aynı dosyayı
  tekrar yüklemesi sayılmaz. Ay = İstanbul saatiyle takvim ayı.
  Maliyet sınırı: canlıda kullanılan her model için ModelFiyati ZORUNLU (işçi açılışta kontrol eder, eksikse
  başlamaz). Token sayısı alınamayan çağrı (§7.1) sınır hesabında 0 sayılır, panelde "sayılamayan çağrı" adedi görünür.

Bildirim (sadece modeller + admin; üreten iş yok)
- **Takip**: kullanici, tur (ihale | firma | konu | mevzuat), hedef (JSON: ikn / firma anahtarı / süzgeç), ayarlar
  (JSON), aktif, kaynak_sohbet (nullable — takip sohbetten açılır).
- **Olay**: tur, anahtar (BENZERSİZ — aynı olay iki kez üretilmez; ör. "sonuc:2026/123456"), veri (JSON), zaman.
- **Bildirim**: kullanici, olay, takip, kanal (uygulama | eposta | mobil), durum (bekliyor | gonderildi | hata),
  okundu. (kullanici, olay, kanal) benzersiz.

### 5.4 Yetki kuralları
- Her sorgu giriş yapmış kullanıcıyla süzülür (ortak yardımcı / yönetici sınıfı; elle yazılmış süzgeç yok).
- Başka hesabın kaydına erişim 404 döner (varlığı sızdırılmaz). BelgeIcerik'e doğrudan uç nokta YOK; içerik
  sadece kullanıcının BelgeYukleme kaydı üzerinden okunur.
- Hesap silme (KVKK, `DELETE /ben`): sohbetler, mesajlar, BelgeYukleme kayıtları, takipler, bildirimler, oturumlar
  silinir; Kullanim satırlarında kullanıcı bağı kaldırılır. Ortak BelgeIcerik başka yükleyeni yoksa temizlik işine
  kalır. Kesin kural avukata sorulacaklar listesine eklenir.

### 5.5 Güven izi (her asistan mesajında `iz`)
Bir müşteri "bana yanlış söyledin" derse o günkü cevabın neye dayandığı gösterilebilsin (hukuki koruma):
araçlar ve parametreleri (veri["araclar"]), model adı ve ayarı, çekirdek sürümü (git commit kısa kodu), bülten son
tarihi (`araclar.kapsam()["son_bulten"]`), belge sha256 (şartname kullanıldıysa). Kullanılan kural id'leri ve mevzuat
belge sürümleri çekirdek döndürmediği için ilk sürümde boş (çekirdeğe eklenmesi ayrı iş).

## 6. API (ilk sürüm, `/api/v1`)
Kimlik: allauth headless "app" akışı — giriş oturum tokenı döner; istemci `X-Session-Token` başlığıyla gönderir
(web ve mobil aynı). Token sunucuda tutulur, çıkışta/şifre değişince iptal olur.

### 6.1 Uç noktalar
- Hesap (allauth headless): kayıt, giriş, çıkış, e-posta doğrulama (6 haneli kod), şifre sıfırlama (kod), oturum.
  Geliştirmede e-posta konsola yazılır; canlı SMTP sağlayıcısı kurulumda seçilir (ayar).
- `GET/PATCH /ben` (ad, firma_adi) · `DELETE /ben` (§5.4).
- Sohbetler: `GET /sohbetler` (sayfalı, yeni önce), `POST /sohbetler`, `GET/PATCH/DELETE /sohbetler/{id}`
  (PATCH: başlık, belge).
- Mesaj: `POST /sohbetler/{id}/mesajlar` {metin} -> **202** {kullanici_mesaji, asistan_mesaji (durum=bekliyor)};
  `POST /sohbetler/{id}/secim` {anahtar} -> firma adayı düğmesi (`ajan.firma_dogrudan`, model çağrılmaz, iş kuyruğu);
  `GET /mesajlar/{id}` durum + veri; `GET /sohbetler/{id}/mesajlar?sonra=<id>` sayfalı.
- Belgeler: `POST /belgeler` (çok parçalı dosya) -> 202 {belge, durum}; `GET /belgeler` · `GET/DELETE /belgeler/{id}`.
- Kullanım: `GET /kullanim?ay=YYYY-MM` (soru sayısı, kalan hak; maliyet KULLANICIYA gösterilmez, sadece panelde).

### 6.2 Hata biçimi
Tüm hatalar `{"kod": "kota_doldu", "mesaj": "<sade Türkçe>"}` + uygun HTTP kodu. Çekirdeğin `_hata_mesaji`
(OpenAI kota/ayar/bağlantı) mesajı mesaj kaydına `hata_kodu` ile yazılır. İç ayrıntı loga, kullanıcıya değil.

### 6.3 Soru akışı
1. İstek: kimlik + kota kontrolü (aşılırsa 429 `kota_doldu`, iş kuyruğa girmez). Metin 500 karaktere kesilir
   (Streamlit ile aynı). Aynı sohbette "bekliyor/isleniyor" asistan mesajı varsa 409 (sıra korunur; aynı hesabı
   kullanan iki kişi aynı sohbete aynı anda yazarsa ikincisi beklemesi gerektiğini görür).
2. Kullanıcı mesajı + boş asistan mesajı tek transaction'da yazılır; iş kuyruğa transaction commit'inden SONRA eklenir.
3. İşçi: mesajı "isleniyor" yapar; geçmişi DB'den kurar (son `GECMIS_MESAJ`=6 mesaj, `metin + not` — app.py ile aynı);
   sohbetin belgesi varsa yükler (§7.2; içerik "hazir" değilse soru belge "hazırlanıyor" mesajıyla 409 alır);
   `kullanim.sayac()` içinde `ajan.sor` çağırır; veri (+ `gecmis_notu`) + iz + kullanım satırlarını yazar; "tamam".
4. Hata: geçici hata (bağlantı) için en çok 2 tekrar; kalıcı hatada durum "hata" + sade mesaj + hak iadesi.
   İş aynı mesajı iki kez işlerse ikinci çalışma "tamam" görür ve çıkar (idempotent).
5. İstemci `GET /mesajlar/{id}` ile izler (önerilen 1 sn, sonra artan). SSE/WebSocket sonra eklenebilir.

## 7. Çekirdekte yapılacak küçük değişiklikler (davranış AYNI kalır)
### 7.1 Kullanım sayacı (`kullanim.py`)
- `contextvars` tabanlı: `with kullanim.sayac() as s:` bloğu içindeki bütün OpenAI çağrıları (ajan Responses,
  `rag._json_iste`, `mevzuat._json_iste`, embedding) `kullanim.kaydet(is_, model, usage)` çağırır; blok dışında
  (Streamlit, testler) hiçbir şey olmaz. Mevcut GELISTIRICI=1 çıktısı aynen kalır.
- Tekrarlayan çağrılar da sayılır: büyük belgede her soruda sorunun embedding'i (`similarity_search`) ve her mevzuat
  sorusunda `mevzuat._vektor` (mevzuat.py:83).
- langchain üzerinden giden embedding'de token sayısı alınamıyorsa TAHMİN yazılmaz, `girdi_token` boş kalır
  (uydurma yok). Builder: bütün çağrı yerlerini tek tek listele.
### 7.2 Belgenin saklanması
- `rag.belge_kaydi(belge) -> dict` (JSON'a uygun; `kokler` ve `db` hariç) ve `rag.belge_yukle(kayit, vektor_arama)` ->
  bugünkü belge sözlüğü (`kokler` yeniden hesaplanır).
- `belge["db"]` bugün tek yerde kullanılıyor (`rag.py:428`, `similarity_search(soru, k)` -> `metadata["sira"]`).
  Aynı arayüzü sağlayan küçük bir sınıf (pgvector sorgusu) verilir. Streamlit Chroma ile devam eder.
- Embedding hesaplaması dışarıdan verilebilir olur ki belge işi vektörleri pgvector'e yazsın.
- Eşdeğerlik testi (zorunlu): 10 örnek şartnamede `belge_hazirla` -> `belge_kaydi` -> `belge_yukle` sonrası madde
  listesi, istenen belgeler, `is_deneyim_durumu` ve bölüm seçimi (sahte vektörle) birebir aynı.
### 7.3 Çalışma klasörü
Çekirdek göreli yollar kullanıyor (`veri.DB_YOLU = "ihaleler.db"`, `load_dotenv(".env")`, `belgeler/mevzuat/...`).
Web ve işçi süreçleri proje kökünden çalışır (Docker WORKDIR = proje kökü; `manage.py` başta köke geçer).
Çekirdekte yol değişikliği yapılmaz.

## 8. İş kuyruğu (Procrastinate)
- Kuyruklar: `soru` (yüksek öncelik), `belge` (şartname işleme + ihale kartı), `zamanli` (temizlik işleri; ileride
  günlük işler).
- İşçi ayrı süreç; web süreci model çağırmaz.
- Belge işi: dosyayı okur (`rag.belge_hazirla` mantığı), büyük belgede parçaları ve vektörleri yazar,
  `ajan.kart_hazirla` ile kartı çıkarır, kullanımı yazar, durum "hazir". Taranmış PDF / 150 sayfa üstü / 10 MB
  üstü: "hata" + sade mesaj (app.py'deki kontroller; web katmanında da ön kontrol).
- Süreç önbellekleri (firma ad tablosu, `kurallar.etkin_kurallar`, `esik.degerler`, `sinir.r_degerleri`) işçide
  süreç başına bir kez yüklenir. Mevzuat yenilenince işçi yeniden başlatılır (bugünkü kural).

## 9. Bildirim (yer hazır; özellik aşamaları — her biri ayrı tasarım)
1. Bu iş: Takip / Olay / Bildirim modelleri + admin + `zamanli` kuyruğu.
2. İhale takibi + Gündem: ilanlardaki ihale tarihinden son teklif / doküman şikayeti / açıklama talebi günleri
   (`sureler.py`); sonuç gelince "bildirim size ne zaman ulaştı?" sorusu; şikayet son günü hatırlatması.
3. Günlük bülten hattı gelince: takip edilen ihalenin sonucu (İKN eşleşmesi), rakip sözleşme bildirimi
   ("sözleşme imzaladı" denir, "dün kazandı" değil — sonuç kaydı sözleşme sonrası yayımlanıyor).
4. Mevzuat değişikliği bildirimi. 5. Konu özeti (haftalık).
Bildirimleri KOD üretir (model maliyeti yok); her bildirimde "nasıl hesaplandı + varsayım" ve "Sor" düğmesi.
Yasal: bilgilendirme ve pazarlama mesajı ayrı; her tür kapatılabilir; İYS/6563 avukata sorulacak.

## 10. Güvenlik ve işletim
- Ayarlar `.env`'den: SECRET_KEY, DEBUG, ALLOWED_HOSTS, VERITABANI_URL, OPENAI_*, e-posta. Üretimde DEBUG kapalı,
  HTTPS zorunlu, güvenli çerez/başlıklar (`manage.py check --deploy` temiz).
- Şifre özeti argon2. Giriş, kayıt, şifre sıfırlama, soru ve yükleme uçlarında hız sınırı (kullanıcı + IP).
- Dosya yükleme: uzantı + içerik imzası (PDF `%PDF`, DOCX zip) kontrolü, boyut ve sayfa sınırı, kullanıcının dosya
  adı diskte kullanılmaz, dosyalar web kökü dışında.
- CORS: sadece ayarlanan web adresleri.
- Loglar: istek kimliği, kullanıcı kimliği; soru metni ve token loga YAZILMAZ (KVKK).
- Yedek: PostgreSQL günlük yedek betiği + belge.
- Docker compose: `web` (gunicorn), `isci` (procrastinate), `db` (pgvector/pgvector:pg18 — compose kendi
  veritabanını tanımlar; geliştirmede mevcut `ihale-pg`'ye bağlanmak ayarla seçilir). Sunucuya taşıma: mevzuat
  tabloları `pg_dump`/`pg_restore` (yeniden dizinleme yok, $0), `ihaleler.db` kopyalanır ve salt okunur bağlanır.
- Yönetim paneli: kullanıcılar, sohbetler (sadece meta; metin görmek ayrı yetki), kullanım (aylık maliyet toplamı,
  sayılamayan çağrı), kota, model fiyatları, belge içerikleri (durum), takip/olay.

## 11. Test
- pytest-django, PostgreSQL test veritabanı (Docker). OpenAI'ye istek giden hiçbir test YOK: `ajan.sor`,
  `ajan.kart_hazirla` ve embedding sahte (proje kuralı). İş kuyruğu testte senkron çalışır.
- Kapsam: kayıt/giriş/kodla doğrulama/sıfırlama; hesap izolasyonu (her uç nokta için "başka hesabın kaydı 404" —
  tek tek); kota (sınır, hak iadesi, ay dönümü); soru akışı (202 -> işçi -> tamam; hata; tekrar; 409); belge
  (aynı dosya iki hesapta tek işleme ve tek ödeme, iki hesabın yanıtları aynı biçimde, aynı anda iki yükleme tek iş,
  taranmış PDF, boyut, hata sonrası yeniden deneme); hesap silme; kullanım kaydı (sayaç blok dışında sessiz);
  çekirdek eşdeğerlik testi (§7.2); `manage.py check --deploy`.
- Mevcut ücretsiz testler (kural_testi_yerel, mevzuat_testi_yerel, firma_testi, toplu_kontrol, baglanti_testi)
  değişmeden geçer.
- Proje kuralı: bitmeden önce zorlayıcı test ajanı (yetki sızıntısı, eşzamanlı istek, bozuk dosya, kota sınırı…)
  + kod inceleme ajanı. Para harcayan uçtan uca deneme (gerçek modelle 1-2 soru + 1 şartname, ~$0,05) Erdem'e
  sorularak en sonda.

## 12. Aşamalar (plan bunları ayrı görevlere böler)
1. Çekirdek sözleşmesi: `kullanim.py`, belge kayıt/yükleme + vektör arayüzü, eşdeğerlik testi (Streamlit aynen çalışır).
2. Django iskeleti, ayarlar, özel kullanıcı modeli, allauth headless (kodla doğrulama/sıfırlama), hesap silme, testler.
3. Sohbet + mesaj + Procrastinate + soru akışı + kota + kullanım kaydı.
4. Belge yükleme + ortak içerik + pgvector + belge işi.
5. Bildirim modelleri, yönetim paneli, temizlik işleri, Docker compose, yedek betiği, `check --deploy`.

## 13. Builder'a bırakılanlar
- Uygulama içi isimlendirme ayrıntıları, sayfalama biçimi, admin ekran düzeni.
- Hız sınırı rakamları (makul varsayılan; ayardan değişir).
- Embedding boyutu `.env`'deki EMBED_MODEL'e göre (text-embedding-3-small = 1536).

## 14. Claude'un verdiği kararlar (Erdem okurken kontrol etsin)
- E-posta doğrulama/şifre sıfırlama bağlantı değil 6 haneli kod.
- Soru hakkı: her gönderim 1; hata iade; ilk varsayılan 300 soru + 30 belge / ay.
- Django 5.2 LTS (6.0 değil).
- Silinen sohbet/içerik 30 gün sonra kalıcı temizlenir.
- Ortak içeriğin işleme maliyeti ilk yükleyene yazılır.
- Kullanıcıya maliyet (dolar) gösterilmez, sadece kalan soru hakkı.
