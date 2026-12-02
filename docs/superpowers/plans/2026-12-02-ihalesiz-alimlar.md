# İhalesiz alımlar — uygulama planı

> Yürütme: superpowers:executing-plans (native). Spec: docs/superpowers/specs/2026-12-02-ihalesiz-alimlar-design.md

**Amaç:** istisna / kapsam dışı / çerçeve münferit sonuçlarını araçlara açmak; istatistiği bozmadan.
**Dal:** `ihalesiz-alimlar`. Test dosyası: `testler/test_ihalesiz.py` (gerçek veri, model yok, $0).

## Global kısıtlar
- SQL tek biçim `?`; sonuca etki eden sorguda kesin sıra (PK tamamı) ya da `/* sira: kume */`; ondalık SQL'de toplanmaz.
- `ilan_turu` değerleri sabitten (`araclar.ALIM_TURLERI`), SQL'e parametre (`?`) ile girer.
- OpenAI çağıran test yok (sonda tek veri_testi ~$0,02, Erdem kuralıyla).

## Task 1: araclar.py temel kurallar
- `ALIM_TURLERI = {ilan_turu: etiket}` (4 tür), `REKABETLI`, `IHALESIZ` (tuple), `ALIMLAR = {"hepsi","ihale","ihalesiz"}`,
  `alim_kosulu(alim) -> (sql, param) | hata`.
- `SONUC_ALANLARI` + `ilan_turu`; `_sonuclari_getir(..., alim="hepsi")`.
- `_oran(r)`: ihalesiz -> (None, "ihalesiz"); `_kendi_yaklasik`: ihalesiz -> None; `YAKLASIK_SQL` ihalesiz -> NULL.
Testler: test_oran_ihalesiz_yok, test_kendi_yaklasik_ihalesiz_bos, test_gecersiz_alim_hata.

## Task 2: araçlar
- `sonuc_istatistigi(alim=None)`: oran/teklif rekabetli kayıtlardan (alim hepsi/ihale); `ihalesiz` bloğu
  {alim_sayisi, sozlesme_sayisi, toplam_bedel_try, not} (alim hepsi/ihalesiz). İkisi de boşsa veri_yok.
- `sonuc_listesi(alim=None)`: satırda `alim_turu`; `alim_dagilimi` {etiket: sözleşme}.
- `firma_siralamasi(alim=None)`: firma başına `ihale_sayisi` (rekabetli İKN) + `ihalesiz_alim` (İKN); sıra toplamla.
Testler: istatistik oranı alim=ihale ile aynı ve DMO konusu "tıbbi sarf" ihalesiz bloğu dolu; liste etiketleri;
sıralamada Polifarma "ilaç" konusunda ihalesiz_alim > 0.

## Task 3: firma.py
- `ad_tablosu` dört türü okur; firma başına `ihale` (toplam İKN, sıralama için), `ihaleli`, `ihalesiz`.
- `aday_etiketi`: ihalesiz varsa "N ihale + M ihalesiz alım".
- `_ipucu_uyanlar` dört tür. `firma_profili`: oran/tek teklif rekabetli; `ihalesiz_alim`, `ihalesiz_sozlesme`,
  `ihalesiz_bedel_try`; `ihale_sayisi`, `sozlesme_sayisi`, `toplam_bedel_try` rekabetli; satırda `alim_turu`.
- `ozet`: ihalesiz satırı; ihale 0 ise "ihale yoluyla kazandığı sözleşme yok".
Testler: Polifarma profili ihale_sayisi 0 & ihalesiz_alim > 0 & özet metni; Aksel ikisi de > 0; firma_testi.py geçer.

## Task 4: ajan.py
- `_ALIM` şeması 4 araca; TALIMAT satırı; `LISTE_ARACLARI` "Alım" sütunu (sonuc_listesi, firma_profili),
  "İhalesiz alım" (firma_siralamasi). `alim_temizle(parametreler, metin)` uydurma alım filtresini siler.
Testler: alim_temizle (istisna/DMO/kapsam dışı/"ihale yoluyla" kalır; başka soruda silinir); tablo sütunu.

## Task 5: kanıt
- fark_avi `_filtre_st` ve veri_kanit_testi girdilerine `alim`; `sql_tarayici.py` 0; K3 hızlı + K4 300 örnek; pytest
  çekirdek; firma_testi; zorlayıcı + kod inceleme alt ajanları; sonda veri_testi (Luna ~$0,02).

## Review focus
1. DMO satırında yaklaşık maliyet/oran sızması (liste, profil, sıralama "yaklasik_maliyet").
2. "ihale" kelimesiyle sorulan soruda modelin alim=ihale uydurup ihalesizleri gizlemesi.
3. Profil sayılarının çifte sayımı (aynı İKN hem ihale hem istisna).
4. İki kaynak farkı (yeni SQL, IN parametreleri).
5. Eski davranışın değişmesi: alim verilmeyen istatistik oranı aynı kalmalı (çerçeve eklendiği için küçük fark normal).
