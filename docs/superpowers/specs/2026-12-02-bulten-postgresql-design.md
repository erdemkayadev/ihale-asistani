# Bülten verisinin PostgreSQL'e taşınması — tasarım

Tarih: 2026-12-02. Durum: Erdem onayladı (2026-12-02; A, beş katmanlı fark avcısı, 2 hafta gölge, kesin sıralama).
İlgili: CLAUDE.md "Veritabanı ve altyapı" (C seçeneği adım 4), `2026-12-02-gunluk-hat-kararlar.md` (hat bundan sonra).

## 1. Amaç ve neden
KİK bülten verisi (`ihaleler.db`, SQLite: 465.011 sonuç + 171.997 ilan satırı) PostgreSQL'e taşınır.
Erdem: "bu adım kritik, profesyonel ve hatasız". Sebepler:
- Günlük güncelleme hattı bu veriye YAZACAK; SQLite'a yazıp sonra taşımak işi iki kez yaptırır.
- Sunucuda tek veritabanı: tek yedek, tek bağlantı, salt-okunur dosya bağlama yok.
- Bildirimler (rakip kazandı, takip edilen ihalenin sonucu) bülten verisiyle API verisini birleştirir: aynı veritabanında.
Erdem'in daha önceki kuralı (2026-11-30): "iki DB yan yana, bütün araçlar aynı sorularla karşılaştırılır, rakamlar
BİREBİR aynı olunca SQLite bırakılır."

## 2. Hedefler / hedef olmayanlar / anti-hedefler
Hedefler
- Bülten tabloları API veritabanında (`ihale_api`), ayrı `bulten` şemasında (Erdem: A).
- Çekirdek (`veri.py` ve onu kullananlar) PostgreSQL'den okur ve yazar; Django'yu bilmez (düz psycopg).
- Geçiş süresince iki kaynak yan yana: `VERI_KAYNAGI=sqlite|postgres`.
- Kanıt testi: bütün araçlar binlerce kombinasyonla iki kaynakta koşulur, çıktılar KARAKTERİ KARAKTERİNE aynı.
- Taşıma betiği tekrar çalıştırılabilir, satır sayısı + tablo parmak izi doğrular.
- `bulten.py` (ve ileride günlük hat) PostgreSQL'e yazar.

Hedef olmayanlar
- Tarih sütunlarını gerçek DATE/TIMESTAMP tipine çevirmek (bugün ISO metin; sıralama ve karşılaştırma doğru çalışıyor).
  Tip değişikliği kanıt testini zorlaştırır; ayrı iş.
- Tutarları NUMERIC'e çevirmek (kaynak zaten REAL; NUMERIC'e çevirmek kuruş temsilini değiştirir). Ayrı iş.
- Günlük güncelleme hattı (sonraki proje). Mevzuat veritabanının (`ihale`) birleştirilmesi.
- Araçların mantığını değiştirmek / iyileştirmek. Bu iş SADECE taşıma; davranış aynı kalır.

Anti-hedefler (çalışsa bile başarısızlık)
- Herhangi bir aracın herhangi bir girdide iki kaynakta farklı sonuç vermesi (sayı, sıra, satır, metin).
- Sessiz veri kaybı: taşımada eksik/fazla satır, NULL'ın boş metne ya da 0'a dönmesi, kayan nokta değişmesi.
- SQLite'ın kanıt testi geçmeden bırakılması ya da geri dönüş yolunun kapanması.
- Mevcut testlerin (kural/mevzuat/firma yerel testleri, toplu_kontrol, API testleri) bozulması.
- Bağlantı sızıntısı / her sorguda yeni bağlantı açılması (yavaşlık).

## 3. Kısıtlar
- PostgreSQL 18 + pgvector, Docker `ihale-pg` (127.0.0.1:5433). API veritabanı `ihale_api` zaten orada.
- Python 3.13, psycopg 3 (kurulu), `psycopg_pool` (eklenecek).
- OpenAI maliyeti: taşıma ve kanıt testi $0 (model yok). Taşıma sonrası `veri_testi.py` (~$0,02, Luna) Erdem'e sorulup
  bir kez koşulur.
- Kodda her satıra kısa Türkçe açıklama; `.env`, `*.db` commit edilmez; `ihaleler.db` taşıma öncesi yedeklenir.

## 4. Yaklaşımlar
- Yer: **A) `ihale_api` içinde `bulten` şeması (seçilen, Erdem)** / B) mevzuat veritabanı `ihale` (API ile köprü
  gerekir) / C) Django modelleri (çekirdek Django'ya bağımlı olur, Streamlit ve testler bozulur — elendi).
- Türkçe arama: **önceden hesaplanmış sütunlar (seçilen)** / PostgreSQL'de aynı fonksiyonu PL/pgSQL ya da plpython ile
  yeniden yazmak (iki ayrı kod = farklılık riski; plpython güvenlik ve kurulum yükü). Önceden hesaplama aynı Python
  fonksiyonunu kullandığı için iki kaynakta BİREBİR aynı sonucu garanti eder ve indekslenebilir (pg_trgm).
- Geçiş: **anahtarla yan yana çalışma + kanıt testi (seçilen)** / tek seferde geçiş (geri dönüş zor, fark görülemez).

## 5. Kararlaştırılan yapı

### 5.1 Şema (`ihale_api` veritabanı, `bulten` şeması)
Tablolar `ilanlar`, `sonuclar`, `islenen_dosyalar` SQLite'takiyle AYNI sütunlar ve aynı birincil anahtar
(ilan/sonuç: `bulten_tarihi, tur, ilan_turu, sira`; islenen_dosyalar: `dosya`). Veri denetimi (builder, gerçek veri):
her sütunda tek tip + NULL, boş metin YOK (eksik hep NULL), NUL/kontrol karakteri yok, NaN/sonsuz/−0.0 yok, sayılar
< 2^53, tarih biçimleri tekdüze -> tip eşlemesi güvenli; taşıma betiği bunları yine de doğrular. Tip eşlemesi (kayıpsız):
| SQLite | PostgreSQL | Not |
|---|---|---|
| TEXT | `text COLLATE "C"` | bayt sırası = SQLite sıralamasıyla aynı (Türkçe dil sıralaması DEĞİL) |
| INTEGER | `bigint` | |
| REAL | `double precision` | IEEE 754 çift, SQLite REAL ile bit bit aynı |
Ek (türetilmiş) sütunlar — yazılırken `veri.py`'deki AYNI Python fonksiyonlarıyla doldurulur, uygulama yazmaz:
- `ilanlar`: `idare_arama`, `konu_arama`, `idare_kucuk`, `usul_kucuk`
- `sonuclar`: `idare_arama`, `konu_arama`, `yuklenici_arama`, `idare_kucuk`, `usul_kucuk`
(`*_arama` = `arama_metni(x)`, `*_kucuk` = `tr_kucuk(x)`; NULL kaynak -> NULL).
İndeksler: SQLite'taki dördü + `ilan_turu`, `bulten_tarihi`, `idare_kucuk`; `*_arama` için pg_trgm GIN (LIKE '% x%' hızı).
Şema kurulumu: `veri_pg_sema.sql` (tekrar çalıştırılabilir, `IF NOT EXISTS`); Django migration'ı DEĞİL (çekirdeğin şeması).

### 5.2 `veri.py` (tek değişen katman)
- `KAYNAK = os.getenv("VERI_KAYNAGI", "sqlite")` (kanıt testi geçince varsayılan `postgres` olur).
- `baglan()` SQLite için aynen kalır (denetim.py, taşıma betiği kullanır).
- PostgreSQL: süreç başına `psycopg_pool.ConnectionPool` (min 1, max 4, `search_path=bulten`), adres `.env`'den
  (`API_VERITABANI_URL` ya da `PG_URL` sunucusunda `ihale_api` — Django ayarıyla aynı kural).
- `sorgu(sql, parametreler)`: SQL tek biçimde yazılır (SQLite biçimi `?`); PostgreSQL'de `?` -> `%s` çevrilir. SQL
  metninde düz `%` ve `?` dizgi içinde kullanılmaz (testle korunur; LIKE kalıpları hep parametre).
- `ifade(ad)` yardımcısı: araçlar SQL'de fonksiyon yerine bunu kullanır.
  `veri.ARAMA("konu")` -> SQLite: `arama_metni(konu)`, PostgreSQL: `konu_arama`;
  `veri.KUCUK("idare")` -> SQLite: `tr_kucuk(idare)`, PostgreSQL: `idare_kucuk`.
- `kayitlari_yaz`, `islenmis_mi`, `islendi_isaretle`: iki kaynakta; PostgreSQL'de türetilmiş sütunlar da yazılır, toplu
  yazım tek işlemde (`executemany` / COPY), hata olursa hiçbiri yazılmaz.

### 5.3 SQL'deki sinsi farklar ve kuralları (kanıt testi her birini ayrıca dener)
1. Türkçe fonksiyonlar: §5.2 `ARAMA`/`KUCUK` (araclar.py:113-134, firma.py:84 ve 160-200 aralığı).
2. NULL sırası (ve sırasız sorgu): SQLite ASC'de NULL başta, DESC'de sonda; PostgreSQL tersi. Her `ORDER BY` açık yazılır
   (`NULLS FIRST/LAST`), SQLite davranışı korunur. (araclar.SIRALAMA zaten `NULLS LAST` yazıyor.)
3. Eşit sıra ve SIRASIZ sorgu (Erdem onayı: bir kerelik davranış değişikliği kabul): satır sırası sonuca etki eden
   HER sorguya kesin sıra konur — `ORDER BY` olanlara sonda birincil anahtar; olmayanlara (firma.py:52 `ad_tablosu`,
   firma.py:54/165 ve `_ihale_illeri`, kalite.py/bulten_ozet.py `GROUP BY`) açık `ORDER BY`. Anlamlı kurallar:
   listeler en yeni önce, eşitse birincil anahtar; firmanın il/iş türü eşitliğinde EN SON SÖZLEŞMESİNİN il/türü
   (`Counter.most_common` yerine açık kural: sayı büyük olan, eşitse en son sözleşme tarihi, eşitse ad sırası).
   Bu değişiklik ÖNCE SQLite'ta yapılır (aşama 1): değişen örnekler Erdem'e gösterilir, ücretsiz testler + `veri_testi`
   (~$0,02, Erdem onayıyla) koşulur; kanıt testi bu yeni KESİN davranışa karşı yapılır. İstatistikler (oran, indirim,
   adet) değişmez; sadece eşitlikteki seçimler değişir.
4. LIKE: SQLite ASCII'de harf duyarsız, PostgreSQL duyarlı. Bütün LIKE kalıpları küçük harf olmalı (aranan sütunlar
   zaten küçük). Kanıt testi büyük harfli girdileri ("ANKARA", "Temizlik") ayrıca dener.
5. Bölme: SQLite sıfıra bölmede NULL, PostgreSQL hata. Bugünkü tek bölme (bulten_ozet.py) payda > 0 süzgeçli, güvenli;
   statik tarayıcı (§5.8 K1) yeni korumasız bölmeyi yasaklar.
5b. Mantıksal değer ve tür: `SUM(x IS NULL OR x = '')` (kalite.py) PostgreSQL'de geçersiz; sayısal sütunu '' ile
   karşılaştırmak hata. kalite.py `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` ve sütun tipine göre koşulla yeniden yazılır.
   `SUM(bigint)` PostgreSQL'de Decimal döner: SQL'de tamsayı toplamı `::bigint` ile, kanıt testi tipleri de karşılaştırır.
6. Alt sorgu takma adı: PostgreSQL'de `FROM (SELECT ...) AS t` (SQLite'ta da geçerli).
7. Metin karşılaştırma/sıralama: `COLLATE "C"` (5.1). `MAX(il)` gibi metin toplamaları bayt sırasıyla.
8. Tamsayı/ondalık: `COUNT` PostgreSQL'de bigint döner (Python int, aynı); `AVG` kullanılırsa numeric döner -> float'a
   çevrilir (bugün SQL'de AVG yok; hesaplar Python'da — kanıt testi tipleri de karşılaştırır).

### 5.4 Taşıma betiği (`bulten_tasi.py`)
1. `ihaleler.db`'yi yedekler (`ihaleler_yedek_<tarih>.db`); SQLite `PRAGMA integrity_check` = ok değilse durur.
2. Şemayı kurar; hedef tablolar boş değilse `--yeniden` verilmedikçe durur.
3. Tablo tablo 10.000'lik gruplarla kopyalar (türetilmiş sütunlar Python'da hesaplanır), tek işlemde.
4. Doğrulama (biri tutmazsa işlem geri alınır, çıkış kodu 1):
   - satır sayıları eşit; her sütun için NULL sayısı eşit; sayısal sütunların min / max eşit; toplamlar SQL'de DEĞİL
     Python'da `math.fsum` ile iki taraftan okunan değerler üzerinden (SQLite SUM(real) telafili, PostgreSQL düz toplar:
     35 trilyonluk toplamda ~3 TL fark — builder ölçümü);
   - HÜCRE HÜCRE: iki kaynak birincil anahtar sırasıyla okunur, her satırın her sütunu `repr` düzeyinde karşılaştırılır
     (NULL ile 0/boş, kayan noktanın son biti, Türkçe karakter); ilk 50 fark rapora;
   - tablo parmak izi: bütün satırlar birincil anahtar sırasıyla, her değer `repr` ile metne dökülüp SHA-256; iki kaynakta aynı;
   - türetilmiş sütunlar: her satırda yeniden hesaplananla aynı.
5. Sonuç raporu ekrana ve `bulten_tasi_rapor.txt`'ye.

### 5.5 Kanıt testi (`veri_kanit_testi.py`, ücretsiz, model yok)
Aynı süreçte iki kaynak (`veri` kaynak değiştirilerek) çalıştırılır; çıktılar `json.dumps(sort_keys=True)` ile
karşılaştırılır, ilk farkta ayrıntı basılır. Kapsam (hepsi deterministik üretilir, rastgele tohumu sabit):
- `araclar.kapsam()`;
- `sonuc_istatistigi`, `sonuc_listesi` (3 sıralama), `firma_siralamasi`, `acik_ihaleler`:
  81 il × 4 tür × usul (yok + her usul) kombinasyonlarının sabit tohumla seçilmiş ≥ 1.500'ü; veride en sık 200 konu
  kelimesi + 1-2 harfli kelimeler ("et", "su") + Türkçe karaktersiz yazımlar; idare/firma kelimeleri; tarih aralıkları
  (tam ay, ay sınırı, veride olmayan dönem); büyük harfli girdiler; hariç tutulan kelimeler;
- `firma.firma_profili`: en çok kazanan 200 firma + sabit tohumla 300 rastgele firma + il/konu/tür ipuçlu 100 çağrı;
  `firma.eslestir` 300 yazım; `firma.ad_tablosu()` tamamı;
- `bulten_ozet.py` ve `kalite.py` çıktıları.
Hedef: %100 aynı. Tek fark varsa geçiş YOK; fark incelenir, sebep bulunur, düzeltilir, yeniden koşulur.
Ayrıca: performans — her araç çağrısının PostgreSQL'deki süresi SQLite'ın 2 katını ya da 1 sn'yi aşmamalı (rapor).

### 5.6 Geçiş ve geri dönüş
1. Taşıma + kanıt testi + rastgele fark avı yeşil -> `VERI_KAYNAGI` varsayılanı `postgres`.
1b. GÖLGE DÖNEMİ (Erdem: 2 hafta): `VERI_GOLGE=1` iken her `veri.sorgu` PostgreSQL'den cevap verir ve AYNI sorgu
   arka planda SQLite'ta da çalışır; sonuçlar farklıysa (satır, sıra, değer) sorgu + iki sonuç `golge_farklar` tablosuna
   (bulten şeması) ve loga yazılır, e-posta/panel uyarısı (e-posta altyapısı hazırsa). Bu dönemde `bulten.py` İKİ kaynağa
   da yazar (tek işlem sırası: önce PostgreSQL, sonra SQLite; biri başarısızsa dosya işlenmiş sayılmaz) ki SQLite eskiyip
   sahte fark üretmesin. Gölge süreyi uzatmaz: SQLite sorgusu ayrı iş parçacığında, zaman aşımı 5 sn, kullanıcı beklemez.
   Bugün gerçek kullanıcı yok: gölge dönemi Erdem'in kendi kullanımı (Streamlit/API) + her gün bir simülasyon/kanıt
   testi koşusuyla beslenir. 2 hafta sıfır fark -> SQLite'a yazma durur, gölge kapanır.
2. Bütün ücretsiz testler + API testleri `postgres` ile; `veri_testi.py` (~$0,02) Erdem'e sorularak.
3. Gölge bittikten sonra `ihaleler.db` 30 gün yedek olarak kalır (salt okunur; `VERI_KAYNAGI=sqlite` ile geri
   dönülebilir; aradaki yeni bültenler bulten.py ile yeniden okunarak eklenir — PDF'ler geliştirme bilgisayarında).
4. 30 gün sonra Erdem onayıyla SQLite kodu (`baglan`, fonksiyon kayıtları) ve dosya kaldırılır.
5. Docker: `ihaleler.db` bağlaması compose'dan kalkar; sunucuya taşıma `pg_dump` ile (docker/README.md güncellenir).

### 5.7 API tarafı
- `kopru.son_bulten` bülten veritabanına ulaşamazsa (şema yok, havuz hatası) None döner ve loglar; cevabı ASLA
  `ic_hata`ya çevirmez (builder bulgusu: bugün iz hesabı try içinde, bir anlık kesinti başarılı cevabı hataya çevirirdi).
  Güven izi alanları cevaptan SONRA, ayrı korumalı blokta hesaplanır.
- Django `ihale_api` bağlantısı ile `veri.py` havuzu ayrı. API testlerinde `veri` havuzu KULLANILMAZ: sunucu/conftest.py
  autouse fixture `kopru.son_bulten`'i sahteler ve `VERI_KAYNAGI`'nı testte geçersiz bir kaynağa çeker ki bir test
  yanlışlıkla gerçek `ihale_api.bulten`'e bağlanamasın (bağlanmaya çalışan test patlar).
- `psycopg_pool` kök requirements.txt'e (Docker imajı) eklenir.

### 5.8 Sinsi fark avcısı (Erdem: "kapsamlı arama, bulucu ve çözücü sistem") — beş katman, hepsi $0
K1. Statik SQL tarayıcısı (`sql_tarayici.py`, pytest'in parçası): projedeki bütün SQL metinlerini bulur (veri.sorgu /
   execute çağrıları, SQL sabitleri) ve kuralları uygular: sonuca etki eden sıra için kesin `ORDER BY` (birincil anahtar
   ya da belgelenmiş anlamlı kural), sıralamada `NULLS FIRST/LAST`, korumasız bölme, SQL metninde düz `%`/`?` dizgisi,
   büyük harf içeren LIKE sabiti, SQLite'a özgü fonksiyon (`substr` dışı listeye göre), takma adsız alt sorgu, `SUM` /
   `AVG` tip dönüşümü yok, boolean toplama. İhlalde dosya:satır + kural. Yeni bulunan her sinsi fark buraya kural olur.
K2. Hücre hücre veri karşılaştırma (§5.4).
K3. Senaryolu kanıt testi (§5.5) — PostgreSQL tarafı İKİ KEZ koşulur (paralel plan farkıyla tekrar kararlılığı).
K4. Rastgele fark avı (`fark_avi.py`, Hypothesis): araç parametreleri için üreteçler (il: 81 il + Türkçe karaktersiz,
   büyük/küçük karışık, yazım hatalı, olmayan; konu: veriden kelimeler + 1-2 harf + rastgele Türkçe harf dizileri +
   noktalama; tür/usul: hepsi + geçersiz; tarih: ay sınırları, veride olmayan dönem, ters aralık; firma: veriden
   yazımlar + kısaltma varyantları). Her girdi iki kaynakta; fark -> Hypothesis otomatik EN KÜÇÜK örneğe indirger,
   `fark_avi_raporu.md`'ye: en küçük girdi, iki ham çıktı, benzediği bilinen kural (K1 sınıflayıcı). Süre/örnek sayısı
   ayarlı (varsayılan 20.000 örnek; gece koşusu 200.000). Bulunan her örnek kalıcı regresyon testine eklenir.
K5. Gölge okuma (§5.6 1b), 2 hafta.
"Çözücü": OTOMATİK DÜZELTME YOK (Erdem'e açıklandı: yanlış düzeltme sessizce başka yeri bozar). Sistem en küçük örnek
+ sınıf + ham çıktıları verir; düzeltme önce başarısız test, sonra kod, sonra K1'e yeni kural.

### 5.9 Diğer kapsam (builder bulguları)
- `kalite.py` ve `denetim.py` PostgreSQL'e taşınır (denetim `veri.baglan()` yerine kaynak bağımsız okuma).
- `bulten.py`: bir PDF'in kayıtları + "işlendi" işareti TEK işlemde (`veri.dosyayi_yaz(dosya, tablo, kayitlar, bilgi)`).
- Sunucuya veri: VPS ve canlı kullanıcı verisi henüz yok. Günlük hat gelene kadar `bulten.py` geliştirme bilgisayarında
  yerel PostgreSQL'e yazar; VPS ilk kurulumda `pg_dump -n bulten` / `pg_restore` (boş sunucu). Hat gelince sunucu
  kendisi yazar.

## 6. Test
- Birim (pytest, ücretsiz): `veri` yer tutucu çevirisi (`?` -> `%s`, dizgi içi `?`/`%` yasağı), `ARAMA`/`KUCUK`,
  türetilmiş sütun hesabı (NULL, Türkçe İ/I, noktalama), `kayitlari_yaz` iki kaynakta aynı satırı üretir, çakışmada günceller,
  yarıda hata olursa hiçbiri yazılmaz; NULL sırası ve sıfıra bölme kuralları küçük test tablosunda.
- Taşıma betiği: küçük örnek SQLite (bilinçli NULL, Türkçe, aşırı uç sayı, aynı anahtar) -> PostgreSQL -> doğrulama;
  bozuk kaynak (eksik satır, değişmiş değer) -> doğrulama YAKALAR (çıkış 1, işlem geri alınır).
- Kanıt testi (5.5) tam veriyle.
- Mevcut ücretsiz testlerin hepsi her iki kaynakla.
- Proje kuralı: zorlayıcı test ajanı (iki kaynakta fark avı: uç girdiler, Türkçe harfler, sıralama, büyük/küçük harf,
  sınır tarihleri) + kod inceleme ajanı.

## 7. Aşamalar
0. K1 statik SQL tarayıcısı (ilk iş: bugünkü bütün ihlalleri listeler = düzeltme iş listesi).
1. `veri.py` çift kaynak + `ARAMA`/`KUCUK` + kesin sıralama (anlamlı kurallar) + kalite.py SQL düzeltmesi SQLite'ta;
   değişen örnekler Erdem'e, ücretsiz testler + veri_testi (~$0,02, onayla).
2. PostgreSQL şeması + `veri.py` PostgreSQL yolu + birim testleri.
3. Taşıma betiği + doğrulama + testleri; gerçek veriyle taşıma (yedekten sonra).
4. Kanıt testi (K3) + rastgele fark avı (K4); fark kalmayana kadar.
5. Geçiş (varsayılan postgres), bulten.py çift yazım + tek işlem, gölge okuma (K5), denetim.py, kopru.son_bulten
   korumalı, Docker/README, CLAUDE.md; alt ajanlar.
6. (2 hafta sonra) gölge sıfır farkla kapanır, SQLite'a yazma durur; 30 gün sonra Erdem onayıyla SQLite kodu kalkar.

## 8. Builder'a bırakılanlar
- Grup boyutu, havuz boyutu ayrıntıları; rapor biçimi; kanıt testi kombinasyonlarının tam listesi (§5.5 alt sınırları
  sağlanarak).
