#!/usr/bin/env bash
set -euo pipefail

test "$(ls /sys/class/net | tr '\n' ' ')" = "lo "
args=(--config=/dev/null --db_host=/var/run/postgresql --db_user=odoo_lab --database=odoo_patch_lab --addons-path=addons --data-dir=/tmp/odoo-data --max-cron-threads=0 --http-interface=127.0.0.1 --http-port=8069)
runuser -u odoo_lab -- python -B odoo-bin shell "${args[@]}" --no-http <<'PY'
env.ref("base.user_admin").password = "synthetic-http-fixture"
env.cr.commit()
PY
runuser -u odoo_lab -- env PYTHONPATH=/source python -B .github/tests/werkzeug_live_server.py "${args[@]}" --logfile=/tmp/odoo-live-http.log &
server=$!
finish() {
    status=$?
    if [[ $status != 0 ]]; then tail -n 100 /tmp/odoo-live-http.log; fi
    kill "$server" 2>/dev/null || true
}
trap finish EXIT
runuser -u odoo_lab -- python -B .github/tests/werkzeug_live_client.py
