# Firma / rakip profili — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kullanıcı rakip firmanın adını (eksik/hatalı da olsa) yazınca ya da listeden tıklayınca kodun hesapladığı profil gelsin.

**Architecture:** Yeni `firma.py`: ad biçimleme, eşleştirme (bellekte ad tablosu), profil hesabı ve profil metni. `ajan.py`
yeni `firma_profili` aracını tanır; cevabı kod yazar; aday listesini `secenekler` olarak döner; düğme yolu için modelsiz
`firma_dogrudan`. `app.py` adayları düğme, sıralama tablosunu satır seçimli gösterir.

**Tech Stack:** Python, SQLite (`veri.sorgu`), Streamlit 1.67 (`st.button`, `st.dataframe(on_select="rerun",
selection_mode="single-row")`), OpenAI Responses (sadece yönlendirme; değişmiyor).

**Spec:** `docs/superpowers/specs/2026-11-30-firma-profili-design.md`

## Global Constraints
- Ltd. ile A.Ş. AYRI firma; kısaltma tek biçime çevrilir, kelime SİLİNMEZ.
- Profil rakamlarını kod yazar; model yazmaz.
- Aday en çok 8; tek aday → doğrudan profil; birden çok → asla sormadan profil yok.
- Yazım hatası adayı (tek harf farkı, 5+ harf) doğrudan profil açmaz, aday olarak sunulur.
- Düğme / satır seçimi modeli çağırmaz.
- Veritabanı şeması değişmez. Her kod satırına kısa Türkçe yorum. pytest yok: düz `assert` betikleri.
- Ücretli çalıştırma sadece Task 5'te `veri_testi.py` (~$0,015, Luna). Şartname yoluna dokunulmaz.

## Review Focus
1. "imicryl" (Türkçe harfsiz) ve "IMICRYL" / "Imıcryl" aynı firmayı bulur → Task 1 testi.
2. Kullanıcı "2" / "ikincisi" yazar: firma tam adı sadece önceki CEVAPTA geçer, süzgeç koruması silmemeli → Task 3 testi.
3. İş ortaklığı adı aday listesine firma olarak girmez ama profilde ayrı sayılır → Task 1 ve 2 testleri.
4. Eski mesajdaki düğmeye sayfa yenilendikten sonra tıklanması doğru firmayı açar (benzersiz anahtar) → Task 4 AppTest.
5. Dönem süzgeci veride olmayan dönem verirse `DONEM_YOK` döner, çökmez → Task 2 testi.

---

### Task 1: Ad biçimleme ve eşleştirme (`firma.py`)

**Files:** Create `firma.py`, `firma_testi.py`

**Interfaces — Produces:**
- `anahtar(ad: str) -> str`: `veri.arama_metni` + `ajan.TURKCESIZ` benzeri harf sadeleştirme + kısaltma tablosu
  `KISALTMA` (ör. "a ş"/"as"/"aş" → "anonim sirketi", "ltd sti"/"ltd şti" → "limited sirketi", "san" → "sanayi",
  "tic" → "ticaret", "koop" → "kooperatif", "ins"/"inş" → "insaat", "taah" → "taahhut"), tek boşluk, kırpılmış.
- `ORTAKLIK = re.compile(r"\bis ortakligi\b|\bortak girisim\b")` (anahtar üzerinde).
- `ad_tablosu() -> dict[str, dict]`: `functools.lru_cache`; asıl sonuçlardaki her `yuklenici` yazımını anahtarına
  toplar: `{anahtar: {"adlar": {yazım: sözleşme}, "ihale": int, "ortaklik": bool}}` (ihale = farklı `_ihale_kodu`).
- `eslestir(aranan: str) -> dict`: `{"tur": "tek"|"aday"|"oneri"|"yok", "adaylar": [{"anahtar", "ad", "ihale"}],
  "daha_fazla": int}`. Kural: aranan anahtarının her kelimesi, ortaklık olmayan bir firma anahtarındaki bir kelimenin
  başı; aranan anahtar bir firmanın anahtarına birebir eşitse yine de diğer eşleşenler varsa "aday". Hiç yoksa 5+ harfli
  kelimelerde `ajan._bir_harf_farkli` ile → "oneri". Sıra: ihale sayısı büyükten; en çok 8; `ad` = en sık yazım.
  (`_bir_harf_farkli` ve `TURKCESIZ` ajan'dan içe aktarılır; ajan firma'yı yalnızca fonksiyon içinde içe aktarır →
  döngüsel içe aktarma olmaz.)

- [ ] **Step 1: `firma_testi.py` yaz (önce başarısız)**
```python
import firma
assert firma.anahtar("Imıcryl Diş Malzemeleri Sanayi ve Ticaret A.Ş") == firma.anahtar("IMICRYL Diş Malzemeleri San. ve Tic. Anonim Şirketi")
assert firma.anahtar("Özkan Temizlik Ltd. Şti.") != firma.anahtar("Özkan Temizlik A.Ş.")
assert firma.anahtar("Özkan Temizlik") != firma.anahtar("Özkan Temizlik İnşaat")       # kelime silinmez
assert firma.ORTAKLIK.search(firma.anahtar("A Ltd. Şti., B A.Ş. İş Ortaklığı"))
s = firma.eslestir("imicryl")                                       # Türkçe harfsiz, tek firma
assert s["tur"] == "tek" and "cryl" in s["adaylar"][0]["ad"].lower()
s = firma.eslestir("imicryl dis")                                   # kelime başı, iki kelime
assert s["tur"] == "tek"
s = firma.eslestir("imcryl")                                        # yazım hatası → öneri, profil değil
assert s["tur"] == "oneri" and s["adaylar"]
assert firma.eslestir("zzqxw")["tur"] == "yok"
s = firma.eslestir("<veride çok firmada geçen bir kelime, Step 2'de yerel sorguyla seçilir>")
assert s["tur"] == "aday" and len(s["adaylar"]) == 8 and s["daha_fazla"] > 0
assert all(not firma.ORTAKLIK.search(a["anahtar"]) for a in s["adaylar"])
import time; t = time.time(); firma.eslestir("temizlik"); assert time.time() - t < 1.0   # tablo hazırken < 1 sn
print("firma_testi: hepsi geçti")
```
- [ ] **Step 2: Çok firmalı kelimeyi yerel sorguyla seç, teste yaz; çalıştır, başarısız gör**
Run: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe firma_testi.py` → Expected: `ModuleNotFoundError: firma`
- [ ] **Step 3: `firma.py`'yi yaz (`anahtar`, `KISALTMA`, `ORTAKLIK`, `ad_tablosu`, `eslestir`)**
- [ ] **Step 4: Çalıştır** → Expected: `firma_testi: hepsi geçti`. Ayrıca ilk `ad_tablosu()` süresini yazdır (bilgi).

### Task 2: Profil hesabı ve metni (`firma.py`)

**Interfaces — Consumes:** Task 1. `araclar._donem`, `araclar._oran`, `araclar._kendi_yaklasik`, `araclar._ihale_kodu`,
`araclar._filtre` (sadece konu için), `araclar.ASIL_SONUC`, `araclar.DONEM_YOK`, `araclar._araliklar`.
**Produces:**
- `firma_profili(firma: str = None, konu: str = None, baslangic: str = None, bitis: str = None,
  anahtar_: str = None) -> dict`. `anahtar_` verilirse eşleştirme atlanır (düğme yolu).
  Dönüş: eşleşme "tek" değilse `{"durum": tur, "aranan", "adaylar", "daha_fazla"}`; dönem yoksa
  `{"veri_yok": DONEM_YOK, ...}`; profilde `{"durum": "profil", "anahtar", "firma", "donem", "ihale_sayisi",
  "sozlesme_sayisi", "toplam_bedel_try", "son_6_ay_ihale", "oran_ortanca_yuzde", "indirim_ortanca_yuzde",
  "oran_dayandigi_sozlesme", "tek_teklif_ihale", "teklif_bilinen_ihale", "idareler": [[ad, n]] (ilk 5),
  "iller": [[il, n]] (ilk 5; araclar._filtre ile aynı il kuralı: İKN'nin ilanı, yoksa tek ilde görünen idare),
  "turler": {tur: ihale}, "ortaklik_ihale": int, "sonuclar": [sonuc_listesi satır biçimi, son 20], "uyarilar"}`.
- `ozet(ham: dict) -> str`: profil / aday / öneri / yok / veri_yok durumlarının kullanıcı metni (Türkçe, binlik
  ayraç, "%86,2"). Aday ve öneri metni NUMARALI liste ("1. Ad — 37 ihale") + "numarasını yazmanız ya da düğmeye
  tıklamanız yeter". Oran < `araclar.AZ_VERI` ise az veri uyarısı. Son satır: veri dönemi ve "sadece kazandığı ihaleler;
  kaybettiği teklifler bültende yok".

- [ ] **Step 1: `firma_testi.py`'ye ekle (önce başarısız):** test firmasının (Task 1'deki tek eşleşen) profilinde
  `ihale_sayisi`, `sozlesme_sayisi`, `toplam_bedel_try` doğrudan SQL ile aynı (aynı yazımlar, asıl sonuç, tam aylar);
  `len(sonuclar) <= 20`; `ozet(profil)` içinde firma adı ve "%" var, `ozet(aday)` içinde "1." ve "2." var;
  `firma_profili("imicryl", baslangic="2010-01-01", bitis="2010-12-31")["veri_yok"] == araclar.DONEM_YOK`;
  ortaklık sayısı: anahtarı firma anahtarını içeren ortaklık adlarının ihale sayısıyla aynı (bir firma için SQL'le).
- [ ] **Step 2: Çalıştır, başarısız gör** (AttributeError: firma_profili)
- [ ] **Step 3: `firma_profili` ve `ozet`'i yaz**
- [ ] **Step 4: Çalıştır** → `firma_testi: hepsi geçti`

### Task 3: Ajan entegrasyonu (`ajan.py`)

**Interfaces — Consumes:** `firma.firma_profili`, `firma.ozet`, `firma.anahtar`.
**Produces:**
- `ARAC_TANIMLARI`'na `firma_profili` (parametreler: `firma` zorunlu, `konu`, `baslangic`, `bitis`). Açıklama:
  "Bir firmanın (rakibin) kazandığı ihalelerin profili … Kullanıcı önceki listeden numara ya da 'o firma' ile seçerse
  listedeki TAM adı ver."
- `_araci_calistir`: `firma_profili` → `firma.firma_profili(**p)` (içe aktarma fonksiyon içinde).
- `LISTE_ARACLARI["firma_profili"] = ("sonuclar", <sonuc_listesi sütunları, "Kazanan" hariç>)`.
- `DENETLENEN`'e `"firma"`; `filtreleri_temizle(parametreler, metin, gecmis_metni="")`: SADECE `firma` için
  `metin + gecmis_metni` ile bakar. `_sor`: `gecmis_metni` = geçmişteki TÜM mesajların (asistan dahil) arama metni.
- `_sor`: `firma_profili` son çağrıysa cevap = `firma.ozet(ham)` (model metni yok, açık ilan gibi), dönüşe
  `"secenekler": [{"anahtar", "etiket": "Ad · N ihale"}]` (aday/öneri durumunda). Diğer dönüş yollarında `secenekler` yok.
- `firma_dogrudan(anahtar_: str) -> dict`: modelsiz; `sor` ile aynı biçimde dönüş (`cevap`, `araclar`,
  `tablolar`, `kaynaklar`, `dogrulanmayan`, `secenekler`).
- `gecmis_notu`: `firma_siralamasi` için "[Sıralama: 1. Ad; 2. Ad; …]", `sonuc_listesi`/`firma_profili` için ilk 5
  satır "[İKN – Kazanan]", `secenekler` için "[Seçenekler: 1. Ad; 2. Ad]".

- [ ] **Step 1: `firma_testi.py`'ye ekle (önce başarısız, model çağırmaz):**
```python
import ajan
p, sil = ajan.filtreleri_temizle({"firma": "Özkan Temizlik A.Ş."}, " 2", gecmis_metni=" 1 özkan temizlik limited 2 özkan temizlik anonim")
assert p.get("firma") and not sil
p, sil = ajan.filtreleri_temizle({"firma": "Uydurma Firma"}, " en çok kim kazanıyor", gecmis_metni="")
assert "firma" not in p and sil
r = ajan.firma_dogrudan(<Task 1 test firmasının anahtarı>)
assert "firma_profili" in r["tablolar"] and r["araclar"][0][0] == "firma_profili"
n = ajan.gecmis_notu({"tablolar": {"firma_siralamasi": [{"Sıra": "1", "Firma": "A Ltd"}, {"Sıra": "2", "Firma": "B AŞ"}]}})
assert "1. A Ltd" in n and "2. B AŞ" in n
```
- [ ] **Step 2: Çalıştır, başarısız gör**
- [ ] **Step 3: Yukarıdaki değişiklikleri yap**
- [ ] **Step 4: Çalıştır** → `firma_testi: hepsi geçti`; `baglanti_testi.py` de geçer.

### Task 4: Arayüz (`app.py`)

**Interfaces — Consumes:** `ajan.firma_dogrudan`, `ajan.gecmis_notu`, sonuçtaki `secenekler`, `firma.anahtar`.
- `mesaji_goster(m, sira)`: `m["secenekler"]` varsa her biri `st.button(etiket, key=f"sec_{sira}_{i}")`; tıklanınca
  `st.session_state.dogrudan = (anahtar, etiket)` + `st.rerun()`. `firma_siralamasi` tablosu
  `on_select="rerun", selection_mode="single-row", key=f"tablo_{sira}_{ad}"`; seçili satır varsa
  `st.button("Profili göster", key=...)` → `dogrudan = (firma.anahtar(Firma), Firma)`.
- Ana akış: `dogrudan` doluysa soru sayısını artır, kullanıcı mesajı "<etiket> profili", `ajan.firma_dogrudan`,
  asistan mesajı `secenekler` ve `not` ile eklenir (mevcut ekleme koduyla ortak yardımcı).

- [ ] **Step 1: Scratchpad AppTest betiği yaz (önce başarısız):** `app.py`'yi `AppTest.from_file` ile şifresiz
  (`APP_SIFRE` boş ortamla) çalıştır; `session_state.mesajlar`'a aday seçenekli bir asistan mesajı koy; düğmeye tıkla;
  beklenen: yeni asistan mesajı, `tablolar` içinde `firma_profili`, `at.exception` boş. Sonra yeniden çalıştır (yenileme)
  ve eski düğmeye tekrar tıkla → yine aynı firma.
- [ ] **Step 2: Çalıştır, başarısız gör**
- [ ] **Step 3: `app.py` değişikliklerini yap**
- [ ] **Step 4: Çalıştır** → hatasız, beklenen mesajlar.

### Task 5: Uçtan uca test, belgeler, commit

- [ ] **Step 1: `veri_testi.py`: TESTLER'e isteğe bağlı `gecmis` desteği; 3 test ekle:** (a) Task 1'deki tek firma
  adıyla "X nasıl bir firma?" → `arac: firma_profili`, `tablo: firma_profili`; (b) çok firmalı kelimeyle → `var: ["1."]`;
  (c) `gecmis` = (b)'nin kullanıcı sorusu + kodun ürettiği aday metni, soru "2" → `arac: firma_profili`,
  `param: {"firma": <2. adayın bir kelimesi>}`.
- [ ] **Step 2: Maliyeti Erdem'e söyle (~$0,015), çalıştır:**
  `.venv/Scripts/python.exe -u veri_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "` → Expected: 9/9.
  Hata: önce kodla düzelt, modeli değiştirme.
- [ ] **Step 3: CLAUDE.md:** Dosyalar (`firma.py`, `firma_testi.py`), tasarım kararları (firma eşleştirme kuralları,
  profili kod yazar, düğme modelsiz, süzgeç korumasında firma geçmişe de bakar), Testler, Sıradaki işler (2 yapıldı;
  yeni madde: kullanıcı hesapları + kayıtlı sohbetler, 3'ün ön koşulu).
- [ ] **Step 4: Commit** (`git status`: .env/.db yok) — `git add firma.py firma_testi.py ajan.py app.py veri_testi.py CLAUDE.md docs/superpowers/`
  Mesaj: "Firma / rakip profili: eksik-hatalı adla eşleştirme, tıklanabilir seçim, kodla yazılan profil". Push Erdem'e sorulur.
