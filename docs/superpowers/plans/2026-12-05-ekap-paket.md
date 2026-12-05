# EKAP İhale Dokümanı Paketi Okuma — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kullanıcı EKAP'tan indirdiği zip'i (ya da içindeki HTML `.doc` idari şartnameyi) yükleyebilsin; paketteki
idari şartname + ön yeterlik + sözleşme + zeyilname farkı + metinli teknik şartnameler tek belge olarak, belge adlı
etiketlerle okunsun; kişisel veriler maskelensin; büyük pakette karma bağlam kullanılsın.

**Architecture:** Yeni saf modüller `kisisel.py` (maskeleme) ve `paket.py` (imza tanıma, güvenli zip açma, HTML→metin,
belge türü tanıma, okunmayan listesi). `rag._metin_ve_bolumler` her yüklemeyi `paket.paket_oku` üzerinden okur, her
belgeyi ayrı `maddeleri_bul` ile böler ve etikete belge adını önekler. `_baglam` büyük pakette karma seçim yapar;
`ajan.sor` karma notu kodla ekler. Arayüz ve API yalnız kabul edilen türleri ve okunmayan listesini gösterir.

**Tech Stack:** Python 3 (.venv), zipfile, html.parser, pypdf, python-docx, pytest; Django + Ninja (sunucu/).

**Spec:** `docs/superpowers/specs/2026-12-05-ekap-paket-design.md`

## Global Constraints
- OpenAI'ye istek giden HİÇBİR test/betik bu planın adımlarında koşulmaz (ui_testi yalnız Görev 7'de, Luna, ~$0,04).
- Komutlar: `PYTHONIOENCODING=utf-8 PYTHONPATH=. .venv/Scripts/python.exe ...` (proje kökünden). API testleri:
  `cd sunucu && ../.venv/Scripts/python.exe -m pytest -q` (Docker ihale-pg açık).
- Kodda her satıra kısa Türkçe açıklama yorumu (CLAUDE.md). Commit mesajları Türkçe, sonunda
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. `.env`, `*.db`, `belgeler/ekap_paketleri/` commit edilmez.
- Yeni sistem paketi / harici program YOK; yalnız saf Python (antiword, LibreOffice, unrar kullanılmaz).
- Sabitler (spec): zip en çok 300 girdi; açılmış toplam en çok 100 MB; tek girdi en çok 40 MB; oran > 100 ve girdi
  > 1 MB → paket reddi; iç içe zip derinliği en çok 2; PDF dosya başına 150 sayfa; taranmış = sayfa başına ortalama
  < 200 karakter; toplam metin `MAKS_METIN` 3.000.000; `rag.TAM_SINIR` 250.000 değişmez; yükleme 10 MB değişmez.
- Etiket önekleri BİREBİR: "İdari Şartname", "Ön Yeterlik Şartnamesi", "Sözleşme Tasarısı", "Zeyilname Farkı",
  "Teknik Şartname (<dosya adı>)", "Ek Belge (<dosya adı>)". Tek .pdf/.docx yüklemede önek YOK.
- Maske metni BİREBİR: `[kişisel veri gizlendi]`.
- Karma not BİREBİR biçim: `Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı: <e1>; <e2>; …`
  (en çok 6 etiket, fazlası ` ve N bölüm daha`).
- Okunmayan nedenleri BİREBİR: "arşiv (.rar/.7z) açılamıyor", "çizim (.dwg)", "tablo (.xls/.xlsx)", "eski Word (.doc)",
  "RTF", "taranmış (metin yok)", "şifreli", "150 sayfadan uzun", "eski sürüm (zeyilname öncesi)", "desteklenmeyen tür",
  "metin sınırı aşıldı".
- s01–s10: etiketler, `istenen` etiketi/bentleri ve iş deneyimi sonucu değişmez (Görev 3 taban çıktısıyla karşılaştırılır).

## Review Focus
1. Kullanıcının kendi hazırladığı zip (EKAP iç zip'i yok, sadece teknik şartname PDF'leri) → hata değil, önekli teknik
   belgeler; `istenen` bugünkü gibi tüm belgeden. (Görev 3 testi `test_sadece_teknik_zip`.)
2. Zip içinde aynı adlı iki farklı dosya (farklı klasörlerde) → etiketler ayrışır: ikinci ` (2)` eki; aynı içerik iki kez
   → bir kez okunur. (Görev 2 `test_ayni_ad_iki_dosya`, `test_ayni_icerik_bir_kez`.)
3. HTML'de charset yok / `windows-1254` / UTF-8 BOM → Türkçe harfler bozulmaz. (Görev 2 `test_html_kodlamalari`.)
4. İKN "2026/2252202", 11 haneli tutar, vergi no (10 hane), sabit hat "0 312 123 45 67" maskelenmez. (Görev 1.)
5. Büyük pakette soru teknik şartnameyle ilgisizse bile not eklenir (sessiz atlama yok); küçük pakette not YOK.
   (Görev 4 `test_karma_not_*`.)

---

### Task 1: Kişisel veri maskeleme (`kisisel.py`)

**Files:**
- Create: `kisisel.py`
- Test: `testler/test_kisisel.py`

**Interfaces:**
- Produces: `kisisel.maskele(metin: str) -> str`; `kisisel.MASKE = "[kişisel veri gizlendi]"`; `kisisel.tc_gecerli(s: str) -> bool`.

- [ ] **Step 1: Failing tests** — `testler/test_kisisel.py`:
```python
import kisisel
M = kisisel.MASKE
def test_ilgili_personel_satiri():
    assert kisisel.maskele("e) İlgili personelinin adı, soyadı ve unvanı: Bayram Can KARAHAN- İnşaat Mühendisi\n1.2. İstekliler") \
        == f"e) İlgili personelinin adı, soyadı ve unvanı: {M}\n1.2. İstekliler"
    assert kisisel.maskele("İlgili Personelin Adı Soyadı ve unvanı: Hayati GÜNGÖR (Müdür Yrd.)") == f"İlgili Personelin Adı Soyadı ve unvanı: {M}"
def test_bos_personel_satiri_dokunulmaz():
    assert kisisel.maskele("e) İlgili personelinin adı, soyadı ve unvanı:\n") == "e) İlgili personelinin adı, soyadı ve unvanı:\n"
def test_tc_kimlik():
    assert kisisel.tc_gecerli("10000000146") and not kisisel.tc_gecerli("12345678901")
    assert kisisel.maskele("TC: 10000000146.") == f"TC: {M}."
    assert kisisel.maskele("Tutar 12345678901 TL") == "Tutar 12345678901 TL"
def test_cep_telefonu():
    for t in ["0532 123 45 67", "05321234567", "+90 532 123 45 67", "0 (532) 123-45-67", "532.123.45.67"]:
        assert kisisel.maskele(f"Tel: {t} ara") == f"Tel: {M} ara", t
def test_maskelenmeyenler():
    for s in ["İKN: 2026/2252202", "0 312 123 45 67", "Vergi no 1234567890", "Faks: 2123843425", "c) Telefon numarası:02123843400"]:
        assert kisisel.maskele(s) == s, s
def test_eposta():
    assert kisisel.maskele("e-posta: ali.veli@gmail.com;") == f"e-posta: {M};"
    assert kisisel.maskele("bilgi@meb.gov.tr") == M
```
- [ ] **Step 2:** `... -m pytest testler/test_kisisel.py -q` → FAIL (modül yok).
- [ ] **Step 3: Implement** `kisisel.py`: dört derlenmiş regex (personel satırı değeri satır sonuna kadar, büyük/küçük
  harf duyarsız, "personel(in)in" ve "adı,? soyadı" varyantları; 11 hane `\b[1-9]\d{10}\b` + `tc_gecerli` resmî algoritma
  [10. hane = ((tekler toplamı*7 − çiftler toplamı) mod 10), 11. hane = ilk 10 toplamı mod 10]; cep: isteğe bağlı
  `+90`/`0`, isteğe bağlı parantez, `5\d{2}` sonra 3-2-2 hane, ayraç `[\s.-]?`, önü/arkası rakam değil; e-posta standart desen).
- [ ] **Step 4:** testler PASS.
- [ ] **Step 5: Commit** `git add kisisel.py testler/test_kisisel.py && git commit -m "Kişisel veri maskeleme (TC, cep, e-posta, ilgili personel)"`

### Task 2: Paket okuyucu (`paket.py`)

**Files:**
- Create: `paket.py`
- Test: `testler/test_paket.py`

**Interfaces:**
- Consumes: yok (`kisisel` Task 3'te rag uygular, burada değil).
- Produces:
  - `class PaketHatasi(Exception)` — `str(e)` kullanıcıya gösterilecek sade Türkçe mesaj.
  - `paket.on_kontrol(bayt: bytes, ad: str) -> str` — tür döndürür: `"pdf" | "docx" | "zip" | "html"`; imza/zip
    sınırları ihlalinde `PaketHatasi`. Ağır okuma yapmaz (API yükleme anında çağırır).
  - `paket.paket_oku(bayt: bytes, ad: str) -> dict`:
    `{"belgeler": [{"tur": str, "ad": str, "sayfalar": [str, ...]}], "okunmayanlar": [{"ad": str, "neden": str}]}`.
    `tur` ∈ {"" (tek pdf/docx), "İdari Şartname", "Ön Yeterlik Şartnamesi", "Sözleşme Tasarısı", "Zeyilname Farkı",
    "Teknik Şartname", "Ek Belge"}; belgeler sırası: idari, ön yeterlik, sözleşme, zeyilname, teknik, ek.
    PDF `sayfalar` sayfa sayfa; docx/HTML tek eleman.
  - `paket.html_metni(bayt: bytes) -> str`; `paket.TAM_GIDEN = {"İdari Şartname", "Ön Yeterlik Şartnamesi", "Sözleşme Tasarısı", "Zeyilname Farkı"}`.

- [ ] **Step 1: Failing tests** — `testler/test_paket.py`. Yardımcı: `_zip(dosyalar: dict[str, bytes], sikistir=True) -> bytes`
  (bellekte `zipfile`), `_html(baslik, govde, charset="iso-8859-9") -> bytes` (EKAP biçimi: `<html xmlns:o=...><head><meta ... charset=...><style>x{}</style></head><body><p>BAŞLIK</p>...`).
  Testler (her biri bir assert grubu):
  - `test_tek_pdf_onek_yok`: s02 PDF baytları → tek belge, `tur == ""`, sayfa sayısı > 1.
  - `test_html_doc_idari_tanima`: başlık "… HİZMET ALIMINDA UYGULANACAK İDARİ ŞARTNAME", ad `x.doc` → `tur == "İdari Şartname"`; aynı içerik ad `belge` ile → aynı tür (içerikten).
  - `test_html_kodlamalari`: iso-8859-9, windows-1254, charset'siz UTF-8, UTF-8 BOM → metinde "ŞĞİÖÇÜ şğıöçü" birebir; `<style>` içeriği metinde yok; `<td>a</td><td>b</td>` → "a | b".
  - `test_ekap_paketi`: dış zip { `16433805_IhaleDokumani.zip` → { `ihale_dokumani_2026-1/2026-1_idari_sartname.doc` (idari HTML), `..._sozlesme_tasarisi.doc` (başlık "SÖZLEŞME TASARISI"), `16433805_IhaleyeKatilimBelgesi.html`, `2026-1_Birim_Fiyat_Teklif_Cetveli.docx` }, `Teknik_Şartname.docx`, `proje.rar`, `cizim.dwg`, `Thumbs.db` } → türler sırasıyla ["İdari Şartname", "Sözleşme Tasarısı", "Teknik Şartname"]; okunmayanlar = [("proje.rar","arşiv (.rar/.7z) açılamıyor"), ("cizim.dwg","çizim (.dwg)")] (katılım belgesi, teklif cetveli, Thumbs.db listede YOK).
  - `test_zeyilname_fark`: HTML içinde "Zeyilname Öncesi" ve "Zeyilname Sonrası" → "Zeyilname Farkı".
  - `test_onyeterlik`: başlık "ÖN YETERLİK ŞARTNAMESİ" → "Ön Yeterlik Şartnamesi".
  - `test_turkce_ad_cp857`: UTF-8 bayraksız, cp857 kodlu "TEKNİK_ŞARTNAME.pdf" adı → etiket adı doğru çözülür.
  - `test_yol_kacisi`: ad `../../x/Teknik.docx` → `ad == "Teknik.docx"`; hiçbir dosya diske yazılmaz (tmp_path boş kalır, `os.listdir` karşılaştırması).
  - `test_bomba`: 50 MB sıfır baytı tek girdi (oran > 100) → `PaketHatasi`; `on_kontrol` da yakalar.
  - `test_girdi_siniri`: 301 küçük girdi → `PaketHatasi`.
  - `test_derinlik`: zip→zip→zip→docx (derinlik 3) → `PaketHatasi`, mesajda "iç içe arşiv çok derin".
  - `test_sifreli_girdi`: flag_bits & 0x1 olan girdi → okunmayan "şifreli".
  - `test_ole_doc_tek_red`: `\xd0\xcf\x11\xe0` ile başlayan `x.doc` tek yükleme → `PaketHatasi` mesajında "eski Word"; zip içindeyse okunmayan "eski Word (.doc)".
  - `test_taranmis_pdf_zipte`: metinsiz 3 sayfalık PDF (pypdf ile boş sayfa) zip içinde → okunmayan "taranmış (metin yok)"; tek yüklemede belge olarak döner (metin boş).
  - `test_bos_paket`: sadece `.rar` içeren zip → `PaketHatasi` mesajı "Pakette okunabilir şartname bulunamadı".
  - `test_iki_idari_zeyilname_secilir`: klasör `ihale_dokumani_2026-1/` ve `27.11.2026-tarihli-zeyilname_2026-1/` altında iki idari → zeyilname klasöründeki seçilir, diğeri okunmayan "eski sürüm (zeyilname öncesi)".
  - `test_ayni_ad_iki_dosya` / `test_ayni_icerik_bir_kez` (Review Focus 2).
  - `test_sadece_teknik_zip`: yalnız iki teknik PDF → hata yok, iki "Teknik Şartname" belgesi.
- [ ] **Step 2:** `... -m pytest testler/test_paket.py -q` → FAIL.
- [ ] **Step 3: Implement** `paket.py`. Kararlar: zip yalnız bellekte (`zipfile.ZipFile(io.BytesIO)`), `ZipInfo.flag_bits & 0x800`
  yoksa `filename.encode("cp437").decode("cp857")`; ad = `posixpath.basename(ad.replace("\\","/"))[:120]`; sınır kontrolü
  açmadan önce `infolist()` üzerinden (girdi sayısı, `file_size` toplamı, oran `file_size / max(compress_size,1)`), açarken
  `z.open(i).read(MAKS_TEK + 1)` ile gerçek boyut da kontrol edilir (yalan başlığa karşı); iç zip özyinelemeli derinlik
  sayacıyla. Tür tanıma: HTML'in ilk 1500 karakterindeki başlık (içerik) → yoksa dosya adı (`idari_sartname`,
  `onyeterlik`, `sozlesme_tasarisi`, `ZFarkDok`); EKAP formları `SESSIZ` adı desenleriyle (`IhaleyeKatilimBelgesi`,
  `Teklif_Cetveli`, `Teklif_Mektubu`, `TeklifMektubu`, `Teminat`, `Kefalet`, `Is_?Ortakligi`, `Yeterlik_Bilgileri`,
  `KIK0\d\d`) ve `Thumbs.db`, `.kml`, `desktop.ini` sessiz atlanır. Teknik/ek: adda "teknik" ya da "şartname/sartname"
  (Türkçe harfsiz karşılaştırma) → "Teknik Şartname", değilse "Ek Belge". PDF/docx okuma `rag.sayfalari_oku` ile aynı
  mantık (bayttan; döngüsel import olmasın diye `paket.py` kendi küçük okuyucusunu içerir, rag ileride onu çağırır).
  Toplam metin `MAKS_METIN` üstündeyse sondan "Ek Belge", sonra "Teknik Şartname" düşülür ("metin sınırı aşıldı").
- [ ] **Step 4:** testler PASS.
- [ ] **Step 5: Commit** `git add paket.py testler/test_paket.py && git commit -m "EKAP paket okuyucu: güvenli zip, HTML .doc, belge türü, okunmayanlar"`

### Task 3: rag entegrasyonu (birleştirme, maske, önekli etiket, istenen kaynağı)

**Files:**
- Modify: `rag.py` (`sayfalari_oku`, `_metin_ve_bolumler`, `belge_hazirla`, `istenen_belgeler` çağrısı, `ihale_karti`, `gercek_etiket`, `KAYIT_ANAHTARLARI`, `belge_yukle`)
- Modify: `toplu_kontrol.py` (`.zip`, `.doc` da okunur; çıktıya belge türleri ve okunmayanlar satırı)
- Test: `testler/test_paket_rag.py`; taban dosyası `testler/veri/toplu_kontrol_taban.txt` (commit edilir)

**Interfaces:**
- Consumes: `paket.paket_oku`, `paket.TAM_GIDEN`, `kisisel.maskele`.
- Produces:
  - Bölüm sözlüğü: `{"etiket", "metin", "sayfa", "belge"}` — `belge` = paket `tur` ("" tek dosyada).
  - `belge` sözlüğünde yeni anahtarlar: `"okunmayanlar": list`, `"belgeler": [{"tur", "ad", "bolum": int}]`,
    `"kaynak_turu": "İdari Şartname" | "Ön Yeterlik Şartnamesi" | None` (istenen ve kartın kaynağı).
  - `KAYIT_ANAHTARLARI` + ("okunmayanlar", "belgeler", "kaynak_turu"); `belge_yukle` eksik anahtarı `[]`/`None` kabul eder.
  - `rag._kaynak_bolumleri(belge) -> list[dict]` (kart/istenen için idari → ön yeterlik → hepsi).

- [ ] **Step 1: Taban çıktısı (DEĞİŞİKLİKTEN ÖNCE)**: `... toplu_kontrol.py > testler/veri/toplu_kontrol_taban.txt`; commit et.
- [ ] **Step 2: Failing tests** — `testler/test_paket_rag.py`:
  - `test_s01_s10_degismedi`: toplu_kontrol çıktısı (yalnız s01–s10 satırları) taban dosyasıyla birebir aynı.
  - `test_paket_etiketleri`: Task 2'deki sentetik EKAP paketi (yardımcıyı `testler/paket_yardimci.py`'ye taşı) → bölüm etiketleri "İdari Şartname Madde 7 - …", "Sözleşme Tasarısı Madde 7 - …", "Teknik Şartname (Teknik_Şartname.docx) Madde 3 - …"; idari ve sözleşmenin ikisinde de Madde 7 var, karışmaz.
  - `test_istenen_idariden`: aynı pakette `belge["istenen"]["etiket"]` "İdari Şartname Madde 7" ile başlar (sözleşmenin Madde 7'si değil); `kaynak_turu == "İdari Şartname"`.
  - `test_istenen_onyeterlikten`: idari (Madde 6 "İhaleye girebilmek için gereken belgeler") + ön yeterlik (Madde 7 yeterlik + iş deneyimi bendi) → istenen ön yeterlikten.
  - `test_kart_metni_idariden`: `ihale_karti` modele giden metin (sahte `_json_iste` yakalar) yalnız idari bölümlerini içerir.
  - `test_maske_uygulanir`: idari HTML'de "İlgili personelinin adı, soyadı ve unvanı: Ali VELİ" → `belge["metin"]` içinde "Ali VELİ" yok, `kisisel.MASKE` var; tek PDF yüklemede de maskeleme çağrılır (monkeypatch sayacı).
  - `test_gercek_etiket_belge_tercihi`: aynı cümle idari ve sözleşmede; model etiketi "Sözleşme Tasarısı Madde 9" → `gercek_etiket(alinti, belge, model_etiketi)` sözleşme bölümünü döndürür; etiket verilmezse ilk eşleşme (idari).
  - `test_kayit_geri_uyum`: `belge_yukle(eski_kayit_okunmayanlar_yok)` çalışır, `okunmayanlar == []`.
  - `test_sadece_teknik_zip` (Review Focus 1): `istenen` bugünkü gibi tüm bölümlerden aranır, `kaynak_turu is None`.
- [ ] **Step 3:** FAIL doğrula.
- [ ] **Step 4: Implement.** `_metin_ve_bolumler(yol)`: baytları oku → `paket.paket_oku(bayt, os.path.basename(yol))` → her
  belge için sayfalar `kisisel.maskele` → bugünkü üst/alt bilgi silme + `maddeleri_bul` AYRI → etiket öneki
  (`tur` + teknik/ekte ` (<ad>)`), tam metin "=== <tür> ===" ayraçlarıyla. Tek belgede `tur == ""` ise bugünkü kod
  yolu birebir. `gercek_etiket(alinti, belge, model_etiketi=None)`: önce model etiketinin öneki hangi `belge` türüyse
  o bölümler; çağıran `sartname_cevapla` model etiketini geçirir. `ihale_karti` ve `istenen_belgeler` girdisi
  `_kaynak_bolumleri(belge)`. `toplu_kontrol.py`: `.zip/.doc` glob'a eklenir; her dosya için "Belgeler: …" ve
  "Okunmadı: …" satırı.
- [ ] **Step 5:** `... -m pytest testler -q` tamamı PASS (271+ önceki dahil); `toplu_kontrol.py | grep "İş deneyim belgesi:"` s01–s10 CLAUDE.md'deki beklenenle aynı.
- [ ] **Step 6: Commit** (taban dosyası, rag.py, toplu_kontrol.py, testler) "rag: EKAP paketini birleşik belge olarak oku, maske, önekli etiket".

### Task 4: Karma bağlam ve not

**Files:**
- Modify: `rag.py` (`_baglam`, `sartname_cevapla` dönüşüne `"karma_not"`), `ajan.py` (`sor` sonunda not ekleme, `karma_notu`)
- Test: `testler/test_karma.py`

**Interfaces:**
- Consumes: bölüm `belge` alanı, `paket.TAM_GIDEN`.
- Produces: `rag._baglam(belge, soru) -> (metin, okunan, secilen_teknik: list[str] | None)`; `sartname_cevapla` sonucu
  `"karma_not": str | None`; `ajan.karma_notu(cevap: str, notlar: list[str]) -> str` (aynı not bir kez eklenir).

- [ ] **Step 1: Failing tests** (`belge["db"]` için sahte nesne: `similarity_search(soru, k)` sabit `sira` listesi döner; model çağrısı yok — `_baglam` ve `karma_notu` doğrudan, `sartname_cevapla` için `_json_iste` sahte):
  - `test_kucuk_paket_tam`: toplam < TAM_SINIR → bağlam tüm bölümler, `secilen_teknik is None`, `karma_not is None`.
  - `test_buyuk_paket_karma`: idari 60k + sözleşme 40k + teknik 300k karakter → bağlamda tüm idari ve sözleşme bölümleri var; teknik bölümlerden yalnız seçilenler (`SECILEN_BOLUM` kadar); sahte db idari bölümü sira'sı da döndürse yalnız teknik/ek olanlar sayılır.
  - `test_karma_not_bicimi`: 8 seçilen etiket → "Not: Teknik şartname uzun olduğu için yalnızca ilgili bölümlerine bakıldı: e1; …; e6 ve 2 bölüm daha".
  - `test_karma_not_bulunamadi_da`: model "bulundu: false" → yine `karma_not` dolu.
  - `test_tam_giden_cok_buyuk`: idari+sözleşme > TAM_SINIR → bugünkü genel seçmeli yol (künye + arama); `karma_not is None`, `okunan` bugünkü gibi.
  - `test_tek_buyuk_pdf_degismedi`: önceki davranış (bugünkü seçmeli yol) aynen.
  - `test_ajan_karma_notu`: `ajan.karma_notu("Cevap.", [n, n])` → "Cevap.\n\n" + n (bir kez).
- [ ] **Step 2:** FAIL doğrula.
- [ ] **Step 3: Implement.** `_baglam`: `belge["tam"]` → bugünkü; değilse `tam_kisim = [b for b in bolumler if b["belge"] in TAM_GIDEN]`,
  toplam ≤ TAM_SINIR ve paket ise teknik/ek indekslerinden `_anahtar_kelimeyle_bul` + `db.similarity_search(soru, k=SECILEN_BOLUM*3)`
  süzülerek en çok `SECILEN_BOLUM`; aksi hâlde bugünkü yol. `sartname_cevapla` `karma_not` üretir. `ajan.sor`: sartname_sor
  sonuçlarındaki `karma_not`ları toplar, `deneyim_tamamla`'dan SONRA `karma_notu` ile ekler (liste/tablo cevabında da).
- [ ] **Step 4:** PASS + `testler` tamamı.
- [ ] **Step 5: Commit** "Karma bağlam: büyük pakette teknik şartname seçmeli, kodla not".

### Task 5: Gerçek paket örnekleri ve beklenen değerler (s11+)

**Files:**
- Create: `belgeler/ekap_paketleri/` (git DIŞI; `.gitignore`'a satır), `testler/test_ekap_gercek.py`, `testler/veri/ekap_beklenen.json` (commit edilir: paket adı → beklenen)
- Modify: `.gitignore`, `docs/sartname_test_seti.md` (s11+ bölümü)

**Interfaces:**
- Consumes: `rag.belge_hazirla(yol, ad, vektor=False)`, `rag.is_deneyim_durumu`.

- [ ] **Step 1:** `Desktop/ekap şartnameler`'den 12 paket kopyala (< 3 MB, çeşit): 2023_1518913 (eski biçim, hizmet, taranmış teknik), 2025_990011 (eski biçim, zeyilname, tarih değişikliği), 2025_1140182 (hizmet %25), 2025_1716117 (yapım, sözleşme zeyilnamesi), 2026_1824919 (mal, teknolojik ürün), 2026_1942505 (danışmanlık + ön yeterlik), 2026_2252202 (mal, istenmiyor), 2026_2299867 (yapım %75), 2026_2371347 (hizmet, zeyilname benzer iş), 2026_2396948 (hizmet %15), 2026_2399122 (mal, metinli docx teknik), 2026_2207639 (taranmış teknikler).
- [ ] **Step 2:** Her paketin idari (danışmanlıkta ön yeterlik) şartnamesinin 7.3.1 / 7.5.1 maddesini ELLE oku (kodun çıktısına bakmadan; `paket.html_metni` + metin araması), beklenen değeri `ekap_beklenen.json`'a yaz: `{"durum": "isteniyor|istenmiyor", "madde": "7.3.1", "oran": "%25" | null, "kaynak_turu": "...", "okunmayan_sayisi": n, "maske": true}`.
- [ ] **Step 3: Test** `test_ekap_gercek.py` (paket klasörü yoksa `pytest.skip`): her paket için durum/madde/oran/kaynak türü beklenene eşit; `metin` içinde ilgili personel adı yok (Madde 1.1 e değeri maske); 2371347'de "ARAÇ VE/VEYA İŞ MAKİNESİ" idari bölümde; danışmanlıkta (1942505) iş deneyimi yanlış "istenmiyor" vermiyor (beklenen JSON'daki değer ya da `istenen is None`).
- [ ] **Step 4:** Koş; uyuşmayanları düzelt (kodda) ya da gerçekten belirsizse Erdem'e sorulacaklar listesine yaz. Danışmanlık için spec kuralı: idarinin yanlış maddesi seçilip "istenmiyor" çıkıyorsa danışmanlıkta (ön yeterlik varken idariden) iş deneyimi tespiti kapatılır.
- [ ] **Step 5: Commit** (.gitignore, test, JSON, doküman; paketler hariç) "s11+ gerçek EKAP paket testi".

### Task 6: Arayüz ve API

**Files:**
- Modify: `app.py:41-75` (kabul türleri, mesajlar, okunan/okunmayan listesi), `sunucu/belgeler/isleme.py` (`dosya_dogrula`), `sunucu/belgeler/api.py` (`belge_cikti`)
- Test: `sunucu/testler/test_belgeler.py` (yeni testler)

**Interfaces:**
- Consumes: `paket.on_kontrol`, `paket.PaketHatasi`, belge kaydındaki `okunmayanlar`, `belgeler`.
- Produces: API belge çıktısına `"okunmayanlar": list`, `"belgeler": list` (eski kayıtta `[]`).

- [ ] **Step 1: Failing API tests:** `test_zip_kabul` (sentetik EKAP paketi → 202/200 ve `uzanti == ".zip"`), `test_html_doc_kabul`, `test_ole_doc_red_400_mesaj` ("eski Word"), `test_bomba_red_400`, `test_cikti_okunmayanlar` (işlenmiş kayıtta liste döner), `test_eski_kayit_okunmayanlar_bos`.
- [ ] **Step 2:** FAIL doğrula (`cd sunucu && ../.venv/Scripts/python.exe -m pytest testler/test_belgeler.py -q`).
- [ ] **Step 3: Implement.** `dosya_dogrula`: uzantı listesi (".pdf", ".docx", ".doc", ".zip"); tür `paket.on_kontrol` ile (imza esas); `PaketHatasi` → `DosyaGecersiz(str(e))`; pdf sayfa kontrolü bugünkü gibi; zip/html'de `sayfa=None`. Saklanan uzantı imzadan (`.zip`, `.doc` HTML için, `.pdf`, `.docx`). `belge_cikti`'ye iki alan. `app.py`: `type=["pdf","docx","doc","zip"]`; etiket "PDF, Word ya da EKAP ihale dokümanı (.zip) — en fazla 10 MB"; `PaketHatasi` mesajını göster; 10 MB üstünde spec'teki mesaj; yüklemeden sonra `st.caption("Okunan: " + …)` ve okunmayan varsa `st.warning("Okunmayan dosyalar: ad (neden), …")`.
- [ ] **Step 4:** API testleri tamamı PASS (133+); çekirdek `testler` PASS.
- [ ] **Step 5:** Streamlit'i yeniden başlatıp (modül önbelleği) sentetik paket + gerçek 2026_2252202 paketini yükleme: model çağırmadan doğrulanamaz (kart Terra'ya gider) → bu adım Görev 7'deki maliyetli denemeye bırakılır; burada yalnız `rag.belge_hazirla` + `app` içe aktarma hatasızlığı (`python -c "import app"` değil; `streamlit` başlatıp sağlık ucu `curl -s localhost:8501/_stcore/health` → `ok`).
- [ ] **Step 6: Commit** "Arayüz ve API: EKAP zip / HTML .doc yükleme, okunmayan dosyalar".

### Task 7: Bağımsız doğrulama, model testi, dokümantasyon

**Files:**
- Modify: `CLAUDE.md` (Durum, Dosyalar, Testler, Temel tasarım kararları: paket + maske kuralları)

- [ ] **Step 1:** Alt ajanlar (CLAUDE.md "Alt ajanla test" kuralları; OpenAI YASAK, proje dosyası değiştirme YOK):
  (a) ZORLAYICI: 45+ girdi — bozuk/kesik zip, iç içe zip, Türkçe adlar, yanlış uzantılar, büyük/küçük harf başlıklar,
  danışmanlık, zeyilnameli, taranmış teknik, maske yanlış pozitif/negatif (İKN, tutar, vergi no, sabit hat, TC), karma
  sınırında (250.000 ± 1) paketler, Erdem'in 71 paketinin tamamında `paket_oku` + `belge_hazirla(vektor=False)` çökme
  taraması ve beklenen iş deneyimi tablosunun kodsuz bağımsız çıkarımı (Task 5 JSON ile karşılaştır).
  (b) KOD İNCELEME: `git diff 01b48c8..HEAD`; güvenlik (zip, yol, bellek), geri uyum, etiket/istenen karışması, karma seçim, API ortak önbellek tutarlılığı.
- [ ] **Step 2:** Bulguları doğrula → önce başarısız teste dök → düzelt → tüm ücretsiz testler + ajan betikleri yeniden.
- [ ] **Step 3:** Erdem'e maliyet söyleyerek: `SARTNAME_MODEL=gpt-6-luna .venv/Scripts/python.exe -u ui_testi.py ...` (~$0,04) → 10/10 beklenir.
- [ ] **Step 4:** CLAUDE.md güncelle; commit. Push öncesi Terra ui_testi (~$0,3) ve gerçek bir EKAP paketiyle uçtan uca deneme (kart Terra ~$0,03) Erdem onayıyla.
