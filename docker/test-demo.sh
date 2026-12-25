#!/bin/bash
# Tests the demo data, next to the demo that is running. Odoo also listens during
# tests, so on a port of its own.
exec bash "$(dirname "$0")/odoo.sh" --test-tags=pet_care_demo --stop-after-init --http-port=8099
