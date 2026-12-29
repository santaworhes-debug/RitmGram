#!/bin/bash
set -euo pipefail
cd /opt/ritmgram
for user in rgcore rgweb rgdata rgcache; do
    id "$user" >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin "$user"
    install -d -o "$user" -g "$user" -m700 "/var/lib/$user"
done
service() {
    local name=$1 user=$2 ram=$3 requires=$4 cmd=$5 extra=$6
    cat >/etc/systemd/system/ritmgram-"$name".service <<EOF
[Unit]
Description=RitmGram $name
After=network.target $requires
Wants=$requires
StartLimitBurst=5
StartLimitIntervalSec=90
[Service]
User=$user
Group=$user
WorkingDirectory=/var/lib/$user
ExecStart=$cmd
UMask=0077
Restart=on-failure
RestartSec=4
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/$user
NoNewPrivileges=true
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
IPAddressDeny=any
IPAddressAllow=localhost
MemoryMax=$ram
TasksMax=80
$extra
[Install]
WantedBy=multi-user.target
EOF
}
service db rgdata 128M "" "/usr/lib/postgresql/18/bin/postgres -D /var/lib/rgdata/pg" "OOMPolicy=kill"
service redis rgcache 48M "" "/opt/ritmgram/packages/usr/bin/redis-server /var/lib/rgcache/redis.conf" "Environment=LD_LIBRARY_PATH=/opt/ritmgram/packages/usr/lib/x86_64-linux-gnu"
service core rgcore 200M "ritmgram-db.service ritmgram-redis.service" "/opt/ritmgram/telesrv" "EnvironmentFile=/etc/ritmgram/core.env"
service web rgweb 156M "ritmgram-core.service" "/opt/ritmgram/venv/bin/python /opt/ritmgram/site/server.py" "EnvironmentFile=/etc/ritmgram/web.env"
systemctl daemon-reload
