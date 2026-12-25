# Write our own page for online appointments

Pet owners make online appointments on a page of our own, in the module `pet_care_portal`, on top of the availability that OCA `resource_booking` calculates. The project otherwise prefers OCA modules over custom code, but in December 2026 none of them fitted Odoo 18.0: the OCA portal can only change a booking that staff already made, and knows nothing about pets.

## Considered Options

- **`website_appointment_booking`**: still an open pull request for 18.0 (OCA/calendar #204), with changes requested. It is made for visitors without login, while our owners log in and choose one of their pets.
- **`website_sale_resource_booking`**: still an open pull request for 18.0 (OCA/e-commerce #1381). It books through the web shop, which is planned for phase 3.

## Consequences

- We review this decision when OCA releases one of these modules for the Odoo version we use. Until then we maintain the page ourselves.
- Errors we find in the OCA portal are fixed in our module, and proposed to OCA when there is no pull request for them yet. Our fix goes when theirs is released.
