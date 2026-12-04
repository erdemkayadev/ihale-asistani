# Günlük güncelleme hattı — tasarım

Tarih: 2026-12-03. Erdem'in kararları: `2026-12-02-gunluk-hat-kararlar.md` (bu belge onların üzerine yazıldı).

## Niyet ve neden

Bülten verisi elle güncelleniyor. Son bülten 27 Kasım 2026; her gün biraz daha eskiyor. Erdem'in şartı: "EN ÖNEMLİSİ
sistem her gün güncel kalmalı". Kullanıcı açık ilanları kaçırırsa ya da geçen haftanın sonuçlarını göremezse ürün
işe yaramaz. Bu hat, bülten ve mevzuatın sunucuda kendiliğinden güncellenmesini sağlar; bozuk veriyi canlıya
sokmadan, her çalışmayı kaydederek ve sorun çıkınca Erdem'e haber vererek.

## Hedefler

1. Bülten her iş günü kendiliğinden indirilsin, okunsun, kontrolden geçsin, canlıya girsin.
2. Mevzuat metni değişince fark edilsin; etkilenen kurallar kapansın ve Erdem haberdar olsun.
3. Bozuk veri canlıya ASLA girmesin; girmediği de kullanıcıya/Erdem'e bildirilsin.
4. Takvime bağlı işler (yeni eşik tebliği, yeni R katsayısı, yeni yılın bayram tablosu) zamanı gelince hatırlatılsın.
5. Her çalışmanın kaydı tutulsun; yönetim panelinden görülebilsin.

## Hedef olmayanlar

- Kurul kararları. Kaynağı otomatik çekilemiyor (Cloudflare + kota). Hat bunu kapsamaz; kararlar elle yüklenir.
- EKAP tarama, doğrudan temin, yasaklı firma. Ayrı işler.
- Yeni veri kaynağı eklemek. Hat bugünkü iki kaynağı (bülten, mevzuat) güncel tutar.

## Anti-hedefler (teknik olarak çalışsa bile başarısızlık sayılır)

- Bozuk ya da eksik bültenin sessizce canlıya girmesi.
- Hattın çökmesi ve kimsenin günlerce fark etmemesi.
- Erdem'in haberi olmadan OpenAI'ye para harcanması.
- Bir dosyanın kontrolden geçememesi yüzünden bütün günün verisinin durması (Erdem kararı: diğerleri girsin).

## Kısıtlar

- Sunucu: Veridyen gnCloud S-5 (4 çekirdek, 8 GB RAM, 160 GB NVMe, Ubuntu 24.04, İstanbul/MARS). 2026-12-03'te alındı.
- Her şey Docker'da (`docker/compose.yml`). Hat ayrı bir işçi olarak aynı derlemeye girer.
- Günlük gömme (embedding) maliyeti sınırı $0,25 (Erdem). Aşılırsa durur ve sorar.
- Bülten kaynağı: `ekap.kik.gov.tr/ekap/ilan/bultenindirme.aspx` (giriş yok, bot koruması yok, istekler arası 3 sn).
- Mevzuat kaynağı: `kik.gov.tr` katalog.
- E-posta: Veridyen'in dışarı SMTP izni henüz TEYİT EDİLMEDİ. İki yol tasarlandı (aşağıda).

## Yaklaşımlar

Kontrol kapısının nereye konacağı tek gerçek mimari seçimdi.

**A) Ayrı bekleme tabloları.** PDF'ler PostgreSQL'de ayrı bir şemaya yazılır, kontroller SQL ile çalışır, geçenler
canlı tabloya kopyalanır. Gerçek tablo üzerinde kontrol imkânı verir; ama bütün tabloların ikinci kez tanımlanması
ve ileride her şema değişikliğinin iki yerde yapılması gerekir.

**B) Bellekte kontrol (SEÇİLDİ — benim kararım, Erdem onayladı).** `bulten.bulteni_oku` zaten PDF'i okuyup kayıtları
bellekte döndürüyor. Kayıtlar canlıya yazılmadan önce kontrolden geçirilir; geçerse `veri.dosyayi_yaz` çağrılır,
geçmezse hiç çağrılmaz ve sebep kaydedilir. Kontrollerimizin hepsi kayıt listesi üzerinde yapılabiliyor; geçmişle
karşılaştırma için veritabanına tek sorgu yeter. `veri.dosyayi_yaz`'ın "kayıtlar + işlendi işareti tek işlem"
yapısına hiç dokunulmaz, sadece önüne bir kapı konur.

**C) Yaz-kontrol-geri al.** Canlı tabloya işlem içinde yazılır, kontroller çalışır, bozuksa geri alınır. Kontroller
gerçek veri üzerinde çalışır; ama işçi tam o anda çökerse yarım veri riski var ve kontrol boyunca tablolar kilitli
kalır.

A gereksiz bakım yükü, C gereksiz risk getiriyordu. B seçildi.

## Erdem'in verdiği kararlar

- Hat, API'nin iş kuyruğunda (procrastinate) ayrı bir "hat" işçisinde zamanlanmış görev olarak çalışır.
- Günde üç deneme: 20:00, 23:00, 07:00 (İstanbul).
- Kontrol kapısı DOSYA bazında: reddedilen dosya canlıya girmez, aynı çalışmadaki diğer dosyalar girer, eksik kalan
  dosya Erdem'e bildirilir.
- Mevzuat yeniden dizinleme otomatik, günlük sınır $0,25; üstündeyse durur ve sorar.
- Kaldığı yerden devam eder (kapalı kalınan günleri toplar).

## Tasarım

### Çalışma akışı

Her tetiklemede sırayla:

1. **Bülten** (model yok, $0). Son işlenmiş bülten tarihinden bugüne kadarki iş günleri için, 4 tür (Mal, Hizmet,
   Yapım, Danışmanlık) x (ilan + sonuç): indir -> oku -> KONTROL KAPISI -> geçerse canlıya yaz.
2. **Mevzuat** (günde bir kez, ilk başarılı çalışmada). Katalog taranır; yeni ya da metni değişmiş belge varsa
   indirilir, metne çevrilir, maliyet tahmini çıkarılır, sınır altındaysa dizinlenir.
3. **Kural kontrolü.** Mevzuat değiştiyse kural kanıtları yeniden denetlenir; kapanan kural varsa kaydedilir.
4. **Takvim uyarıları.** Tarihi yaklaşan ama karşılığı yüklenmemiş belgeler kontrol edilir.
5. **Özet.** Çalışma kaydedilir; sorun varsa e-posta gönderilir.

Bir adım hata verirse sonraki adımlar yine çalışır; her adımın sonucu ayrı kaydedilir.

### Kontrol kapısı (`bulten_kapi.py`, yeni dosya)

`kontrol(bilgi, kayitlar, gecmis) -> (gecti: bool, sebepler: list[str])`. Saf fonksiyon; veritabanına kendisi
bakmaz, geçmiş doluluk oranları parametre olarak verilir (testlenebilirlik).

Kontroller:

1. **Dosya adı / içerik uyumu.** `BULTEN_27112026_MAL.pdf` içeriği "Mal" demeli. (Bugün `bulten.py`'de var, buraya taşınır.)
2. **Bülten tarihi uyumu.** Dosya adındaki tarih ile `bilgi["bulten_tarihi"]` aynı olmalı.
3. **Kayıt sayısı sıfır değil.** PDF açıldı ama hiç kayıt okunamadıysa okuyucu bozulmuş olabilir.
4. **Zorunlu alanlar.** Her kayıtta `ikn`, `bulten_tarihi`, `tur`, `ilan_turu` dolu olmalı. Biri bile boşsa red.
5. **Çift kayıt yok.** Dosya içinde aynı `(ikn, sira)` iki kez geçmemeli.
6. **Doluluk oranı düşüşü.** Her alan için, aynı tür ve aynı tablodaki son 3 ayın doluluk oranı ile bu dosyanınki
   karşılaştırılır. Geçmişte >= %90 dolu olan bir alan bu dosyada < %50 ise red. Bu kontrol SADECE dosyada en az
   20 kayıt varsa uygulanır (tek kayıtlık bültende oran anlamsız).
7. **İl değerleri** (ilan tablosu). 81 il listesinde olmayan il değeri varsa red.

**Eşik gerekçesi:** Tek bülten 1 ile 1.337 kayıt arasında değişiyor (2026-09'dan bugüne ölçüldü), bu yüzden "kayıt
sayısı makul mü" diye bakmak işe yaramaz. Asıl sinyal doluluk oranı: yüklenici alanı aylardır %100 doluyken birden
%40'a düşerse okuyucu bozulmuştur. %90 -> %50 aralığı bilerek geniş; amaç gerçek bozulmayı yakalamak, normal
dalgalanmayı reddetmemek.

**Reddedilen dosya:** canlıya yazılmaz, "işlendi" işareti konmaz (sonraki çalışmada yeniden denenir), PDF diskte
kalır, sebep kaydedilir ve e-postaya girer. Aynı dosya 3 kez üst üste reddedilirse e-postada ayrıca vurgulanır
(okuyucu düzeltilmeden geçmeyecek demektir).

### Mevzuat adımı

Mevcut betikler sarmalanır: `mevzuat_indir.metinleri_yenile()` -> değişen belge varsa `mevzuat_yukle.belgeleri_yaz()`
-> `mevzuat_yukle.dizinle()`.

**Maliyet kapısı:** dizinlemeden ÖNCE, yeniden gömülecek parça sayısı x ölçülmüş birim maliyet ile tahmin çıkarılır
(5.761 parça = $0,036 ölçümünden). Tahmin $0,25'i aşıyorsa dizinleme YAPILMAZ; metin yüklenir, parçalar
"dizinlenmemiş" kalır, Erdem'e "şu kadar tutuyor, onayın lazım" e-postası gider. Onay elle verilir
(`python mevzuat_yukle.py --onayli`).

**Kural sürümü.** Mevzuat metni değişince `kural_surumu` kaydı (API veritabanında tek satır: sayı + tarih) artırılır.
Çalışan süreçler (web, soru işçileri) her istekte bu sayıya bakar; değişmişse `kurallar.etkin_kurallar(yenile=True)`,
`esik.degerler(yenile=True)` ve `sinir.r_degerleri(yenile=True)` çağrılır. Böylece yeniden başlatma gerekmez
(Erdem kararı).

**Kapanan kural.** `kurallar.kural_durumu` ile her kuralın kanıtı yeniden denetlenir. Kapanan kural varsa e-postanın
konu satırına uyarı girer: kapalı kural kullanıcıya hesap yapmaz, "yeniden kontrol ediliyor" der.

### Takvim uyarıları

Model çağırmaz, $0. Her gün kontrol edilir:

- **Eşik tebliği:** 1 Şubat'a 20 günden az kaldıysa ve yeni dönemin tebliği yüklü değilse uyar. (Tutarlar dönem
  dışındaysa `esik.py` zaten rakam vermiyor; uyarı bunun öncesinde gelmeli.)
- **R katsayısı:** Şubat ayındaysak ve o yılın KİK kararı yüklü değilse uyar. (Erdem elle indiriyor.)
- **Diyanet bayram tablosu:** İçinde bulunduğumuz yıl + 1 yıl `sureler.DIYANET_BAYRAM`'da yoksa uyar.

### Çalışma kaydı

Yeni Django uygulaması `hat`, tek model `HatCalismasi`:

- `baslangic`, `bitis`, `tetikleyici` (zamanli / elle)
- `durum`: basarili / uyarili / hatali
- `bulten_ozet`: JSON — indirilen dosya sayısı, okunan, reddedilen (dosya adı + sebep), yazılan kayıt sayısı
- `mevzuat_ozet`: JSON — değişen belge, dizinlenen parça, tahmini maliyet, onay bekleyen var mı
- `kural_ozet`: JSON — kapanan kural listesi
- `takvim_uyarilari`: JSON
- `hata`: metin (varsa)

Panelde (`/yonetim/`) listelenir. Erdem son çalışmaları, reddedilen dosyaları ve kapanan kuralları buradan görür.

### E-posta özeti

Günde bir (son çalışmadan sonra, 07:00). Konu satırı duruma göre:

- Sorun yoksa: `[ihale] Günlük özet — 3 bülten, 412 kayıt`
- Sorun varsa: `[ihale] UYARI — 1 bülten reddedildi, 2 kural kapandı`

Gövdede: hangi bültenler girdi, hangisi neden reddedildi, mevzuatta ne değişti, kapanan kural var mı, takvim
uyarıları, onay bekleyen maliyet.

**Gönderim yolu (SMTP teyidi bekleniyor):**

- **Yol 1 (tercih):** Veridyen sunucusundan doğrudan SMTP (isimtescil hesabının SMTP'si üzerinden). Günde 1-2
  e-posta; Veridyen sözleşmesindeki "toplu mail yasağı" kapsamına girmez.
- **Yol 2 (SMTP kapalıysa):** Brevo benzeri bir servisin ücretsiz katmanı (günde birkaç yüz e-posta bedava),
  API anahtarıyla HTTPS üzerinden. Sunucudan SMTP portu gerekmez.

Django'nun e-posta ayarı tek yerden (`ayarlar/uretim.py`) geldiği için iki yol arasında geçiş tek ayar değişikliği.
**Erdem'e sorulacak:** destek ekibinin cevabı. Tasarımın geri kalanı bu cevaptan bağımsız.

### Zamanlama ve kaldığı yerden devam

`sunucu/isler.py`'ye üç `@app.periodic` görev eklenir (20:00, 23:00, 07:00; `tzinfo="Europe/Istanbul"`), hepsi aynı
işi çağırır. İş, başında "bugün zaten başarıyla tamamlanmış mı" diye bakar; tamamlanmışsa hiçbir şey yapmaz.
Böylece üç deneme, "ilk başaran kazanır" mantığıyla çalışır.

Bülten adımı her zaman son işlenmiş tarihten bugüne bakar; sunucu birkaç gün kapalı kalsa bile eksikleri toplar.
`bulten_indir.py`'nin "bülten yok" günlerini işaretleyen `_bulten_yok.json` mantığı korunur.

**Aynı anda iki çalışma olmasın:** procrastinate kuyruğunda `hat` kuyruğu tek işçiyle çalıştırılır
(`--concurrency 1`), ayrıca iş başında PostgreSQL danışma kilidi (advisory lock) alınır.

### Kaynak kullanımı

Bülten okuma işlemci yoğun. Hat işçisi tek süreç olarak çalışır ve soru/belge işçileriyle aynı makineyi paylaşır;
4 çekirdekli sunucuda sorun beklenmiyor. Hat çalışırken kullanıcı sorusu yavaşlamasın diye hat işçisi düşük
öncelikle (`nice`) başlatılır.

## Uygulayıcıya bırakılanlar

- `bulten_indir.py` ve `bulten.py`'nin `if __name__ == "__main__"` bloklarının fonksiyona dönüştürülmesi (komut
  satırı kullanımı korunur).
- `HatCalismasi` modelinin tam alan tipleri ve panel görünümü.
- Doluluk oranı geçmişini getiren sorgunun biçimi (tek sorgu, `/* sira: kume */`).
- E-posta gövdesinin tam metni.
- Testlerin düzeni (kontrol kapısı saf fonksiyon olduğu için model çağırmayan testlerle kapsanır).

## Bilinen eksikler / ertelenenler

- Kurul kararları hatta yok (kaynak alınamıyor).
- Yasaklı firma (Resmî Gazete) hatta yok; ayrı iş.
- `firma.ad_tablosu` her işçide 613 MB tutuyor ve 8 sn'de kuruluyor; hat bunu değiştirmez. PostgreSQL trigram
  indeksine taşınması ayrı iş.
- Bülten PDF arşivi (12 GB) sunucuya taşınmaz; sunucu sıfırdan biriktirir. Geçmiş PDF gerekirse yeniden indirilir.
