#!/usr/bin/env bash
# Testnet only. Three wallet servers, reachable from this computer only (127.0.0.1):
#   8001 treasury (can spend)   8002 watch (viewing key only)   8003 payees (recipients)
# Usage: testnet/up.sh PATH_TO_zkool_graphql
set -euo pipefail
export MSYS_NO_PATHCONV=1
here="$(cd "$(dirname "$0")" && pwd)"
cp "$1" "$here/zkool_graphql"
docker build -q -t lpz-zkool "$(cygpath -m "$here" 2>/dev/null || echo "$here")"
rm "$here/zkool_graphql"
port=8001
for name in treasury watch payees; do
  docker rm -f "lpz-$name" >/dev/null 2>&1 || true
  docker run -d --name "lpz-$name" -p "127.0.0.1:$port:8000" -v "lpz-$name:/data" lpz-zkool \
    zkool_graphql -d "/data/$name.db" -p 8000 --bind-address 0.0.0.0 -C 1 \
    -l https://testnet.zec.rocks:443 --allow-unauthenticated --allow-unencrypted-database
  port=$((port + 1))
done
