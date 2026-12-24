# Build scheduling and billing on OCA bookings and sales orders

We replace the custom appointment, appointment line and invoice code with OCA `resource_booking` and `sale_resource_booking` on top of standard sales orders, and `pet_care_management` only adds what is specific to pets. This follows the project's preference for default Odoo first, OCA second and custom code last, at the cost of adopting OCA's booking states and screens.

## Consequences

The OCA booking modules are AGPL-3, so this project is AGPL-3 too.
