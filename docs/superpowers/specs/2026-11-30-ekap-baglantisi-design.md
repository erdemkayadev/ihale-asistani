# Tablolarda İKN'den EKAP bağlantısı — kısa tasarım (2026-11-30)

## Amaç
Kullanıcı tablodaki ihaleyi tek tıkla EKAP'ta açıp aslından doğrulayabilsin.

## Kapsam
- Var: `sonuc_listesi` ve `acik_ihaleler` tablolarında İKN hücresi tıklanabilir.
- Yok (şimdilik): `firma_siralamasi` "Örnek İKN" hücresi (birden çok İKN, hücreye tek bağlantı konabiliyor);
  modelin cevap metnindeki İKN'ler.
- Asla: model çağrısı, maliyet. Bağlantıyı kod üretir.

## EKAP adres biçimi (Erdem tarayıcıda doğruladı, 2026-11-30)
`https://ekapv2.kik.gov.tr/ekap/search/{yıl}_{numara}`, örnek `2026/2205185` → `.../search/2026_2205185`.
- Sonuçlanmış eski ihale açılıyor (2024/1855503).
- Sonuçlarda 2.972 İKN'de `-sayı` eki var (`2026/1581446-4`): ek atılınca doğru ihale açılıyor.
- İlanlarda ek yok.

## Yaklaşımlar
- A) İKN hücresinin kendisi bağlantı (SEÇİLDİ): sütun eklenmez, tablo sade kalır.
- B) Ayrı "EKAP" sütunu: İKN hücresi değişmez ama 10 sütunlu tabloya bir sütun daha.
- C) Cevap metnindeki İKN'ler: modelin metnine dokunur, ayrı iş.

## Tasarım
- `ajan.ekap_baglantisi(ikn)`: ek atılır, `/` → `_`, sonuna `#<asıl İKN>` (hücrede ekli İKN aynen görünsün diye).
- `ajan.tablo_yap` değişmez: tablo satırlarında İKN düz yazı kalır (terminal, testler, simülasyon etkilenmez).
- `app.mesaji_goster`: tabloda "İKN" sütunu varsa değerleri bağlantıya çevirir, `st.column_config.LinkColumn`
  ile `display_text` = `#` sonrasını gösteren düzenli ifade.
- Test: `ekap_baglantisi` için yerel, ücretsiz deneme (önce başarısız). Veritabanı yoluna dokunulmadığı için ücretli
  test gerekmez; yine de `app.py` içe aktarma kontrolü yapılır.

## Doğrulanan nokta
- `#` sonrası EKAP'ta sorun çıkarmıyor: `.../search/2026_1581446#2026/1581446-4` doğru ihaleyi açtı (Erdem, 2026-11-30).
