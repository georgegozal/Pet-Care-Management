#!/bin/bash
# Runs Odoo on the database of the demo, with these extra options.
repo=/mnt/pet-care
exec /entrypoint.sh odoo \
    --database=pet_care \
    --addons-path="$repo,$repo/oca/partner-contact,$repo/oca/calendar,$repo/oca/sale-workflow,$repo/oca/web" \
    --http-port="$ODOO_PORT" \
    "$@"
