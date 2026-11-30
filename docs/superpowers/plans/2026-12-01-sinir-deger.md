# Sınır Değer (Kural Motoru Konu 5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Yapım ve hizmet ihalelerinde sınır değeri KOD hesaplasın; formüller tebliğ metnine, R katsayısı KİK kararına kanıtla bağlı olsun, metin değişince kural kapansın.

**Architecture:** Mevzuat metin çıkarıcısı Genel Tebliğ'deki Word denklemlerini düz metne, formül resmini parmak izine çevirir; R kararı mevzuat DB'ye ayrı belge olarak yüklenir. Yeni `sinir.py` saf hesap + R okuma + girdi tespiti; `mevzuat.sinir_cevabi` teminat/süre/eşik yollarıyla aynı sözleşmeyle `mevzuat_cevapla` adım 4'e eklenir.

**Tech Stack:** Python (.venv), python-docx + lxml (OMML), PostgreSQL/pgvector (Docker `ihale-pg`), `decimal.Decimal`.

**Spec:** `docs/superpowers/specs/2026-12-01-sinir-deger-design.md` (her görevden önce oku; § numaraları oraya atıf).

## Global Constraints
- Python her zaman `.venv/Scripts/python.exe`; ortam `PYTHONIOENCODING=utf-8 PYTHONPATH=.`; proje kökünden çalıştır.
- Kodda her satıra kısa Türkçe açıklama yorumu (CLAUDE.md). Commit mesajı Türkçe, sonunda `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- OpenAI'ye istek giden HİÇBİR şey Erdem onayı olmadan çalışmaz: `mevzuat_yukle.py` (`--sadece-metin` hariç), `mevzuat_testi.py`, `ui_testi.py`, `veri_testi.py`, `simulasyon.py`, `ajan.sor`. Önce tahmini maliyet söylenir.
- `.env`, `*.db`, `belgeler/` asla commit edilmez; commit öncesi `git status`.
- Tutar/tarih SADECE kullanıcının kendi mesajlarından (`kullanici_metinleri`). R, N, eşik SADECE yüklü metinden; koda rakam yazılmaz (N 1,00/1,20 ve %40/%120/%60 sabitleri kanıtlı kural satırlarına bağlı olmak şartıyla kodda durabilir).
- Hesap `Decimal`, yuvarlama `ROUND_HALF_UP`. Yapım ara yuvarlama: Tort1, σ, Tort2 → 0,01; C, K → 0,001; SD → 0,01.
- Emin değilsen HESAPLAMA, SOR. Yanlış "altında/üstünde" en kötü hata.
- Sahte model (yerel testlerde): `mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None, "dayanaklar": [], "eksik_bilgi": None}`.
- Çağrı biçimi: `mevzuat.mevzuat_cevapla(soru, bugun=date(2026,12,1), kullanici_metni=soru, kullanici_metinleri=[soru, *önceki_kullanıcı_mesajları_yeniden_eskiye])`.
- Tüm yeni testler `kural_testi_yerel.py` içinde yeni bölüm `sinir` (dosyanın mevcut `if kos("..."):` + `assert` + son satırda `print("sinir: hepsi geçti")` stili). Koşma: `.venv/Scripts/python.exe kural_testi_yerel.py sinir`.

## Review Focus
1. Karışık yazımlı teklif listesi ("4,1 milyon; 4.250.000 TL; 4 milyon 300 bin; 3.950.000") → dördü de doğru okunmalı, okunamayan varsa hesap yok + soru. (Test: Task 5 `liste_yazimlari`.)
2. Listede aynı tutar iki kez → "aynı teklifi veren iki istekli mi?" sorusu, hesap yok. (Test: Task 5 `ayni_tutar_iki_kez`.)
3. Kullanıcının teklifi SD'ye eşit ya da 1 kuruştan yakın / iki hesapta farklı tarafta → "sınırda", altında/üstünde denmez. (Test: Task 3 `konum_sinirda`.)
4. "yemek ihalesi" (malzemeli mi değil mi belirsiz; R 0,77 vs Diğer 0,78) → R grubu sorulur. (Test: Task 5 `yemek_belirsiz`.)
5. YM etiketsiz ya da etiketten sonra ("5 milyon ym, teklifler 4,2 4,4 5,1 milyon") → YM doğru ayrılır; ayrılamazsa soru. (Test: Task 5 `ym_sonra_etiket`.)

---

### Task 1: Genel Tebliğ formüllerini metne çevir

**Files:**
- Modify: `mevzuat_indir.py` (`_metin`, `ac_ve_oku`, `metinleri_yenile`)
- Test: `kural_testi_yerel.py` (bölüm `sinir`, alt başlık "formül metni")

**Interfaces:**
- Produces: `mevzuat_indir.FORMUL_BASLIK = {"Kamu İhale Genel Tebliği"}`; `mevzuat_indir._metin(veri: bytes, uzanti: str, formul: bool = False) -> str | None`. `formul=False` iken çıktı BUGÜNKÜYLE BAYT BAYT AYNI. `formul=True` iken paragraf/hücre metni XML üzerinden yürünür: `w:t` metni, `m:oMath` → doğrusal metin, `w:drawing`/`v:imagedata` → `[formül görseli sha256:<ilk 12 hex>]` (resim baytının sha256'sı, `part.related_parts[rId]`).
- OMML doğrusal kuralları: `m:f` → `(pay)/(payda)`; `m:sSub` → taban+alt (Tort1, Tn); `m:sSup` → taban+`^`+üst; `m:rad` → `√(…)`; `m:nary` → `Σ(…)`; `m:d` → `(…)`; diğerleri: çocukların metni.

- [ ] **Step 1: Failing test** — `sinir` bölümüne:
```python
import mevzuat_indir, pathlib
gt = pathlib.Path("belgeler/mevzuat/acik/1571/kamu_ihale_genel_tebligiguncel_-_yururluk_tarihi_15-11-2026.docx").read_bytes()
eski = mevzuat_indir._metin(gt, ".docx")                              # varsayılan: değişmemeli
yeni = mevzuat_indir._metin(gt, ".docx", formul=True)
assert "SD (Sınır değer) = \n" in eski or "SD (Sınır değer) = " in eski   # bugünkü davranış (formül boş)
assert "(K×Tort2)/(C×N)" in yeni.replace(" ", ""), "SD formülü metinde yok"
assert "(3,2C-C^2-0,6)/(C+1)" in yeni.replace(" ", "").replace("−", "-")
assert "[formül görseli sha256:" in yeni                              # 79.1.2 resmi
for yol in pathlib.Path("belgeler/mevzuat/acik/1571").glob("Mülga*.docx"):   # varsayılan çıktı değişmedi
    b = yol.read_bytes(); assert mevzuat_indir._metin(b, ".docx") == mevzuat_indir._metin(b, ".docx", formul=False)
```

- [ ] **Step 2:** `.venv/Scripts/python.exe kural_testi_yerel.py sinir` → FAIL (`formul` parametresi yok).
- [ ] **Step 3:** `_metin(..., formul)` uygula; `ac_ve_oku` ve `metinleri_yenile` `formul=(belge başlığı in FORMUL_BASLIK)` geçsin (`metinleri_yenile` başlığı mevcut .txt'nin `BAŞLIK:` satırından okur).
- [ ] **Step 4:** Test PASS. Çıktıdaki gerçek doğrusal metni yazdır ve Task 4'te kanıt olarak kullanılacak tam dizgileri bu dosyanın sonuna "Task 1 çıktısı" diye not et (Tort1, σ, Tort2, üç K, SD, resim izi).
- [ ] **Step 5:** Commit: `Mevzuat metni: Genel Tebliğ formülleri düz metne, formül resmi parmak izine`.

### Task 2: R kararını mevzuat belgesi olarak tanıt

**Files:**
- Create: `belgeler/mevzuat/r_katsayisi/2026/bilgi.json` (git dışı; içerik aşağıda)
- Modify: `mevzuat_hazirla.py` (yeni `yerel_belgeler`), `mevzuat_yukle.py` (`belgeleri_yaz` içinde `dokler += mh.yerel_belgeler()`)
- Test: `kural_testi_yerel.py` `sinir`

**Interfaces:**
- `bilgi.json`: `{"ad": "KİK Kurul Kararı 2026/DK.D-25 (Sınır Değer Tespit Katsayısı)", "karar_tarihi": "21.01.2026", "gecerli_bas": "2026-02-01", "kaynak_url": "https://ekap.kik.gov.tr/ekap/Oku.aspx"}`
- Produces: `mevzuat_hazirla.R_ZINCIR = "Sınır Değer Tespit Katsayısı Kararı"`; `mevzuat_hazirla.yerel_belgeler(bugun: date | None = None) -> list[dict]` — `dokumanlar()` ile AYNI anahtarlar (`id`="r_katsayisi_<yıl>", `ust_id`, `zincir`=R_ZINCIR, `dosya`, `ek`=False, `ad`, `metin_adi`, `tur`="karar", `is_turu`="hizmet", `yururluk`=gecerli_bas, `rg_tarih`=None, `rg_sayi`=None, `kaynak_url`, `metin`). Metin `mevzuat_indir._metin(karar.docx, ".docx")`. Sadece `gecerli_bas <= bugun` olan EN YENİ yıl döner (tek belge, guncel).

- [ ] **Step 1: Failing test:**
```python
import mevzuat_hazirla as mh
d = mh.yerel_belgeler(date(2026, 12, 1))
assert len(d) == 1 and d[0]["zincir"] == mh.R_ZINCIR and d[0]["yururluk"] == date(2026, 2, 1)
assert "Diğer Hizmetler | 0,78" in d[0]["metin"] and "1/2/2026 ve sonrasında" in d[0]["metin"]
assert mh.yerel_belgeler(date(2026, 1, 15)) == []                    # karar henüz geçerli değil
p = mh.parcala(d[0]["metin"], d[0]); assert p and all(x["metin"] for x in p)
```
- [ ] **Step 2:** FAIL koş. **Step 3:** uygula. **Step 4:** PASS koş.
- [ ] **Step 5:** Commit: `Mevzuat: R katsayısı kararı yerel belge olarak (yıl klasöründen, en yeni geçerli olan)`.

### Task 3: Veritabanına yükle — DURMA NOKTASI (ücretli)

**Files:** yok (komutlar)

- [ ] **Step 1:** Yedek gerekmez (mevzuat DB tekrar üretilebilir) ama önce sayım: `.venv/Scripts/python.exe -c "import mevzuat_db;db=mevzuat_db.baglan();print(db.execute('select count(*),count(embedding) from mevzuat_parca').fetchone())"`.
- [ ] **Step 2:** `.venv/Scripts/python.exe mevzuat_indir.py --metin-yenile` (ücretsiz). Beklenen: yalnızca Genel Tebliğ .txt'leri değişir (`git`-dışı; `metin/` altında tarih kontrolüyle doğrula).
- [ ] **Step 3:** `.venv/Scripts/python.exe mevzuat_yukle.py --sadece-metin` (ücretsiz). Çıktıdaki "N vektörü yeniden hesaplanacak parça" sayısını al; maliyeti `N × ortalama parça tokenı (≈ 2500 karakter / 2,56) × $0.02/1M` ile tahmin et.
- [ ] **Step 4: DUR.** Erdem'e: değişen belge/parça sayısı + tahmini $ — onay iste. Onaysız devam yok.
- [ ] **Step 5 (onaydan sonra):** `.venv/Scripts/python.exe mevzuat_yukle.py`. Sonra `.venv/Scripts/python.exe kural_testi_yerel.py` (TÜM bölümler) ve `.venv/Scripts/python.exe mevzuat_testi_yerel.py` → hepsi geçmeli (Genel Tebliğ parçaları değişti; başka kuralın kanıtı bozulduysa kanıtı yeni metne göre düzelt, KAPATMA).
- [ ] **Step 6:** Commit (sadece kod/test değiştiyse).

### Task 4: `sinir.py` — saf hesap

**Files:**
- Create: `sinir.py`
- Test: `kural_testi_yerel.py` `sinir`

**Interfaces (Produces):**
- `yapim_sd(ym: Decimal, teklifler: list[Decimal], n: Decimal) -> dict` anahtarlar: `sd` (yuvarlamalı, 45.2 usulü), `sd_tam` (hiç ara yuvarlama yok, 0,01'e), `tort1`, `sigma`, `tort2`, `c`, `k`, `aralik_disi` (list), `sapma_disi` (list), `durum` ∈ {"normal","tek","aralik_bos","taban"}.
  `durum`: "tek" = %40–%120'de tek teklif (Tort2 = o); "aralik_bos" = hiç yok (SD = YM×0,40); "taban" = hesap YM×0,40 altına düştü. Aralıkta 2+ teklif ama σ hesabı için n−1 = 0 olamaz (2 teklif → n−1 = 1, sorun yok).
- `hizmet_sd(ym: Decimal, teklifler: list[Decimal], r: Decimal) -> dict` anahtarlar: `sd`, `sd_tam`, `sayilan`, `disarida` (YM×0,60'tan düşük ya da YM'den yüksek), `ortalama`. Sayılan yoksa n = 0 → SD = YM × R (formül: (YM+0)/(0+1)×R) — `durum`="sayilan_yok" ile işaretle (cevap bunu varsayım olarak yazar).
- `sinirlar_teklifsiz(tur: str, ym: Decimal, r: Decimal | None = None, n: Decimal | None = None) -> dict` → hizmet: `{"alt": ym*0,60*r (hariç), "ust": ym*r (dahil)}`; yapım: `{"alt": ym*0,40 (dahil), "ust": ym*0,855/n}`.
- `konum(teklif: Decimal, s: dict) -> str` ∈ {"alti","ustu","esit","sinirda"}: `teklif < sd` ve `teklif < sd_tam` ve `sd - teklif >= 0,01` → "alti"; simetrik "ustu"; `teklif == sd == sd_tam` → "esit" (altında sayılmaz); diğer her şey "sinirda".

- [ ] **Step 1: Failing tests:**
```python
import sinir; from decimal import Decimal as D
T = [D(x) for x in "38700 44000 48000 49500 55000 62000 68200 69000 72200 82000 112800 123300".split()]
s = sinir.yapim_sd(D(100000), T, D("1.20"))                           # Tebliğ 45.2 örneği
assert (s["tort1"], s["sigma"], s["tort2"], s["c"], s["k"], s["sd"]) == \
       (D("66270.00"), D("20317.05"), D("63237.50"), D("0.632"), D("0.627"), D("52281.00")), s
assert s["aralik_disi"] == [D(38700), D(123300)] and s["sapma_disi"] == [D(44000), D(112800)]
assert [t for t in T if sinir.konum(t, s) == "alti"] == [D(38700), D(44000), D(48000), D(49500)]
assert sinir.yapim_sd(D(100000), [D(70000)], D(1))["durum"] == "tek"
assert sinir.yapim_sd(D(100000), [D(30000), D(130000)], D(1))["sd"] == D("40000.00")
h = sinir.hizmet_sd(D(1000000), [D(x) for x in (700000, 800000, 900000, 550000, 1050000)], D("0.78"))
assert h["sd"] == D("663000.00") and h["disarida"] == [D(550000), D(1050000)]
assert sinir.hizmet_sd(D(1000000), [D(600000), D(1000000)], D("0.78"))["sayilan"] == [D(600000), D(1000000)]   # sınırlar dahil
# Review Focus 3: konum_sinirda
assert sinir.konum(D("52281.00"), s) in ("esit", "sinirda") and sinir.konum(D("52280.995"), s) == "sinirda"
# teklifsiz sınırlar kesin mi: rastgele 2000 teklif kümesi (random.seed(1)) yapımda alt<=sd<=ust+0,01, hizmette alt<sd<=ust
```
- [ ] **Step 2:** FAIL. **Step 3:** uygula (Decimal, `quantize(..., ROUND_HALF_UP)`; σ için `Decimal.sqrt()`). **Step 4:** PASS (rastgele özellik testi dahil; tutmazsa `ust` sabitini yükseltme — DUR ve spec §5.4'e göre sadece alt sınırı ver).
- [ ] **Step 5:** Commit: `Sınır değer: yapım ve hizmet hesabı (Tebliğ 45.2 örneği birebir)`.

### Task 5: `sinir.py` — R okuma, kural satırları, girdi tespiti

**Files:**
- Modify: `sinir.py`, `kurallar.py` (KURALLAR'a `sd_*`), `docs/kurallar.md` (yeniden üret)
- Test: `kural_testi_yerel.py` `sinir` + `tablo` bölümü (bütün kurallar etkin)

**Interfaces (Produces):**
- `sinir.GRUPLAR = ["Araç Kiralama Hizmetleri", "Bilgisayar Sistemlerine Yönelik Hizmetler", "Malzemeli Yemek Hizmetleri", "Mühendislik Hizmetleri", "Sigorta Hizmetleri", "Personel/Öğrenci Taşıma Hizmetleri", "Diğer Hizmetler"]`
- `sinir.r_oku(metin: str) -> dict` (saf): `{grup: Decimal, "_bas": date}`; 7 satır sırayla, 0,5 < R < 1, "İlanı veya duyurusu D/M/YYYY ve sonrasında" cümlesi; biri tutmazsa `{"_hata": "..."}`. `"_son"` = `_bas` + 1 yıl − 1 gün.
- `sinir.r_degerleri(db, bugun: date, yenile: bool = False) -> dict` — R_ZINCIR güncel belgesinden okur, süreç önbelleği; bugün dönem dışıysa `{"_hata": "yeni dönem R katsayısı kararı yüklenmedi"}`.
- `kurallar.KURALLAR += [_sd(id, zincir, madde, fikra, kanit, aciklama) …]`: `sd_yapim_aralik`, `sd_yapim_ort`, `sd_yapim_k`, `sd_yapim_formul`, `sd_yapim_n`, `sd_yapim_tek`, `sd_hizmet_personel`, `sd_hizmet_formul` (Task 1 resim izi + "yüzde 60’ından düşük ve yaklaşık maliyetten yüksek olanlar dışındaki"), `sd_r` (R_ZINCIR, kanıt "personel çalıştırılmasına dayalı olmayan hizmet alımı ihalelerinde sınır değer tespitinde ekte yer verilen R katsayılarının kullanılmasına"), `sd_sonuc_hizmet` / `sd_sonuc_yapim` (Yön. 59(2)/60(2) "açıklama istenmeksizin reddedilir"), `sd_esik_yari_hizmet` / `sd_esik_yari_yapim` (59(3)/60(3)), `sd_liste` (59(5)), `sd_mal_yok` (Mal Yön. 58 "diğer tekliflere veya yaklaşık maliyete göre teklif fiyatı aşırı düşük olanları tespit eder"). Formül satırlarının kanıtı Task 1 çıktısındaki doğrusal dizgiler. `konu="sinir"`.
- Girdi tespiti (hepsi `kurallar.sade` metin üzerinde):
  - `sinir_turu(metin: str) -> str | None` ∈ {"hesap","tanim_r", None} (spec §5.1 NİYET / KAPSAM_DISI).
  - `personel_mi(k: str) -> bool | None` — açık ifade yoksa None (temizlik/güvenlik → None, VARSAYMA).
  - `r_grubu(k: str) -> list[str]` — eşleşen GRUPLAR; "yemek" geçip "malzemeli/malzemesiz" yoksa `["Malzemeli Yemek Hizmetleri", "Diğer Hizmetler"]` (belirsiz).
  - `n_bul(k: str) -> Decimal | None` (açık "N 1,2" / "sınır değer katsayısı 1,00"), `n_tahmin(k: str) -> list[Decimal]` (iş kelimesinden; belirsizse `[1.00, 1.20]`).
  - `girdiler(metinler: list[str], bugun: date) -> dict` → `{"ym", "kar_haric_ym", "benim", "teklifler", "gecersiz", "ilan", "_soru"}`; `_soru` doluysa hesap yok. `kurallar.tutarlari_bul` / `_etiket_ata` / `sureler.tarihleri_bul` kullanır, gerekirse genişletir (spec §9).

- [ ] **Step 1: Failing tests:**
```python
import sinir, kurallar, mevzuat_db; db = mevzuat_db.baglan(); B = date(2026, 12, 1)
r = sinir.r_degerleri(db, B, yenile=True)
assert r["Diğer Hizmetler"] == D("0.78") and r["Bilgisayar Sistemlerine Yönelik Hizmetler"] == D("0.87") and r["_bas"] == date(2026, 2, 1)
assert "_hata" in sinir.r_degerleri(db, date(2027, 2, 15), yenile=True)
assert "_hata" in sinir.r_oku("Diğer Hizmetler | 0,78")              # eksik tablo reddedilir
assert all(kurallar.etkin_kurallar(db, yenile=True)[k["id"]] for k in kurallar.KURALLAR if k["konu"] == "sinir")
bozuk = {**kurallar.KURAL["sd_yapim_formul"], "kanit": "(K×Tort2)/(C×N×2)"}; assert not kurallar.kural_durumu(bozuk, db)
g = sinir.girdiler(["ym 5 milyon, teklifler 4,1 milyon; 4.250.000 TL; 4 milyon 300 bin; 3.950.000"], B)   # liste_yazimlari
assert g["ym"] == D(5000000) and sorted(g["teklifler"]) == [D(3950000), D(4100000), D(4250000), D(4300000)] and not g["_soru"]
assert sinir.girdiler(["ym 5 milyon teklifler 4,2 milyon 4,2 milyon 4,6 milyon"], B)["_soru"]           # ayni_tutar_iki_kez
g = sinir.girdiler(["5 milyon ym, teklifler 4,2 4,4 5,1 milyon"], B)                                     # ym_sonra_etiket
assert g["ym"] == D(5000000) and g["teklifler"] == [D(4200000), D(4400000), D(5100000)] or g["_soru"]
assert len(sinir.r_grubu(kurallar.sade("yemek ihalesi sınır değer"))) == 2                               # yemek_belirsiz
assert sinir.personel_mi(kurallar.sade("temizlik ihalesi")) is None
assert sinir.n_bul(kurallar.sade("sınır değer katsayısı (N) 1,00")) == D("1.00")
g = sinir.girdiler(["ym 100 bin, teklifler 44 bin, 48 bin, 55 bin; 44 bin TL'lik teklif elendi"], B)
assert g["teklifler"] == [D(48000), D(55000)] and g["gecersiz"] == [D(44000)]                           # elenen çıkar
g = sinir.girdiler(["ym 100 bin, teklifler 48 bin 55 bin 62 bin, bizim teklif 50 bin"], B)
assert D(50000) in g["teklifler"] and g["benim"] == D(50000) and len(g["teklifler"]) == 4               # kendi teklifi eklenir
```
- [ ] **Step 2:** FAIL. **Step 3:** uygula; `docs/kurallar.md` yeniden üret (`python -c "import kurallar; open('docs/kurallar.md','w',encoding='utf-8').write(kurallar.uzman_sayfasi())"`). **Step 4:** `kural_testi_yerel.py sinir` ve `kural_testi_yerel.py tablo` PASS.
- [ ] **Step 5:** Commit: `Sınır değer: R kararından okuma, kanıtlı kural satırları, girdi tespiti`.

### Task 6: `mevzuat.sinir_cevabi` ve yönlendirme

**Files:**
- Modify: `mevzuat.py` (`sinir_sorusu`, `sinir_cevabi`, `mevzuat_cevapla` adım 2 ve 4, `kural_konusu_mu`), gerekirse `ajan.py` (`belge_gerekli_mi` yalnızca `kural_konusu_mu` üzerinden)
- Test: `kural_testi_yerel.py` `sinir` (mevzuat_cevapla üzerinden, sahte model)

**Interfaces:**
- Consumes: Task 4-5 fonksiyonları; `esik.degerler(db, bugun)` anahtarları `esik_yapim`, `esik_genel`, `esik_diger`; `_kural_alintisi(kural_id, db)`; `SON_NOT`, `KURAL_NOTU`, `_birlestir`.
- Produces: `sinir_sorusu(metinler: list[str], bugun: date) -> tuple[str | None, list[str]]` (eşik yolundaki gibi: tür + eskiden yeniye kullanılan metinler; takip en çok 3 tur; liste mesajı "mesajın çoğu tutar" ise 12 kelime sınırına takılmaz). `sinir_cevabi(is_turu, metinler, bugun, db) -> dict | None` diğer kural yollarıyla aynı sözleşme. Cevap yapısı spec §5.3 / §5.4 sırasıyla; kaynaklar `_kural_alintisi` + R satırı birebir.

- [ ] **Step 1: Failing tests** (her biri `mevzuat_cevapla` ile; `c = cevap["cevap"]`):
  - 45.2 örneği yapım, N 1,20 yazılı, "teklifim 49.500" → `"52.281,00"` in c, `"ALTINDA"` ya da "altında" in c, kaynaklarda "Kamu İhale Genel Tebliği" ve `cevap["kural"]`.
  - Hizmet "diğer", YM 1.000.000, teklifler 700/800/900 bin, 550 bin, 1,05 milyon, "personel çalıştırmaya dayalı değil", "bakım onarım hizmeti" → `"663.000,00"` in c, "0,78" in c, R kaynağında "Diğer Hizmetler".
  - Personele dayalı, "kar hariç ym 2.400.000, teklifim 2.350.000" → "2.400.000,00" in c ve "altında" in c.
  - Teklif öncesi hizmet "diğer", YM 1.000.000 → "468.000" in c ve "780.000" in c ve "tahmini" ya da "yazarsanız" in c; hesaplanmış tek SD YOK.
  - Mal alımı "mal alımında sınır değer nasıl hesaplanır" → "formül" in c ve "Mal Alımı İhaleleri Uygulama Yönetmeliği" kaynakta; rakam yok. Danışmanlık için aynı ("formül" in c, rakam yok).
  - Eşik yarısı: 45.2 örneği (YM 100.000, yapım) → c'de "ilan" ve "açıklama istenmeksizin" seçeneği anılır (YM < esik_yapim/2); YM 500 milyon yapım + teklifler → "açıklama istenmesi zorunlu" (YM ≥ esik_yapim/2 ise; değeri `esik.degerler` ile test içinde hesapla, rakam yazma). Her iki durumda 59(5)/60(5) liste notu ve "listede olup olmadığını kontrol edin".
  - İş türü yok → `cevap["soru_sor"]` dolu, rakam yok. Temizlik ihalesi, personele dayalı mı belirsiz → soru.
  - İlan tarihi "ilan 15.01.2026" hizmet → R yüklü değil, rakam yok.
  - Takip: önce "yapım işi sınır değer hesapla N 1,00", sonra "ym 100 bin teklifler 44 bin 48 bin 55 bin 62 bin" → hesap yapılır.
  - Aynı mesajda "sınır değer ne çıkar ve kesin teminat ne kadar" (teklifler + YM verili) → iki cevap `_birlestir` ile, SON_NOT bir kez.
  - Yanlış öncül "sınır değer yaklaşık maliyetin %80'i değil mi" (hizmet) → "Dikkat" in c.
  - `mevzuat.kural_konusu_mu("bu ihalede teklifler 4,1 4,3 milyon ym 5 milyon sınır değer ne")` True.
- [ ] **Step 2:** FAIL. **Step 3:** uygula. **Step 4:** `kural_testi_yerel.py` TÜM bölümler + `mevzuat_testi_yerel.py` PASS (gerileme yok).
- [ ] **Step 5:** Commit: `Kural motoru konu 5: sınır değer cevabı (oturum sonrası kesin, teklif öncesi kesin aralık, sor korumaları)`.

### Task 7: Alt ajanla zorlayıcı test ve kod incelemesi (ZORUNLU, CLAUDE.md)

- [ ] **Step 1:** İki ajan, `general-purpose`, model opus, arka planda, CLAUDE.md "Alt ajanla test" bölümündeki istem kurallarıyla (proje yolu, .venv, ortam, scratchpad, OpenAI yasağı, sahte model, çağrı biçimi, "dosya değiştirme"):
  1. Zorlayıcı test: 45+ sınır değer sorusu (karaktersiz, yazım hatalı, liste biçimleri, sınıra eşit teklif, tek teklif, aralık dışı, iki-üç tur, mal/danışmanlık, yanlış öncül, R grubu belirsiz, N belirsiz, geçmiş ilan tarihi); beklenen SD'yi KODU ÇALIŞTIRMADAN tebliğ formülünden kendisi hesaplar; KRİTİK/ÖNEMLİ/KÜÇÜK raporlar.
  2. Kod inceleme: `git diff c4d867e..HEAD`; yanlış sonuç, Decimal/yuvarlama, regex yanlış pozitifi, takip karışması, kanıtın formülü gerçekten bağlayıp bağlamadığı, çökme.
- [ ] **Step 2:** Her bulguyu kendin doğrula; gerçek olanı ÖNCE `kural_testi_yerel.py` yeni bölüm `sinir_ajan`'a başarısız test olarak yaz, sonra düzelt.
- [ ] **Step 3:** Tüm ücretsiz testler + ajanın betiği yeniden (gerileme). Commit: `Sınır değer: alt ajan bulguları düzeltildi`.

### Task 8: Uçtan uca (ücretli, onaylı) ve belgeler

- [ ] **Step 1:** `mevzuat_testi.py`'ye ~10 sınır değer sorusu ekle (beklenen: rakam + kaynak; mal → formül yok; teklif öncesi → aralık).
- [ ] **Step 2:** Erdem'e maliyet söyle (~$0,01, Luna) → onayla `.venv/Scripts/python.exe -u mevzuat_testi.py --son 10 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "` → 10/10.
- [ ] **Step 3:** CLAUDE.md: "Konu 5: Sınır değer (YAPILDI)" bölümü (formül kanıtı yöntemi, R kararı yıllık yükleme adımı: kararı EKAP'tan indir → `belgeler/mevzuat/r_katsayisi/<yıl>/karar.doc` + `bilgi.json` → Word ile .docx → `mevzuat_yukle.py` → `sinir.r_degerleri(db, bugun, yenile=True)`), "Sıradaki işler" güncelle, test komutları listesine `kural_testi_yerel.py sinir`.
- [ ] **Step 4:** `git status` (belgeler/, .env, *.db yok) → commit. Push Erdem'e sorulur (şartname yolu değişmediyse Terra ui_testi gerekmez).

---
## Task 1 çıktısı (Task 1 Step 4'te doldurulur)

`mevzuat_indir._metin(gt, ".docx", formul=True)` çıktısındaki gerçek satırlar (Genel Tebliğ, 15.11.2026 sürümü; satır no ±):

| Ne | Doğrusal dizgi (metinde birebir) | `rag._duz` sonrası |
|---|---|---|
| Tort1 | `(Tort1 = (Σ(Tn))/(n))` | ` tort 1 tn n ` (Σ silinir; 13 karakter < EN_KISA_ALINTI=15 -> tek başına kanıt OLAMAZ, çevre metinle uzat) |
| σ | `(σ = √((Σ((Tn-Tort1)^2))/(n-1)))` (45.1 ve 45.2 örneğinde iki kez) | ` tn tort 1 2 n 1 ` (σ, √, Σ, ^, /, -, parantez silinir) |
| Tort2 | `(Tort2= (Σ(Ti))/(n))` | ` tort 2 ti n ` (kısa: tek başına kanıt OLAMAZ, çevre metinle uzat) |
| K (C < 0,60) | `C < 0,60 → \t\tK=C` | ` c 0 60 k c ` (kısa: tek başına kanıt OLAMAZ) |
| K (0,60 ≤ C ≤ 1,00) | `K=(3,2 C-C^2-0,6)/(C+1)` (iki kez) | ` k 3 2 c c 2 0 6 c 1 ` |
| K (C > 1,00) | `K=(C^2 -0,8 C+1,4)/(C+1)` | ` k c 2 0 8 c 1 4 c 1 ` |
| SD | `SD (Sınır değer) = (K×Tort2)/(C×N)` (iki kez) | ` sd sınır değer k tort 2 c n ` |
| 79.1.2 hizmet formül resmi | `[formül görseli sha256:bc06300b9e6d]` (rId16, media/image5.wmf; "R: Sınır Değer Tespit Katsayısını" satırından hemen sonra) | ` formül görseli sha 256 bc 06300 b 9 e 6 d ` |

Diğer 4 resim (53.5 yeni birim fiyat, gif): `bc7c0b928a52`, `cc8b928344c1`, `ebdbdd7cef4d`, `29467e64019f`.

UYARI (Task 4 için): `rag._duz` harf/rakam dışını sildiği için `×`, `/`, `-`, `+`, `^`, `√`, `Σ`, `σ`, parantez ve ondalık
virgül kanıt eşleşmesinde YOK SAYILIR (ör. `(K×Tort2)/(C×N)` ile `(K+Tort2)/(C-N)` aynı `_duz` biçimini verir;
`3,2` -> `3 2`). Formül yapısının değişmesini yakalamak için kanıt kontrolüne ek olarak ham metinde (operatörlerle)
birebir alt dizgi kontrolü düşünülmeli. Resim izi hex'i `_duz`'da harf/rakam arasında bölünür ama sıra korunur
(farklı resim farklı dizi verir).
