# Pet Care Management

An Odoo 18.0 Community addon for a business that treats and grooms animals, and bills their owners. It builds on standard Odoo and OCA modules, and adds only what is specific to pet care.

The addon is being rebuilt from its Odoo 17.0 version. It currently provides the staff roles, the registration of pets and their owners, the pets' health details and vaccinations, the vaccination reminder emails, appointments with their reminders, visit outcomes with their analysis, a printed list of a pet's appointments, and billing the services performed through sales orders, invoices and payments. A second module, `pet_care_l10n_it`, adds the Italian VAT and ENPAV, separates veterinary invoices to private owners and keeps them out of SdI. Follow the [open issues](https://github.com/georgegozal/Pet-Care-Management/issues) for what comes next.

## Roles

- **Doctor**: treats pets
- **Groomer**: grooms pets
- **Receptionist**: handles owners, pets, appointments, invoices and payments
- **Manager**: oversees every appointment, does everything a receptionist does and configures the business

## Installation

```sh
git clone --recurse-submodules https://github.com/georgegozal/Pet-Care-Management.git
```

Then follow the [setup guide](docs/setup-guide.md). For an Italian company, the [Italian configuration guide](docs/italian-configuration-guide.md) explains the taxes and invoices step by step, without technical knowledge.

## Screenshots

These show the Odoo 17.0 version and will be replaced.

<p align='center'>
  <img src="pet_care_management/static/src/image/pet_form.jpg" width="200" >
  <img src="pet_care_management/static/src/image/appointment_form.jpg" width="200" >
  <img src="pet_care_management/static/src/image/invoice_form.jpg" width="200" >
</p>

## Licence

AGPL-3.0. See [LICENSE](LICENSE).
