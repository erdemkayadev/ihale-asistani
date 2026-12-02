# İhalesiz alımlar (istisna / kapsam dışı / çerçeve münferit) — tasarım (Erdem onayı 2026-12-02)

## Neden
Veritabanında duran ama araçların hiç okumadığı sonuç kayıtları: istisna 132.903 satır (48.563 İKN; %94'ü 4734/3-g,
%70'i Devlet Malzeme Ofisi ilaç/tıbbi sarf alımları), çerçeve anlaşma münferit sözleşme 3.949, kapsam dışı 1.256.
Bugün "Polifarma" (1.292 istisna sözleşmesi) için bot "ihale yok" diyor: ilaç/medikal firmalarına yanlış izlenim.
Erdem: hedef kitle ihaleyle ilgilenen HERKES; bu veri eklenmeli.

## Kararlar (Erdem onaylı)
1. Firma profili, sonuç listesi, firma sıralaması dört türü de kapsar; her satırda alım türü yazar
   ("İhale" / "Çerçeve anlaşma" / "İstisna" / "Kapsam dışı").
2. Oran / indirim / teklif sayısı / tek teklif istatistiği SADECE ihale + çerçeve kayıtlarından. İhalesiz kayıtlar
   (istisna + kapsam dışı) ayrı satırda sayı ve toplam bedel olarak verilir. Neden: 81.644 istisna satırında yaklaşık
   maliyet sözleşme bedelinin 20 katından büyük (DMO: tek İKN, işin toplam maliyeti; firmaya kalem kalem iş) ->
   karıştırılırsa "%99 indirim" gibi yanlış rakam.
3. Yeni filtre `alim`: "hepsi" (varsayılan) / "ihale" (ihale + çerçeve) / "ihalesiz" (istisna + kapsam dışı).
4. İl: istisna kayıtlarının çoğunda il bulunmuyor (DMO ili konu metninde). İl sayıları zaten alt sınır; aynı not.
5. Açık ilanlar değişmez.

## Kurallar (koddan)
- İhalesiz satırda oran hesaplanmaz (`_oran` -> None, "ihalesiz"), yaklaşık maliyet gösterilmez (`_kendi_yaklasik`
  -> None; `YAKLASIK_SQL` NULL): tüm işin maliyeti tek sözleşmeninki gibi gösterilmez (kısımlı kuralıyla aynı ilke).
- Sayılar: "ihale" sayıları rekabetli kayıtlardan; ihalesiz alım sayısı farklı İKN, sözleşme sayısı satır, bedel TL (fsum).
- Model `alim` filtresini uydurursa (soruda istisna/ihalesiz/DMO/kapsam dışı ya da "ihale yoluyla/istisna hariç" yoksa)
  kod siler (`ajan.alim_temizle`), varsayılan "hepsi".
- Gölge dönemi sürüyor: yeni SQL de iki kaynakta aynı sonucu vermeli (K1 tarayıcı, K3/K4 iki kaynak testleri).

## Yaklaşımlar
A (seçilen): mevcut araçlara tür etiketi + `alim` filtresi; istatistik rekabetli kayıtlardan.
B: ayrı "istisna_listesi" aracı — model yanlış aracı seçerse firma profili yine eksik kalır; reddedildi.
C: hepsini karıştırmak — yanlış oran üretir; reddedildi.

## Kapsam dışı (bu iş değil)
il bilgisini DMO konu metninden çıkarmak; günlük güncelleme hattı.
