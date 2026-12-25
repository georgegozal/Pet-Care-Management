# Pet Care Management

An Odoo 18.0 Community app for a business that treats and grooms animals, and bills their owners. It builds on standard Odoo and OCA modules, and adds only what is specific to pet care. It is in English and Italian.

- Pets with their owners, health details and vaccinations
- Appointments with doctors and groomers, only when they work and are free
- Email reminders of appointments and of vaccinations that are due
- Visit outcomes, with an analysis and a printed list of a pet's appointments
- Sales orders, invoices and payments for the services performed

<p align="center">
  <img src="docs/images/pet.png" alt="A pet with its owner, health details and vaccinations" width="270">
  <img src="docs/images/appointment.png" alt="An appointment that was done and billed" width="270">
  <img src="docs/images/invoice.png" alt="A paid invoice with ENPAV and VAT" width="270">
</p>

## Modules

| Module | What it does |
| --- | --- |
| `pet_care_management` | Everything above. Works in any country |
| `pet_care_l10n_it` | For Italy: VAT and ENPAV, separate veterinary invoices to private owners that stay out of SdI, and an export for Sistema Tessera Sanitaria |

The OCA modules they need are included as git submodules in `oca`.

## Roles

- **Doctor**: treats pets
- **Groomer**: grooms pets
- **Receptionist**: handles owners, pets, appointments, invoices and payments
- **Manager**: oversees every appointment, does everything a receptionist does and configures the business

## Installation

```sh
git clone --recurse-submodules https://github.com/georgegozal/Pet-Care-Management.git
```

Then follow the [setup guide](docs/setup-guide.md), from an empty database to the first paid invoice. For daily work, and to configure the app without technical knowledge, there is the [configuration and user guide](docs/user-guide.md).

In Italy, have an accountant answer [these questions](docs/setup-guide.md#17-ask-your-accountant-before-going-live) before going live.

## Planned

- **Phase 2**: online booking, website and customer portal
- **Phase 3**: shop, stock, online payment and Point of Sale

See the [open issues](https://github.com/georgegozal/Pet-Care-Management/issues) for what is being worked on. There is no upgrade path from the Odoo 17.0 version.

## Licence

AGPL-3.0. See [LICENSE](LICENSE).
