# Kural motoru (iş deneyimi zaman şartı) — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** İş deneyim belgesinin zaman şartı sorularında sonucu kod hesaplasın ve yazsın; kural dayandığı maddenin
güncel metniyle tutmazsa kendiliğinden devre dışı kalsın.

**Architecture:** `kurallar.py` (kural tablosu + kendini doğrulama + iş deneyimi hesabı + tarih ayıklama, saf
fonksiyonlar; DB sadece doğrulamada), `mevzuat.py` (kural yolu: soru konuya girerse cevabı kod yazar, model
çağrılmaz), `ajan.py` (kullanıcının ham mesajlarını mevzuat aracına geçirir).

**Tech Stack:** Python, PostgreSQL (mevcut mevzuat tabloları), `rag._duz` normalizasyonu. Yeni bağımlılık yok.

**Spec:** `docs/superpowers/specs/2026-12-01-kural-motoru-design.md`

## Global Constraints
- Sonuç cümlesi ve tarih hesabı kod; kural yolunda cevap için model ÇAĞRILMAZ.
- Tarihler sadece kullanıcının kendi mesajlarından (şimdiki + önceki kullanıcı mesajları); model parametresinden değil.
- Kural değerleri sadece güncel mevzuat metninden; her satırın `kanit` ifadesi güncel madde metninde (rag._duz) geçmeli.
- Sınır payı 7 gün; ilan tarihi yoksa bugün ve bir yıl önce için hesap, sonuçlar farklıysa sor.
- Her kod satırına kısa Türkçe yorum; test önce başarısız görülür; ücretsiz testler `kural_testi_yerel.py`.

## Review Focus
1. Sadece yıl verilmesi ("2010 tarihli") → belge tarihi 31.12.2010 (en lehte), cevapta yazılır.
2. Belge tarihi pencere içindeyse kesin "geçerli" denmez (kabul daha önce olabilir) → kabul tarihi sorulur.
3. İki turlu konuşma: tarih önceki kullanıcı mesajında, iş türü şimdiki mesajda → kural yine çalışır.
4. Kanıt ifadesi metinde bulunamazsa kural cevap vermez, yorum cevabı + "kural kontrol ediliyor" notu.
5. Teknolojik ürün belgesi / iş ortaklığı / alt yüklenici / tutar sorusu → kural yoluna girmez.

---

### Task 1: Kural tablosu ve kendini doğrulama (`kurallar.py`)
**Produces:** `KURALLAR: list[dict]` (alanlar: id, konu, is_turu, deger, birim, kabul_turu, zincir, madde, fikra,
kanit, aciklama); `kural_durumu(kural, db) -> bool` (zincirin güncel belgesinde madde parçalarından birinde kanit
geçiyor mu); `etkin_kurallar(db, yenile=False) -> dict[id, bool]` (süreç başına önbellek); `uzman_sayfasi() -> str`
(Markdown tablo).
- [ ] Test: her satır gerçek DB'de etkin; kanıtı değiştirilmiş kopya satır etkin değil; olmayan madde etkin değil.
- [ ] Başarısız gör → yaz → geçir → commit.

### Task 2: Tarih ayıklama ve iş deneyimi hesabı (`kurallar.py`, saf)
**Produces:** `tarihleri_ayikla(metinler: list[str]) -> dict` (belge/kabul/ilan/ihale: (date, sadece_yil));
`is_deneyimi_zaman(is_turu, belge_tarihi, kabul_tarihi, ilan_tarihi, ihale_tarihi, bugun, yapimla_ilgili=False)
-> {"sonuc": "gecerli"|"gecersiz"|"belirsiz", "gerekce", "soru", "varsayimlar", "kurallar": [id]}`.
- [ ] Testler: mal 2010 → geçersiz; hizmet kabul bugün−3 yıl → geçerli; yapım 2015 kabulü 2026 ilan → geçerli,
  2010 → geçersiz; danışmanlık yapımla ilgili 15 yıl; belge tarihi pencere içinde → belirsiz + kabul sorusu;
  sınır payı; ilan tarihi yok iki sonuç aynı/farklı; ilan ile ihale arası kabul → geçerli; "2010 tarihli" yıl.
- [ ] Başarısız gör → yaz → geçir → commit.

### Task 3: Entegrasyon (`mevzuat.py`, `ajan.py`)
**Produces:** `mevzuat.kural_cevabi(soru, is_turu, metinler, bugun, db) -> dict|None` (konu dışı ya da kural devre dışı
→ None; devre dışıysa `kural_notu`); `mevzuat_cevapla(..., kullanici_metinleri=None)`; ajan ham kullanıcı
mesajlarını geçirir. Cevap biçimi: **Sonuç** + gerekçe + varsayımlar + soru (belirsizse) + SON_NOT; kaynaklar
dayanak maddelerin DB parçasından birebir cümle.
- [ ] Testler (sahte model, çağrı sayısı 0): Erdem'in iki turlu örneği; konu dışı soru eski yola gider; devre dışı
  kural → eski yol + not; teknolojik ürün belgesi → kural yok.
- [ ] Başarısız gör → yaz → geçir; tüm yerel testler → commit.

### Task 4: Uçtan uca test, belgeler (ÜCRETLİ ~$0,01, Erdem'e söyle)
- [ ] `mevzuat_testi.py`'ye 5 soru (mal 2010, hizmet 2023 kabul, yapım 2012, iki turlu mal, belge tarihi pencere içi).
- [ ] CLAUDE.md, `docs/kurallar.md` (uzman sayfası), commit.
