#!/usr/bin/env bash
set -eu
# One API instance owns the temporary evidence. A restart discards pending evidence.
umask 077
ulimit -c 0
mkdir -p /dev/shm/helpmate-review
redis-server --port 0 --unixsocket /dev/shm/helpmate-review/redis.sock --unixsocketperm 700 \
  --dir /dev/shm/helpmate-review --save '' --appendonly no --slowlog-log-slower-than -1 \
  --maxmemory 24mb --maxmemory-policy noeviction &
cache_pid=$!
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" &
api_pid=$!
cleanup() {
  kill "$api_pid" "$cache_pid" 2>/dev/null || true
  wait || true
}
trap cleanup EXIT
trap 'exit 0' TERM INT
wait -n
exit 1
