# Target Odoo 18.0

The addon was written for Odoo 17.0, whose standard support ended in September 2026. We move to 18.0 while the addon is small and has no data to migrate, because OCA's `animal` module is released there and its Italian localisation is the most complete of the supported versions.

## Considered Options

- **19.0**: supported a year longer (September 2028 instead of September 2027), but `animal` was not yet released there.

## Consequences

- An upgrade needs planning before September 2027.
- `website_sale_resource_booking` was still an open pull request for 18.0 when this was decided (OCA/e-commerce #1381), so paid online booking depends on it being merged. Online booking through the `resource_booking` portal does not.
