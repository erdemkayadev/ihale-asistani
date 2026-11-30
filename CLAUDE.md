# ihale-asistani — proje notları (Claude Code için)
Son güncelleme: 2026-11-29. Yeni oturum: önce "Durum" ve "Sıradaki işler" bölümlerini oku.

## Kullanıcı ve çalışma kuralları
- Kullanıcı: Erdem. Türkçe, kısa ve doğrudan yaz. Kodu sen yaz; kodda her satıra kısa Türkçe açıklama yorumu koy.
- Her terminal/git komutunun yanına ne işe yaradığını kısa açıklama olarak yaz.
- Uydurma rakam/bilgi YOK. Bilmiyorsan "bilinmiyor" de ya da dosyadan/çıktıdan doğrula.
- Deneme-yanılma ile kullanıcıyı yorma: değişikliği önce kendin test et (testler aşağıda), sonra sun.
- Ekran görüntüsü isteme; doğrulamayı terminal çıktısı veren test betikleriyle yap.
- MALİYET: Erdem OpenAI harcamasına çok hassas (birkaç dolar yüklüyor; ~$1'lık test bile "çok para").
  Para harcayan her çalıştırmadan önce tahmini maliyeti söyle; gerekmedikçe koşma. Model hatasını pahalı modele
  geçerek değil KODLA düzelt. Önce model çağırmayan yerel denemeyle doğrula.
- GÜVENLİK: `.env` (OpenAI anahtarı, APP_SIFRE) ve `ihaleler.db` (ve tüm `*.db` yedekleri) ASLA commit edilmez.
  Commit öncesi `git status` kontrol et. `ihaleler.db` üzerinde DELETE gibi işlemden önce yedek al
  (`cp ihaleler.db ihaleler_yedek_<tarih>.db`).
- Commit: testler tam geçince commit et; push öncesi Terra ile şartname testi (aşağıda). Commit mesajı Türkçe.
- Ortam: Windows, dal `main`, uzak depo `origin` (GitHub), sanal ortam `.venv`.
  Kabukta `python` sistem Python'una (C:\Python315, paketsiz) gider: her zaman `.venv/Scripts/python.exe` kullan.
  Konsol Türkçe karakter için `PYTHONIOENCODING=utf-8` gerekir (yoksa çıktı bozulur, grep boş döner).
  Klasör yolunda boşluk var ("erdem kaya"): yolları tırnakla. `python -c` içinde iç içe tırnak sorun çıkarıyor:
  uzun denemeleri scratchpad'e .py dosyası olarak yaz, `PYTHONPATH=.` ile proje klasöründen çalıştır.

## Ne yapıyor
Türkiye kamu ihaleleri için Streamlit chatbot. İki kaynak:
1. KİK bülten verisi (SQLite `ihaleler.db`): sonuçlanmış ihaleler, açık ilanlar.
2. Kullanıcının yüklediği şartname (PDF/Word): madde alıntılı cevap.
Hedef: satılacak / abonelikle çalışacak ürün. Doğruluk önemli, ama maliyet de (yukarıdaki kural).
Farkımız (EKAP'ta yok): geçmiş sonuç analizi (oran, indirim, teklif sayısı, kim kazanıyor), sohbetle soru, şartnameyi
alıntılı okuma.

## Dosyalar
- `app.py`: Streamlit arayüzü. Belge yüklenince `rag.belge_hazirla` + `ajan.kart_hazirla` (kart; API hatasında sade
  uyarı `belge["kart_hatasi"]`), sorular için `ajan.sor`.
- `ajan.py`: Yönlendirme (OpenAI Responses API + function calling). Araçlar: kapsam, sonuc_istatistigi, sonuc_listesi,
  firma_siralamasi, acik_ihaleler, sartname_sor. Kod düzeltmeleri: filtreleri_temizle, madde_tamamla, deneyim_tamamla,
  veri_notlari, teklifi_sil, acik_ozeti.
- `araclar.py`: Veritabanı araçları (model SQL yazmaz). Dönem metni Türkçe ay adlarıyla ("Haziran 2024 – Kasım 2026").
- `rag.py`: Şartname okuma, madde bulma, alıntı doğrulama, ihale kartı, iş deneyimi tespiti (kodla), liste özeti.
- `firma.py`: Firma / rakip profili. Ad eşleştirme (bellekte ad tablosu, ilk çağrıda ~2 sn), profil hesabı, profil metni
  (`ozet`, kod yazar).
- `veri.py`, `bulten.py`, `bulten_indir.py`: SQL yardımcıları, bülten PDF okuyucu, bülten indirici.
- `toplu_kontrol.py`: Model çağırmadan 10 şartnamede kodun iş deneyimi tespitini basar (ücretsiz).
- `ui_testi.py`: Şartname uçtan uca testi (10 test, gerçek model). Çıktı: `ui_testi_sonuc.txt`.
- `veri_testi.py`: Veritabanı uçtan uca testi (6 test, gerçek model). Çıktı: `veri_testi_sonuc.txt`.
- `simulasyon.py`: 20 personalı gerçek kullanıcı simülasyonu (aşağıda). Çıktı: `simulasyon_rapor.txt`, `simulasyon_sonuc.jsonl`.
- `model_kontrol.py`: Hangi OpenAI modellerine erişim var, kısa istekle dener.
- `kalite.py`, `denetim.py`: Bülten verisi kalite/denetim betikleri (raporları kalite.txt, denetim.txt).
- Şartname örnekleri: `belgeler/sartnameler/s01_*` … `s10_*`.
- Test/simülasyon çıktı dosyaları .gitignore'da.

## Veri (doğrulanmış)
- Tam okunmuş aylar: Haziran 2024 – Kasım 2026, son bülten 2026-11-27 (`araclar.kapsam()` "Eksik aylar: yok").
- Yaklaşık 327.265 sonuç ve 140.756 ilan kaydı (bu rakamın sayım tanımı bilinmiyor). Ham tablo sayımı (2026-11-30):
  sonuclar 465.011 satır / 223.073 farklı İKN; ilanlar 171.997 satır / 152.338 farklı İKN. 2024-06 öncesi kırıntı kayıt yok (`[0, 0, 0]`, 2026-11-29).
- Denetim: 80 rastgele örneğin 80'i PDF ile uyuşuyor.
- Sonuç ilanlarında il yazmıyor; il, ilandaki İKN ya da tek ilde görünen idare adından bulunuyor. İl bazlı sayılar alt sınır.
- 2025-10'dan beri bazı idareler "Yaklaşık Maliyeti"ni PDF'te boş bırakıyor (okuyucu hatası değil).
- Bülten verisi otomatik güncellenmiyor (yeni bülten indirme/okuma elle çalıştırılıyor).

## Temel tasarım kararları (bozma)
Model talimata güvenilir uymadığı için kritik çıktıları KOD üretir:
- Açık ilan cevabı: `ajan.acik_ozeti` (kaç ilan, hangi filtre; konu filtresi yoksa uyarı).
- "Hangi belgeler isteniyor": tablo ve özet kodla (`rag.liste_ozeti`). Liste kararı KULLANICININ sorusuna göre
  (`rag.LISTE_SORUSU`). Bu soruda şartname modeli hiç çağrılmaz.
- İş deneyimi: `rag.is_deneyim_durumu` (10 şartnamede doğrulandı). `ajan.deneyim_tamamla` cevapta oran, madde numarası
  ya da diğer deneyim şartı eksikse şartnamedeki cümleyi aynen ekler.
- Madde numarası: `ajan.madde_tamamla` model "Madde 20" yazıp alt maddeyi atlarsa doğrulanmış alıntıdaki tek alt
  madde numarasını ekler ("Madde 20.1"; ekliyse "Madde 20’ye (20.1)" — ek uyumu bozulmasın). Birden çok aday varsa dokunmaz.
- Belge yüklüyken ilk turda araç çağrısı zorunlu (`tool_choice="required"`); "teşekkürler/tamam" gibi kısa mesajlar hariç.
- Belge yokken soru BELİRLİ bir ihaleye/belgeye atıf yapıyorsa ("bu ihalede", "şartnamede"; `ajan.belge_gerekli_mi`)
  model çağrılmadan yükleme mesajı döner. Genel kural soruları ("teminat oranı") mevzuat_sor'a gider (2026-12-01).
- Alıntılar belgede birebir doğrulanır (`alinti_belgede_mi`). Madde etiketini kod koyar (`gercek_etiket`).
  "Bu madde boş bırakılmıştır" alıntısı ve başka alıntının içinde geçen alıntı gösterilmez.
- Sayı kontrolü: cevaptaki sayılar araç çıktılarında yoksa bir kez düzelttirilir, hâlâ varsa uyarı eklenir.
- Uydurma filtre koruması (`filtreleri_temizle` / `_soruda_mi`): soruda geçmeyen konu/il/usul/idare/firma filtresi
  silinir. Türkçe karaktersiz yazım ("komur" ~ "kömür") ve 5+ harfli kökte tek yazım hatası ("Sivaz", "ankrada",
  "tmeizlik") soruda geçmiş sayılır.
- `ajan.veri_notlari` (cevabın sonuna kod ekler): filtre yine silindiyse "şu filtre uygulanmadı" notu (model "Sivas'ta"
  dese bile kullanıcı bilsin); istenen dönem veride yoksa (`araclar.DONEM_YOK`) elimdeki dönem; "verim yok" → "veri yok".
- Konu araması: kelime başına göre ("perde" → "perdeler"). 1-2 harfli kelime ("et", "su") tam kelime
  (`araclar.KISA_KELIME = 2`; "et" artık "etüt/etiket" bulmaz).
- `sonuc_istatistigi` indirimi de verir (`indirim_ortanca_yuzde` = 100 − oran): "yüzde kaç indirimle" sorusu için.
- `sonuc_listesi`: yaklaşık maliyet sütunu (kısımlıda kısmın kendi maliyeti; bilinmiyorsa boş, tüm ihalenin maliyeti
  gösterilmez) ve `sirala` = yeni (varsayılan) / bedel / yaklasik_maliyet ("en büyük ihale" soruları).
- "İstersen ... yapayım mı?" kapanışları silinir (`teklifi_sil`).
- İç terim geçen cümle silinir (`ajan.ic_terim_sil`: "araç çıktısında yok" gibi; simülasyonda görüldü).
- Firma profili (`firma.py`, araç `firma_profili`): rakamları ve metni KOD yazar, model sadece aracı çağırır.
  Ad biçimi: Türkçe harfsiz, kısaltma tek biçime ("A.Ş." = "Anonim Şirketi", "Ltd. Şti." = "Limited Şirketi"),
  kelime SİLİNMEZ (Ltd. ile A.Ş. ayrı firma). Eşleşme: yazılan her kelime bir kelimenin başı. Sormadan profil
  sadece ad birebir ya da her kelime TAM geçiyorsa ve tek firma varsa; yoksa en çok 8 aday (düğme + numaralı liste);
  hiç yoksa tek harf hatasıyla "bunu mu demek istediniz". İş ortaklıkları aday olmaz, profilde ayrı sayılır.
  Aday düğmesi / sıralama satırından "profili göster" modeli ÇAĞIRMAZ (`ajan.firma_dogrudan`).
  Aday etiketi: ad · ihale · iş türü · il; ilk 8 düğme, hepsi (200'e kadar) aranabilir kutuda.
  il / konu / tur: firma KESİNSE profil yine TAM, ayrı satırda "il: X için N ihale" + tablo o ihaleler
  (kullanıcı ili çoğu zaman firmayı tanıtmak için söyler: simülasyonda "Gaziantep'te Sibort" sadece 1 ihale
  gösteriyordu); belirsizse İPUCU (uyanlar başta, "uyan yok" açıkça; uyan tek firmada
  da onay). Onay (`firma.yazilmis_mi`): modelin verdiği adın bir kelimesi şu anki soruda geçiyorsa hepsi geçmeli
  (model listeden/kendinden ad tamamlayamaz); hiçbiri geçmiyorsa ("2", "ilki") geçmişe bakılır.
  firma_profili çağrıldığı turda döngü biter (cevabı kod yazar; tahminle yeni çağrı yok, model çağrısı tasarrufu);
  birden çok çağrıda kullanıcının yazdığı adla olan gösterilir (`ajan.firma_cagrisi_sec`).
- Süzgeç korumasında `firma` önceki mesajlara (cevaplar dahil) da bakar (`GECMISE_BAKAN`): kullanıcı listeden "2" der.
- `ajan.gecmis_notu` tablo özetini de yazar (sıralama adları, ilk satırlar, seçenekler): model "2. kim" sorusunu anlar.
- API hataları: `ajan.sor` ve `ajan.kart_hazirla` çökmez, sade Türkçe mesaj döner (`_hata_mesaji`: kota / ayar /
  bağlantı), ayrıntıyı terminale yazar.

## Modeller ve .env
`.env` anahtarları: OPENAI_API_KEY, MODEL, MODEL_EFFORT, SARTNAME_MODEL, SARTNAME_EFFORT, EMBED_MODEL, APP_SIFRE.
GELISTIRICI=1 ise `rag._json_iste` her çağrının token ve önbellek sayısını basar.
- Canlı ayar (Erdem'in kararı, 2026-11-29): MODEL=gpt-6-luna (low), SARTNAME_MODEL=gpt-6.1-terra (low).
  Kontrol: `grep -E "^(MODEL|SARTNAME_MODEL|MODEL_EFFORT|SARTNAME_EFFORT)=" .env` (anahtarı ekrana basmadan).
- Luna şartname testinde de 10/10 geçti ve ~7 kat ucuz. Canlıda şartnameyi Luna'ya almak için önce şartname ağırlıklı
  Luna/Terra karşılaştırma simülasyonu gerekir (~$1); Erdem "sonra bakarız" dedi, henüz yapılmadı.
- OpenAI proje izin listesi (Limits → Model usage): gpt-5.4-nano, gpt-5.4, gpt-5.4-mini, gpt-5.4-mini-2026-03-17,
  gpt-6-luna, gpt-6.1-terra, text-embedding-3-small. gpt-5.6-luna izinli DEĞİL.
- Fiyatlar (1M token, giriş/çıkış): gpt-6.1-terra $1/$5 (önbellekten okuma $0.05, önbellek yazma 1,25x);
  gpt-6-luna $0.10/$0.50 (önbellek fiyatı bilinmiyor); gpt-5.4-nano $0.20/$1.25. mini ve gpt-5.4 fiyatı bilinmiyor.
- Ölçülen maliyet (tahmini, simülasyondan): veritabanı sorusu ~$0,0006 (Luna); şartname sorusu ~$0,012 (Terra);
  şartname yükleme (ihale kartı) ~$0,035 (Terra). Gerçek rakam OpenAI Usage sayfasında (henüz karşılaştırılmadı).
- Önbellek: GPT-5.6 ve sonrası modellerde sadece işaretli noktalarda çalışıyor. `rag._json_iste`, belge kısmını
  (`sabit`) `prompt_cache_breakpoint` ile işaretliyor ve `prompt_cache_options: {"mode": "explicit"}` gönderiyor
  (`extra_body` üzerinden). İhale kartı önbelleğe yazılmıyor. Aynı belgenin 2. sorusundan itibaren girdinin büyük
  kısmı önbellekten geliyor (doğrulandı).
- OpenAI'de proje VE organizasyon harcama limiti ayrı; ikisine de takılınabilir (2026-11-29 ikisi de doldu, Erdem
  yükseltti). Limit dolunca arayüz çökmez, "kullanım limiti doldu" mesajı çıkar.

## Testler
```bash
export PYTHONIOENCODING=utf-8                                                                   # Türkçe çıktı için
SARTNAME_MODEL=gpt-6-luna .venv/Scripts/python.exe -u ui_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "   # şartname, geliştirme (Luna, ~$0,04)
.venv/Scripts/python.exe -u ui_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "      # şartname, push öncesi (Terra, ~$0,3)
.venv/Scripts/python.exe -u veri_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "    # veritabanı, 11 test (Luna, ~$0,02)
.venv/Scripts/python.exe toplu_kontrol.py | grep "İş deneyim belgesi:"                          # ücretsiz kod kontrolü
.venv/Scripts/python.exe baglanti_testi.py                                                      # ücretsiz EKAP bağlantısı testi
.venv/Scripts/python.exe firma_testi.py                                                         # ücretsiz firma profili testi (~30 sn)
.venv/Scripts/python.exe mevzuat_testi_yerel.py                                                 # mevzuat, ücretsiz (Docker ihale-pg açık olmalı)
.venv/Scripts/python.exe kural_testi_yerel.py                                                   # kural motoru (iş deneyimi, teminat, süre), ücretsiz
.venv/Scripts/python.exe -u mevzuat_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "   # mevzuat, 15 soru (Luna, ~$0,025)
.venv/Scripts/python.exe -u simulasyon.py --sohbet 200 --paralel 6 --sartnamesiz                # simülasyon (Luna, ~$0,2)
```
Kurallar:
- GELİŞTİRİRKEN şartname modeli Luna (`SARTNAME_MODEL=gpt-6-luna` öneki; .env değişmez, load_dotenv mevcut ortam
  değişkenini ezmez). PUSH ÖNCESİ bir kez Terra ile (.env'deki canlı ayar): model farkından çıkan hatalar burada yakalanır.
- Şartname testi sadece şartname yolu (rag.py, ajan'ın sartname_sor kısmı) değişince koşulur.
- Veritabanı yolu değişince veri_testi (ucuz) koşulur.
- Simülasyon: 20 persona (temizlik, yemek, güvenlik, inşaat, medikal… farklı yazış: kısa, Türkçe karaktersiz, yazım
  hatalı, resmi); şablon (doğru cevabı kod hesaplar: aracı doğru filtreyle yerelde çağırır) / serbest (Luna üretir,
  çok turlu, kapsam dışı, kandırma) / şartname (kodun tespiti ve doğrulanmış kartla karşılaştırır). Şartname dahil 200
  sohbet ~$0,7; `--sartnamesiz` ~$0,2. Otomatik puanlama her şeyi yakalamaz: cevapları ELLE de oku (filtre düşmesi
  hatası ancak elle okuyunca bulundu, sonra puanlamaya eklendi).
- Superpowers kurulu (aşağıda): "önce başarısız test" döngüsü bu projede model çağırmayan yerel denemelerle yapılır
  (filtreleri_temizle, madde_tamamla, veri_notlari, puanla gibi fonksiyonlar). Para harcayan testler yukarıdaki
  kurallara göre koşulur; bu kural superpowers'tan önceliklidir.

Beklenen iş deneyimi tespitleri (s04 ve s07 İSTENMİYOR, diğerleri İSTENİYOR):
s01 7.5.1 | s02 7.3.8 (+ diğer şart 7.3.5 "aktif olarak en az 2500 personel") | s03 k) %70 | s04 istenmiyor (7.3 boş)
| s05 g) | s06 7.5.1 %25 | s07 istenmiyor (+ diğer şart j)) | s08 7.5.1 %70 | s09 l) | s10 7.5.1 %80

## Durum (2026-11-29 sonu)
- (2026-12-01) Teminat ve süre kuralları commit edildi; origin.e PUSH EDİLMEDİ (çok sayıda commit önde; push öncesi Terra testi, Erdem.e sor).
  Simülasyon (firma soruları dahil, 200 sohbet): 240/244 (%98), $0,18; kalan 4 hatanın 3'ü simülatör/tartışmalı,
  iç terim sızıntısı kodla düzeltildi. ic_terim_sil sonrası şartname testi koşulmadı (risk düşük). Son testler: şartname 10/10 (Terra ve Luna, 2026-11-29),
  veritabanı 11/11 (2026-11-30, firma ve ipucu soruları dahil), firma_testi ve baglanti_testi geçiyor.
- Simülasyon geçmişi: 1. tur (şartname dahil, 200 sohbet) %95 → bulunan hatalar kodla düzeltildi → 2. tur
  (şartnamesiz, 200 sohbet) 242/245 (%99), $0,16. Kalan 2 hata simülatörün yanlış etiketi (sistem doğru),
  1'i "ankrada" (düzeltildi). Düzeltmeden sonra simülasyon tekrar koşulmadı.
- Değerlendirme: 3-5 kişilik pilot için kullanılabilir; satış için eksikler aşağıda.

## Sıradaki işler (öncelik sırasıyla)
KARAR (Erdem, 2026-11-30 gece): VERİTABANI GEÇİŞİ "C SEÇENEĞİ" - bir seferde tek şey, her adım kendi testiyle:
  1. PostgreSQL + pgvector Docker'da (Docker Desktop kurulu; yerelde PG 18 de kurulu, çakışmasın diye farklı port).
     MySQL/Oracle değil: Oracle ücretli; MySQL'de vektör ve benzer yazım (pg_trgm) zayıf. Tek veritabanında her şey.
  2. MEVZUAT doğrudan pgvector'e (Chroma'ya DEĞİL; çift iş olmasın): madde madde parça, etiketler (belge, madde no,
     yürürlük başı/sonu, RG tarih/sayı, güncel mi), karma arama (vektör + Türkçe metin), mevzuat_sor aracı, alıntı
     doğrulama (şartnamedeki gibi), "şu tarihli metne göre" notunu kod koyar. Amaç: teklif verirken "güncel mevzuata
     uygun mu / eski tarihte hangi kural geçerliydi" sorusu uydurmasız. Hesaplar (sınır değer vb.) kod + tebliğ alıntısı.
  3. API brainstorming + FastAPI.  4. ihaleler.db -> PostgreSQL (iki DB yan yana, bütün araçlar aynı sorularla
     karşılaştırılır, rakamlar birebir aynı olunca SQLite bırakılır; tr_kucuk/arama_metni SQL fonksiyonları
     önceden hesaplanmış sütun olur).  5. Şartname vektörleri pgvector'e (kayıtlı sohbetlerle).
  Erdem: "uygulama sona gelmeye başlayınca komple PostgreSQL'e geçeriz."
MEVZUAT İNDİRME (2026-11-30 gece, arka planda): mevzuat_indir.py -> belgeler/mevzuat/ (git dışı). Katalog: 987 belge
  (sürümleriyle; .docx 552, .zip 320, .pdf 48, .doc 44, .rar 23). Sonuç: belgeler/mevzuat/rapor.txt. .doc ve .rar metne
  çevrilmedi (çevirici bulunacak). KİK sunucusu eski şifreleme kullanıyor: sadece KİK adreslerinde SECLEVEL=1,
  sertifika doğrulaması açık. Ücretsiz; OpenAI'ye bir şey gönderilmedi.

POSTGRESQL KURULDU (2026-12-01, C seçeneği 1. adım tamam): Docker konteyneri `ihale-pg`
  (pgvector/pgvector:pg18, PostgreSQL 18.7), SADECE 127.0.0.1:5433 (5432'de başka proje var: washtrue-db),
  veri `ihale_pgdata` biriminde (kalıcı), --restart unless-stopped. Bağlantı .env: PG_URL (şifre PG_SIFRE, rastgele).
  Eklentiler: vector, pg_trgm; Türkçe metin araması ('turkish') çalışıyor (test edildi). Docker Desktop açık olmalı.
  Python: psycopg[binary], pgvector. load_dotenv stdin'de çalışmaz: load_dotenv(".env").
MEVZUAT .DOC: mevzuat_doc_cevir.py (Word ile, makrolar kapalı) eski .doc'ları .docx + metne çevirdi; Word'ün
  "Dosya Engelleme" güvenlik ayarı birkaç çok eski formu açmadı (ayar DEĞİŞTİRİLMEDİ; 2009 öncesi, kapsam dışı).
MEVZUAT KAPSAMI (Erdem kararı): önce A = her belgenin GÜNCEL sürümü, test edilince B = 2022 ve sonrası eski tam
  metin sürümleri. 2022 öncesi ve "değişiklik yapılmasına dair" belgeler dizinlenmez. Türkçe 2,56 karakter/token:
  B tahmini ~$0,18 (eski tahmin $0,13 yanlıştı).
MEVZUAT SORU-CEVABI YAPILDI (2026-12-01, A aşaması; tasarım docs/superpowers/specs/2026-12-01-mevzuat-sor-design.md):
  50 belge (21 KİK belgesi + ekleri), 5761 parça, PostgreSQL'de. Dizinleme toplam ~$0,036. Testler: mevzuat_testi
  15/15 (son düzeltmeden sonra takılan soru 2/2), veri_testi 11/11, ui_testi 10/10 (Luna).
  Dosyalar: mevzuat_db.py (şema), mevzuat_hazirla.py (seçim/parçalama, saf), mevzuat_yukle.py (yükle + dizinle,
  ücretli, tekrar çalıştırılabilir, metni değişmeyen parçanın vektörü korunur), mevzuat.py (arama + cevap),
  mevzuat_testi_yerel.py (ücretsiz; bölüm: db/hazirla/ara/cevap/ajan), mevzuat_testi.py (ücretli, ~$0,025).
  Metin değişince: `python mevzuat_indir.py --metin-yenile` sonra `python mevzuat_yukle.py --sadece-metin`, maliyeti
  ölç, sonra `python mevzuat_yukle.py`.
  Kurallar (bozma): kapsam açık başlık listesiyle (mevzuat_hazirla.ZINCIR/TUM_GUNCEL/KANUNLAR); kayıpsız parçalama
  (kapsama >= %97 testli; \xa0, içindekiler, tablo yeri, "EK" başlığı, sadece-başlık parça sorunları çözüldü);
  baslik = sürüm zinciri anahtarı; arama: iş türü + tarih süzgeci, vektör + Türkçe kelime (RRF), madde no, madde
  BAŞLIĞI eşleşmesi, atıf, tutar sorusunda Eşik Değerler Tebliği Madde 3 (kanundaki tutarlar eski); cevap: model
  JSON (cevap/sonuc/dayanaklar/eksik_bilgi), alıntı birebir doğrulanır (yanlış numarada gerçek parça bulunur), bir
  kez düzelttirme, etiket + tarih kodla, sayılar alıntıda olmalı (yazıyla "beş" = 5; "yüzde" 100 değil), iç terim
  cümlesi silinir, model kullanıcıdan mevzuat metni isteyemez, iş türü belirsiz + türe özgü konu -> modelsiz soru,
  geçmiş tarih + güncel metin -> her zaman uyarı, tür/tarih KULLANICININ metninden (model gün uyduramaz).
  Belge yokken "yükleyin" sadece belirli belgeye atıfta (ajan.belge_gerekli_mi; SARTNAME_SORUSU kaldırıldı).
  Erdem denemesi sonrası (2026-12-01): etiket "(güncel metin)" / "(güncel metin, yürürlük gg.aa.yyyy)" (kanunda 2002
  ilk yayın tarihi yanıltıyordu); ek adı okunur ("… eki: Tip İdari Şartname (Pazarlık, 21/b-c-f)"; ekran adı ayrı,
  dizinlenmiş metin aynı -> yeniden dizinleme yok); eksik bilgide önce kural sonra soru; geçmiş tarihte modele
  "o tarihte de böyleydi deme" notu; başlık eşleşmesinde dolgu kelimeler (gösteren, ilişkin…) sayılmaz; Dayanak satırı yok.
  Ertelenen küçükler: aynı maddeden iki alıntıda etiket iki kez; iş türüne özgü yönetmelik hükmü (hizmet %9) varken
  model bazen sadece kanunun genel aralığını veriyor (talimatla iyileştirilebilir).
SIRADAKİ: B aşaması (2022+ eski sürümler, ~$0,18, onayla) ya da hesaplamalar (sınır değer vb., formül tebliğden) ya da
  API brainstorming (FastAPI kararı).
MANTIK HATASI SORUNU VE KARAR (2026-12-01, ŞU AN BRAINSTORMING AŞAMASINDA, kod yazılmadı):
  Erdem'in denemesi: "İş deneyim belgem 2010 tarihli, geçerli mi?" -> "mal". Alıntılar doğruydu ama model Geçici Madde
  2/14'ü (eski düzenlenmiş belgeler kullanılabilir) 5 yıl şartının istisnası sandı. Doğrusu: belge tarihi >= kesin
  kabul tarihi, yani kabul en geç 2010 -> Madde 37/1 "son beş yıl" şartını sağlamaz; geçici madde biçimle ilgili, süreyi
  kaldırmaz. Bu hata türü (çok adımlı hukuki çıkarım) koddaki alıntı doğrulamasıyla yakalanmıyor.
  Erdem: "insanlar bu cevaplarla ihaleye girecek, mantık hatası ~0 olmalı". Söylenen: %0,01'i bir dil modeliyle garanti
  etmek de ölçmek de mümkün değil (ölçmek için ~30.000 doğrulanmış soru gerekir). Kabul edilen yön, 3 katman:
  1) KURAL MOTORU: en sık/riskli soru türlerinin kuralı mevzuattan bir kez çıkarılır, KOD hesaplar, testle sabitlenir
     (ör. iş türüne göre iş deneyimi süresi + belge tarihinden kabul tarihi çıkarımı). Model sadece anlatır + alıntılar.
  2) Kalan sorular: bugünkü alıntılı model cevabı, ama "yorum" olarak işaretli, emin değilse emin gibi konuşmaz.
  3) ZORLAYICI TEST: DeepEval (GitHub 19.7k yıldız, Apache-2.0, Python) çerçeve + geliştirmede Claude alt ajanları hakem
     ve tuzaklı soru üretici (OpenAI maliyeti yok); bulunan her hata kalıcı teste ya da kural motoruna. promptfoo
     (27.8k, MIT, Node) alternatif. Satış öncesi bir ihale uzmanı kural motorunu ve örnek seti onaylamalı.
  Brainstorming'de açık soru: kural motoruna İLK girecek 5-10 konu. Erdem'in verdiği kaynaklar:
  - Uzmanlık tezi (Ülkü Boyraz, İLBANK 2018, "Mal ve Hizmet Alımlarında Şartnamelerin Önemi"): Kurul iptal nedenleri
    hep belge ÇELİŞKİSİ: idari-teknik şartname, idari şartname-ilan (teklif geçerlilik 60/45 gün, iş deneyimi, birim
    fiyat/götürü bedel), idari şartname-standart form (teklif mektubu türü, geçici teminat mektubu muhatabı, teklif
    cetvelinde ücret grupları), götürü bedelde iş artışı hükmü (KİSK'e aykırı), teknik şartname-İş Kanunu (işe alma/
    çıkarma idarede), firmayı işaret eden şart (imalathane 50 km), belirsiz iş süresi, eksik asgari işçilik verisi
    (yol ücreti), alt yüklenici yasağı-KİGT çelişkisi, EKAP ile satılan doküman farkı. İsteklinin kendi hataları:
    geçici teminat mektubu muhatabı (2008 düzeltici işlem, 2018 iptal), teklif zarfında ihale saati yok (zorunlu değil).
    Tezdeki süre/oran rakamları 2018 tarihli: kullanmadan önce güncel mevzuattan (bizim DB) doğrulanmalı.
  - Mahmut Honca (Uzman İhale) yazısı, sık uyuşmazlıklar: eksik/yanlış teklif, yeterlik kriterine uymama, yanlış
    değerlendirme, şeffaflık ihlali, sonuç bildirimi hataları, rakip itirazı, sözleşme yorumu, teslim süresi, şartnameye
    aykırılık; personel hataları: yanlış usul, EKAP kullanıcı hataları, yaklaşık maliyet, gerekçesiz komisyon kararı,
    doğrudan teminde limit/parçalama.
  - ihaledergisi.com: bot erişimi 403, okunamadı (engel aşılmaya çalışılmadı). Erdem metin olarak paylaşabilir.
  - Prof. Dr. Ayşe Erbay sunumu (hastane alımları, idare bakışı): teknik şartname kontrol listesi (marka/model yok,
    "en az üç marka/firma girebilmeli", "tercih nedeni" ifadesi olmamalı, maddeler çelişmemeli, idari şartname
    hususu teknik şartnamede olmamalı, muğlak/kanıtlanamaz özellik olmamalı) -> 2. yön (şartname denetimi) için.
    İçindeki 22/d tutarları (67.613 / 22.524 TL) ÇOK ESKİ: yıllık tutarlar asla sunum/makaleden alınmaz, tebliğden.
  - Bilgi Edinme Hakkı Kanunu Yönetmeliği (4982): başvuru 15 iş günü (başka birim/kurum gerekirse 30), ret ->
    15 gün içinde Bilgi Edinme Değerlendirme Kurulu. ÖNEMLİ: Madde 42 "erişilen bilgi ve belgeler ticari amaçla
    çoğaltılamaz, kullanılamaz, izinsiz yayınlanamaz" -> EKAP verisini bilgi edinme yoluyla alıp üründe kullanmak
    (yol haritası 5-7) bu yolla YAPILAMAZ; avukata sorulacaklar listesine eklendi.
  - Erdem kararı (2026-12-01): kural motoru YAKLAŞIM B = değerler tabloda (her satır: değer + iş türü + belge/madde
    + yürürlük), mantık küçük Python fonksiyonlarında; her satırın değeri gösterdiği madde metninde geçmeli (test).
    Model sadece bilgi ayıklar, sonucu kod yazar. Erdem şartı: "EN ÖNEMLİSİ sistem her gün güncel kalmalı":
    mevzuat, bülten, KİK kararları vb. yenilenince/eklenince bulunup sisteme girmeli. Önerilen bağ: güncelleme
    hattı yeni sürüm yükleyince kural testleri yeniden koşar; tutmayan kural OTOMATİK devre dışı (o konuda alıntılı
    "yorum" cevabına düşer + uyarı) ve Erdem'e haber gider. Eski kural asla sessizce cevap vermez.
  - Erdem kararı (2026-12-01): önce 1. yön (isteklinin kendi teklif hataları, kural motoru), 2. yön sonra.
  - KURAL MOTORU İLK KONU YAPILDI (2026-12-01; tasarım docs/superpowers/specs/2026-12-01-kural-motoru-design.md,
    plan docs/superpowers/plans/2026-12-01-kural-motoru.md): iş deneyim belgesinin ZAMAN şartı, 4 iş türü
    (mal 5 yıl kesin kabul 37/1, hizmet 5 yıl kabul 39/1, yapım 15 yıl geçici kabul 39/2, danışmanlık 5 / yapımla
    ilgili 15 yıl 38/1; ilan ile ihale arası kabul de sayılır). Dosyalar: kurallar.py (tablo + kanıt kontrolü +
    tarih ayıklama + hesap), mevzuat.kural_cevabi (cevabı kod yazar, model YOK), kural_testi_yerel.py (ücretsiz:
    tablo/hesap/cevap), docs/kurallar.md (uzman sayfası, kurallar.uzman_sayfasi() ile üretilir).
    Kurallar (bozma): sonuç üç değerli (geçerli/geçersiz/belirsiz); belge tarihi -> kabul en geç belge tarihi;
    sadece yıl -> en lehte 31.12; ilan tarihi yoksa bugün ve 1 yıl önce, sonuç farklıysa sor; sınıra 7 günden
    yakınsa belirsiz; tarihler SADECE kullanıcının kendi mesajlarından (ajan ham mesajları geçirir); tarihsiz genel
    soru, teknolojik ürün/iş ortaklığı/alt yüklenici/tutar/benzer iş kural yoluna girmez; kanıt ifadesi güncel
    metinde yoksa kural devre dışı + "yeniden kontrol ediliyor" notu. Mevzuat yeniden yüklenince
    kurallar.etkin_kurallar(db, yenile=True). Sıradaki kural konuları: teminatlar, süreler, eşik/limitler, sınır değer.
    Zorlayıcı test (Erdem isteği, 2026-12-01): mevzuat_testi.py'ye 15 gerçek hayat sorusu (karaktersiz yazım, sınıra 3
    gün, yanlış öncül "10 yıl", iki turlu, iş ortaklığı, günlük dil "temizlik", ilan-ihale arası kabul). İlk koşu 10/15;
    bulunan ve kodla düzeltilen: "ihalesi için 2012" yılı ihale tarihi sanılıyordu (ihale etiketi artık sadece "ihale
    tarihi"/"ihale 05.12.2026"); "bitirdik" = bitiş (kabul ondan sonra -> sor); "bu ihalede kullanabilir miyiz" süre
    sorusu şartname mesajına düşmez (mevzuat.kural_konusu_mu); temizlik/güvenlik/yemek -> hizmet (varsayım yazılır);
    iş ortaklığı/alt yüklenici/tutar/benzer iş geçse de süre hesaplanır + "bu kısım değerlendirilmedi" notu (sadece
    teknolojik ürün kural dışı); eksik bilgi cevabına son not; tarihsiz "kaç yıl?" sorusu da kural tablosundan
    (model 39/12 mezuniyet fıkrasını seçmişti), tutar/oran soruları bu yola girmez. Son koşu 15/15 (Luna, ~$0,06 toplam).
    Komut: `python -u mevzuat_testi.py --son 15` (sadece kural soruları, ~$0,02).
    Erdem arayüz denemesi (2026-12-01): aynı sohbette 2. soru 1. sorunun bilgileriyle karışıyordu (önceki "mal" türü
    ve 2010 tarihi). Kural (bozma): şimdiki mesaj kendi belge/kabul/bitiş tarihini veriyorsa YENİ sorudur, geçmiş
    kullanılmaz; vermiyorsa ("mal", "ilan tarihi …") takip cevabıdır, en yakın önceki soruyla birleşir. İş türü de
    önce şimdiki mesajdan (temizlik -> hizmet dahil), model geçmişten başka tür verse bile (kural_testi_yerel sohbet).
    Konu sırası (Erdem onayladı): iş deneyim belgesi (YAPILDI), teminatlar (YAPILDI), süreler (YAPILDI), eşik/
    limitler, sınır değer en son.
  - TEMİNAT KURALLARI YAPILDI (2026-12-01): kurallar.py'de tem_* satırları (geçici %3 4734/33 + danışmanlıkta zorunlu
    değil; kesin %6 4734/43; mal 54/2 ve danışmanlık 58/2 ihale bedelinin %6'sı (+21/b-c-f istisnası, hakediş kesintisi);
    hizmet 55/2 ve yapım 56/2: teklif >= sınır değer -> teklifin %6'sı, altı -> YAKLAŞIK MALİYETİN %9'u; mektup süresi
    4734/35 + yönetmelik (5): teklif geçerlilik bitişinden en az 30 gün). kurallar.teminat_bilgileri (tutar SADECE
    kullanıcının mesajından: "2.450.000 TL", "2,45 milyon", "12 milyon 400 bin"; yüzde/yıl/gün/tarih tutar değil;
    etiket en yakın kelime: teklif / yaklaşık maliyet / sınır değer; etiketsiz tutar = teklif + varsayım yazılır),
    kurallar.teminat_hesapla (sınır değer bilinmiyorsa iki durum + soru), mevzuat.teminat_cevabi (model YOK).
    Kural (bozma): eşleştirmeler sade (Türkçe harfsiz) yazımla (kurallar.sade; is_turu_bul da artık sade: "yapim isi");
    oran/tutar/"neyin üzerinden" sorusu kural yolunda, iade/kabul edilen değerler/ek kesin/fiyat farkı/iş ortaklığı vb.
    model yolunda; geçmiş tarihli soru model yolunda (eski sürüm uyarısı); takip cevabı ("sınır değerin altındayız",
    en çok 12 kelime, kendi teminat sorusu yoksa) önceki teminat sorusunun tutarlarıyla birleşir; tutar verilmişse
    "bu ihalede" sorusu şartname istemez. Canlı testte bulunan: model "teklif mi yaklaşık maliyet mi" sorusunda sadece
    %9'u söyledi (%6'yı atladı) -> kural yoluna alındı. mevzuat_testi 40/40 (Luna, ~$0,06). Ek kesin teminat (4735/12)
    henüz kural değil. Erdem denemesi: tek kelimelik takip ("üstündeyiz") anlaşılmıyordu -> mevzuat._kisa_sinir; mal/
    danışmanlıkta "%9 / sınır değer" öncülü varsa "Dikkat: … %9 kuralı yok" notu (yanlış öncül açıkça düzeltilir).
  - SÜRE KURALLARI YAPILDI (2026-12-01): kurallar.py sure_* satırları (Kanun 55 şikayet 10 gün / 21-b,c 5 gün; 55
    doküman şikayeti ihaleden 3 iş günü önce; 55 idare kararı 10 gün; 55 itirazen 10 gün (karar yoksa karar süresi
    bitiminden); 56 iptale karşı 5 gün; 41 bekleme; 42 davet 10 gün (+12 yabancı); 29 açıklama talebi ihaleden 20 gün
    önce; Başvurular Tebliği 4(2) "izleyen günden başlar", 4(5) son gün tatilse ilk iş günü). sureler.py: tatil takvimi
    (`holidays` paketi, requirements.txt'te; dini bayramlar paketten, arife = yarım gün = iş günü), uc_is_gunu_once
    (Tebliğ 4(7) tablosuyla testli: Pzt ihale -> önceki Salı = geriye 4. iş günü), tarih etiketleri (bildirim / karar /
    farkına varma / doküman / ilan / ihale / şikayet; etiketsiz tarih kısa takip cevabında başlangıç sayılır),
    sure_hesapla; mevzuat.sure_cevabi (model YOK). Kurallar (bozma): tarih SADECE kullanıcının mesajından; geçmiş tam
    tarih olağan (bildirim geçen hafta) ama "2023 yılında" gibi geçmiş YIL sorusu model yolunda; süre dolmuşsa "geçmiş
    görünüyor" notu; bayram/arife aralıktaysa resmi takvim uyarısı; tatil uzaması sadece Tebliğ'in kapsadığı başvuru
    sürelerinde, davet ve açıklama talebinde son gün tatilse ÖNCEKİ iş günü önerilir (Kanun 64 -> Borçlar Kanunu,
    metni yüklü değil); idare karar süresi tatile düşerse uzatılmadan (güvenli taraf) + varsayım notu; posta
    tebligatı hesaplanmaz (Kanun 65 metni DB'de "…" ile eksik). Süre soruları iş türü sorusunu atlar, tarihli süre
    sorusu "bu ihalede" dese de şartname istemez. İlan süreleri (Kanun 13) idare tarafı: kural değil.
    Testler: kural_testi_yerel sure, mevzuat_testi son 11 soru 11/11 (Luna ~$0,01).
    TATİL TAKVİMİ (Erdem isteği, 2026-12-01): her yıl paketten (sabit tatiller her yıl doğru). Dini bayramlar
    sureler.DIYANET_BAYRAM tablosuyla doğrulanır (2026-2033, Diyanet "Dini Günler" sayfalarından okundu, kaynak
    adresleri kodda). Paket o yıl için tabloyla aynı değilse ya da yıl tabloda yoksa (2034+ paket de "tahmini" diyor)
    cevaba "… yılının dini bayram tarihleri Diyanet takvimiyle doğrulanmadı" uyarısı eklenir. YILLIK İŞ: Diyanet
    yeni yılı yayımlayınca tabloya ekle (kural_testi_yerel takvim paketle karşılaştırır). Uzama notunda tatil adları
    yazılır. Zor örnekler testli: 29.02.2028 + Ramazan, 23 Nisan + Kurban 2029, 2033 ikinci Ramazan, son gün arife
    (yarım gün, uzamaz), 29 Ekim / 15 Temmuz / 30 Ağustos, 3 iş günü sayımına bayram girmesi.
    Sıradaki konular: eşik/limitler, sınır değer en son.
  Ortaya çıkan ürün fikri (Erdem'e önerildi): "ŞARTNAME DENETİMİ" = yüklenen şartnamede Kurul'un iptal/düzeltici işlem
  sebebi saydığı çelişki ve mevzuata aykırılıkları bulmak (şikayet süresiyle birlikte). Henüz karar yok.
Eski API notları:
- Çatı: FastAPI önerildi (çekirdek bağımsız Python modülleri; web + mobil aynı API). Erdem "sektörde Django daha
  yaygın" dedi; alternatif Django + Django Ninja. KARAR HENÜZ VERİLMEDİ, ilk soru bu.
- Yönetim paneli: FastAPI'de SQLAdmin (Django admin benzeri) + bize özel ekranlar (bülten durumu, OpenAI maliyeti,
  kullanım, KVKK talepleri). Erdem "Django standardında panel yapabilir miyiz" diye sordu: evet dendi.
- Veritabanı: SQLite yerine PostgreSQL (pg_trgm benzer yazım araması firma adı için yararlı).
- Sunucu: Erdem'in Türk firmasından sunucusu var. API satışı yok; sadece kendi web sitesi + mobil uygulama.
- Bülten: sunucuda her gün otomatik indir -> oku -> testlerden geçir -> ekle (hata varsa ekleme, haber ver).
  EKAP sitesini otomatik tarama / Cloudflare aşma YOK; resmi bülten indirme yolu.
- Hesap/giriş ve ödeme: sonra tartışılacak.
- Yasal (avukat değiliz): büyük ihtimalle sorun yok ama satıştan önce bilişim/KVKK avukatıyla 1 saat danışma
  önerildi. Riskler: şahıs firmaları (gerçek kişi) profili = KVKK (aydınlatma metni, silme talebi yolu, VERBİS?);
  yüklenen şartname OpenAI'ye gidiyor = yurt dışı aktarım (kullanıcıya açıkça söyle, sözleşmeye yaz).
EKAP incelemesinden (2026-11-29) çıkan liste. EKAP v2 (ekapv2.kik.gov.tr) Cloudflare "gerçek kişi" kontrolü
koyuyor: otomatik tarayıcıyla gezilemedi ve aşılmaya çalışılmadı. Özellikler arama servisinin parametrelerinden
(ihale-mcp search_tenders), mobil uygulama ve rakip uygulama açıklamalarından çıkarıldı.
1. YAPILDI (2026-11-30): sonuç listesi ve açık ilan tablolarında İKN tıklanınca EKAP açılır
   (`ajan.ekap_baglantisi`: `https://ekapv2.kik.gov.tr/ekap/search/{yıl}_{numara}#{İKN}`; Erdem tarayıcıda doğruladı,
   ekli İKN'de "-4" eki atılır). Kalan: firma tablosundaki "Örnek İKN" ve cevap metnindeki İKN'ler bağlantısız.
2. YAPILDI (2026-11-30): firma / rakip profili (tasarım: docs/superpowers/specs/2026-11-30-firma-profili-design.md).
   Veride sadece kazanan var; kaybedilen teklifler yok. firma_siralamasi'nın kendi ad birleştirmesi hâlâ eski (ayrı iş).
YOL HARİTASI (Erdem onayı, 2026-11-30): Streamlit test/pilot içindir; ürün web sitesi + mobil uygulama olacak.
   Sıra: (a) API katmanı (FastAPI): çekirdek (ajan, araclar, firma, rag) Streamlit'ten bağımsız bir kapıdan açılır;
   (b) kullanıcı hesapları + kayıtlı sohbetler API üzerinde (Streamlit içinde YAPMA, web'e geçince çöpe gider;
   3. madde de buna bağlı); (c) web sitesi, sonra mobil. Çekirdek fonksiyonlar arayüzden bağımsız kalmalı.
3. Kayıtlı arama + e-posta bildirimi ("Ankara'da yeni temizlik ilanı çıkınca haber ver"): rakiplerin para kazandığı
   ana özellik. Önce bülten verisinin günlük otomatik güncellenmesi gerekir.
4. Teklif yardımcısı: yaklaşık maliyete göre benzer ihalelerin oran dağılımı + aşırı düşük teklif sınır değeri.
   Sınır değer formülü KİK tebliğinden BİREBİR doğrulanmadan yapılmaz.
5-7. EKAP verisi gerektirenler (önce yasal yol: KİK veri paylaşımı / izin): açık ilanlarda şartname filtreleri
   (iş deneyimi var mı, personel çalıştırmaya dayalı mı…), İKN ile şartnamenin otomatik gelmesi, doğrudan temin /
   yasaklı firma.
Diğer:
- OpenAI Usage sayfasından gerçek maliyeti simülasyon tahminleriyle karşılaştır.
- Pilot: 3-5 gerçek kullanıcı; gelen soruları simülasyona ve testlere ekle.
- İsteğe bağlı: `denetim.py` gruplarını 30 ayın tamamına genişletme; firma adı normalizasyonu (aynı firma farklı
  yazılınca ayrı sayılıyor); konu araması kelime tabanlı (eş anlamlıları bulmaz).

## Araçlar (Claude Code)
- Superpowers 7.0.2 eklentisi kurulu (claude-plugins-official, kullanıcı kapsamı): brainstorming, writing-plans,
  executing-plans, systematic-debugging, test-driven-development, verification-before-completion, code review,
  git worktrees vb. Yeni özelliğe brainstorming → writing-plans ile başla. Küçük işlerde ("şu metni düzelt") plan yapma.
  Kapatmak: `claude plugin disable superpowers@claude-plugins-official`.
- Hafıza notları: `~/.claude/projects/.../memory/` (Erdem'in profili, maliyet hassasiyeti).
- Başsız tarayıcı (gstack browse) var; EKAP Cloudflare yüzünden açılmıyor. Gerekirse görünür modda açıp
  güvenlik kontrolünü Erdem geçer.
