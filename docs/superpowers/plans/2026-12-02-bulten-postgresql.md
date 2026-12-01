# Bülten → PostgreSQL Taşıma — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bülten verisini (ihaleler.db) davranış farkı olmadan `ihale_api.bulten` şemasına taşımak; farkları beş katmanlı "sinsi fark avcısı" ile kanıtlamak; 2 haftalık gölge okumayla geçmek.

**Architecture:** Bütün SQL `veri.py`'den geçer; `VERI_KAYNAGI=sqlite|postgres` ile iki kaynak yan yana. Türkçe arama türetilmiş sütunlarla (aynı Python fonksiyonu). Önce sıralamalar SQLite'ta kesinleştirilir (bir kerelik onaylı davranış değişikliği), sonra PostgreSQL bu kesin davranışa karşı kanıtlanır.

**Tech Stack:** Python 3.13, sqlite3, psycopg 3 + psycopg_pool, PostgreSQL 18 (Docker ihale-pg, pg_trgm), pytest, hypothesis.

**Spec:** `docs/superpowers/specs/2026-12-02-bulten-postgresql-design.md` (bölüm numaraları ona göre; §5.3 sinsi farklar, §5.8 beş katman).

## Global Constraints
- OpenAI'ye istek giden test YOK. `veri_testi.py` (~$0,02) sadece Task 2 sonunda ve Task 8'de, Erdem'e SORULARAK.
- Kodda her satıra kısa Türkçe yorum; `.venv/Scripts/python.exe`; `PYTHONIOENCODING=utf-8`; yollar tırnaklı.
- `ihaleler.db` değiştiren her adımdan önce yedek: `cp ihaleler.db ihaleler_yedek_<tarih>.db`. `*.db`, `.env` commit yok.
- Tip eşlemesi: TEXT → `text COLLATE "C"`, INTEGER → `bigint`, REAL → `double precision`. Tarih/tutar tipi DEĞİŞMEZ.
- SQL tek biçimde yazılır (`?` yer tutucu); SQL metninde düz `%` ve dizgi içi `?` YOK (LIKE kalıpları hep parametre).
- Sonuca etki eden her sorguda kesin sıra (spec §5.3.3). Sıranın önemsiz olduğu sorgu SQL'inde açık işaret:
  `/* sira: kume */` (sonuç küme/sözlük olarak kullanılıyor ve anahtar tekil).
- Kesin sıra kuralları: listeler `bulten_tarihi DESC` (ya da mevcut kural) + sonda birincil anahtar
  `bulten_tarihi, tur, ilan_turu, sira`; firmanın il/iş türü eşitliğinde sayı büyük → eşitse en son `sozlesme_tarihi` →
  eşitse ad sırası (`Counter.most_common` kullanılmaz).
- Mevcut ücretsiz testler (kural_testi_yerel, mevzuat_testi_yerel, firma_testi, baglanti_testi, toplu_kontrol,
  `pytest testler`, `cd sunucu && pytest`) her görev sonunda geçer.
- PostgreSQL adresi: `API_VERITABANI_URL` yoksa `PG_URL` sunucusunda `ihale_api` (Django ayarıyla aynı kural); testler
  ayrı veritabanı `ihale_veri_test` kullanır (fixture kurar/siler).

## Review Focus
1. Büyük/küçük harf: "ANKARA", "Temizlik", "İZMİR" girdileri iki kaynakta aynı satırları getirir (SQLite LIKE ASCII duyarsız). (Task 5, 6)
2. Tekrar kararlılığı: aynı araç çağrısı PostgreSQL'de iki kez koşulunca birebir aynı (paralel plan). (Task 5)
3. Bölüm sınırı: bülten tarihi ay sınırında (31 Ocak / 1 Şubat) olan kayıtlar dönem süzgecinde iki kaynakta aynı. (Task 5)
4. Bülten veritabanına ulaşılamazken API cevabı `ic_hata`ya dönmez. (Task 7)
5. Gölge okumada SQLite yavaş/kilitliyse kullanıcı beklemez, fark sahte üretilmez. (Task 7)

---

### Task 1: K1 — Statik SQL tarayıcısı

**Files:** Create `sql_tarayici.py`, `testler/test_sql_tarayici.py`, `testler/sql_ihlal_taban.json`

**Interfaces:**
- Produces: `sql_tarayici.tara(yollar: list[str]) -> list[Ihlal]`; `@dataclass Ihlal: dosya: str, satir: int, kural: str, sql: str`.
  Kurallar (kural adları sabit): `siralama_yok` (SELECT çok satır döner, `ORDER BY` yok, `/* sira: kume */` yok; tek satır
  dönen `COUNT(*)`/`MAX`/`MIN` toplamaları hariç), `pk_esitlik_yok` (`ORDER BY` var ama `sira` ile bitmiyor ve
  `/* sira: kume */` yok), `nulls_yok` (`ORDER BY` NULL olabilen sütunda `NULLS FIRST/LAST` yok — NULL olamayanlar:
  birincil anahtar sütunları, `ikn`), `bolme` (`/` payda `NULLIF` ya da `> 0` süzgeci yok), `yuzde_soru` (SQL metninde
  `%` ya da dizgi içi `?`), `like_buyuk` (LIKE sabitinde büyük harf), `sqlite_fonk` (`tr_kucuk(`, `arama_metni(`,
  `ifnull(`, `group_concat(`, `julianday(`, `strftime(` SQL metninde), `takma_adsiz_alt_sorgu` (`FROM (SELECT ...)` sonrası
  takma ad yok), `bool_toplam` (`SUM(` içinde `IS NULL`/`=` karşılaştırması).
  SQL bulma: `ast` ile `veri.sorgu(`, `.execute(`, `.executemany(` çağrılarının ilk argümanındaki dizgi/f-string sabit
  parçaları + `SQL`/`_SQL` ile biten modül sabitleri; f-string'de değişken parçalar `{…}` olarak bırakılır.
- `sql_ihlal_taban.json`: bugünkü ihlaller (dosya, kural, sql başı); test "taban dışı yeni ihlal yok" der; Task 2–3 tabanı
  boşaltır, Task 8'de taban BOŞ olmalı.

- [ ] **Step 1: Başarısız testler** — her kural için bir pozitif ve bir negatif örnek (küçük sahte .py dosyası
  `tmp_path`'te): ör. `veri.sorgu("SELECT ikn FROM sonuclar WHERE tur = ?")` → `siralama_yok`;
  aynı + `/* sira: kume */` → ihlal yok; `"... ORDER BY bulten_tarihi DESC"` → `pk_esitlik_yok`;
  `"SELECT a / b FROM t"` → `bolme`; `"... LIKE 'A%'"` → `yuzde_soru` + `like_buyuk`;
  `"SELECT tr_kucuk(idare) ..."` → `sqlite_fonk`; `"SELECT k FROM (SELECT 1 AS k) WHERE k=1"` → `takma_adsiz_alt_sorgu`;
  `"SELECT SUM(x IS NULL) FROM t"` → `bool_toplam`; f-string `f"SELECT {alan} FROM t ORDER BY a, sira"` çözülür.
  Ve `test_projede_yeni_ihlal_yok`: `tara(<proje .py'leri, .venv/sunucu hariç>)` ⊆ taban.
- [ ] **Step 2:** `.venv/Scripts/python.exe -m pytest testler/test_sql_tarayici.py -q` → FAIL (modül yok).
- [ ] **Step 3:** Uygula; tabanı üret (`python sql_tarayici.py --taban-yaz`), çıktıyı oku: bu liste Task 2'nin iş listesi.
- [ ] **Step 4:** PASS. **Step 5:** Commit `SQL tarayıcısı (sinsi fark avcısı K1) + bugünkü ihlal tabanı`.

### Task 2: SQLite'ta kesin davranış (bir kerelik onaylı değişiklik)

**Files:** Modify `veri.py`, `araclar.py`, `firma.py`, `kalite.py`, `bulten_ozet.py`, `bulten.py`; Create `testler/test_kesin_siralama.py`, `siralama_farki.py` (rapor betiği, kalıcı değil → scratchpad)

**Interfaces:**
- Produces (veri.py): `ARAMA(sutun: str) -> str` ve `KUCUK(sutun: str) -> str` (bu görevde SQLite ifadesi döner:
  `arama_metni(x)` / `tr_kucuk(x)`; Task 3'te PostgreSQL sütun adı); `PK = "bulten_tarihi, tur, ilan_turu, sira"`;
  `dosyayi_yaz(dosya: str, tablo: str, kayitlar: list[dict], bilgi: dict) -> None` (kayıtlar + islenen_dosyalar TEK işlem).
- Produces (firma.py): `ad_tablosu()` sorgusu `sozlesme_tarihi` da çeker ve `ORDER BY sozlesme_tarihi DESC NULLS LAST, PK`;
  `_en_cok(sayac: Counter, son_tarih: dict) -> str | None` (sayı büyük → eşitse en son tarih → eşitse ad sırası).
- araclar.py: her `ORDER BY` sonuna `, {veri.PK}`; `NULLS` açık; SQL'deki `tr_kucuk(`/`arama_metni(` → `veri.KUCUK`/`ARAMA`;
  alt sorgulara takma ad; `/* sira: kume */` işaretleri sadece küme kullanımlarında.
- kalite.py: `SUM(CASE WHEN x IS NULL THEN 1 ELSE 0 END)` (sayısal) / `... OR x = ''` (metin) + `ORDER BY`;
  bulten_ozet.py `ORDER BY`.

- [ ] **Step 1: Başarısız testler** (`testler/test_kesin_siralama.py`, gerçek ihaleler.db üzerinde, model yok):
  `test_firma_esitlik_en_son_sozlesme` (`_en_cok(Counter({"Ankara": 2, "İzmir": 2}), {"Ankara": "2026-01-02", "İzmir": "2026-03-01"}) == "İzmir"`; eşit tarihte ad sırası);
  `test_ad_tablosu_tekrar_ayni` (`ad_tablosu.cache_clear()` ile iki kez hesapla, `json.dumps(sort_keys=True)` eşit);
  `test_sonuc_listesi_kesin_sira` (aynı çağrı iki kez aynı; `sonuc_listesi(konu="temizlik")["kayitlar"]` sırası `(bulten_tarihi DESC, PK)` ile tutarlı);
  `test_dosyayi_yaz_tek_islem` (ikinci kayıt hatalıysa ne kayıt ne işaret yazılır — geçici SQLite kopyasında);
  `test_tarayici_taban_bos_kume` (Task 1 tabanında `siralama_yok`/`pk_esitlik_yok`/`sqlite_fonk`/`bool_toplam`/`takma_adsiz_alt_sorgu` kalmadı).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Uygula. Değişiklikten ÖNCE `siralama_farki.py` ile eski davranışın çıktısını kaydet (sabit 300 araç
  çağrısı + `ad_tablosu` il/tür alanları), sonra yeniyle karşılaştır: değişen çağrı sayısı, değişen firma sayısı,
  10 örnek (eski → yeni). Sayısal istatistiklerde (adet, oran, indirim, ortanca) fark OLMAMALI — varsa dur, incele.
- [ ] **Step 4:** PASS + bütün ücretsiz testler + `toplu_kontrol` aynı + `firma_testi` geçer.
- [ ] **Step 5:** ERDEM'E SOR (proje kuralı, para): değişen örnekleri göster, `veri_testi.py` (~$0,02) onayı. Onaylı ise koş, 11/11 bekle.
- [ ] **Step 6:** Commit `Kesin sıralama ve SQLite'a özgü fonksiyonlar soyutlandı (davranış değişikliği Erdem onaylı)`.

### Task 3: PostgreSQL şeması ve `veri.py` PostgreSQL yolu

**Files:** Create `veri_pg_sema.sql`, `testler/conftest.py` (PG test veritabanı fixture'ı), `testler/test_veri_pg.py`; Modify `veri.py`, `requirements.txt` (`psycopg_pool==3.3.3`), `gelistirme_gereksinimleri.txt` (`hypothesis`)

**Interfaces:**
- Consumes: Task 2 `ARAMA`, `KUCUK`, `PK`, `dosyayi_yaz`.
- Produces (veri.py): `KAYNAK` (modül değişkeni; `kaynak_sec(ad: str)` testte değiştirir ve havuzu sıfırlar);
  `pg_adresi() -> str`; `_havuz()` (süreç başına `ConnectionPool(min_size=1, max_size=4)`, bağlantıda
  `SET search_path TO bulten`); PostgreSQL'de `sorgu` `?`→`%s` çevirir (dizgi sabiti içinde `?` yok varsayımı Task 1'le
  korunur), `ARAMA("konu")` → `konu_arama`, `KUCUK("idare")` → `idare_kucuk`;
  `turet(tablo: str, kayit: dict) -> dict` türetilmiş sütunları ekler (`*_arama` = `arama_metni`, `*_kucuk` = `tr_kucuk`,
  spec §5.1 listesi); `kayitlari_yaz`/`dosyayi_yaz` PostgreSQL'de türetilmişlerle yazar, tek işlem.
- `veri_pg_sema.sql`: `CREATE SCHEMA IF NOT EXISTS bulten; CREATE EXTENSION IF NOT EXISTS pg_trgm;` tablolar (spec §5.1
  tipleri, COLLATE "C"), indeksler (SQLite'takiler + `ilan_turu`, `bulten_tarihi`, `idare_kucuk`; `*_arama` GIN trigram).
  `veri.pg_sema_kur(db_adresi)` bu dosyayı çalıştırır.

- [ ] **Step 1: Başarısız testler** (fixture: `ihale_veri_test` veritabanını kurar, şemayı yükler, test sonunda siler;
  aynı küçük örnek kayıtlar hem geçici SQLite dosyasına hem PG'ye yazılır):
  `test_yer_tutucu` (`?`→`%s`); `test_turet` (NULL, "İZMİR İL SAĞLIK" → `" izmir il sağlık"`, noktalama);
  `test_iki_kaynak_ayni_satirlar` (aynı 30 kayıt; 6 örnek sorgu iki kaynakta `repr` eşit — NULL'lı sıralama dahil);
  `test_cakisma_gunceller`; `test_dosyayi_yaz_tek_islem_pg`; `test_like_buyuk_harf_ikisi_ayni` (küçük harfli kalıp);
  `test_sum_bigint_tipi` (tamsayı toplamı int döner); `test_havuz_tek_baglanti` (100 sorgu ≤ 4 bağlantı).
- [ ] **Step 2–4:** FAIL → uygula → PASS (+ SQLite kaynağıyla bütün ücretsiz testler).
- [ ] **Step 5:** Commit `veri.py PostgreSQL yolu, bulten şeması`.

### Task 4: K2 — Taşıma betiği ve hücre hücre doğrulama

**Files:** Create `bulten_tasi.py`, `testler/test_bulten_tasi.py`

**Interfaces:**
- Produces: `bulten_tasi.tasi(sqlite_yolu: str, pg_adresi: str, yeniden: bool = False) -> Rapor`;
  `bulten_tasi.dogrula(sqlite_yolu, pg_adresi) -> Rapor`; `@dataclass Rapor: tamam: bool, satirlar: dict, farklar: list[str]`.
  Doğrulama (spec §5.4): satır sayısı; sütun başına NULL sayısı; sayısal min/max; `math.fsum` toplamları iki taraftan
  okunan değerlerle; HÜCRE HÜCRE `repr` karşılaştırma PK sırasıyla (ilk 50 fark); türetilmiş sütunlar yeniden hesapla eşit;
  `PRAGMA integrity_check`. Taşıma tek işlem; doğrulama başarısızsa geri alınır. CLI: `python bulten_tasi.py [--yeniden]`
  önce `ihaleler_yedek_<tarih>.db` yedeği alır, raporu `bulten_tasi_rapor.txt`'ye yazar, başarısızsa çıkış 1.

- [ ] **Step 1: Başarısız testler** (küçük SQLite örneği: NULL'lar, Türkçe, 1e15 sayı, 0.1+0.2 gibi kayan nokta):
  `test_tasi_dogrula_tamam`; `test_eksik_satir_yakalanir`; `test_degismis_hucre_yakalanir` (PG'de bir değeri 1 ulp
  değiştir → fark raporunda); `test_null_bos_ayri` (NULL ↔ '' değişimi yakalanır); `test_dolu_hedef_yeniden_yoksa_durur`;
  `test_hata_olursa_geri_alinir`.
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5:** Gerçek veri: `python bulten_tasi.py` (yedek alınır) → rapor `tamam`; 465.011 / 171.997 / islenen satır sayıları raporda.
- [ ] **Step 6:** Commit `Bülten taşıma betiği + hücre hücre doğrulama (K2); gerçek veri taşındı`.

### Task 5: K3 — Senaryolu kanıt testi

**Files:** Create `veri_kanit_testi.py` (CLI + pytest'ten çağrılabilir `kanit(n_kombinasyon, n_firma) -> Sonuc`), `testler/test_veri_kanit.py` (küçük örneklemle hızlı sürüm)

**Interfaces:**
- Consumes: `veri.kaynak_sec`.
- Produces: her çağrı `(ad, parametreler)` için iki kaynakta çıktı → `json.dumps(sort_keys=True, ensure_ascii=False, default=repr)`;
  PostgreSQL tarafı İKİ kez (tekrar kararlılığı). Kapsam spec §5.5 (≥ 1.500 kombinasyon sabit tohum 20261202, 200+300 firma,
  100 ipuçlu profil, 300 `eslestir`, `ad_tablosu`, `kapsam`, kalite.py/bulten_ozet.py çıktıları) + Review Focus 1 ve 3 girdileri.
  Süre ölçümü: PostgreSQL süresi > 2× SQLite ve > 1 sn olan çağrılar raporda (başarısızlık değil, uyarı; çok yavaşsa indeks).
  Çıktı: `veri_kanit_raporu.txt` (özet + ilk 20 fark tam ayrıntıyla).
- [ ] **Step 1:** `test_veri_kanit.py`: 150 kombinasyon + 30 firma örneklemle `farklar == []` ve `pg_tekrar_farki == []` (gerçek ihale_api.bulten; şema yoksa skip).
- [ ] **Step 2:** Koş → fark varsa her biri: sebep (spec §5.3 hangi kural), önce başarısız birim testi (test_veri_pg.py), düzelt, K1'e kural (gerekiyorsa).
- [ ] **Step 3:** Tam koşu `python veri_kanit_testi.py` → 0 fark, 0 tekrar farkı.
- [ ] **Step 4:** Commit `Kanıt testi (K3): 0 fark`.

### Task 6: K4 — Rastgele fark avı (Hypothesis)

**Files:** Create `fark_avi.py`, `testler/test_fark_avi.py`, `testler/fark_avi_bulunanlar.py` (bulunan örnekler kalıcı regresyon)

**Interfaces:**
- Produces: hypothesis stratejileri `il_st`, `konu_st`, `tur_st`, `usul_st`, `donem_st`, `firma_st` (spec §5.8 K4 içerikleri;
  veriden örnekler `veri` üzerinden bir kez okunur); `@given` testleri her araç için iki kaynağı karşılaştırır;
  `settings(max_examples=int(os.getenv("FARK_AVI_ORNEK", "300")), derandomize=False, database=DirectoryBasedExampleDatabase(".hypothesis"))`.
  CLI: `FARK_AVI_ORNEK=20000 python -m pytest testler/test_fark_avi.py` ; bulunan farkta `fark_avi_raporu.md`'ye en küçük
  girdi + iki ham çıktı + `sinifla(fark) -> str` (bilinen kural adı ya da "bilinmiyor").
- [ ] **Step 1:** Testleri yaz (varsayılan 300 örnek, hızlı).
- [ ] **Step 2:** 20.000 örnekle arka planda koş; her bulunan fark → `fark_avi_bulunanlar.py`'ye sabit örnek (önce FAIL), düzelt, PASS.
- [ ] **Step 3:** 20.000 örnek 0 fark. Commit `Rastgele fark avı (K4) + bulunan örnekler`.

### Task 7: Geçiş: varsayılan PostgreSQL, gölge okuma (K5), çift yazım, API koruması

**Files:** Modify `veri.py`, `bulten.py`, `denetim.py`, `kalite.py`, `sunucu/sohbet/kopru.py`, `sunucu/conftest.py`, `docker/compose.yml`, `docker/README.md`, `CLAUDE.md`; Create `testler/test_golge.py`, `sunucu/testler/test_bulten_kesinti.py`

**Interfaces:**
- veri.py: varsayılan `KAYNAK="postgres"`; `VERI_GOLGE=1` iken `sorgu` PG'den döner, aynı sorgu SQLite'ta ayrı iş
  parçacığında (zaman aşımı 5 sn) koşar; sonuçlar farklıysa `bulten.golge_farklar(zaman, sql, parametreler, pg_ozet,
  sqlite_ozet)` tablosuna + `log.warning`. Zaman aşımı/hata fark sayılmaz (ayrı sayaç `golge_atlanan`). Kullanıcı yolu
  gölgeyi beklemez.
  `dosyayi_yaz` gölge döneminde (`VERI_CIFT_YAZIM=1`) önce PG sonra SQLite; SQLite başarısızsa PG işlemi geri alınır
  (dosya işlenmemiş sayılır, sonraki çalışmada tekrar).
- denetim.py: `veri.baglan()` yerine `veri.sorgu` (kaynak bağımsız).
- kopru.py: iz alanları (`son_bulten`, `cekirdek`) cevap yazımından ayrı `try`; hata → None + log; durum asla `ic_hata` olmaz.
- sunucu/conftest.py: autouse fixture `kopru.son_bulten` → sabit `"2026-11-27"`; `VERI_KAYNAGI` testte `"kapali"`
  (veri.sorgu çağrılırsa `RuntimeError("API testinde bülten veritabanı kullanılmaz")`).
- compose: `ihaleler.db` bağlaması kalkar; README: `pg_dump -n bulten` ile ilk yükleme.
- [ ] **Step 1: Başarısız testler:** `test_golge_fark_kaydedilir` (SQLite'ta bir satırı değiştir → `golge_farklar`'da 1 kayıt);
  `test_golge_ayni_kayit_yok`; `test_golge_yavas_sqlite_beklemez` (SQLite sorgusu 10 sn uyutulur → kullanıcı < 1 sn, `golge_atlanan` 1);
  `test_cift_yazim_sqlite_hatasi_pg_geri_alir`; `test_bulten_kesintisinde_cevap_tamam` (API: `veri.sorgu` patlar → mesaj `tamam`, iz `son_bulten` None).
- [ ] **Step 2–4:** FAIL → uygula → PASS; bütün ücretsiz testler PG kaynağıyla; `cd sunucu && pytest`.
- [ ] **Step 5:** Commit `Geçiş: PostgreSQL varsayılan, gölge okuma (K5), çift yazım, API bülten kesintisine dayanıklı`.

### Task 8: Bağımsız doğrulama

- [ ] **Step 1:** Bütün testler (iki kaynak), `sql_tarayici` tabanı BOŞ, kanıt testi tam, fark avı 20.000.
- [ ] **Step 2:** İki opus alt ajan (arka plan): (a) zorlayıcı fark avcısı — iki kaynakta farklı sonuç üretecek girdi arar
  (Türkçe harf, büyük/küçük, sınır tarihleri, sıralama eşitlikleri, NULL, uç sayılar, eşzamanlı yazım + okuma, gölge
  modu), OpenAI YASAK; (b) kod inceleme `git diff <başlangıç>..HEAD`.
- [ ] **Step 3:** Bulgular → önce başarısız test → düzelt → tüm testler + ajan betikleri yeniden.
- [ ] **Step 4:** ERDEM'E SOR: `veri_testi.py` PostgreSQL ile (~$0,02). Onaylıysa koş (11/11).
- [ ] **Step 5:** CLAUDE.md "Veri" + "Durum": gölge başlangıç tarihi (2 hafta sonra kapanış), 30 gün yedek; commit; PR (gh).
