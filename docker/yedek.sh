#!/bin/sh
# Günlük PostgreSQL yedeği (sunucuda cron ile: 0 4 * * * /yol/docker/yedek.sh). 14 günden eski yedekler silinir.
set -eu
KLASOR="${YEDEK_KLASORU:-/var/yedek/ihale}"          # yedeklerin yeri (sunucu diski)
mkdir -p "$KLASOR"
TARIH=$(date +%Y%m%d_%H%M)
for VT in ihale ihale_api; do                          # mevzuat + API veritabanı
  docker compose -f "$(dirname "$0")/compose.yml" exec -T db pg_dump -U ihale -Fc "$VT" > "$KLASOR/${VT}_$TARIH.dump"
done
find "$KLASOR" -name "*.dump" -mtime +14 -delete       # eski yedekleri sil
echo "yedek tamam: $KLASOR ($TARIH)"
