# Pet Care Management

An Odoo 18.0 Community app for a business that treats and grooms animals, and bills their owners. It builds on standard Odoo and OCA modules, and adds only what is specific to pet care. It is in English and Italian.

- Pets with their owners, health details and vaccinations
- Appointments with doctors and groomers, only when they work and are free
- Email reminders of appointments and of vaccinations that are due
- Visit outcomes, with an analysis and a printed list of a pet's appointments
- Sales orders, invoices and payments for the services performed
- A portal where owners see their pets, appointments and invoices, and make, move and cancel appointments online

<p align="center">
  <img src="docs/images/pets.png" alt="The pets, each with its picture and owner" width="270">
  <img src="docs/images/pet.png" alt="A pet with its owner, health details and vaccinations" width="270">
  <img src="docs/images/appointment.png" alt="An appointment that was done and billed" width="270">
  <img src="docs/images/invoice.png" alt="A paid invoice with ENPAV and VAT" width="270">
</p>

What a pet owner sees after logging in:

<p align="center">
  <img src="docs/images/portal-pet.png" alt="The page of a pet with its details, vaccinations and appointments" width="270">
  <img src="docs/images/portal-free-times.png" alt="Choosing a doctor and a free time for an online appointment" width="270">
  <img src="docs/images/portal-appointment.png" alt="A confirmed appointment that can still be moved or canceled" width="270">
</p>

## Modules

| Module | What it does |
| --- | --- |
| `pet_care_management` | Everything above except the portal. Works in any country |
| `pet_care_portal` | The owner portal, with emails to owners and staff about online changes. A manager chooses which appointment types owners can book online |
| `pet_care_l10n_it` | For Italy: VAT and ENPAV, separate veterinary invoices to private owners that stay out of SdI, and an export for Sistema Tessera Sanitaria |

The OCA modules they need are included as git submodules in `oca`.

## Pro modules

More modules build on this app. They are not in this repository, and neither is their code. [Contact me](https://georgegozal.github.io) if you are interested.

- **Grooming record**: before and after photos for each grooming appointment, and notes on coat and style for the next time. Owners see the photos on their page, never the notes

<p align="center">
  <img src="docs/images/pro-grooming-record.png" alt="A groomer's record of a poodle: notes on coat and style, with before and after photos" width="400">
  <img src="docs/images/pro-grooming-photos.png" alt="The owner's page of a grooming appointment, with the before and after photos" width="400">
</p>

- **WhatsApp**: appointment reminders on WhatsApp for owners who agreed to it, and by email for everyone else or if WhatsApp fails. Staff read and answer owners' messages inside Odoo, also in a small window on top of the page they are working on. An owner who replies STOP gets no more reminders there. In English and Italian. Still being tested with Meta, not yet used with real owners

<p align="center">
  <img src="docs/images/pro-whatsapp-window.png" alt="A WhatsApp chat with an owner in a small window, on top of the appointment of their cat" width="400">
</p>

## Roles

- **Doctor**: treats pets
- **Groomer**: grooms pets
- **Receptionist**: handles owners, pets, appointments, invoices and payments
- **Manager**: oversees every appointment, does everything a receptionist does and configures the business

## Try it

You only need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, and Git. Get the code:

```sh
git clone --recurse-submodules https://github.com/georgegozal/Pet-Care-Management.git
cd Pet-Care-Management
```

Then start the demo with one command:

```sh
docker compose up
```

The first start takes a few minutes. When it says `Starting the demo`, open <http://localhost:8069> and log in. The password is the same as the login:

| Role | Login |
| --- | --- |
| Doctor | `demo_doctor` |
| Groomer | `demo_groomer` |
| Receptionist | `demo_receptionist` |
| Manager | `demo_manager` |
| Administrator | `admin` |
| Pet owner | `demo_owner` |

Happy Paws is a small Italian business with owners, pets, appointments from last week and for the coming days, and paid and unpaid invoices. One visit is still to bill: log in as the receptionist, and use the filter **To Bill** in **Appointments**. The other contacts and products are Odoo's own sample data.

To see what a pet owner sees, log in as `demo_owner`, in a private window if you want to stay logged in as staff. This is Giulia Rossi, who has a cat and a canary. She can make an appointment online for everything but surgery. The receptionist finds it in the list of **Appointments** with the filter **Online Appointments**.

- **Stop** it with Ctrl+C. What you changed is still there the next time.
- **Start over**, with appointments around today again: `docker compose down --volumes`, and then `docker compose up`. This deletes what you changed in the demo.
- **Update** it after `git pull --recurse-submodules`: start over, with `docker compose up --build`.
- **Another port**, if 8069 is taken: `ODOO_PORT=8070 docker compose up`.

The demo is only for trying things out, because everyone knows its passwords. It cannot be reached from other computers.

## Installation

```sh
git clone --recurse-submodules https://github.com/georgegozal/Pet-Care-Management.git
```

Then follow the [setup guide](docs/setup-guide.md), from an empty database to the first paid invoice and the first online appointment. For daily work, and to configure the app without technical knowledge, there is the [configuration and user guide](docs/user-guide.md).

In Italy, have an accountant answer [these questions](docs/setup-guide.md#18-ask-your-accountant-before-going-live) before going live.

## Status

See the [open issues](https://github.com/georgegozal/Pet-Care-Management/issues) for what is being worked on. There is no upgrade path from the Odoo 17.0 version.

## Licence

AGPL-3.0. See [LICENSE](LICENSE).
