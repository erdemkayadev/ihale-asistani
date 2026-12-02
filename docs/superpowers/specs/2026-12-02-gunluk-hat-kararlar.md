# Günlük güncelleme hattı — verilen kararlar (tasarım henüz yazılmadı)

Tarih: 2026-12-02. Durum: kararlar Erdem'den; tam tasarım bülten PostgreSQL taşımasından SONRA yazılacak.

- Hat SUNUCUDA çalışır (Erdem). Sunucu: alınacak VPS (Ubuntu 24.04 LTS, root+SSH, 2 çekirdek / 4 GB / 80 GB, Türkiye).
  Mevcut isimtescil cPanel paylaşımlı hosting API/hat için uygun değil; e-posta (SMTP) ve tanıtım sitesi için kullanılabilir.
- Sıra (Erdem): önce bülten verisi (ihaleler.db) PostgreSQL'e taşınır, sonra hat doğrudan PostgreSQL'e yazar.
- Yaklaşım A: hat, API'nin iş kuyruğunda (procrastinate) ayrı "hat" işçisinde zamanlanmış görev; her çalışmanın kaydı
  API veritabanında (yönetim paneli); mevzuat değişince süreçler önbelleklerini "kural sürümü" kaydına bakarak kendileri
  yeniler (yeniden başlatma yok).
- Akış: her gün 20:00, 23:00, 07:00 (İstanbul) dener. 1) Bülten (model yok): indir -> bekleme alanında oku -> KONTROL KAPISI
  (kayıt sayısı makul, zorunlu alanlar, tür/tarih tutarlı, çift kayıt yok) -> geçerse canlıya; geçmezse canlıya HİÇBİR ŞEY
  + uyarı. 2) Mevzuat (günde bir): yeni/değişen belge -> metin -> kural kontrolü -> kapanan kural uyarısı.
  3) Takvim uyarıları: 1 Şubat yaklaşıp yeni eşik tebliği yoksa; Şubat'ta yeni R katsayısı yoksa; gelecek yılın Diyanet
  bayram tablosu yoksa. 4) Günlük e-posta özeti (sorun varsa konu satırında uyarı).
- Para: mevzuat yeniden dizinleme OTOMATİK, günlük sınır $0,25 (Erdem); üstündeyse durur ve sorar. Bülten ve uyarılar $0.
- İlkeler: bozuk veri asla canlıya girmez; kaldığı yerden devam eder (kapalı kalınan günleri toplar); her çalışma kayıtlı.
