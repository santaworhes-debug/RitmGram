#!/bin/bash
# First-time setup. Run after services.sh on Ubuntu 26.04, with PostgreSQL 18 installed.
set -euo pipefail
cd /opt/ritmgram
umask 077
test ! -e /etc/ritmgram/core.env
install -m700 -d /etc/ritmgram
dbpass=$(openssl rand -hex 24)
cachepass=$(openssl rand -hex 24)
code=$(python3 -c 'import secrets; print(10000000+secrets.randbelow(90000000))')
install -o rgdata -m 600 /dev/null /var/lib/rgdata/init.pw
trap "rm -f /var/lib/rgdata/init.pw" EXIT
printf "%s\n" "$dbpass" > /var/lib/rgdata/init.pw
runuser -u rgdata -- /usr/lib/postgresql/18/bin/initdb -D /var/lib/rgdata/pg --locale=C.UTF-8 -U telesrv --auth-local=peer --auth-host=scram-sha-256 --pwfile=/var/lib/rgdata/init.pw >/dev/null
cat >>/var/lib/rgdata/pg/postgresql.conf <<'EOF'
listen_addresses='127.0.0.1'
port=15432
unix_socket_directories='/var/lib/rgdata'
shared_buffers=16MB
work_mem=1MB
maintenance_work_mem=12MB
max_connections=22
max_locks_per_transaction=512
shared_preload_libraries='pg_stat_statements'
jit=off
EOF
cat >/var/lib/rgcache/redis.conf <<EOF
bind 127.0.0.1
port 16379
requirepass $cachepass
appendonly yes
dir /var/lib/rgcache
maxmemory 24mb
maxmemory-policy noeviction
EOF
chown rgcache:rgcache /var/lib/rgcache/redis.conf
cat >/etc/ritmgram/core.env <<EOF
GOMEMLIMIT=110MiB
GOMAXPROCS=2
TELESRV_LISTEN=127.0.0.1:2398
TELESRV_ADVERTISE_IP=127.0.0.1
TELESRV_PUBLIC_BASE_URL=http://127.0.0.1:2401
TELESRV_PUBLIC_WEB_BASE_URL=http://127.0.0.1:2401
TELESRV_PUBLIC_LINK_WEB_ADDR=127.0.0.1:2401
TELESRV_POSTGRES_DSN=postgres://telesrv:$dbpass@127.0.0.1:15432/telesrv_main?sslmode=disable
TELESRV_POSTGRES_MAX_CONNS=10
TELESRV_POSTGRES_MIN_CONNS=2
TELESRV_DEBUG_ADDR=
TELESRV_REDIS_ADDR=127.0.0.1:16379
TELESRV_REDIS_PASSWORD=$cachepass
TELESRV_DEV_AUTH_CODE=$code
TELESRV_PHONE_CODE_LENGTH=8
TELESRV_ADMIN_API_TOKEN=$(openssl rand -hex 32)
TELESRV_ADMIN_API_ADDR=127.0.0.1:2599
TELESRV_TURN_SECRET=$(openssl rand -hex 32)
TELESRV_RSA_KEY=/var/lib/rgcore/server.pem
TELESRV_LANGPACK_SEED_DIR=/opt/ritmgram/upstream/data/langpack
TELESRV_BLOB_DIR=/var/lib/rgcore/blobs
TELESRV_BLOB_STAGING_DIR=/var/lib/rgcore/staging
TELESRV_SFU_ENABLE=false
TELESRV_TURN_ENABLE=false
TELESRV_LIVESTREAM_ENABLE=false
TELESRV_EXTERNAL_MEDIA_ENABLE=false
TELESRV_WEBPAGE_PREVIEW_ENABLE=false
TELESRV_LOG_LEVEL=warn
EOF
cat >/etc/ritmgram/web.env <<EOF
RG_CODE=$code
RG_APP_HASH=$(openssl rand -hex 16)
EOF
runuser -u rgcore -- openssl genrsa -traditional -out /var/lib/rgcore/server.pem 2048
openssl rsa -in /var/lib/rgcore/server.pem -RSAPublicKey_out -out /opt/ritmgram/server.pub
chmod 644 /opt/ritmgram/server.pub
systemctl enable --now ritmgram-db ritmgram-redis
for attempt in {1..20}; do pg_isready -h 127.0.0.1 -p 15432 -U telesrv -d postgres && break; sleep 1; done
PGPASSWORD=$dbpass createdb -h 127.0.0.1 -p 15432 -U telesrv telesrv_main
systemctl enable --now ritmgram-core
