#!/usr/bin/env bash
set -euo pipefail

if [ "$(ls /sys/class/net | tr '\n' ' ')" != "lo " ]; then
    echo "The suite requires a loopback-only container."
    exit 1
fi
export TZ=UTC
pg_ctlcluster 15 main start
useradd --create-home odoo_lab
runuser -u postgres -- createuser odoo_lab
runuser -u postgres -- createdb --owner=odoo_lab odoo_patch_lab
runuser -u postgres -- psql -v ON_ERROR_STOP=1 -d odoo_patch_lab -c "CREATE EXTENSION unaccent; CREATE EXTENSION pg_trgm;"
args=(--config=/dev/null --db_host=/var/run/postgresql --db_user=odoo_lab --database=odoo_patch_lab --addons-path=addons --data-dir=/tmp/odoo-data --max-cron-threads=0 --http-interface=127.0.0.1 --http-port=8069)
server=
finish() {
    status=$?
    if [[ $status != 0 ]]; then
        for file in /tmp/odoo-init.log /tmp/odoo-http.log; do
            if [[ -f $file ]]; then tail -n 100 "$file"; fi
        done
    fi
    if [[ -n $server ]]; then kill "$server" 2>/dev/null || true; fi
}
trap finish EXIT
runuser -u odoo_lab -- python -B odoo-bin "${args[@]}" --no-http --stop-after-init \
    --without-demo=all -i website_sale,sale_management,l10n_generic_coa --logfile=/tmp/odoo-init.log
runuser -u odoo_lab -- python -B odoo-bin shell "${args[@]}" --no-http < tools/maintenance/jquery/portal-seed.py
runuser -u odoo_lab -- python -B odoo-bin "${args[@]}" --logfile=/tmp/odoo-http.log &
server=$!
runuser -u odoo_lab -- /usr/bin/python3 -B tools/maintenance/jquery/portal-browser.py
