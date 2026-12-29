#!/bin/bash
# Add one host to an existing nginx stream map, preserving the previous file.
set -euo pipefail
domain=${1:?Pass the hostname}
[[ $domain =~ ^[a-z0-9.-]+$ ]]
cd /opt/ritmgram
map=/etc/nginx/mtg-stream.conf
ssl=/etc/nginx/conf.d/ritmgram-ssl.conf
test -e /etc/letsencrypt/live/ritmgram/fullchain.pem
test ! -e "$ssl"
grep -qF 'map $ssl_preread_server_name $mtg_backend {' "$map"
! grep -qF "$domain" "$map" || exit 1
cp -p "$map" /etc/ritmgram/stream-before.conf
sed "s/DOMAIN/$domain/g" site/deploy/https.conf >"$ssl"
sed -i "/map \$ssl_preread_server_name \$mtg_backend {/a\\        $domain 127.0.0.1:10561;" "$map"
if nginx -t && systemctl reload nginx; then
    echo "HTTPS routing installed"
else
    cp -p /etc/ritmgram/stream-before.conf "$map"
    rm "$ssl"
    exit 1
fi
