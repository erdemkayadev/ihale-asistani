# Bülten okuyucu: tanınmayan bölüm başlıkları — teşhis ve düzeltme planı

Tarih: 2026-12-04. Durum: UYGULANDI (2026-12-04; sonuç CLAUDE.md "Durum"). Eski durum: TEŞHİS BİTTİ, UYGULANMADI (Erdem: "profesyonel şekilde düzelt, hata istemiyorum";
kota yenilenince uygulanacak). Günlük hattın ÖN KOŞULU: düzeltilmeden hat her gün aynı hatayı üretir.

## Bulgu (doğrulandı)

`bulten.py` bölüm başlığını `BOLUM` kalıbıyla tanıyor: başlık `İHALE|ÇERÇEVE|İSTİSNA|KAPSAM DIŞI` ile başlamalı ve
sadece büyük harf içermeli. Tanınmayan bölümdeki ilanlar bir ÖNCEKİ bölümün adını (`ilan_turu`) alıyor.

4.332 PDF tarandı (`scratchpad/baslik_tara.py`; gerçek başlık = "N. METİN" satırından hemen sonra "N.1. ... BÜLTENİ").
26 farklı gerçek başlıktan 5'i tanınmıyor:

| Başlık | Dosya |
|---|---|
| 13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI | 213 sonuç |
| 13(b)/1 KAPSAMINDAKİ İHALE İLANLARI | 196 ilan |
| 13(b)/1 KAPSAMINDAKİ İHALE DÜZELTME İLANLARI | 196 ilan |
| 13(b)/1 KAPSAMINDAKİ İHALE İPTAL İLANLARI | 196 ilan |
| İHLE İLANLARI (KİK'in PDF'inde yazım hatası) | 1 (BULTEN_15042025_MAL.pdf) |

Etkiler:
1. **Yanlış etiket.** İlan tablosunda "ÇERÇEVE ANLAŞMA İHALE İPTAL İLANLARI" 2.843 kayıt (2024-06-03..2026-05-21);
   gerçek çerçeve iptali bir bültende birkaç tane olur, çoğu 13(b)/1 kayıtları. 13(b)/1 İHALE İLANLARI gerçek açık
   ihaleler; `acik_ihaleler` sadece "İHALE İLANLARI"na baktığı için kullanıcı bunları HİÇ görmüyor.
2. **Kayıp.** Sıra no her bölümde 1'den başlıyor; yanlış etiketli kayıt aynı etiketli gerçek kayıtla aynı birincil
   anahtarı `(bulten_tarihi, tur, ilan_turu, sira)` alınca üstüne yazılıyor. 61 ilan dosyasında 83 kayıt silinmiş
   (`islenen_dosyalar.kayit` > tablodaki satır). Sonuç dosyalarında kayıp ölçülmedi/bulunmadı.
3. **Sonuçlarda şüpheli tür.** "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME" 3.949 kayıt SADECE 2024-06-03..2024-08-29.
   PDF'teki tam başlık "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME SONUÇLARININ İLANI" (iki satıra bölünmüş olabilir).
   13(b)/1 sonuç kayıtlarının bir kısmı bu etiketi ya da "İHALE SONUÇLARININ İLANLARI"nı almış olabilir — UYGULAMADA
   DOSYA DOSYA ÖLÇ. Not: ihalesiz alımlar işi (2026-12-02) bu türü `araclar.REKABETLI`'ye koydu; etiket düzelince
   gözden geçir.
4. **Yanlış tablo.** sonuclar'da 2025-06-03 tarihli ilan türü kayıtlar (İHALE İLANLARI 113, İPTAL 17, İSTİSNA 5,
   DÜZELTME 1, KAPSAM DIŞI 1): o gün bir ilan bülteni sonuç tablosuna yazılmış ya da sonuç bayrağı yanlış. AYRI İNCELE
   (`bulten.BASLIK` / `bilgi["sonuc"]`).

## Düzeltme adımları

1. **Önce başarısız testler** (`testler/test_bulten_bolum.py`, model yok):
   - BULTEN_01082024_HIZMET.pdf: okunan kayıtlarda `(ilan_turu, sira)` tekrarı yok; 2024/1001549 ilan_turu =
     "13(b)/1 KAPSAMINDAKİ İHALE İLANLARI"; 2024/870163 = "13(b)/1 KAPSAMINDAKİ İHALE İPTAL İLANLARI".
   - BULTEN_15042025_MAL.pdf: "İHLE" bölümündeki kayıtlar "İHALE İLANLARI" olur (KİK yazım hatası, açık eşleme).
   - Bir 13(b)/1 sonuç dosyası: kayıtlar "13(b)/1 KAPSAMINDAKİ İHALE SONUÇLARININ İLANLARI".
   - Bütün testlerde: bölüm başlığı birden çok satıra bölünmüşse tam başlık alınır (münferit sözleşme).
   PDF'ler git dışında: test PDF yoksa `skip` (CI'da değil, yerelde koşar) + küçük metin kalıbı testi (saf, her yerde).
2. **Okuyucu.** Başlık tanımayı "N. METİN" + hemen ardından "N.1. ... BÜLTENİ" işaretine dayandır (taramada 0 yanlış);
   `ilan_turu` = KİK'in tam başlık metni (13(b)/1 dahil); bilinen yazım hataları için küçük açık eşleme tablosu
   (`İHLE İLANLARI` -> `İHALE İLANLARI`). Tanınmayan yeni başlık çıkarsa SESSİZCE önceki bölüme atama YOK:
   kayıt `ilan_turu = "BİLİNMEYEN: <metin>"` alır ve kontrol kapısı dosyayı reddeder.
3. **Araçlar** (Erdem'e bildir, mantıklı varsayılan): `acik_ihaleler` asıl ilan = İHALE İLANLARI + 13(b)/1 İHALE
   İLANLARI; düzeltme/iptal uyarısı 13(b)/1 DÜZELTME/İPTAL'i de okur. `araclar.ALIM_TURLERI`'ne "13(b)/1 KAPSAMINDAKİ
   İHALE SONUÇLARININ İLANLARI" REKABETLI olarak eklenir (etiket "İhale (13/b-1)"); münferit türünün tam adı.
4. **Kontrol (hat kapısı da kullanacak):** dosyada `(ilan_turu, sira)` tekrarı -> red; okunan kayıt = yazılan satır
   (yazımdan sonra `SELECT COUNT(*)`), değilse işlem geri alınır.
5. **Yeniden okuma.** Yedek: `pg_dump -n bulten` (ve dosya adı tarihli). Etkilenen dosyalar: 13(b)/1 içeren 196 ilan +
   213 sonuç + 15042025_MAL + 2025-06-03 dosyaları. Her dosya TEK işlemde: o `(bulten_tarihi, tur)` için tablo satırları
   + `islenen_dosyalar` kaydı silinir, yeni okuyucuyla yazılır, sayı doğrulanır. Öncesi/sonrası rapor: ilan_turu
   dağılımı, toplam satır, kaybolan 83'ün geri geldiği.
6. **Testler:** çekirdek pytest, firma_testi, veri_testi (Luna ~$0,02), zorlayıcı + kod inceleme alt ajanları.
   K3/K4 iki kaynak testleri (SQLite donmuş arşiv) yeniden okunan tarihlerde FARK verecek: gölge kapandığı için bu
   beklenen; testler ya bu tarihleri dışlar ya emekliye ayrılır (uygulamada karar ver, CLAUDE.md'ye yaz).
7. `firma.ad_tablosu` ve araçların önbelleği: yeniden okuma sonrası uygulama yeniden başlatılır.

## Açık sorular (uygulamada ölç)
- 13(b)/1 sonuç kayıtları hangi etiketi almış (münferit mi, İHALE SONUÇLARI mı)? Dosya bazında eski/yeni karşılaştır.
- 2025-06-03 sonuç tablosundaki ilan kayıtlarının kaynağı.
