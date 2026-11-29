# Tablolarda İKN'den EKAP bağlantısı — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sonuç listesi ve açık ilan tablolarında İKN hücresi tıklanınca ihale EKAP'ta açılsın.

**Architecture:** Bağlantıyı saf bir fonksiyon (`ajan.ekap_baglantisi`) üretir; `ajan.ekap_satirlari` tablo satırlarındaki
"İKN" değerini bağlantıya çevirir. `ajan.tablo_yap` değişmez (terminal, testler, simülasyon etkilenmez). `app.py` sadece
ekranda çevirir ve `st.column_config.LinkColumn` ile `#` sonrasını (asıl İKN) gösterir.

**Tech Stack:** Python, Streamlit 1.67 (`LinkColumn(display_text=<düzenli ifade>)`: ilk yakalama grubu gösterilir).

**Spec:** `docs/superpowers/specs/2026-11-30-ekap-baglantisi-design.md`

## Global Constraints
- Adres: `https://ekapv2.kik.gov.tr/ekap/search/{yıl}_{numara}#{asıl İKN}` (Erdem tarayıcıda doğruladı).
- `-sayı` eki bağlantıdan atılır, hücrede aynen görünür.
- Model çağrısı yok, maliyet yok. pytest yok: test düz Python betiği (`assert`), `.venv/Scripts/python.exe` ile.
- Her kod satırına kısa Türkçe yorum.
- `firma_siralamasi` ("Örnek İKN") ve `sartname_sor` tabloları değişmez.

## Review Focus
1. Boş / "-" İKN (tablo_yap boşları "-" yapar): bağlantı üretilmez, hücre boş kalır, çökmez → Task 1 testi.
2. Ekli İKN `2026/1581446-4`: bağlantı `..._1581446#2026/1581446-4` → Task 1 testi.
3. Başında/sonunda boşluk olan İKN: kırpılır → Task 1 testi.
4. "İKN" sütunu olmayan tablo (firma, şartname): satırlar aynen döner → Task 1 testi.
5. `LinkColumn` düzenli ifadesi Streamlit'te hata vermez → Task 2 AppTest.

---

### Task 1: Bağlantı fonksiyonları

**Files:**
- Modify: `ajan.py` (tablo_yap'ın hemen altı, ~satır 197)
- Create: `baglanti_testi.py`

**Interfaces:**
- Produces: `ekap_baglantisi(ikn: str) -> str | None`; `ekap_satirlari(satirlar: list[dict]) -> list[dict]`;
  sabit `EKAP_GOSTER = r"#(.+)$"` (app.py'de display_text).

- [ ] **Step 1: Başarısız testi yaz (`baglanti_testi.py`)**

```python
import ajan
K = "https://ekapv2.kik.gov.tr/ekap/search/"
assert ajan.ekap_baglantisi("2026/2205185") == K + "2026_2205185#2026/2205185"
assert ajan.ekap_baglantisi("2026/1581446-4") == K + "2026_1581446#2026/1581446-4"
assert ajan.ekap_baglantisi(" 2024/1855503 ") == K + "2024_1855503#2024/1855503"
assert ajan.ekap_baglantisi("-") is None and ajan.ekap_baglantisi("") is None and ajan.ekap_baglantisi(None) is None
satir = [{"İKN": "2026/1581446-4", "Konu": "yemek"}]
assert ajan.ekap_satirlari(satir) == [{"İKN": K + "2026_1581446#2026/1581446-4", "Konu": "yemek"}]
assert satir[0]["İKN"] == "2026/1581446-4"                          # asıl liste değişmemeli
firma = [{"Örnek İKN": "2024/1, 2024/2"}]
assert ajan.ekap_satirlari(firma) == firma
import re
assert re.search(ajan.EKAP_GOSTER, K + "2026_1581446#2026/1581446-4").group(1) == "2026/1581446-4"
print("baglanti_testi: hepsi geçti")
```

- [ ] **Step 2: Çalıştır, başarısız olduğunu gör**
Run: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe baglanti_testi.py`
Expected: `AttributeError: module 'ajan' has no attribute 'ekap_baglantisi'`

- [ ] **Step 3: `ajan.py`'ye `EKAP_ADRES`, `EKAP_GOSTER`, `ekap_baglantisi`, `ekap_satirlari` ekle**
İKN `yıl/numara` biçiminde değilse (düzenli ifade `^\d{4}/\d+`) None. `ekap_satirlari` yeni sözlükler döner.

- [ ] **Step 4: Testi çalıştır**
Expected: `baglanti_testi: hepsi geçti`

### Task 2: Arayüzde tıklanabilir İKN

**Files:**
- Modify: `app.py:112-117` (`mesaji_goster`)

**Interfaces:**
- Consumes: `ajan.ekap_satirlari`, `ajan.EKAP_GOSTER`.

- [ ] **Step 1: `mesaji_goster` içinde tablo "İKN" sütunu içeriyorsa `ajan.ekap_satirlari` ile çevir, `st.dataframe(...,
  column_config={"İKN": st.column_config.LinkColumn("İKN", display_text=ajan.EKAP_GOSTER)})`; içermiyorsa eskisi gibi.**

- [ ] **Step 2: Doğrula (ücretsiz)**
Scratchpad'de `streamlit.testing.v1.AppTest.from_function` ile aynı dataframe + LinkColumn çağrısını çalıştır.
Expected: `at.exception` boş. Ayrıca `.venv/Scripts/python.exe -c "import ast;ast.parse(open('app.py',encoding='utf-8').read())"` hatasız.

- [ ] **Step 3: Commit (spec + plan + kod + test birlikte)**
```bash
git status   # .env / *.db yok mu
git add ajan.py app.py baglanti_testi.py docs/superpowers/
git commit -m "Tablolarda İKN tıklanınca ihale EKAP'ta açılır"
```
Push Erdem'e sorulur (şartname yoluna dokunulmadı, Terra testi gerekmez).
