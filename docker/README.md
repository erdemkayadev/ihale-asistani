# Sunucu kurulumu (API)

## .env (proje kökünde, ASLA commit edilmez)
Mevcut alanlar (OPENAI_API_KEY, MODEL, SARTNAME_MODEL, EMBED_MODEL, PG_SIFRE ...) + API için:
- `DJANGO_SECRET_KEY` (uzun rastgele), `DJANGO_ALLOWED_HOSTS` (ör. `api.alanadi.com`)
- `CORS_IZINLI` (web sitesi adresi, ör. `https://alanadi.com`)
- `EPOSTA_SUNUCU`, `EPOSTA_PORT`, `EPOSTA_KULLANICI`, `EPOSTA_SIFRE`, `EPOSTA_GONDEREN` (doğrulama kodları)
- `CEKIRDEK_SURUM` (isteğe bağlı: `git rev-parse --short HEAD`)

## İlk kurulum
1. Bülten verisi artık PostgreSQL'de (`ihale_api` içinde `bulten` şeması); `ihaleler.db` sunucuya KOPYALANMAZ.
2. `docker compose -f docker/compose.yml --env-file .env up -d db`
3. Mevzuat tablolarını yerelden taşı (yeniden dizinleme YOK, $0):
   yerelde `pg_dump -h 127.0.0.1 -p 5433 -U ihale -Fc ihale > ihale.dump`,
   sunucuda `docker compose -f docker/compose.yml exec -T db pg_restore -U ihale -d ihale < ihale.dump`
4. `docker compose -f docker/compose.yml exec db createdb -U ihale ihale_api`
   Bülten verisini yerelden taşı: yerelde `pg_dump -h 127.0.0.1 -p 5433 -U ihale -Fc -n bulten ihale_api > bulten.dump`,
   sunucuda `docker compose -f docker/compose.yml exec -T db pg_restore -U ihale -d ihale_api < bulten.dump`
   (yeniden okuma yok; ardından `python bulten_tasi.py --dogrula` yerelde SQLite yedeğine karşı TAMAM demeli).
5. `docker compose -f docker/compose.yml run --rm web python sunucu/manage.py migrate`
6. `docker compose -f docker/compose.yml run --rm web python sunucu/manage.py createcachetable`
7. `docker compose -f docker/compose.yml run --rm web python sunucu/manage.py collectstatic --noinput`
8. `docker compose -f docker/compose.yml run --rm web python sunucu/manage.py createsuperuser`
9. Yönetim panelinden (`/yonetim/`) model fiyatlarını gir (MODEL, SARTNAME_MODEL, EMBED_MODEL). Fiyat yoksa işçi başlamaz.
10. `docker compose -f docker/compose.yml --env-file .env up -d`
11. Önüne nginx + HTTPS (Let's Encrypt) koy; `127.0.0.1:8000`'e yönlendir. `X-Forwarded-Proto` VE
    `X-Forwarded-For $remote_addr` başlıklarını geçir (giriş hız sınırları gerçek IP'ye göre işlesin;
    nginx'ten önce başka bir vekil sunucu varsa .env'de `GUVENILIR_PROXY` sayısını artır).
12. Yedek: `docker/yedek.sh`'ı cron'a ekle (her gün 04:00).

## Mevzuat / tebliğ güncellenince
İşçiyi yeniden başlat (kural önbellekleri süreç içinde): `docker compose -f docker/compose.yml restart isci web`.

İşçiler: `isci` (sorular + zamanlanmış işler, 2 kopya) ve `isci_belge` (şartname). Yük artarsa `deploy.replicas` artırılır.
