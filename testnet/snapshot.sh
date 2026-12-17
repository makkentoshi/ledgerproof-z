#!/usr/bin/env bash
# Sync the view-only wallet and copy its database to local/watch.db
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
(cd testnet && python -c "import zk; print('synced to', zk.sync('watch', 1)['synchronizeAccount'])")
docker stop -t 20 lpz-watch >/dev/null
rm -f local/watch.db local/watch.db-wal local/watch.db-shm
docker cp -q lpz-watch:/data/watch.db local/watch.db
docker cp -q lpz-watch:/data/watch.db-wal local/watch.db-wal 2>/dev/null || true
docker start lpz-watch >/dev/null
