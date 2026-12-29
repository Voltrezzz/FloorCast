#!/usr/bin/env bash
# Disposable, loopback-only production rehearsal. Never use a supplied database.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
for tool in nginx openssl initdb pg_ctl pg_dump pg_restore createdb psql; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
test -s dist/index.html
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGUSER PGDATABASE PGPORT PGHOST PGPASSWORD
unset FLOORCAST_VIEWER_PASSWORD FLOORCAST_OPERATOR_PASSWORD FLOORCAST_EDITOR_PASSWORD
for name in ${!UVICORN_@}; do unset "$name"; done
server=
proxy=
dir=$(mktemp -d)
dir=$(realpath "$dir")
stop_app() {
  if [[ -n ${server:-} ]]; then
    kill "$server" 2>/dev/null || true
    wait "$server" || true
    server=
  fi
}
cleanup() {
  stop_app
  if [[ -n ${proxy:-} ]]; then
    kill "$proxy" 2>/dev/null || true
    wait "$proxy" || true
  fi
  for cluster in source target; do
    if [[ -f "$dir/$cluster/postmaster.pid" ]]; then
      pg_ctl -D "$dir/$cluster" -m fast -w stop || return
    fi
  done
  rm -rf -- "$dir"
}
trap cleanup EXIT
export PORT=8144 FLOORCAST_BIND=127.0.0.1 FORWARDED_ALLOW_IPS=127.0.0.1
export FLOORCAST_ORIGIN=https://127.0.0.1:8145
FLOORCAST_ADMIN_PASSWORD=$(openssl rand -hex 24)
export FLOORCAST_ADMIN_PASSWORD
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -addext 'subjectAltName=IP:127.0.0.1' -keyout "$dir/key" -out "$dir/cert" 2>/dev/null
export PGHOST=127.0.0.1 PGUSER=rehearsal PGSSLMODE=verify-full
export PGPASSFILE="$dir/pass" PGSSLROOTCERT="$dir/cert"
start_cluster() {
  local cluster=$1 role_password
  export PGPORT=$2
  openssl rand -hex 24 > "$dir/password"
  initdb -D "$dir/$cluster" -U rehearsal --pwfile="$dir/password" --auth=scram-sha-256 \
    --locale=C -E UTF8 >/dev/null
  role_password=$(openssl rand -hex 24)
  printf '127.0.0.1:%s:*:rehearsal:%s\n' "$PGPORT" "$(cat "$dir/password")" > "$PGPASSFILE"
  printf '127.0.0.1:%s:*:floorcast_app:%s\n' "$PGPORT" "$role_password" > "$dir/app-pass"
  cat >> "$dir/$cluster/postgresql.conf" <<EOF
ssl=on
ssl_cert_file='$dir/cert'
ssl_key_file='$dir/key'
listen_addresses='127.0.0.1'
unix_socket_directories='$dir'
port=$PGPORT
jit=off
EOF
  pg_ctl -D "$dir/$cluster" -l "$dir/$cluster.log" -w start
  psql -X -d postgres -Atc 'SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()' | grep -qx t
  # A per-database logical backup excludes cluster roles. Rotate the login here.
  psql -X -v ON_ERROR_STOP=1 -d postgres <<EOF
CREATE ROLE floorcast_app LOGIN PASSWORD '$role_password';
EOF
}
start_cluster source 15444
source_id=$(psql -X -d postgres -Atc 'SELECT system_identifier FROM pg_control_system()')
psql -X -v ON_ERROR_STOP=1 -d postgres -c 'CREATE SCHEMA AUTHORIZATION floorcast_app'
cat > "$dir/proxy.conf" <<EOF
daemon off;
pid $dir/nginx.pid;
error_log $dir/nginx.log;
events {}
http {
  access_log off;
  client_body_temp_path $dir/body;
  proxy_temp_path $dir/proxy;
  fastcgi_temp_path $dir/fastcgi;
  scgi_temp_path $dir/scgi;
  uwsgi_temp_path $dir/uwsgi;
  server {
    listen 127.0.0.1:8145 ssl;
    ssl_certificate $dir/cert;
    ssl_certificate_key $dir/key;
    location / {
      proxy_pass http://127.0.0.1:8144;
      proxy_http_version 1.1;
      proxy_set_header Host \$http_host;
      proxy_set_header X-Forwarded-Proto https;
      proxy_set_header Upgrade \$http_upgrade;
      proxy_set_header Connection upgrade;
    }
  }
}
EOF
nginx -p "$dir" -e stderr -c "$dir/proxy.conf" &
proxy=$!
exercise() {
  export DATABASE_URL="postgresql://floorcast_app@127.0.0.1:$PGPORT/$1?sslmode=verify-full"
  PGPASSFILE="$dir/app-pass" PGUSER=floorcast_app bash scripts/start-hosted.sh > "$dir/app.log" 2>&1 &
  server=$!
  for _ in {1..120}; do
    kill -0 "$server"
    kill -0 "$proxy"
    if ! grep -q 'Uvicorn running on http://127.0.0.1:8144' "$dir/app.log"; then
      sleep 0.25
      continue
    fi
    if [[ $(curl --noproxy '*' --cacert "$dir/cert" -so /dev/null -w '%{http_code}' "$FLOORCAST_ORIGIN/") == 401 ]]; then
      psql -X -d "$1" -Atc "SELECT count(*) FROM pg_stat_activity a JOIN pg_stat_ssl s USING(pid)
        WHERE a.datname=current_database() AND a.usename='floorcast_app' AND s.ssl
        AND EXISTS (SELECT 1 FROM pg_locks l WHERE l.pid=a.pid AND l.locktype='advisory' AND l.granted)" | grep -qx 1
      node scripts/check-staging.mjs "$dir" "$1"
      stop_app
      if ! grep -q 'Application shutdown complete' "$dir/app.log"; then
        echo "Worker did not acknowledge graceful shutdown" >&2
        exit 1
      fi
      return
    fi
    sleep 0.25
  done
  echo "Expected HTTPS authentication challenge" >&2
  exit 1
}
exercise postgres
pg_dump -Fc -f "$dir/backup" postgres
pg_ctl -D "$dir/source" -m fast -w stop
start_cluster target 15445
target_id=$(psql -X -d postgres -Atc 'SELECT system_identifier FROM pg_control_system()')
[[ -n "$source_id" && -n "$target_id" && "$source_id" != "$target_id" ]]
createdb recovered
pg_restore --exit-on-error --single-transaction -d recovered "$dir/backup"
exercise recovered
echo "Verified reverse proxy, PostgreSQL TLS and recovery on a new cluster"
