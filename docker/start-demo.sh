#!/bin/bash
# Starts Odoo with the demo, and installs it first when that was not done yet.
set -e
cd "$(dirname "$0")"

# Written when the installation is complete: one that was interrupted starts again.
installed=/var/lib/odoo/pet_care_installed

if [ ! -e ../oca/calendar/resource_booking ]; then
    echo "The OCA modules are missing. Run: git submodule update --init" >&2
    exit 1
fi

if [ ! -e "$installed" ]; then
    echo "Installing the demo. This takes a few minutes, only the first time."
    export PGHOST="$HOST" PGUSER="$USER" PGPASSWORD="$PASSWORD"
    dropdb --if-exists --force pet_care
    bash odoo.sh --init=pet_care_l10n_it,pet_care_portal --stop-after-init
    # Odoo only logs it when demo data fails to install, and goes on without it.
    if [ "$(psql --dbname=pet_care --tuples-only --no-align --command="
        SELECT bool_and(demo) FROM ir_module_module
        WHERE name IN ('pet_care_management', 'pet_care_l10n_it', 'pet_care_portal')
        ")" != t ]; then
        echo "The demo data could not be installed. The log above says why." >&2
        exit 1
    fi
    touch "$installed"
fi

echo "Starting the demo at http://localhost:$ODOO_PORT"
exec bash odoo.sh --no-database-list
