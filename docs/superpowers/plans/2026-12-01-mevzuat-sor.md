# Mevzuat soru-cevabı (mevzuat_sor) — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kullanıcı mevzuat sorusunu sorduğunda doğru iş türünün, doğru tarihli sürümünden, belgede birebir doğrulanmış
madde alıntısıyla cevap alsın; kurala dayalı sonuç sadece alıntıdan çıkıyorsa söylensin.

**Architecture:** `mevzuat_db.py` (PostgreSQL bağlantı + şema), `mevzuat_hazirla.py` (katalogdan sürüm seçimi,
yürürlük, sınıflandırma, parçalama, atıf; saf fonksiyonlar), `mevzuat_yukle.py` (embedding + yükleme, ücretli, bir
kez), `mevzuat.py` (arama + cevap + kod kontrolleri). `ajan.py` yeni `mevzuat_sor` aracını tanır. Şartname
koruma fonksiyonları (`rag._duz`, `rag.maddeleri_bul`) yeniden kullanılır.

**Tech Stack:** Python, PostgreSQL 18 + pgvector + Türkçe tsvector (Docker `ihale-pg`, .env `PG_URL`), psycopg 3,
OpenAI `EMBED_MODEL` (text-embedding-3-small, 1536 boyut) ve `MODEL` (Luna) JSON şeması.

**Spec:** `docs/superpowers/specs/2026-12-01-mevzuat-sor-design.md`

## Global Constraints
- Kapsam A: her belgenin GÜNCEL sürümü (başlık başına adında "Güncel" geçenlerin en yeni RG tarihlisi; yoksa en yeni
  RG tarihli tam metin) + Kanun 4734, 4735 + yönetmelik ekleri. 2022 öncesi, mülga, "Değişiklik Yapılmasına Dair",
  KHK, formlar (2012) HARİÇ.
- Modele soru başına en çok 8 parça. Cevap modeli `MODEL` (Luna).
- Alıntı parça metninde `rag._duz` ile birebir; etiket ve tarih notunu KOD yazar; doğrulanmış dayanak yoksa
  "Bu sorunun cevabını yüklü mevzuatta bulamadım."
- İş türü belirsiz ve soru türe özgüyse MODEL ÇAĞRILMADAN iş türü sorulur.
- Para: sadece Task 3 (dizinleme ~$0,01-0,02) ve Task 7 (test ~birkaç sent) ücretli; koşmadan önce Erdem'e söyle.
  Sorgu embedding'i soru başına ~0,00001$ (yerel arama testlerinde de oluşur; ihmal edilebilir, yine de söylenir).
- Her kod satırına kısa Türkçe yorum. pytest yok: düz `assert` betikleri (`mevzuat_testi_yerel.py`).
- `.env`, `*.db`, `belgeler/mevzuat/` commit edilmez.

## Review Focus
1. İki "Güncel" işaretli sürümü olan başlık (İhalelere Yönelik Başvurular Hakkında Yönetmelik: 1554 ve 1497) → en
   yeni tarihli seçilir → Task 2 testi.
2. Genel Tebliğ alt madde numaraları ("38.1.2.") parçalarda doğru etiketlenir → Task 2 testi.
3. Belge yüklü DEĞİLKEN mevzuat sorusu "şartname yükleyin" mesajına düşmez (ajan.SARTNAME_SORUSU) → Task 6 testi.
4. Sorudaki tarih bugünden eskiyse (A'da eski sürüm yok) cevapta "bu tarih için eski sürüm yüklü değil" notu → Task 5.
5. Modelin alıntısı iki parçanın sınırına denk gelirse doğrulama düşer, sonuç gösterilmez (uydurma yerine
   "bulamadım") → Task 5 testi.

---

### Task 1: PostgreSQL şeması (`mevzuat_db.py`)
**Produces:** `baglan() -> psycopg.Connection` (autocommit, register_vector, `load_dotenv(".env")`);
`sema_kur(db) -> None` (CREATE EXTENSION vector, pg_trgm; tablolar `mevzuat_belge`, `mevzuat_parca` spec §1 sütunlarıyla;
`arama tsvector GENERATED ALWAYS AS (to_tsvector('turkish', metin)) STORED`; HNSW `vector_cosine_ops`, GIN, btree);
`EMBED_BOYUT = 1536`. Idempotent (IF NOT EXISTS).
- [ ] Test (`mevzuat_testi_yerel.py`): `sema_kur` iki kez çalışır, hata yok; `information_schema.columns`'ta iki tablonun
  sütunları spec ile aynı; Türkçe arama `to_tsvector('turkish','teklifler') @@ plainto_tsquery('turkish','teklif')`.
- [ ] Başarısız gör → yaz → geçir.

### Task 2: Belge seçimi, yürürlük, sınıflandırma, parçalama (`mevzuat_hazirla.py`, saf, ücretsiz)
**Consumes:** `belgeler/mevzuat/katalog.json`, `belgeler/mevzuat/metin/*.txt`, `rag.maddeleri_bul`.
**Produces:**
- `guncel_belgeler(katalog) -> list[dict]` (A kuralı).
- `yururluk(belge) -> date` ("Yürürlük Tarihi: dd.mm.yyyy" adda varsa, yoksa rg_tarih).
- `is_turu(belge) -> "mal"|"hizmet"|"yapim"|"danismanlik"|"ortak"` (başlık/addan: "Mal Alımı", "Hizmet Alımı"
  (Danışmanlık hariç), "Yapım İşleri", "Danışmanlık"; diğerleri ortak).
- `tur(belge) -> "kanun"|"yonetmelik"|"teblig"|"esas"|"karar"|"ek"` (ek: dosya adı "Ek-", "EK-", "Tip", "Standart").
- `parcala(metin, belge) -> list[{"madde","fikra","bolum","metin","atiflar"}]`: rag.maddeleri_bul; Genel Tebliğde alt
  madde ("38.1.", "38.1.2.") ayrı parça, madde = "38.1.2"; uzun maddeler (> 2500 karakter) "(1)", "(2)" fıkralarına;
  her parçanın metninin başına "<belge adı> - Madde <no> <başlık>\n" eklenir; madde yapısı yoksa ~2000 karakterlik
  paragraf grupları (madde = "").
- `atiflar(metin) -> list[str]`: "4734 sayılı Kanunun 38 inci maddesi" → "4734:38"; "bu Yönetmeliğin 63 üncü maddesi"
  → "@:63" (aynı belge).
- [ ] Testler: başvuru yönetmeliğinde 1554/1497'den en yenisi; Mal/Hizmet/Yapım/Danışmanlık güncel yönetmelikleri
  seçildi (1550, 1544, 1565, 1553), mülga/değişiklik/2012 formları yok; `yururluk` 1550 → 2026-05-09; `is_turu`
  1553 → danismanlik, 1544 → hizmet, 1571 → ortak; Mal yönetmeliği parçalarında "Madde 38" var ve metni
  "MADDE 38" ile başlıyor; Genel Tebliğ'de madde "38.1" parçası var; `atiflar` iki örnekte doğru.
- [ ] Başarısız gör → yaz → geçir. Sonra seçilen belge/parça sayısını ve toplam karakteri yazdır (Task 3 maliyeti).

### Task 3: Dizinleme (`mevzuat_yukle.py`, ÜCRETLİ ~$0,01-0,02, Erdem'e söyle)
**Consumes:** Task 1, Task 2. **Produces:** dolu tablolar; `yukle(sinir=None)`; yeniden çalışınca embedding'i olan
parçayı atlar; embedding 100'lük gruplar, hata olursa artan bekleme.
- [ ] Önce `--sinir 2` (2 belge, kuruşun altında) → tablolarda satır var, embedding NULL değil.
- [ ] Tam yükleme; rapor: belge, parça, token (yanıt `usage`), tahmini $.

### Task 4: Arama (`mevzuat.py`)
**Produces:**
- `is_turu_bul(metin) -> str|None` (soru/sohbet/şartname adı; birden çok tür ya da hiçbiri → None).
- `tarih_bul(metin, bugun) -> date` ("2023'teki" → 2023-12-31; "15.03.2024" → o gün; yok → bugun).
- `TURE_OZGU = re.compile(...)` (iş deneyim, benzer iş, yaklaşık maliyet, sınır değer, tip şartname… türe göre değişen).
- `ara(soru, is_turu, tarih, k=8) -> list[parca]`: süzgeç (is_turu IN (tür,'ortak') + yürürlük), vektör 20 + ts_rank 20,
  RRF (k=60), sorudaki madde no ("38. madde", "madde 38") doğrudan eklenir, atıflar bir kademe eklenir, ilk k.
- [ ] Testler (sorgu embedding'i kuruşun çok altında): "mal alımında iş deneyim belgesi" → Mal yönetmeliği parçası
  ilk 8'de; "yapım işlerinde aşırı düşük teklif" → Yapım yönetmeliğinden, Mal'dan değil; "4734 madde 10" → 4734:10;
  `tarih_bul` 3 örnek; `is_turu_bul` belirsizde None.

### Task 5: Cevap ve kod kontrolleri (`mevzuat.py`)
**Consumes:** Task 4, `rag._duz`, `rag._json_iste` (model parametresi eklenir: `_json_iste(..., model=None)`;
verilmezse eski davranış, SARTNAME_MODEL).
**Produces:** `mevzuat_cevapla(soru, is_turu=None, tarih=None) -> {"bulundu","cevap","sonuc","kaynaklar":[{"etiket",
"alinti"}],"soru_sor": str|None}`. JSON şeması spec §4. Kurallar spec §4 (doğrulama, bir kez düzelttirme, etiket
"<belge adı>, Madde <no> (<dd.mm.yyyy> tarihli metin)", sonuçtaki sayılar dayanakta, eksik_bilgi → soru_sor, tarih
eskiyse not, son not).
- [ ] Testler (model sahte: `mevzuat._json_iste` yerine sabit cevap döndüren fonksiyon, ücretsiz): doğru alıntı →
  etiket kodla; uydurma alıntı → atılır, dayanak kalmazsa "bulamadım"; sonuç sayısı alıntıda yok → sonuç gösterilmez;
  eksik_bilgi → soru_sor; tür belirsiz + TURE_OZGU → model hiç çağrılmaz (sahte fonksiyon çağrı sayısı 0).

### Task 6: Ajan entegrasyonu (`ajan.py`)
**Produces:** araç `mevzuat_sor(soru, is_turu?, tarih?)` (ARAC_TANIMLARI + _araci_calistir); TALIMAT satırı (mevzuat,
kanun, yönetmelik, tebliğ, "kurala uygun mu" soruları); `SARTNAME_SORUSU` erken dönüşü mevzuat sorusunu
yakalamasın (mevzuat kelimeleri varsa geç); mevzuat cevabını kod yazar (firma gibi), kaynaklar mevcut alıntı
gösterimine gider; `soru_sor` varsa cevap o.
- [ ] Testler (yerel): belge yokken "4734'e göre geçici teminat oranı nedir" `BELGE_GEREKLI`'ye düşmez; araç tanımı var;
  `_araci_calistir("mevzuat_sor", ...)` sahte modelle çalışır.

### Task 7: Uçtan uca test, belgeler, commit (ÜCRETLİ ~birkaç sent)
- [ ] `mevzuat_testi.py`: 15-20 soru (her iş türü, ortak kural, tarihli soru, eksik bilgi, mevzuatta olmayan, tür
  belirsiz, "uygun mu" durumu). Beklenen: araç mevzuat_sor, kaynak etiketinde beklenen belge + madde, uydurma yok.
- [ ] Erdem'e maliyeti söyle, koş; hatayı kodla düzelt. Arayüzde elle bir deneme (Erdem).
- [ ] CLAUDE.md (dosyalar, tasarım kararları, testler, PG), commit (git status: .env/.db/belgeler/mevzuat yok).
