# ihale-asistani — proje notları (Claude Code için)

## Kullanıcı ve çalışma kuralları
- Kullanıcı: Erdem. Türkçe, kısa ve doğrudan yaz. Kodu sen yaz; kodda her satıra kısa Türkçe açıklama yorumu koy.
- Her terminal/git komutunun yanına ne işe yaradığını kısa açıklama olarak yaz.
- Uydurma rakam/bilgi YOK. Bilmiyorsan "bilinmiyor" de ya da dosyadan/çıktıdan doğrula.
- Deneme-yanılma ile kullanıcıyı yorma: değişikliği önce kendin test et (testler aşağıda), sonra sun.
- Ekran görüntüsü isteme; doğrulamayı terminal çıktısı veren test betikleriyle yap.
- GÜVENLİK: `.env` (OpenAI anahtarı, APP_SIFRE) ve `ihaleler.db` ASLA commit edilmez. Commit öncesi `git status` kontrol et.
  `ihaleler.db` üzerinde DELETE gibi bir işlemden önce yedek al (`cp ihaleler.db ihaleler_yedek_<tarih>.db`).
- Ortam: Windows, dal `main`, sanal ortam `.venv`.
  Claude Code'un kabuğunda `python` sistem Python'una (C:\Python315, paketsiz) gider: her zaman `.venv/Scripts/python.exe` kullan.
  Konsol Türkçe karakter için `PYTHONIOENCODING=utf-8` gerekir (yoksa grep boş döner).

## Ne yapıyor
Türkiye kamu ihaleleri için Streamlit chatbot. İki kaynak:
1. KİK bülten verisi (SQLite `ihaleler.db`): sonuçlanmış ihaleler, açık ilanlar.
2. Kullanıcının yüklediği şartname (PDF/Word): madde alıntılı cevap.
Hedef: satılacak / abonelikle çalışacak ürün. Doğruluk maliyetten önemli.

## Dosyalar
- `app.py`: Streamlit arayüzü. Belge yüklenince `rag.belge_hazirla` + `rag.ihale_karti` çağırır, sorular için `ajan.sor`.
- `ajan.py`: Yönlendirme (OpenAI Responses API + function calling). Araçlar: kapsam, sonuc_istatistigi, sonuc_listesi,
  firma_siralamasi, acik_ihaleler, sartname_sor.
- `araclar.py`: Veritabanı araçları (model SQL yazmaz). Dönem metni Türkçe ay adlarıyla ("Haziran 2024 – Kasım 2026").
- `rag.py`: Şartname okuma, madde bulma, alıntı doğrulama, ihale kartı, iş deneyimi tespiti (kodla), liste özeti.
- `veri.py`, `bulten.py`: SQL yardımcıları, bülten PDF okuyucu.
- `toplu_kontrol.py`: Model çağırmadan 10 şartnamede kodun iş deneyimi tespitini basar (ücretsiz).
- `ui_testi.py`: Şartname uçtan uca testi (10 test, gerçek model çağırır). Çıktı: `ui_testi_sonuc.txt`.
- `veri_testi.py`: Veritabanı uçtan uca testi (6 test, gerçek model). Çıktı: `veri_testi_sonuc.txt`.
- `model_kontrol.py`: Hangi OpenAI modellerine erişim var, kısa istekle dener.
- `kalite.py`, `denetim.py`: Bülten verisi kalite/denetim betikleri.
- Şartname örnekleri: `belgeler/sartnameler/s01_*` … `s10_*`.

## Veri (doğrulanmış)
- Tam okunmuş aylar: Haziran 2024 – Kasım 2026, son bülten 2026-11-27 (`araclar.kapsam()` "Eksik aylar: yok" verdi).
- Yaklaşık 327.265 sonuç ve 140.756 ilan kaydı.
- Denetim: 80 rastgele örneğin 80'i PDF ile uyuşuyor.
- Sonuç ilanlarında il yazmıyor; il, ilandaki İKN ya da tek ilde görünen idare adından bulunuyor. Bu yüzden il bazlı sayılar alt sınır.
- 2025-10'dan beri bazı idareler "Yaklaşık Maliyeti"ni PDF'te boş bırakıyor (okuyucu hatası değil).
- 2024-06 öncesi kırıntı kayıtlar silindi: ilanlar/sonuclar/islenen_dosyalar sayımı `[0, 0, 0]` (2026-11-29 doğrulandı).

## Temel tasarım kararları (bozma)
Model talimata güvenilir uymadığı için kritik çıktıları KOD üretir:
- Açık ilan cevabı: `ajan.acik_ozeti` (kaç ilan, hangi filtre; konu filtresi yoksa uyarı).
- "Hangi belgeler isteniyor": tablo ve özet kodla (`rag.liste_ozeti`).
  Liste kararı KULLANICININ sorusuna göre (`rag.LISTE_SORUSU`), modelin yeniden yazdığı soruya göre değil.
  Bu soruda şartname modeli hiç çağrılmaz.
- İş deneyimi: `rag.is_deneyim_durumu` (10 şartnamede doğrulandı). `ajan.deneyim_tamamla` cevapta oran, madde numarası
  ya da diğer deneyim şartı eksikse şartnamedeki cümleyi aynen ekler.
- Belge yüklüyken ilk turda araç çağrısı zorunlu (`tool_choice="required"`); "teşekkürler/tamam" gibi kısa mesajlar hariç.
- Belge yokken şartname konusu sorulursa (`ajan.SARTNAME_SORUSU`) model çağrılmadan yükleme mesajı döner.
- Alıntılar belgede birebir doğrulanır (`alinti_belgede_mi`). Madde etiketini kod koyar (`gercek_etiket`).
  "Bu madde boş bırakılmıştır" alıntısı ve başka alıntının içinde geçen alıntı gösterilmez.
- Sayı kontrolü: cevaptaki sayılar araç çıktılarında yoksa bir kez düzelttirilir, hâlâ varsa uyarı eklenir.
- Uydurma filtre koruması: soruda geçmeyen konu/il/usul/idare/firma filtresi silinir.
- "İstersen ... yapayım mı?" kapanışları silinir (`teklifi_sil`).
- API hataları: `ajan.sor` çökmez, sade Türkçe mesaj döner, ayrıntıyı terminale yazar (`_hata_mesaji`).

## Modeller ve .env
`.env` anahtarları: OPENAI_API_KEY, MODEL, MODEL_EFFORT, SARTNAME_MODEL, SARTNAME_EFFORT, EMBED_MODEL, APP_SIFRE.
GELISTIRICI=1 ise `rag._json_iste` her çağrının token ve önbellek sayısını basar.
- Karar (2026-11-29, Erdem): MODEL=gpt-6-luna (low), SARTNAME_MODEL=gpt-6.1-terra (low). Terra pahalı; her model
  hata yapmadığı en ucuz yerde çalışsın. Model hatasını Terra'ya geçerek değil, kodla düzelt (madde_tamamla, deneyim_tamamla gibi).
  Kontrol: `grep -E "^(MODEL|SARTNAME_MODEL|MODEL_EFFORT|SARTNAME_EFFORT)=" .env` (anahtarı ekrana basmadan).
- OpenAI proje izin listesi (Limits → Model usage): gpt-5.4-nano, gpt-5.4, gpt-5.4-mini, gpt-5.4-mini-2026-03-17,
  gpt-6-luna, gpt-6.1-terra, text-embedding-3-small. gpt-5.6-luna izinli DEĞİL.
- Fiyatlar (OpenAI sayfası, 1M token, giriş/çıkış): gpt-6.1-terra $1/$5 (önbellekten okuma $0.05, 30 dk önbellek
  yazma 1,25x); gpt-6-luna $0.10/$0.50; gpt-5.4-nano $0.20/$1.25.
- Önbellek: GPT-5.6 ve sonrası modellerde sadece işaretli noktalarda çalışıyor. `rag._json_iste`, belge kısmını
  (`sabit`) `prompt_cache_breakpoint` ile işaretliyor ve `prompt_cache_options: {"mode": "explicit"}` gönderiyor
  (`extra_body` üzerinden). Eski modellerde düz metin gidiyor. İhale kartı önbelleğe yazılmıyor.
  Doğrulandı: aynı belgenin 2. sorusundan itibaren girdinin büyük kısmı önbellekten geliyor.

## Test sonuçları
- nano + nano (kod düzeltmelerinden sonra): şartname 10/10.
- Terra + Terra (medium, önbellek düzeltmesinden önce): şartname 10/10, veritabanı 6/6.
- Luna(low) yönlendirme + Terra(low) şartname, eski kod: şartname 6/10, veritabanı 6/6.
  Hatalar: cevapta madde numarası (7.5.1, 20.1) eksik; "2500" testi ("2.500" yazımı).
  Bunun üzerine `deneyim_tamamla`'ya madde kontrolü eklendi, liste sorusunda model çağrısı kaldırıldı,
  test "2.500"ü kabul edecek şekilde düzeltildi.
- 2026-11-29, Luna(low) + Terra(low), son kod: şartname 9/10, veritabanı 6/6.
  Kalan hata: s04 "Kısmi teklif" cevabı "Madde 20'ye göre" diyor, "20.1" yazmıyor (alıntı doğru, 20.1 içeriyor).
  Çözüm: `ajan.madde_tamamla` (alıntıdaki tek alt madde numarasını cevaba ekler) → şartname 10/10. Commit 1935b6f.

## Test komutları
```bash
export PYTHONIOENCODING=utf-8                                                                   # Türkçe çıktı için
SARTNAME_MODEL=gpt-6-luna .venv/Scripts/python.exe -u ui_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "   # şartname, geliştirme (Luna)
.venv/Scripts/python.exe -u ui_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "      # şartname, push öncesi (Terra)
.venv/Scripts/python.exe -u veri_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "    # veritabanı
.venv/Scripts/python.exe toplu_kontrol.py | grep "İş deneyim belgesi:"                          # ücretsiz kod kontrolü
```
Testler gerçek model çağırır ve para harcar. Gereksiz tekrar koşma.
- GELİŞTİRİRKEN şartname modeli Luna: komutun başına `SARTNAME_MODEL=gpt-6-luna` (.env değişmez; load_dotenv mevcut
  ortam değişkenini ezmez). Luna ile şartname testi ~$0,04, Terra ile ~$0,3 (2026-11-29: ikisi de 10/10).
- PUSH ÖNCESİ bir kez Terra ile (.env'deki canlı ayar) şartname testi: model farkından çıkan hatalar burada yakalanır.
- Şartname testi sadece şartname yolu (rag.py, ajan'ın sartname_sor kısmı) değişince koşulur.
- Superpowers (test-driven-development vb.) kurulu: "önce başarısız test" döngüsü bu projede ücretsiz testlerle yapılır
  (model çağırmayan birim denemeleri: filtreleri_temizle, madde_tamamla, puanla gibi fonksiyonlar). Gerçek modeli
  çağıran testler (ui_testi, veri_testi, simulasyon) bu kurallara göre ve gerekince koşulur; bu kural önceliklidir.
- Simülasyon: `.venv/Scripts/python.exe -u simulasyon.py --sohbet 200 --paralel 6 [--sartnamesiz]`
  20 persona; şablon (doğru cevabı kod hesaplar) / serbest (Luna üretir) / şartname. Rapor: simulasyon_rapor.txt.
  200 sohbet ~$0,7 (şartnamesiz ~$0,3). Otomatik puanlama her şeyi yakalamaz: cevapları elle de oku.
- OpenAI'de proje VE organizasyon harcama limiti ayrı; ikisine de takılınabilir (2026-11-29 oldu).

Beklenen iş deneyimi tespitleri (10 satır: s04 ve s07 İSTENMİYOR, diğerleri İSTENİYOR; 2026-11-29 doğrulandı):
s01 7.5.1 | s02 7.3.8 (+ diğer şart 7.3.5 "aktif olarak en az 2500 personel") | s03 k) %70 | s04 istenmiyor (7.3 boş)
| s05 g) | s06 7.5.1 %25 | s07 istenmiyor (+ diğer şart j)) | s08 7.5.1 %70 | s09 l) | s10 7.5.1 %80

## Durum / sıradaki işler
1. (Tamam) Son kod Luna+Terra ile 10/10 ve 6/6, commit 1935b6f. Push edilmedi.
2. (Tamam) Kart çıkarma `ajan.kart_hazirla`'da: API hatasında sade uyarı (`belge["kart_hatasi"]`), ayrıntı terminale.
   Sahte hatalarla (kota, bağlantı, 403, bozuk çıktı) ve AppTest ile denendi.
3. Simülasyon (200 sohbet, 2026-11-29): %95. Bulunan ve kodla düzeltilenler: Türkçe karaktersiz konu ve tek harf hatalı il
   filtresinin silinmesi (`_soruda_mi`), silinen filtre notu ve veride olmayan dönemde kapsam notu (`veri_notlari`).
   Sonra düzeltilenler: `indirim_ortanca_yuzde` alanı; sonuc_listesi'nde yaklaşık maliyet sütunu ve `sirala`
   (yeni / bedel / yaklasik_maliyet); 1-2 harfli konu kelimesi ("et", "su") tam kelime aranır (`KISA_KELIME`);
   yer değiştiren iki harf ("ankrada") tanınır. Tekrar simülasyon (şartnamesiz, 200 sohbet): 242/245 (%99), $0,16;
   kalan 2 hata Luna'nın yanlış etiketi (sistem doğru), 1'i "ankrada" (düzeltildi).
4. OpenAI Usage sayfasından Terra ile soru başına gerçek maliyet kontrol edilmeli (henüz bakılmadı).
5. İsteğe bağlı: `denetim.py` gruplarını 30 ayın tamamını kapsayacak şekilde genişletme; firma adı normalizasyonu;
   konu araması kelime tabanlı (sınırlı).
