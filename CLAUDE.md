# ihale-asistani — proje notları (Claude Code için)
Son güncelleme: 2026-12-06. Yeni oturum: önce "Durum (2026-12-06)", "Alt ajanla test" ve "Sıradaki işler"
bölümlerini oku; diğer bölümlere sadece ilgili iş için bak (token tasarrufu).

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
- ALT AJANLA TEST ZORUNLU (Erdem, 2026-12-01): küçük iş değilse bağımsız zorlayıcı test ajanı + kod inceleme ajanı
  koşturmadan "bitti" deme (ayrıntı: "Alt ajanla test" bölümü). Ajanlar OpenAI'ye para harcamaz.
- Erdem token/bağlam tasarrufu istiyor: uzun oturumda gereksiz dosya okuma yapma; bu dosya her şeyi özetler.
- Python düzenleme betiklerinde (scratchpad) değiştirilecek kod parçalarını r'''…''' ile yaz; `\b`, `\n` kaçışları
  aksi hâlde bozuluyor (bu oturumda iki kez oldu). Kısa değişikliklerde Edit aracı daha güvenli.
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
- `paket.py`: EKAP ihale dokümanı paketi (.zip) ve EKAP HTML .doc okuyucu (bellekte, güvenli sınırlar), PDF/docx okuyucu.
- `kisisel.py`: KVKK maskesi (ilgili personel, geçerli TC, cep, e-posta -> "[kişisel veri gizlendi]").
- `firma.py`: Firma / rakip profili. Ad eşleştirme (bellekte ad tablosu: ilk çağrıda ~8 sn, işçi başına ~613 MB), profil hesabı, profil metni
  (`ozet`, kod yazar).
- `veri.py`, `bulten.py`, `bulten_indir.py`: SQL yardımcıları, bülten PDF okuyucu, bülten indirici.
- `toplu_kontrol.py`: Model çağırmadan 10 şartnamede kodun iş deneyimi tespitini basar (ücretsiz).
- `ui_testi.py`: Şartname uçtan uca testi (10 test, gerçek model). Çıktı: `ui_testi_sonuc.txt`.
- `veri_testi.py`: Veritabanı uçtan uca testi (6 test, gerçek model). Çıktı: `veri_testi_sonuc.txt`.
- `simulasyon.py`: 20 personalı gerçek kullanıcı simülasyonu (aşağıda). Çıktı: `simulasyon_rapor.txt`, `simulasyon_sonuc.jsonl`.
- `model_kontrol.py`: Hangi OpenAI modellerine erişim var, kısa istekle dener.
- `kalite.py`, `denetim.py`: Bülten verisi kalite/denetim betikleri (raporları kalite.txt, denetim.txt).
- Mevzuat ve kural motoru: `mevzuat.py` (mevzuat_sor arama + cevap + kural yönlendirmesi), `kurallar.py` (kural
  tablosu, kanıt kontrolü, iş deneyimi ve teminat hesabı, tutar okuma), `sureler.py` (süreler, tatil takvimi),
  `esik.py` (eşik/limit tutarları tebliğden), `mevzuat_db.py`, `mevzuat_hazirla.py`, `mevzuat_yukle.py`,
  `mevzuat_indir.py`, `mevzuat_doc_cevir.py`; `docs/kurallar.md` (uzman onay sayfası, koddan üretilir).
- Testler: `kural_testi_yerel.py` (ücretsiz, 12 bölüm), `mevzuat_testi_yerel.py` (ücretsiz), `mevzuat_testi.py`
  (ücretli, 64 soru; çıktı `mevzuat_testi_sonuc.txt`).
- Tasarım/plan belgeleri: `docs/superpowers/specs/` ve `docs/superpowers/plans/` (ekap, firma, mevzuat-sor, kural-motoru).
- Şartname örnekleri: `belgeler/sartnameler/s01_*` … `s10_*`.
- Test/simülasyon çıktı dosyaları .gitignore'da.

## Veri (doğrulanmış)
- Tam okunmuş aylar: Haziran 2024 – Kasım 2026, son bülten 2026-11-27 (`araclar.kapsam()` "Eksik aylar: yok").
- Yaklaşık 327.265 sonuç ve 140.756 ilan kaydı (bu rakamın sayım tanımı bilinmiyor). Ham tablo sayımı (2026-11-30):
  sonuclar 465.011 satır / 223.073 farklı İKN; ilanlar 171.997 satır / 152.338 farklı İKN. 2024-06 öncesi kırıntı kayıt yok (`[0, 0, 0]`, 2026-11-29).
  Bülten düzeltmesi sonrası (2026-12-04): sonuclar 464.874 / 223.034 İKN; ilanlar 172.217 / 152.512 İKN.
- Denetim: 80 rastgele örneğin 80'i PDF ile uyuşuyor.
- Sonuç ilanlarında il yazmıyor; il, ilandaki İKN ya da tek ilde görünen idare adından bulunuyor. İl bazlı sayılar alt sınır.
- 2025-10'dan beri bazı idareler "Yaklaşık Maliyeti"ni PDF'te boş bırakıyor (okuyucu hatası değil).
- Bülten verisi otomatik güncellenmiyor (yeni bülten indirme/okuma elle çalıştırılıyor).
- KAYNAK (2026-12-02): bülten verisi PostgreSQL'de (`ihale_api` veritabanı, `bulten` şeması; `veri.py` varsayılanı
  `postgres`). `ihaleler.db` YEDEK (+ `ihaleler_yedek_20261202.db`); `VERI_KAYNAGI=sqlite` ile geri dönülebilir.
  Tasarım specs/2026-12-02-bulten-postgresql-design.md, plan plans/2026-12-02-bulten-postgresql.md.
- Sinsi fark avcısı (5 katman, $0): K1 `sql_tarayici.py` (pytest'te; yeni riskli SQL kırmızı olur), K2 `bulten_tasi.py`
  (hücre hücre; `--dogrula`), K3 `veri_kanit_testi.py` (2.502 çağrı 0 fark), K4 `fark_avi.py` (Hypothesis), K5 gölge. K3/K4/K5 EMEKLİ
  (2026-12-04, Erdem: bülten düzeltmesiyle PostgreSQL bilerek SQLite arşivinden farklı; pytest atlar, betik --zorla ister).
- KURALLAR (bozma): SQL tek biçim (`?`); Türkçe arama `veri.ARAMA/KUCUK` (PostgreSQL'de önceden hesaplanmış *_arama /
  *_kucuk sütunları, AYNI Python fonksiyonu); sonuca etki eden her sorguda kesin sıra (birincil anahtarın TAMAMI) ya
  da `/* sira: kume */` / `/* sira: tekil */`; ondalık sütun SQL'de toplanmaz (Python fsum); firma il/tür eşitliği en
  son sözleşme (`firma._en_cok`, Erdem onaylı); araç girdisi: tarih YYYY[-AA[-GG]] metin, en çok 20 ifade x 100 karakter,
  kelimesi kalmayan konu/idare/firma -> sade hata; girdi NFC.
- GÖLGE DÖNEMİ KAPANDI (Erdem kararı, 2026-12-02 erken): fark 0, 945 gerçek karşılaştırma + kanıt testi 2.502 çağrı
  + fark avı ~20 bin girdi hepsi 0 fark; kullanıcı yokken 2 hafta beklemek bilgi katmıyordu. `.env`'den iki satır silindi
  (yedek `.env.yedek_20261202_golge`). SQLite artık DONMUŞ ARŞİV (2026-12-02 verisi; yeni bülten yazılmaz). Erdem:
  `ihaleler.db` diskte kalsın (acil son çare, `VERI_KAYNAGI=sqlite`); SQLite kodu şimdilik silinmez. Asıl güvence
  PostgreSQL yedeği (`docker/yedek.sh`, pg_dump) — düzenli çalışmıyor, günlük hatta/VPS'te kurulacak.
  Eski gölge notu: başlangıç 2026-12-02 (`.env`: VERI_GOLGE=1, VERI_CIFT_YAZIM=1). Her okuma arka planda SQLite'ta
  da koşar; fark `bulten.golge_farklar`, sayaçlar `bulten.golge_sayac`. Durum: `python -c "import veri;
  print(veri.golge_durumu())"`. Kapanış (`kapanabilir`): fark 0 + en az 1.000 karşılaştırma + karşılaştırılamayan < %10.
  Kapanınca: .env'den iki satır silinir (SQLite'a yazma durur); 30 gün sonra Erdem onayıyla SQLite kodu kaldırılır.
  `bulten.py` gölgede iki kaynağa yazar (tek işlem). Kesintide bülten çağrısı 5 sn'de hata verir (havuz).
- Erdem'in pgAdmin bağlantısı: kullanıcı `ihale_okuyucu` (SADECE OKUMA: SELECT yetkisi + oturum salt okunur;
  şifre `.env` PG_OKUYUCU_SIFRE), 127.0.0.1:5433, veritabanları ihale_api (bülten+API) ve ihale (mevzuat).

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
.venv/Scripts/python.exe kural_testi_yerel.py                                                   # kural motoru, 12 bölüm, ücretsiz (~1 dk; Docker açık)
.venv/Scripts/python.exe kural_testi_yerel.py esik                                              # tek bölüm (tablo hesap cevap zor genel sohbet teminat sure takvim esik ajan esik_ajan sinir sinir_ajan)
.venv/Scripts/python.exe -u mevzuat_testi.py 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "   # mevzuat + kural, 64 soru (Luna, ~$0,08)
.venv/Scripts/python.exe -u mevzuat_testi.py --son 10 2>&1 | grep "\[ OK \]\|\[HATA\]\|test geçti\|  - "   # sadece son 10 soru (eşik), ~$0,01
.venv/Scripts/python.exe -u simulasyon.py --sohbet 200 --paralel 6 --sartnamesiz                # simülasyon (Luna, ~$0,2)
.venv/Scripts/python.exe -m pytest testler -q                                                   # çekirdek pytest (paket, maske, karma, gerçek EKAP paketleri dahil), ücretsiz ~3 dk
cd sunucu && ../.venv/Scripts/python.exe -m pytest -q                                           # API (Django) testleri, ücretsiz, Docker ihale-pg açık
.venv/Scripts/python.exe sql_tarayici.py                                                        # K1: riskli bülten SQL'i (0 olmalı)
.venv/Scripts/python.exe bulten_tasi.py --dogrula                                               # K2: SQLite yedeği ile PostgreSQL hücre hücre
.venv/Scripts/python.exe -m pytest testler/test_bulten_bolum.py -q                               # bülten okuyucu bölüm testleri (~1 dk, PDF'li)
.venv/Scripts/python.exe bulten_yeniden_oku.py                                                  # okuyucu değişirse: tara -> plan -> uygula --onay
# K3 veri_kanit_testi / K4 test_fark_avi EMEKLİ (2026-12-04)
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

## API omurgası (Django, 2026-12-02, dal `api-omurga`) — tasarım specs/2026-12-01-api-omurga-design.md, plan plans/2026-12-01-api-omurga.md
- Erdem kararları: Django + Ninja; TEK HESAP (ekip/rol/davet YOK; firmada herkes aynı hesapla girer); şartname ortak
  önbellek (sha256; aynı dosya bir kez işlenir/ödenir, kimin yüklediği görünmez); omurga şimdi, özellikler üstüne.
- `sunucu/` (Django 5.2 LTS): hesaplar (allauth headless, 6 haneli kodla doğrulama/sıfırlama, X-Session-Token),
  sohbet (soru POST -> 202 -> procrastinate işçisi -> `sohbet/kopru.py` ajan.sor), belgeler (BelgeIcerik ortak +
  BelgeYukleme hesap; pgvector `PgArama`), tuketim (Kullanim/ModelFiyati/Kota; varsayılan 300 soru + 30 belge/ay;
  hata = hak iadesi), bildirim (Takip/Olay/Bildirim sadece tablo), temizlik.py (takılı mesaj 10 dk, kalıcı silme 30 gün).
  Çekirdek ekleri: `kullanim.py` (sayaç; blok dışında sessiz), `rag.belge_kaydi/belge_yukle/parca_metinleri`,
  `belge_hazirla(vektor=False)`. Django uygulaması adı `tuketim` (çekirdek `kullanim.py` ile çakışmasın).
- Geliştirme: `cd sunucu && ../.venv/Scripts/python.exe manage.py runserver` (DB: PG_URL sunucusunda `ihale_api`),
  işçi `manage.py procrastinate worker`, panel `/yonetim/`, API belgesi `/api/v1/docs`. Kurulum: docker/README.md.
- Ortak içerikte belge adı nötr ("belge"); modele her hesabın KENDİ dosya adı gider (sızıntı olmasın).
- Durum (2026-12-02): 12 görev + alt ajan düzeltmeleri commit'li (dal `api-omurga`, son 802adde). API 129/129,
  çekirdek pytest 25/25, kural/mevzuat/firma/bağlantı yerel testleri geçti, Docker imajı derlendi (check --deploy temiz).
  Terra ui_testi 10/10 (~$0,3). PR #1 ile main'e BİRLEŞTİRİLDİ (2026-12-02, 523fdb2), push edildi.
  Gerçek modelle uçtan uca API denemesi (2026-12-02): kayıt -> şartname (s02) -> 2 soru, hepsi doğru, toplam ~$0,050
  (kart Terra $0,023; şartname sorusu ilk kez $0,025 [sartname_cevabi 2 çağrı: önbelleksiz + önbellekli], veri sorusu
  Luna ~$0,001). gh kuruldu (C:\Program Files\GitHub CLI\gh.exe), `gh auth login` Erdem yapacak.
- Önemli kurallar: işçi işi sadece "bekliyor" mesajda alır, sonucu sadece "isleniyor" ise yazar (zaman aşımı iadesi
  bozulmaz); şartname içeriği en çok 3 kez işlenir (para sınırı); kart yeniden denemesinde içerik "hazir" kalır ve
  maliyet tetikleyen hesaba yazılır; geçmişe hata cevapları da girer (app.py gibi); panelde soru içeriği/başlık/dosya
  adı/araç parametresi sadece `sohbet.metin_gor` izniyle; üretimde `GUVENILIR_PROXY`=1 (nginx X-Forwarded-For).
- Ertelenen küçükler (API): form gövdesi / 3 MB gövde 400 yanıtı bizim biçimde değil; ayın 31'inde 03:00 temizliği
  aynı ayın 1'inde silinen sohbetin hakkını sayımdan düşürür; maliyet sınırı eşzamanlı sorularla biraz aşılabilir,
  belge yükleme maliyet sınırına bakmaz; mesaj listesi ?sonra= yoksa en eski 50 (sonraki bilgisi yok); silinmiş
  şartnameye bağlı sohbet belgesiz cevaplanır ve kullanıcıya söylenmez; giriş kilidi (allauth 5 deneme) başkasının
  hesabını 5 dk kilitletebilir; kalıcı temizlik dosyayı satırdan önce siler; kesilen dosya adında uzantı düşer.

## Durum (2026-12-06) — YENİ OTURUM BURADAN BAŞLASIN
- EKAP PAKETİ (dal `ekap-paket`, PUSH EDİLMEDİ, main'e birleşmedi): spec specs/2026-12-05-ekap-paket-design.md, plan
  plans/2026-12-05-ekap-paket.md. Kullanıcı EKAP'tan indirdiği zip'i (ya da tek .doc/.pdf/.docx) yükler; hepsi birlikte okunur.
  - Okuma (`paket.paket_oku`): zip YALNIZ bellekte, sadece dosya adı; sınırlar 300 girdi, okunan dosyaların açılmış toplamı
    100 MB, tek dosya 40 MB (üstü açılmadan "çok büyük"), oran>100 (1 MB üstü) = bomba -> red, derinlik 2; rar/7z/dwg/dxf/
    xls/xlsx/ods/csv açılmadan "okunmadı"; bozuk girdi -> PaketHatasi (API 422). Tür İÇERİKTEN (HTML başlığı), olmazsa
    addan; EKAP HTML idari varsa "idari" adlı PDF/Word ek belge olur. Okunmayanlar kullanıcıya listelenir.
  - KVKK (`kisisel.maskele`, her yolda, modele/vektöre/kayda gitmeden önce): "İlgili personel… adı…" değeri (":", ";",
    "|" ya da zeyilname tablosunda alt satır), kontrol hanesi tutan TC, cep (05xx/+90/ayraçlı 5xx), tüm e-postalar.
    İKN, tutar, vergi no, sabit hat maskelenmez. Bilinen: boşluklu "532 1234567" / "123 456 789 50" maskelenmez.
  - Etiket: bölüm etiketine belge türü öneki ("İdari Şartname Madde 7 - …"; teknik/ekte dosya adı da). Etiket desenleri
    ÖNEK HARİÇ aranır (`onek` alanı). İstenen belgeler ön yeterlik -> idari; EKAP belgesi varsa sözleşme/teknikten ASLA.
    Kart idari şartnameden. Zeyilname farkı bölümüne "Zeyilname Öncesi eski hâldir" notu (sadece modele).
  - KARMA BAĞLAM (Erdem "A+"): toplam <= 250 bin tam; üstünde idari/ön yeterlik/zeyilname TAM, sözleşme sığarsa tam,
    teknik/ek (sığmazsa sözleşme) en çok 12 bölüm, 250 bin bütçe; cevabın sonuna KOD not ekler ("Not: Teknik şartname
    uzun olduğu için yalnızca ilgili bölümlerine bakıldı: …"; not modele gitmez). Maddesiz uzun Word/HTML 6000'lik
    "Bölüm N" parçalarına bölünür (450 bin karakterlik RfP her soruda gidiyordu).
  - İş deneyimi: bende gömülü asıl oran/tutar cümlesi dayanakta ÖNE (yapımda "%80" kuralı ilk görünüyordu); danışmanlıkta
    "N TRY'den az olmamak" tutarı da oran cümlesi. `madde_tamamla` numarasız alıntıda alt maddeyi belgeden bulur.
  - Arayüz/API: pdf/docx/doc/zip kabul; 10 MB üstü zip'te "idari ve teknik şartnameyi ayrı yükleyin"; belge çıktısında
    `okunmayanlar`, `belgeler`; işçi paket hatasının asıl nedenini yazar.
  - Gerçek örnekler: `belgeler/ekap_paketleri/` (12 paket, GIT DIŞI) + `testler/veri/ekap_beklenen.json` (elle okundu);
    Erdem'in 71 paketi `Desktop/ekap şartnameler` (65 tam, 5 karma, 1 genel; çökme 0, yanlış "istenmiyor" 0).
  - Testler: çekirdek 377 geçti, API 141, sql_tarayici 0, toplu_kontrol s01–s10 aynı (taban testler/veri/
    toplu_kontrol_taban.txt), Luna ui_testi 9/10 (s04 "20.1" model alıntıyı numarasız kopyaladı -> kodla düzeltildi,
    yerel testle doğrulandı; Luna yeniden koşulmadı). Alt ajanlar: inceleme 1 kritik + 2 önemli, zorlayıcı ~320 kontrol
    3 kritik + 4 önemli -> düzeltildi. Harcama: ~$0,04.
  - Push öncesi (2026-12-06, Erdem onayıyla): Terra ui_testi 10/10; gerçek paket 2026_2371347 uçtan uca: 3 belge okundu,
    taranmış teknik "okunmadı" listesinde, 3 maske, kart 14 alanın 14'ü doğrulandı (zeyilnameyle gelen benzer iş dahil),
    soru (benzer iş + oran) doğru, alıntılar idari şartnameden. Ölçülen: kart 19.198 girdi/1.281 çıktı token (~$0,026),
    ilk soru 34.510/281 (~$0,036, önbelleksiz). Oturum harcaması toplam ~$0,40.
  - Ertelenen: danışmanlıkta puanlama bentleri (8.6.x) dayanakta; idari tek başına >250 bin ise not yok; OLE .doc / rar /
    taranmış teknik okunmaz (71'de 9 eski Word, 19 rar, 31 taranmış); on_kontrol paketi web sürecinde açar.

## Durum (2026-12-05)
- Her şey commit'li ve PUSH EDİLDİ (2026-12-05, main 1e2882b; öncesinde Terra ui_testi 10/10, ~$0,3). Çalışma ağacı temiz.
- Bu oturumda yapılan (ayrıntı aşağıdaki "Mevzuat ekleri" bölümünde): EKAP uygulama notları (docs/ekap_notlari.docx,
  Erdem okudu, OK), Orta-Yüksek Teknoloji listesi (KİK sitesindeki dosyayla birebir aynı, doğrulandı), 4734/4735 kanun
  gerekçeleri ("neden" soruları), Doğrudan Temin Tebliği (Word iç tablo okuma düzeltmesiyle), DT yönlendirmesi (DT'de
  ihale kuralı hesaplanmaz), uzun madde başlıkları, harfli ek maddeler (58/A, 20/B). Veritabanı (yerel Docker ihale-pg)
  güncel: 56 belge, 6130 parça, hepsi vektörlü; kural kanıtları 64/64 etkin.
- Son test durumu: pytest testler 271 geçti (2 atlandı), API 133/133, kural_testi_yerel 14 bölüm, mevzuat_testi_yerel
  6 bölüm, sql_tarayici 0, toplu_kontrol 10 şartname beklendiği gibi, Terra ui_testi 10/10.
- Oturum OpenAI harcaması: ~$0,3 (Terra testi) + ~$0,01 (vektörler).
- Mevzuat güncellemeleri SADECE yerel Docker'da; sunucuya taşınmadı (Sıradaki işler 2).
- Erdem'de bekleyen: KİK başvurusu (docs/kik_basvuru.md, doldurup gönderecek); şartname test seti s11+ indirme
  (docs/sartname_test_seti.md). Teknoloji listesi her OCAK yeniden kontrol edilecek (KİK sayfası tarih vermiyor).
- Brave/Chrome eklentisi VS Code oturumunda görünmedi; web için WebSearch + web-fetch ajanı kullanıldı.

## Mevzuat ekleri (2026-12-05): EKAP notları, teknoloji listesi, kanun gerekçeleri
- Yeni mevzuat_belge.tur değerleri (mevzuat_hazirla.py okur, mevzuat_yukle.py yükler; parçalama/etiket türe göre):
  - 'not' = `docs/ekap_notlari.docx` (git'te): KİK EKAP kılavuzlarından KENDİ CÜMLELERİMİZLE 22 not, her notta "Kaynak: KİK
    … kılavuzu (tarih)". TELİF: kılavuz metni birebir saklanmaz/kopyalanmaz (kılavuzlar yasaklıyor; Erdem onayı). Etiket
    "KİK kılavuzlarından derleme, <derleme tarihi>"; yürürlük = docx'teki "Derleme tarihi". Docx değişince yükle.
  - 'liste' = Orta ve Yüksek Teknolojili Sanayi Ürünleri Listesi (`belgeler/mevzuat/teknoloji_listesi/liste.pdf` +
    bilgi.json, git dışı; dosya tarihi 13.01.2023; 05.12.2026 KİK sitesindeki dosyayla birebir aynı — KİK sayfası güncelleme tarihi vermiyor, Ocak aylarında yeniden bak). 3142 satır, sıra
    bitişik değilse yüklenmez. Arama: `mevzuat.liste_sorusu_mu` (yerli…avantaj / fiyat avantajı / yüksek teknoloji /
    teknoloji listesi / cpv); sorulan CPV (noktalı yazım dahil) en başa, ürün adı eşleşmesi asıl maddelerden sonra,
    en çok 3 liste parçası + Kanun 63 dayanağı her zaman. Not kodla eklenir (dosya tarihi + "bulunamaması listede
    olmadığı anlamına gelmez, CPV ile kontrol"; ürün bulunamazsa tarihsiz not).
  - 'gerekce' = 4734/4735 gerekçeli metinleri (belgeler/mevzuat/metin/kanun_473x_Gerekceli__0.txt). Paragraf maddesine
    bağlanır ("(4734/33)", 3 haneli KHK "(678/31)", "(4734/Geçici md.4)", işaretsiz "Gerekçe madde 9"); kanun madde
    metni alınmaz. SADECE `gerekce_sorusu_mu` (neden / niye / niçin / gerekçesi / mantığı / amacı ne / hangi nedenle /
    sebebi ne; "gerekçeli karar", "neden olur", "mücbir sebep", "amacıyla" DEĞİL) sorularında aranır.
- Yönlendirme (bozma): kural motoru HER ZAMAN önce; "neden" sorusunda kural cevap verdiyse model ayrıca çağrılır ve
  SADECE kanun gerekçesine dayanan açıklaması "**Gerekçe:**" başlığıyla kural cevabının arkasına eklenir
  (`_gerekce_ekle_cevaba`; SON_NOT bir kez). Gerekçedeki oran/tutar sayı doğrulamasında KAYNAK SAYILMAZ (4734/43
  gerekçesi taslaktaki %10'u söylüyor); modele de "sayıları madde metninden ver" notu gider. GEREKCE_NOTU kodla eklenir.
- İş deneyimi tetiğine "geçersiz / kabul edilmedi / reddedildi" eklendi (önceden model yoluna düşüyordu).
- Testler: testler/test_ekap_notlari.py, test_teknoloji_listesi.py, test_gerekce.py (ücretsiz; DB ve metin dosyası
  yoksa atlanır). Alt ajanlar: zorlayıcı (61 soru, sahte vektörle 27 -> 46; kalan N grubu sahte vektörden, gerçek
  vektörle notlar bulunuyor; K grubunda harness modeli çağırınca "model" yazıyor, cevap kuralda) + inceleme (K1 yönlendirme,
  K2 eski oran, liste tetiği, kayıp gerekçeler, docx tarihleri) -> düzeltildi.
- DOĞRUDAN TEMİN TEBLİĞİ YÜKLENDİ (2026-12-05; KİK 1454, değişiklikler işlenmiş, RG 23.08.2024; 23 madde). Önceden
  yüklenmemişti çünkü Word dosyası bütün gövdeyi tablo hücresindeki İÇ TABLODA tutuyor: `mevzuat_indir._metin` artık
  hücre içindeki tabloları da sırayla okur (iç tablosuz hücrede çıktı aynı). Diskteki 317 metin dosyası değişti
  (yalnız ekleme; kapsamdaki tek değişen bu tebliğ, kalanı eski sürümler -> B aşamasında daha dolu metin).
  - Parçalayıcı: madde başlığı mevzuatta 130 karaktere kadar (`EN_UZUN_BASLIK`; rag şartname yolu 100, değişmedi),
    üstteki madde satırı ("GEÇİCİ MADDE 17- (Mülga…") başlık sayılmaz -> 8 belgede başlıklar düzeldi.
  - Arama: `mevzuat.dt_sorusu_mu` ("doğrudan temin", "doğrudan-temin", "DT", "22/d"; "doğrudan teminat" DEĞİL) ->
    tebliğin en yakın 2 parçası eklenir; tebliğin genel başlıkları ("Tekliflerin istenmesi") SADECE DT sorusunda
    başlık eşleşmesine girer; "doğrudan temin tebliği madde 14" tebliğin maddesini getirir. Başlık eşleşmesi Türkçe
    harfsiz ("dogrudan temin" -> 4734/22).
  - YÖNLENDİRME (bozma): DT sorusunda ihale kuralları HESAPLANMAZ (Kanun 22: ilan ve teminat yok): teminat, şikayet/davet
    süresi, iş deneyimi, sınır değer kural yolları atlanır, iş türü sorulmaz; sadece 22/d tutar sınırı kuralda kalır
    (bölme/aşma sorusu tutarsızsa o da model yoluna: tebliğ 14/3-14/4).
  - Testler: testler/test_dogrudan_temin.py (9). Alt ajanlar: zorlayıcı 101 kontrol (1 kritik + 2 önemli: DT'de teminat/
    süre hesaplanıyordu, bölme sorusu limit tablosuyla yutuluyordu) + inceleme (tebliğ başlıkları ihale sorularına
    karışıyordu) -> düzeltildi.
  - Ertelenen: mücavir alan kuralı (tebliğ 14/5) kodda yok (iki limit de gösterilir, yanlış rakam yok);
    [DÜZELTİLDİ 2026-12-05: harfli ek maddeler ("MADDE 58/A –") artık kendi numarasıyla ("58/A"); `mevzuat_hazirla.
    MADDE_BASLIK/MADDE_HARF`, harf SADECE numaranın hemen arkasından ("30453/m" RG sayısı harf değil); 48/A, 58/A-B,
    59/A-B, 60/A-B, 18/A, 20/A-C, 62/A, 89/A, 97/A ayrıldı; mülga 57/A öncekine katılır]; 60+ karakterlik başlıklar başlık eşleşmesine girmiyor;
    vMerge hücredeki iç tablo tekrar yazılabilir (bugün yüklü belgede yok); DT takip mesajı ("peki bölebilir miyiz")
    tebliği getirmez; soruda geçen tarih yüzünden geçmiş tarih uyarısı ("01.12.2026 bildirildi") model yolunda gereksiz.

## Durum (2026-12-04)
- BÜLTEN OKUYUCU DÜZELTMESİ YAPILDI (2026-12-04; spec specs/2026-12-04-bulten-bolum-duzeltme-design.md):
  - Başlık = "N. BAŞLIK" (+ en çok 2 devam satırı, arada boş satır olabilir) + "N.1. ... BÜLTENİ" işareti; ilan_turu
    KİK'in TAM başlığı (`bulten.BILINEN`, 26 başlık); `YAZIM_HATASI` ("İHLE"); tanınmayan -> "BİLİNMEYEN: ..." + red.
  - İkinci ağ `bulten.bolum_denetimi`: her büyük harfli başlık adayı / her işaret tanınmış bir başlığa karşılık gelmeli
    (bozuk ilk başlık + ARADA İLAN OLMADAN tanınan kopya kabul: "41.", "İLANLARI1.", "L İLANLARI", "Dizin1.").
  - `kontrol_et`: kayıt yok, (ilan_turu, sira) tekrarı, bölümde sıra 1..n değil, bilinmeyen bölüm -> red.
    `dosya_kontrol`: dosya adı (tür, _SONUC) içerikle aynı mı + ikinci ağ. Bülten ilan/sonuç türü BÖLÜMLERDEN okunur
    (KİK 03.06.2025 MAL ilan bülteninin sayfa başlıkları yanlışlıkla "Sonuç İlanları" diyordu).
  - `veri.dosyayi_yaz` ve `dosyayi_yeniden_yaz` (tek işlem: grup sil + yaz + işaret): her (tarih, tür) grubunda
    okunan = tabloda, değilse geri alma. Kalıcı araç `bulten_yeniden_oku.py tara|plan|uygula --onay`.
  - Uygulandı: yedek `yedekler/bulten_once_13b_20261204.dump` (git dışı, geri yükleyip doğrulandı); 351 dosya yeniden
    yazıldı, 83 kayıp kayıt geri geldi, 2.841 "çerçeve iptal" -> 13(b)/1 ihale ilanı, 3.949 kesik "münferit" -> 13(b)/1
    ihale sonucu, 03.06.2025 Mal 137 ilan sonuclar'dan ilanlar'a. islenen_dosyalar toplamı = tablo satırları (637.091).
    13(b)/1 bölümü SADECE 2024-06..2024-08 bültenlerinde var (bugün açık 13(b)/1 ilanı yok).
  - Bilinen PDF kusuru: BULTEN_02102024_HIZMET_SONUC sıra 326'nın İKN satırı PDF metninde yok (eskiden de okunmuyordu;
    yeni kapı bu dosyayı reddeder, veritabanındaki eski hâli duruyor). Günlük hatta böyle dosya "elle bak" olur.
  - Araçlar: `araclar.ALIM_TURLERI` tam adlar + 13(b)/1 ("İhale (13/b-1)", rekabetli) + `ESKI_MUNFERIT` (SQLite
    arşivi eski kesik adı tutuyor, düşmesin); `acik_ihaleler` `ASIL_ILANLAR` / `DEGISIKLIK_ILANLARI` (13(b)/1 dahil).
  - Testler: testler/test_bulten_bolum.py (PDF'li olanlar PDF yoksa atlanır). Alt ajanlar: inceleme 2 önemli + 3 küçük,
    zorlayıcı 131 kontrol (4 önemli) -> düzeltildi. Çekirdek pytest 229/229 (iki kaynak K3/K4 hariç), API 133/133,
    firma_testi, sql_tarayici 0, veri_testi 11/11 (~$0,02).
  - K3 `veri_kanit_testi` / K4 `test_fark_avi` EMEKLİ (Erdem kararı 2026-12-04): PostgreSQL artık bilerek SQLite
    arşivinden farklı. pytest modül düzeyinde atlar; betik `--zorla` olmadan çalışmaz.
  - Ertelenen: bulten_ozet/kalite/denetim sadece "İHALE İLANLARI"/"İHALE SONUÇLARININ İLANLARI" sayar; "çerçeve
    anlaşma ilanı/sonucu" türleri (4+2 ilan, 0 sonuç) araçlarda görünmez (eskiden de); işaretsiz başlık ilk satırı önceki
    bölüm adının önekiyse ikinci ağ susar (KİK'te işaret hep var; varsayımsal).
- SUNUCU (2026-12-03): Veridyen gnCloud S-5 (4 çekirdek/8 GB/160 GB NVMe, Ubuntu 24.04, İstanbul MARS), aylık $33,09+KDV.
  Erişim: `ssh -p 35342 root@185.149.103.142` SADECE anahtarla (Erdem'in `~/.ssh/id_ed25519`; şifreyle SSH kapalı:
  /etc/ssh/sshd_config.d/99-guvenlik.conf + 50-cloud-init.conf'ta satır yorumda). ufw: yalnız 35342/80/443. Docker 29.10
  + Compose kurulu. Dışarı SMTP 25/587/465 AÇIK (test edildi). Panel konsolu root şifresiyle acil giriş (Erdem ayarlayacak).
  Uygulama/veri HENÜZ TAŞINMADI. Günlük hat tasarımı: specs/2026-12-03-gunluk-hat-design.md (inceleme soruları
  cevaplanmadı: tatil/bülten yok ayrımı, mevzuat tarama sıklığı, .doc çevirisi sunucuda yok, maliyet kapısında yarım
  dizin, özet e-postası her gün mü, kural_surumu nerede, aralık tür bazında, TZ, _bulten_yok.json kalıcı birim).
- İHALESİZ ALIMLAR (dal `ihalesiz-alimlar`, spec/plan 2026-12-02-ihalesiz-alimlar): istisna 132.903 (çoğu DMO ilaç/tıbbi
  sarf, 4734/3-g), kapsam dışı 1.256, çerçeve münferit 3.949 kayıt artık araçlarda. Kurallar (bozma): oran/indirim/teklif
  SADECE ihale + çerçeveden (`araclar.REKABETLI`); ihalesiz satırda oran ve yaklaşık maliyet YOK (DMO'da YM tüm işin);
  `alim` filtresi hepsi/ihale/ihalesiz, model uydurursa `ajan.alim_temizle` siler (SADECE şimdiki mesaj, kelime tabanlı,
  "X hariç" = ihale); firma_siralamasi ihale sayısına göre + `ihalesiz_ilk` (Erdem onayı; toplamla sıralama "en çok ihale"
  sorusunu bozuyordu); profil: ihale sayıları/dağılımlar ihaleli, ihalesiz ayrı satır; idare "dmo" -> "devlet malzeme
  ofisi". Testler: testler/test_ihalesiz.py (62). Alt ajanlar: zorlayıcı 112 kontrol + inceleme 1 kritik/4 önemli ->
  düzeltildi. Çekirdek 208/208, API 133/133, K3 0 fark, firma_testi, veri_testi 11/11 (~$0,02). Erdem isteğiyle PR'sız
  doğrudan main'e push edildi (2026-12-03, c5f00e2).
  Ertelenen: ad_tablosu ilk çağrı ~8 sn (465 bin satır; eskiden ~5); "istisna" sonrası kısa takip ("peki Sivas'ta?")
  alim'i taşımaz (hepsi döner, bilerek); ipucu etiketi "Ankara (30 ihale)" ihalesizleri de sayar; bulten_ozet/kalite/
  denetim sadece ASIL_SONUC. Disk: C: ~25 GB boş; belgeler/bulten 12 GB PDF, iki gereksiz SQLite kopyası 640 MB, Docker
  ~3,4 GB silinebilir — Erdem "sonra konuşuruz" dedi, DOKUNMA.
- Test süresi: tam set ~40 dk (kanıt 20 dk + pytest/fark avı 29 dk). Geliştirmede hızlı set kullan, tam seti arka planda.
- API omurgası main'de (PR #1). Bülten PostgreSQL taşıması main'de (PR #2, 2026-12-02). Gölge dönemi 2026-12-02'de
  erken kapatıldı (yukarıda "Veri" bölümü).
- SIRA (Erdem, 2026-12-04): (1) bülten okuyucu düzeltmesi (13(b)/1) YAPILDI -> (2) uygulama + veriyi sunucuya taşı ->
  (3) günlük hat (tasarımdaki inceleme soruları Erdem'e sorulacak) -> (4) Kurul kararları (izin gelirse / elle).
- KURUL KARARLARI (2026-12-03): ücretsiz toplu kaynak YOK (ihale.gov.tr ekapv2'ye yönlendiriyor; açık veri/API yok;
  ticari: KİKARAR ~70 bin karar ücretli, Lexpera, Kazancı). İhalelere Yönelik Başvurular Hakkında Yönetmelik m.24/2:
  "Kurumun internet sayfasında yayımlanan Kurul kararlarına erişim ücretsizdir" (Resmî Gazete'de YOK; 4734'ün eski
  "RG'de yayımlattırılır" hükmü artık geçerli değil). e-Devlet girişli tarayıcıyı programla sürme denendi: Cloudflare
  otomasyonu "Doğrulama başarısız" ile reddetti; gizlenme (stealth, Scrapling vb.) ile aşma YAPILMAZ (Claude reddetti,
  kalıcı). Yol: KİK'e erişim izni başvurusu (taslak docs/kik_basvuru.md; bilgi edinme DEĞİL, m.42) / KİKARAR'dan fiyat /
  Erdem'in elle indirdiği kararlar -> `belgeler/kik_kararlari/` (git dışı). Mevzuat şeması kararları zaten destekliyor
  (mevzuat_belge.tur='karar'; bugün 1 kayıt: R katsayısı 2026/DK.D-25). Toplu dizinleme tahmini 10 bin karar ~$1,25
  (karar uzunluğu ölçülmedi) -> günlük $0,25 sınırı dışında, Erdem onayıyla.
- YASAKLAMA KARARLARI Resmî Gazete'de (4734 m.58, 4735 m.26: "Resmi Gazetede yayımlanmak üzere ... gönderilir"):
  "yasaklı firma" özelliği EKAP'sız yapılabilir (RG arşivi açık). Yapılmadı.
- Ertelenen küçükler (taşıma): tarayıcı .format()/join SQL'ini çözmez; fark_avi/veri_kanit_testi araclar.datetime ve
  firma.ad_tablosu'nu geri almaz; bulten_ozet.py NULL il/usul biçimi; veri.KAYNAK süreç geneli (iş parçacığı başına
  değil — canlıda tek kaynak olduğu için sorun yok; iki kaynağı paralel kullanan araç yazılırsa contextvar gerekir).
- Bu oturumun OpenAI harcaması: Terra şartname testi ~$0,3 + API uçtan uca ~$0,05 + veri_testi 2 x ~$0,02.

## Durum (2026-12-01 sonu)
- Her şey commit'li ve PUSH EDİLDİ (2026-12-01, 05bc860; öncesinde Terra ui_testi 10/10).
  Sonraki push'larda da: Terra ile tam şartname testi (~$0,3) + Erdem'e sor. `.env` ve `*.db` asla commit edilmez.
- Son test durumu (2026-12-01): kural_testi_yerel 12 bölüm hepsi geçti; mevzuat_testi_yerel hepsi geçti;
  mevzuat_testi (gerçek model, Luna) 64/64 (~$0,08). Şartname testi (ui_testi) en son 2026-12-01 başında 10/10 Luna;
  veri_testi 11/11 (2026-12-01). Kural motoru şartname yoluna dokunmadı.
- Bu oturumun toplam OpenAI harcaması ~$0,25 (mevzuat dizinleme ~$0,04 + testler). Alt ajanlar OpenAI'ye para harcamaz.
- Streamlit arayüzü yerelde çalışıyordu (`.venv/Scripts/python.exe -m streamlit run app.py --server.headless true
  --server.address localhost`, http://localhost:8501). Kod değişince yeniden başlatılmalı (modüller önbellekte kalıyor).
- Değerlendirme: bülten + şartname + mevzuat + kural motoru ile 3-5 kişilik pilot için kullanılabilir; satış için
  eksikler "Sıradaki işler"de.

## Alt ajanla test (Erdem kuralı, 2026-12-01 — BOZMA)
Erdem: "ufak işler olmadığında test edilmesi gereken şeyleri alt ajanlarla test etmeden geçmiyorsun". Hafızada da var.
- Küçük iş değilse (yeni kural, hesap, yönlendirme değişikliği) "bitti" demeden önce İKİ bağımsız alt ajan
  (Agent aracı, general-purpose, model opus, arka planda):
  1. ZORLAYICI TEST AJANI: 45+ gerçek hayat sorusu üretir (karaktersiz, yazım hatalı, kısaltmalı, farklı tutar/tarih
     yazımı, yanlış öncül, sınıra tam eşit, iki-üç turlu sohbet, kapsam dışı benzer soru, geçmiş/gelecek dönem),
     beklenen sonucu kodu çalıştırmadan ÖNCE mevzuat metninden ve takvimden kendisi hesaplar, kodu modelsiz koşar,
     KRİTİK (emin dille yanlış sonuç) / ÖNEMLİ / KÜÇÜK diye raporlar, betiklerini scratchpad'de bırakır.
  2. KOD İNCELEME AJANI: `git diff <önceki>..HEAD` inceler; yanlış sonuç, regex yanlış pozitifi, takip/konu karışması,
     çökme, testlerin kanıtlamadığı şeyler; her hipotezi küçük betikle tetikler.
- Ajan istemlerinde MUTLAKA: proje yolu, `.venv/Scripts/python.exe`, `PYTHONIOENCODING=utf-8 PYTHONPATH=.`, scratchpad
  klasörü, "OpenAI'ye istek giden betik YASAK (mevzuat_testi.py, ui_testi.py, veri_testi.py, simulasyon.py, ajan.sor)",
  sahte model: `mevzuat._json_iste = lambda *a, **k: {"bulundu": False, "cevap": "MODEL_YOLU", "sonuc": None,
  "dayanaklar": [], "eksik_bilgi": None}`, çağrı biçimi `mevzuat.mevzuat_cevapla(soru, bugun=date(...),
  kullanici_metni=soru, kullanici_metinleri=[soru, *önceki_kullanıcı_mesajları_yeniden_eskiye])`, "proje dosyalarını
  değiştirme, sadece raporla".
- Ajan bulgusunu körü körüne kabul etme: önce kendin doğrula; gerçek olanı ÖNCE başarısız teste dök
  (kural_testi_yerel.py `ajan` / `esik_ajan` bölümleri bu iş için), sonra düzelt, tüm ücretsiz testleri koş, ajanın
  kendi betiğini de yeniden koş (gerileme kontrolü). "Hesap yapmadan sor" güvenli taraftır, yanlış sayı vermek değil.
- Bu oturumdaki sonuç: 1. tur teminat+süre 113 sorudan 40 hata -> 105/113 (kalan 8'de yanlış sonuç yok: soruyor ya da
  betiğin yanlış alarmı); kod incelemesi 6 kritik + 7 önemli -> düzeltildi. 2. tur eşik 98 kontrolde 34 hata (6 kritik)
  + inceleme 7 kritik + 7 önemli -> düzeltildi, gerileme kontrolüyle. Ajan betikleri (scratchpad, kalıcı değil):
  ajan_test/zor_test.py + ek_test.py (teminat/süre), ajan_esik/esik_zorla.py + oku_bozma.py (eşik).
  Scratchpad silinmiş olabilir; gerekirse ajan yeniden koşturulur. Kalıcı olan: kural_testi_yerel.py'deki testler.

## Mevzuat soru-cevabı (2026-12-01, A aşaması) — tasarım docs/superpowers/specs/2026-12-01-mevzuat-sor-design.md
- 50 belge (21 KİK belgesi + ekleri), 5761 parça, PostgreSQL (Docker `ihale-pg`). Dizinleme ~$0,036.
- Dosyalar: mevzuat_db.py (şema: mevzuat_belge [baslik = sürüm zinciri anahtarı, kik_id, ad = ekran adı, guncel, tur,
  yururluk_bas/son], mevzuat_parca [madde, fikra, bolum, metin, tsvector, embedding]), mevzuat_hazirla.py (seçim/
  parçalama, saf), mevzuat_yukle.py (yükle + dizinle, ücretli, tekrar çalıştırılabilir, metni değişmeyen parçanın
  vektörü korunur), mevzuat.py (arama + cevap + kural yolları), mevzuat_indir.py (KİK'ten indirme), mevzuat_doc_cevir.py.
- Metin değişince: `python mevzuat_indir.py --metin-yenile` -> `python mevzuat_yukle.py --sadece-metin` (maliyeti ölç)
  -> `python mevzuat_yukle.py`. Sonra MUTLAKA `kurallar.etkin_kurallar(db, yenile=True)` ve `esik.degerler(db, bugun,
  yenile=True)` (çalışan uygulama yeniden başlatılmalı; önbellek süreç boyunca kalır).
- Kurallar (bozma): kapsam açık başlık listesiyle (mevzuat_hazirla.ZINCIR/TUM_GUNCEL/KANUNLAR); kayıpsız parçalama
  (kapsama >= %97 testli); arama: iş türü + tarih süzgeci, vektör + Türkçe kelime (RRF), madde no, madde BAŞLIĞI
  eşleşmesi (dolgu kelimeler sayılmaz), atıf, tutar sorusunda Eşik Değerler Tebliği Madde 3; cevap: model JSON
  (cevap/sonuc/dayanaklar/eksik_bilgi), alıntı birebir doğrulanır, bir kez düzelttirme, etiket + tarih kodla
  ("(güncel metin)" / "(güncel metin, yürürlük gg.aa.yyyy)", ek adı okunur), sayılar alıntıda olmalı (yazıyla "beş"
  = 5), iç terim cümlesi silinir, model kullanıcıdan mevzuat metni isteyemez, iş türü belirsiz + türe özgü konu ->
  modelsiz soru (TUR_SORUSU), geçmiş tarih + güncel metin -> her zaman uyarı + modele "o tarihte de böyleydi deme",
  tür/tarih KULLANICININ metninden. Son not (SON_NOT): "Kurul kararlarına bakılmadı. Bu bilgi karar desteğidir…".
- Ertelenen küçükler: aynı maddeden iki alıntıda etiket iki kez; Eşik tebliği etiketinde "yürürlük 22.01.2026" (RG
  tarihi; Tebliğ Madde 5'e göre yürürlük 01.02.2026) — veri alanı yururluk_bas RG tarihini tutuyor.
- B aşaması (2022+ eski tam metin sürümleri) YAPILMADI (~$0,18, Erdem onayı gerekir). Bu yapılmadan geçmiş tarihli
  sorular hep "güncel metin" uyarısıyla cevaplanır, kural motoru geçmiş dönem hesabı yapmaz.

## Kural motoru (2026-12-01) — tasarım docs/superpowers/specs/2026-12-01-kural-motoru-design.md
Neden: Erdem'in denemesinde ("İş deneyim belgem 2010 tarihli, geçerli mi?" -> "mal") alıntılar doğruydu ama model
Geçici Madde 2'yi 5 yıl şartının istisnası sandı. Erdem: "insanlar bu cevaplarla ihaleye girecek, mantık hatası ~0".
Kabul edilen 3 katman: (1) KURAL MOTORU — kritik soruda sonucu KOD hesaplar, model sadece yönlendirir;
(2) kalan sorular alıntılı model cevabı; (3) zorlayıcı test (alt ajanlar; DeepEval/promptfoo ileride düşünülebilir).
Erdem kararı "Yaklaşım B": değerler tabloda, mantık küçük Python fonksiyonlarında, her değer kanıt ifadesiyle metne
bağlı. Erdem şartı: "EN ÖNEMLİSİ sistem her gün güncel kalmalı" -> metin değişince kural OTOMATİK kapanır, eski kural
asla sessizce cevap vermez (ileride güncelleme hattı + Erdem'e bildirim).

### Mimari (dosyalar)
- `kurallar.py`: KURALLAR tablosu (her satır: id, konu, is_turu, deger, birim, zincir [mevzuat_belge.baslik], madde,
  fikra, kanit [madde metninde BİREBİR geçmesi gereken ifade], aciklama). `kural_durumu` kanıtı güncel madde
  parçalarında `rag.alinti_belgede_mi` ile arar (kelime tam olmalı: "zorunlu değil" ≠ "zorunlu değildir").
  `etkin_kurallar(db, yenile)` süreç önbelleği; tutmayan kural "[kural] DEVRE DIŞI" basar ve cevap vermez
  (KURAL_NOTU: "hesap kuralı güncellenen mevzuata göre yeniden kontrol ediliyor"). `uzman_sayfasi()` ->
  docs/kurallar.md (ihale uzmanının onaylayacağı tablo; tablo değişince yeniden üret:
  `python -c "import kurallar; open('docs/kurallar.md','w',encoding='utf-8').write(kurallar.uzman_sayfasi())"`).
  Ayrıca: iş deneyimi tarih ayıklama/hesap, teminat tutar okuma/hesap, sade(), tl(), yukari().
- `sureler.py`: süre hesapları, tatil takvimi, tarih etiketleme.
- `esik.py`: eşik değer / parasal limit tutarlarını tebliğden okur, hesaplar.
- `mevzuat.py`: yönlendirme (`mevzuat_cevapla`) + kural cevap yazıcıları (kural_cevabi [iş deneyimi], teminat_cevabi,
  sure_cevabi, esik_cevabi), `_kural_alintisi` (kanıtın geçtiği satırı BİREBİR alıntılar), `_birlestir`.
- `ajan.py`: mevzuat_sor aracı; kullanıcının HAM mesajlarını (`kullanici_metinleri`, önce şimdiki) geçirir —
  tutar/tarih asla modelin yeniden yazdığı sorudan alınmaz. `belge_gerekli_mi` -> `mevzuat.kural_konusu_mu` True ise
  "bu ihalede" dense bile şartname istemez (tarihli süre, tutarlı teminat/eşik soruları).
- Testler: `kural_testi_yerel.py` (ücretsiz; bölümler: tablo, hesap, cevap, zor, genel, sohbet [iş deneyimi], teminat,
  sure, takvim, esik, ajan [1. tur ajan bulguları], esik_ajan [2. tur]); tek bölüm: `python kural_testi_yerel.py esik`.
  `mevzuat_testi.py` (ücretli; 64 soru; `--son N` sadece son N).

### Yönlendirme (mevzuat_cevapla sırası — bozma)
1. İş türü: şimdiki mesajdan (sade yazımla: "yapim isi"); TUR_IPUCU (temizlik/güvenlik/yemek/catering/personel
   çalıştırma) -> hizmet + "hizmet alımı olarak değerlendirildi" varsayımı; teminat takip zincirinde önceki mesajlardan.
2. İş türü yok + türe özgü konu (TURE_OZGU) -> modelsiz TUR_SORUSU; AMA teminat/süre/eşik soruları bunu atlar
   (iş türünü kendileri sorar ya da gerekmez).
3. kural_cevabi (iş deneyimi zamanı). Cevap verirse biter.
4. Değilse: teminat_cevabi (geçmiş YIL sorusu hariç) + sure_cevabi + esik_cevabi hepsi denenir; cevap verenler
   `_birlestir` ile tek cevapta toplanır (aynı mesajda "şikayet son gün ne ve kesin teminat ne kadar" ikisi de
   cevaplanır; SON_NOT bir kez; başka bir konunun kuralı kapalıysa onun notu da eklenir).
5. Hiçbiri cevap vermezse alıntılı model yolu (+ kural kapalıysa KURAL_NOTU).

### Ortak koruma kuralları (bütün kural yolları — bozma)
- Tutar ve tarih SADECE kullanıcının kendi mesajlarından. Eşleştirmeler `kurallar.sade` (Türkçe harfsiz, harf sayısı
  aynı) metin üzerinde.
- Emin değilsen HESAPLAMA, SOR: olumsuzluk ("altında değiliz", "yabancı değiliz", "büyükşehir dışında/olmayan/yok",
  "genel bütçeli değiliz", "belediye değiliz"), belirsizlik ("mı/mi", "bilmiyoruz", "kalırsak", "olursa"), aynı
  etikete iki farklı tutar, birbirine yakın (0,5–2 kat) etiketsiz ek tutar, hangi tutarın ne olduğu iki okumada da
  çözülemiyorsa, ondalıklı yıl ("3,5 yıl"), yılı belirsiz mezuniyet ("2011'de" -> 14 ya da 15 yıl iki sonuç + soru).
- Güvenli taraf: belirsizse ERKEN son gün (bendi yazılmamış pazarlık -> 5 gün; idare karar süresi tatile düşerse
  uzatılmadan; davet/açıklama son günü tatilse önceki iş günü), "en az" tutarlar kuruşta YUKARI yuvarlanır (yukari()).
- Takip (kısa cevap önceki soruya bağlanır): en çok 12 kelime, en çok 3 tur geriye; soru işareti / soru kelimesi
  (ESIK_SORU: ?, nasıl, nedir, neden, hangi, ne zaman) ya da başka konu (teminat/süre/eşik türü, kapsam dışı kelime)
  varsa YENİ sorudur. Kendi tarihini/tutarını veren mesaj yeni sorudur (iş deneyiminde VAKA kuralı).
- Yanlış öncül açıkça düzeltilir (mal/danışmanlıkta "%9" -> "Dikkat: … %9 kuralı yok").
- Geçmiş YIL sorusu ("2023 yılında / 2023'teki") -> model yolu (o yılın metni yüklü değil; sureler.gecmis_yil_mi).
- Her cevap: sonuç + gerekçe + "Varsayımlar:" + soru (varsa) + kapsam notu + SON_NOT; kaynaklar kanıt satırının
  birebir alıntısı.

### Konu 1: İş deneyim belgesinin ZAMAN şartı (YAPILDI)
- Satırlar isd_*: mal 5 yıl KESİN kabul (Mal Yön. 37/1, ilan-ihale arası 37/2, Geçici 2 süreyi kaldırmaz); hizmet 5 yıl
  kabul (39/1, 39/2); yapım 15 yıl GEÇİCİ kabul (39/2, 39/3); danışmanlık 5 yıl, yapımla ilgili danışmanlık 15 yıl (38/1, 38/2).
- `kurallar.is_deneyimi_zaman`: sonuç üç değerli (geçerli/geçersiz/belirsiz); belge tarihi -> kabul en geç belge
  tarihi; sadece yıl -> en lehte 31.12; ilan tarihi yoksa bugün ve 1 yıl önce denenir, sonuç farklıysa sorulur; sınıra
  7 günden yakınsa (SINIR_PAYI) belirsiz; "bitirdik" = bitiş (kabul sonra olabilir -> sor).
- Tarihsiz "kaç yıl?" sorusu da tablodan (`_sure_bilgisi`); teknolojik ürün kural dışı; iş ortaklığı/alt yüklenici/
  tutar/benzer iş geçse de süre hesaplanır + "bu kısım değerlendirilmedi" notu.

### Konu 2: Teminatlar (YAPILDI)
- Satırlar tem_*: geçici en az %3 (4734/33; danışmanlıkta dokümanda belirtilmişse zorunlu değil); kesin %6 (4734/43);
  mal 54/2 ve danışmanlık 58/2 ihale bedelinin %6'sı (+mal 21/b-c-f istisnası, danışmanlıkta hakediş kesintisi);
  hizmet 55/2 ve yapım 56/2: teklif >= sınır değer -> TEKLİFİN %6'sı, altı -> YAKLAŞIK MALİYETİN %9'u; geçici teminat
  mektubu süresi 4734/35 + yönetmelikler (5): teklif geçerlilik bitişinden en az 30 gün (ihale + gün + 30; ihale günü
  sayılmadı, varsayım yazılır).
- Tutar okuma (`kurallar.tutarlari_bul`): "2.450.000 TL", "1.250.000,50", "2,45 milyon", "2.5 milyon" (noktalı ondalık
  sadece birimle), "2 buçuk milyon", "12 milyon 400 bin", "1 milyar 200 milyon" (azalan birim zinciri tek tutar),
  "2 500 000 TL", "milyona" eki, ₺; yüzde/yıl/gün/tarih tutar DEĞİL; birimsiz 5+ haneli sayı sadece önünde
  teklif/bedel/maliyet/ym/tutar varsa (İKN, vergi no, telefon tutar sayılmaz).
- Etiketleme (`_etiket_ata`): teklif (teklif/ihale bedeli/sözleşme bedeli), ym (yaklaşık maliyet, ym, yk, muhammen
  bedel, keşif bedeli, tahmini bedel), sinir (sınır değer); ardından karşılaştırma gelen kelime etiket değil
  ("yaklaşık maliyetin altında"). İki okuma: etiket ÖNCE / etiket SONRA ("5 milyon ym, 3,8 milyon teklif") + çelişmeyen
  birleşim; puan (eşleşmeyen tutar + kullanılmayan etiket, virgüllü zayıf eşleşme); eşitse ve farklıysa SORULUR.
- sinir_alti: olumsuzluk/belirsizlik okunur; yazılan sınır değer rakamıyla "altındayız" sözü çelişirse sorulur.
- Kapsam dışı (model yolu): kabul edilen değerler, iade, gelir kaydı, ek kesin teminat (4735/12, henüz kural değil),
  fiyat farkı, iş ortaklığı, geçici/kesin KABUL, "ne kadar kalır". Şikayet konulu ve tutarsız mesaj teminat değildir.
  "Kesin teminatı kaç gün içinde" -> süre (davet). Geçici ve kesin aynı mesajda -> ikisi de.

### Konu 3: Süreler (YAPILDI)
- Satırlar sure_*: şikayet 10 gün / 21-b,c 5 gün (Kanun 55); ilan/doküman/zeyilname şikayeti ayrıca ihaleden 3 iş günü
  önce (55; Tebliğ 4(7): Pzt ihale -> önceki Salı = geriye 4. iş günü; karara şikayette UYGULANMAZ); idare kararı 10 gün;
  itirazen 10 gün (karar alınmadıysa idarenin 10 günlük süresinin bitiminden); şikayet/itirazen şikayet ÜZERİNE alınan
  iptale karşı 5 gün doğrudan Kurum (56) — kendiliğinden iptalde önce idareye şikayet (10 gün), belirsizse ikisi + soru;
  ihale sonucuna "itirazen" denirse "önce idareye şikayet" notu + şikayet süresi; bekleme (41); sözleşmeye davet 10 gün
  (+12 yabancı, "yabancı değiliz" hariç; 42); açıklama talebi son teklif gününden 20 gün önce (29; aşırı düşük teklif
  açıklaması DEĞİL); Başvurular Tebliği 4(2) "izleyen günden başlar", 4(5) son gün tatilse ilk iş günü.
- Tarih okuma (`sureler.tarihleri_bul(metin, bugun)`): gg.aa.yyyy, gg/aa/yyyy, "4 Aralık 2026", yılsız "15 ocak"
  (bugüne en yakın yıl), "4.12.26", "dün"/"bugün" (mesajda açık tarih varsa çevrilmez), 2000..bugün+10 dışı atılır.
  Etiket: tarihten ÖNCEKİ en yakın anahtar kelime tercih edilir (kelime sonu + "tarihi" dahil ölçülür), yoksa sonraki;
  arada başka tarih varsa o kelime o tarihin değildir. Etiketler: bildirim (bildir/tebliğ/geldi/ulaştı), karar,
  farkına varma, doküman (indir/doküman/şartname), ilan, ihale (ihale tarihi/günü, "ihale 10.12", son teklif),
  şikayet (şikayet ettik/etmiştik/yaptık, başvurduk); etiketsizse "tarih".
- Tür tespiti (`sure_turu`): NIYET (son gün, kaç gün, süre, ne zaman…) ya da ZAYIF_NIYET (edebilir mi, hala…) + tarih;
  KAPSAM_DISI (dava, posta, dilekçe, iş deneyim, iade, fiyat farkı…); "idare/Kurum kaç günde karar verir" model yolu;
  21/b-c yazımları: 21/b, 21-b, 21.b, 21 b, "21'inci maddenin (b)".
- Notlar: süre dolmuşsa "geçmiş görünüyor"; son gün bugünse "Son gün bugün"; uzamada hangi tatil olduğu yazılır;
  posta tebligatı hesaplanmaz (Kanun 65 metni DB'de "…" ile eksik); ilan süreleri (Kanun 13) idare tarafı, kural değil.
- TATİL TAKVİMİ: `holidays` paketi (requirements.txt) her yıl; arife ve 28 Ekim yarım gün = iş günü; idari izin iş
  günü (Tebliğ 4/6). Dini bayramlar `sureler.DIYANET_BAYRAM` ile doğrulanır: 2026-2033 Diyanet "Dini Günler"
  sayfalarından okundu (vakithesaplama.diyanet.gov.tr dinigunler.php?yil=2026 ve icerik.php?icerik=154,185-190;
  paketle birebir aynı; 2033'te iki Ramazan Bayramı). Tabloda olmayan yıl (2034+, paket de "tahmini" diyor) ya da
  paket farklıysa cevaba "doğrulanmadı" uyarısı. YILLIK İŞ: Diyanet yeni yılı yayımlayınca tabloya ekle.

### Konu 4: Eşik değerler ve parasal limitler (YAPILDI) — `esik.py`
- Tutarlar KODA YAZILMAZ: yüklü "Eşik Değerler ve Parasal Limitler Tebliği" (2026/1, dönem 01.02.2026–31.01.2027)
  Madde 3'teki "belirtilen ESKİ,-TL (yazı) YENİ,-TL (yazı)" 23 çifti sırayla okunur (ANAHTARLAR), Ek tablo ile hem
  küme hem BÖLÜM BÖLÜM ("MADDE 21 (f) |" başlıkları, EK_BOLUM) karşılaştırılır; yeni > eski, sıra (SIRALI), dönem
  (Ek "… DÖNEMİNDE" + Madde 3 "tarihinden itibaren geçerli") kontrol edilir. Biri tutmazsa okuma reddedilir.
  Bugün dönem dışındaysa ("_hata": yeni dönem tebliği yüklenmedi) rakam verilmez. Yeni yıl tebliği yüklenince kod
  değişmeden güncellenir (aynı biçimde %20 artmış sahte tebliğle doğrulandı).
- Kanun anlamı satırları esik_* (kanıtla): 8 (eşik değerler), 13 (eşit veya aşan = eşik üstü), Tebliğ 4 (5018 öncesi
  bütçe statüsü), 21/f, 22/d, 53/j-1, 53/j-2, 62/h (+ deneyimi olana uygulanmaz).
- Hesaplar: itirazen şikayet başvuru bedeli (53/j-2; ym <=10.785.492: 64.652; <=43.142.132: 129.385; <323.566.103:
  194.085; üstü 258.810; tam 323.566.103 iki dilime de giriyor -> "KİK'ten teyit"); KİK payı (sözleşme > 6.813.294 ->
  onbinde beş, yukarı yuvarlama); 22/d doğrudan temin (büyükşehir içi 1.021.827, diğer 340.391; "aşmayan" dahil;
  büyükşehir belirsizse iki satır + soru; sadece tutar sınırı, kapsam ayrıca); 21/f (3.406.508'e kadar, mal ve hizmet;
  yapımı saymıyor); eşik (8/a genel/katma bütçe mal-hizmet 18.734.124, 8/b diğer idareler 31.223.628, 8/c yapım
  686.924.429; idare: bakanlık/genel-katma bütçe -> 8/a, belediye/KİT/il özel idaresi -> 8/b, döner sermaye/
  üniversite/hastane/SGK -> SOR; iş türü yoksa yapım satırı da + soru); 62/h mühendis/mimar (mezuniyetten sonraki her
  TAM yıl 3.781.281, en çok 15 yıl; mezuniyet yılına bağlı sayı aranır; deneyim/belgesi varsa uygulanmaz; yapım
  dışı iş türünde uyarı).
- Dönem: soruda bu dönem dışında tam tarih ya da sonraki yıl ("2027 yılında") varsa rakam verilmez (önceki dönem
  tutarları yüklü değil / yeni dönem 1 Şubat'ta değişecek). Geçmiş yıl sorusu model yolu (mühendis "mezun" hariç).
- Kapsam dışı (model yolu): yerli istekli, KDV, parçalama/bölme/fatura, damga, iade, temsil ağırlama, diğer 22 bentleri
  (22/f protez vb.), süre soruları ("kaç gün", "ne kadar sürer", ilan süresi), katılım/yabancı, teminat, "idareye
  şikayet bedeli" (53/j-2 sadece itirazen). "itiraz başvurusu için KİK'e ne kadar" -> bedel (KİK payı değil).

### Konu 5: Sınır değer / aşırı düşük teklif (YAPILDI 2026-12-01) — `sinir.py`, spec 2026-12-01-sinir-deger-design.md
- Formül KAYNAĞI: Kamu İhale Genel Tebliği 45.1.1 (yapım: %40–%120 aralığı, Tort1, σ (n−1), Tort2, C, K üç dal,
  SD = K×Tort2/(C×N), %40 taban, tek teklif; yuvarlama 45.2 örneğinden: Tort/σ 2, C/K 3 ondalık) ve 79.1 (hizmet:
  personele dayalı -> kâr hariç YM; değilse ((YM+ΣT)/(n+1))×R, sayılan YM×0,60..YM). Mal: formül yok (Mal Yön. 58);
  danışmanlık: yüklü metinde yok. Tebliğ 45.2 örneği testte birebir (52.281,00).
- Formüller DB metninde Word denklemi/resim olduğu için `mevzuat_indir._metin(formul=True)` SADECE `FORMUL_BASLIK`
  (Genel Tebliğ) için denklemleri düz metne, resmi "[formül görseli sha256:…]" parmak izine çevirir. Kural satırlarında
  `ham` alanı: formül HAM metinde birebir (operatörler dahil; rag._duz operatörleri siler). Formül değişirse kural kapanır.
- R katsayısı: KİK kararı her yıl (2026: 21.01.2026, 2026/DK.D-25). YILLIK İŞ: Erdem kararı EKAP'tan indirir
  (EKAP otomatik TARANMAZ) -> `belgeler/mevzuat/r_katsayisi/<yıl>/karar.doc` + Word ile karar.docx + `bilgi.json`
  ({"ad","karar_tarihi","gecerli_bas":"YYYY-02-01","kaynak_url"}) -> `python mevzuat_yukle.py` (eski yıl guncel=FALSE
  olur) -> `sinir.r_degerleri(db, bugun, yenile=True)` (uygulama yeniden başlatılmalı). Okuma 7 satır + tarih doğrular;
  dönem dışında rakam yok.
- Girdi okuma (`sinir.girdiler`) ilkesi: hiçbir sezgisel kural bir tutarı SESSİZCE atamaz/birleştiremez; belirsizse `_soru`
  ve `_soru` doluysa cevap HİÇBİR rakamı kullanmaz. Güvenlik ağı: okunmadan kalan rakam grubu -> soru. Elenen/şüpheli/
  eklenen teklif "Varsayımlar"da açıkça yazılır. konum: alti/ustu/esit (altında sayılmaz)/sinirda (1 kuruş ya da iki
  hesap farklı tarafta -> "komisyon hesabına bakın").
- Testler: `kural_testi_yerel.py sinir` ve `sinir_ajan`. Alt ajan sonuçları: zorlayıcı 92 soru 61 -> 84 geçti (kalan 8'de
  yanlış rakam yok), kod incelemesi 3+2 kritik düzeltildi. Ajan betikleri scratchpad'de (ajan_sinir/zorla.py, ajan_inceleme/).
- Ertelenen: "N 1,00 mı 1,20 mi" yazımı okunmaz (soru); yazıyla YM; SD+teminat aynı mesajda teminat hesaplanan SD'yi
  kullanmaz; "açıklama istenmeksizin reddedilecek alımlar listesi" DB'de yok (sadece fıkra); geçmiş yıl R'leri yok;
  `belgeleri_yaz` genel KİK belgelerinin eski sürümünü kapatmıyor (bugün sorun yok; günlük güncelleme hattında ele al).
- Maliyet notu: sahte model `_json_iste` embedding'i KESMEZ; model yoluna düşen yerel denemede `_model_cevabi` ve
  `_vektor` da sahtelenmeli (sinir bölümleri böyle).

### Bilinen eksikler (ertelendi; hiçbiri yanlış sayı vermiyor, sadece soru soruyor ya da model yoluna gidiyor)
- Yazıyla tutar/yıl ("iki buçuk milyon", "on yıl"), "geçen cuma", teminat mektubunda ay adlı ihale tarihi
  (kurallar._ayikla ay adını okumaz) -> tekrar soruyor.
- "ym 10,785,492" (İngilizce virgül) okunmaz; "2 milyon 450" -> 2.000.450 (şüpheli).
- İstanbul gibi il adından büyükşehir çıkarımı yok; üniversite statüsü tartışmalı (sorar).
- Yanlış öncül düzeltmesi sadece mal/danışmanlık %9 için; limitlerde ("binde 5 değil mi") yok.
- Ek kesin teminat (4735/12) kural değil. Sınır değer hesabı (konu 5) YAPILMADI.
- Tebliğ yazıyla tutar ile rakam karşılaştırılmıyor (Ek tablo bölüm kontrolü var).
- `esik`/`kurallar` önbelleği yeni tebliğ yüklenince ancak uygulama yeniden başlayınca yenilenir.

## Veri kaynakları araştırması (2026-12-02) — yasal durum
- Mevcut veride KULLANILMAYAN: istisna sonuçları 132.903 (çoğu 4734/3-g), çerçeve münferit 3.949, kapsam dışı 1.256
  (araçlar sadece "İHALE SONUÇLARININ İLANLARI"); sonuçların sadece %68'i ille eşleşiyor. İkisi de $0 kod işi.
- KİK Kurul kararları: SADECE EKAP v2 (ekapv2.kik.gov.tr/sorgulamalar/kurul-kararlari; tek sayfa uygulama, veri servisi
  dinamik). Resmî Gazete'de uyuşmazlık kararı YOK. Otomatik çekme = EKAP tarama (Erdem kararı: YOK) -> KİK'ten yazılı
  izin / veri paylaşımı ya da lisanslı veri tabanı (Lexpera ~78 bin karar, ücretli).
- KİK karar servisi (2026-12-02, Erdem onayıyla keşif): POST https://ekapv2.kik.gov.tr/b_ihalearaclari/api/KurulKararlari/
  GetKurulKararlari | GetKurulKararlariDk | GetKurulKararlariMk (JSON). KORUMA: her istek Cloudflare Turnstile insan
  doğrulaması (b_han/api/human-verification) + uygulamaya gömülü anahtarla AES şifreleme; jetonsuz ilk istek 429
  API_QUOTA_EXCEEDED "KURUM_IP_KOTASI ... SIGN_IN" (anonim kota 0). Turnstile çözme / hesapla toplu çekim / IP değiştirme
  YAPILMADI ve YAPILMAZ (kasıtlı koruma aşımı). Yol: KİK'e resmî başvuru (API/protokol); izin gelirse teknik iş kısa.
- ÇŞB birim fiyatları (yfk.csb.gov.tr; yıllık 2024/2025, aylık Eylül 2025'ten): Erişim Beyanı "kaynak gösterilse dahi
  ticari amaçla ... bilgisayar programlarında ... veri tabanlarında kullanılması yasaktır" -> YAZILI İZİN olmadan YOK.
- TCMB EVDS (endeksler, API anahtarı ücretsiz): EVDS şartları kaynak göstererek kullanım der, TCMB genel şartları ticari
  için yazılı izin der -> evds@tcmb.gov.tr'den yazılı teyit sonra.
- Asgari ücret / SGK oranları: Resmî Gazete metni, doğrulamalı okunabilir (esik.py gibi). Yasal sorun yok.
- Yasaklama kararları Resmî Gazete ilanlar bölümünde (doğrulanmadı, ileride bakılacak).

## Erdem'in verdiği kaynaklar (kural ve 2. yön için)
- Uzmanlık tezi (Ülkü Boyraz, İLBANK 2018, "Mal ve Hizmet Alımlarında Şartnamelerin Önemi"): Kurul iptal nedenleri
  hep belge ÇELİŞKİSİ: idari-teknik şartname, idari şartname-ilan (teklif geçerlilik 60/45 gün, iş deneyimi, birim
  fiyat/götürü bedel), idari şartname-standart form (teklif mektubu türü, geçici teminat mektubu muhatabı, teklif
  cetvelinde ücret grupları), götürü bedelde iş artışı hükmü (KİSK'e aykırı), teknik şartname-İş Kanunu (işe alma/
  çıkarma idarede), firmayı işaret eden şart (imalathane 50 km), belirsiz iş süresi, eksik asgari işçilik verisi,
  alt yüklenici yasağı-KİGT çelişkisi, EKAP ile satılan doküman farkı. İsteklinin kendi hataları: geçici teminat
  mektubu muhatabı (2008 düzeltici işlem, 2018 iptal), teklif zarfında ihale saati yok (zorunlu değil). Tezdeki
  rakamlar 2018: kullanmadan önce güncel mevzuattan doğrula.
- Mahmut Honca (Uzman İhale): sık uyuşmazlıklar (eksik/yanlış teklif, yeterlik, yanlış değerlendirme, şeffaflık, sonuç
  bildirimi, rakip itirazı, sözleşme yorumu, teslim süresi, şartnameye aykırılık; personel: yanlış usul, EKAP hataları,
  yaklaşık maliyet, gerekçesiz karar, doğrudan teminde limit/parçalama).
- ihaledergisi.com: bot erişimi 403 (aşılmaya çalışılmadı); Erdem metin olarak paylaşabilir.
- Prof. Dr. Ayşe Erbay sunumu: teknik şartname kontrol listesi (marka/model yok, en az üç marka girebilmeli, "tercih
  nedeni" yok, maddeler çelişmemeli, idari husus teknik şartnamede olmamalı, muğlak özellik yok) -> 2. yön. İçindeki
  22/d tutarları ÇOK ESKİ: yıllık tutarlar asla sunum/makaleden alınmaz, tebliğden.
- Bilgi Edinme Yönetmeliği (4982): Madde 42 "erişilen bilgi ticari amaçla kullanılamaz" -> EKAP verisini bilgi
  edinme yoluyla alıp üründe kullanmak YAPILAMAZ (avukata sorulacaklar listesinde).
- Kararlar: önce 1. yön (isteklinin kendi hataları = kural motoru), 2. yön ("ŞARTNAME DENETİMİ": yüklenen şartnamede
  Kurul'un iptal/düzeltici işlem sebebi saydığı çelişki ve aykırılıklar + şikayet süresi) sonra; henüz karar yok.

## Sıradaki işler (öncelik sırasıyla; Erdem'e sorarak seç)
1. (YAPILDI 2026-12-04) Bülten okuyucu düzeltmesi (K3/K4 emekli).
2. Uygulama + veriyi Veridyen sunucusuna taşı (Docker compose; bülten 885 MB + mevzuat DB; günlük pg_dump yedeği
   sunucu dışına).
3. Günlük güncelleme hattı (specs/2026-12-03-gunluk-hat-design.md; önce inceleme soruları Erdem'e).
4. Kurul kararları (izin/elle) ve yasaklı firma (Resmî Gazete).
5. Mevzuat B aşaması (2022+ eski sürümler, ~$0,18). 6. Web -> mobil (API hazır: Django + Ninja).
7. 2. yön: şartname denetimi. 8. firma.ad_tablosu'nu PostgreSQL trigram'a taşı (613 MB / 8 sn).
9. Satıştan önce: bir ihale uzmanı docs/kurallar.md ve örnek seti onaylasın; bilişim/KVKK avukatı (1 saat).
(Yapılanlar: push, sınır değer, API omurgası, PostgreSQL taşıması, ihalesiz alımlar, sunucu kiralama + güvenlik,
2026-12-05 mevzuat ekleri: EKAP notları, teknoloji listesi, gerekçeler, Doğrudan Temin Tebliği, harfli maddeler.)
Küçük açıklar (mevzuat, yanlış rakam yok): mücavir alan kuralı (DT tebliği 14/5); 60+ karakterlik başlıklar başlık
eşleşmesine girmiyor; DT takip mesajı tebliği getirmiyor; model yolunda sorudaki tarih gereksiz "geçmiş tarih" uyarısı
çıkarabiliyor; MADDE_NO "58/A" yazımını aramıyor.

## Veritabanı ve altyapı
- KARAR (Erdem, 2026-11-30): "C seçeneği", her adım kendi testiyle: (1) PostgreSQL + pgvector Docker — YAPILDI;
  (2) mevzuat pgvector'de — YAPILDI; (3) API + FastAPI; (4) ihaleler.db -> PostgreSQL (iki DB yan yana, bütün araçlar
  aynı sorularla karşılaştırılır, rakamlar birebir aynı olunca SQLite bırakılır); (5) şartname vektörleri pgvector'e.
  Erdem: "uygulama sona gelmeye başlayınca komple PostgreSQL'e geçeriz." MySQL/Oracle değil (vektör/pg_trgm zayıf; ücret).
- Docker konteyneri `ihale-pg` (pgvector/pgvector:pg18, PostgreSQL 18.7), SADECE 127.0.0.1:5433 (5432'de başka proje:
  washtrue-db), veri `ihale_pgdata` biriminde, --restart unless-stopped. .env: PG_URL (şifre PG_SIFRE). Eklentiler:
  vector, pg_trgm, Türkçe metin araması. Docker Desktop açık olmalı. Python: psycopg[binary], pgvector.
  load_dotenv stdin'de çalışmaz: load_dotenv(".env").
- Mevzuat indirme: mevzuat_indir.py -> belgeler/mevzuat/ (git dışı); katalog 987 belge (sürümleriyle); KİK sunucusu
  eski şifreleme: sadece KİK adreslerinde SECLEVEL=1, sertifika doğrulaması açık. .rar metne çevrilmedi.
  mevzuat_doc_cevir.py (Word, makrolar kapalı) .doc'ları çevirdi; Word "Dosya Engelleme" ayarı DEĞİŞTİRİLMEDİ.
- Mevzuat kapsamı (Erdem kararı): A = her belgenin GÜNCEL sürümü (yapıldı); B = 2022+ eski tam metin sürümleri
  (yapılmadı). 2022 öncesi ve "değişiklik yapılmasına dair" belgeler dizinlenmez. Türkçe 2,56 karakter/token.

## Ürün / API / yasal notlar
- Çatı: Django 5.2 + Ninja (KARAR VERİLDİ ve yapıldı, PR #1).
- Yönetim paneli: FastAPI'de SQLAdmin + özel ekranlar (bülten durumu, OpenAI maliyeti, kullanım, KVKK talepleri,
  devre dışı kurallar).
- Sunucu: Veridyen gnCloud S-5 (2026-12-03; ayrıntı "Durum"). Radore'den vazgeçildi (Erdem: internette çok şikayet);
  isimtescil'de VDS paket yükseltmesi yok. isimtescil cPanel hosting (erzadesign) e-posta/tanıtım için kalabilir.
  API satışı yok; kendi web sitesi + mobil uygulama.
- Bülten: sunucuda her gün otomatik indir -> oku -> testlerden geçir -> ekle (hata varsa ekleme, haber ver). EKAP
  sitesini otomatik tarama / Cloudflare aşma YOK; resmi bülten indirme yolu.
- Hesap/giriş ve ödeme: sonra.
- Yasal (avukat değiliz): şahıs firmaları profili = KVKK (aydınlatma, silme talebi, VERBİS?); yüklenen şartname
  OpenAI'ye gidiyor = yurt dışı aktarım (kullanıcıya açıkça söyle, sözleşmeye yaz); Bilgi Edinme m.42.
- EKAP incelemesi (2026-11-29; EKAP v2 Cloudflare "gerçek kişi" kontrolü, aşılmadı):
  1. YAPILDI: sonuç/açık ilan tablolarında İKN -> EKAP bağlantısı (`ajan.ekap_baglantisi`:
     `https://ekapv2.kik.gov.tr/ekap/search/{yıl}_{numara}#{İKN}`; ekli İKN'de "-4" atılır). Kalan: firma tablosundaki
     "Örnek İKN" ve cevap metnindeki İKN'ler bağlantısız.
  2. YAPILDI: firma / rakip profili (docs/superpowers/specs/2026-11-30-firma-profili-design.md). Veride sadece kazanan
     var. firma_siralamasi'nın kendi ad birleştirmesi hâlâ eski (ayrı iş).
  3. Kayıtlı arama + e-posta bildirimi (rakiplerin para kazandığı özellik; önce günlük bülten güncellemesi).
  4. Teklif yardımcısı: benzer ihalelerin oran dağılımı + aşırı düşük sınır değeri (formül tebliğden BİREBİR).
  5-7. EKAP verisi gerektirenler (önce yasal yol): şartname filtreleri, İKN ile şartnamenin otomatik gelmesi,
     doğrudan temin / yasaklı firma.
- YOL HARİTASI (Erdem onayı, 2026-11-30): Streamlit test/pilot içindir; ürün web + mobil. Sıra: API katmanı ->
  kullanıcı hesapları + kayıtlı sohbetler API üzerinde (Streamlit içinde YAPMA) -> web -> mobil.
- Diğer: OpenAI Usage sayfasından gerçek maliyeti tahminlerle karşılaştır; pilot 3-5 kullanıcı (soruları teste ekle);
  denetim.py'yi 30 aya genişletme; firma adı normalizasyonu; konu araması eş anlamlıları bulmaz.

## Araçlar (Claude Code)
- Superpowers 7.0.2 eklentisi kurulu (claude-plugins-official, kullanıcı kapsamı): brainstorming, writing-plans,
  executing-plans, systematic-debugging, test-driven-development, verification-before-completion, code review,
  git worktrees vb. Yeni özelliğe brainstorming → writing-plans ile başla. Küçük işlerde ("şu metni düzelt") plan yapma.
  Kapatmak: `claude plugin disable superpowers@claude-plugins-official`.
- Hafıza notları: `~/.claude/projects/.../memory/` (Erdem'in profili, maliyet hassasiyeti, alt ajanla test zorunluluğu).
- Başsız tarayıcı (gstack browse) var; EKAP Cloudflare yüzünden açılmıyor. Gerekirse görünür modda açıp
  güvenlik kontrolünü Erdem geçer.
