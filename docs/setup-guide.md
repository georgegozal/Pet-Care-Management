# Setup guide

How to install Pet Care Management on Odoo 18.0 Community. Later features add their own manual steps here.

## 1. Requirements

- A working Odoo 18.0 Community installation with PostgreSQL. See the [Odoo documentation](https://www.odoo.com/documentation/18.0/administration/on_premise.html).
- Git.

## 2. Get the code

The OCA modules are git submodules, each fixed to a commit that was tested with this module.

```sh
git clone --recurse-submodules https://github.com/georgegozal/Pet-Care-Management.git
```

If you already cloned the repository without its submodules, or after pulling a change that moves them:

```sh
git submodule update --init
```

Install the Python requirements in the same environment as Odoo:

```sh
cd Pet-Care-Management
pip install -r requirements.txt
```

The OCA modules come from these submodules:

| Submodule | Modules used |
| --- | --- |
| `oca/partner-contact` | `animal` |
| `oca/calendar` | `resource_booking` |
| `oca/sale-workflow` | `sale_resource_booking` |
| `oca/web` | `web_calendar_slot_duration`, `web_ir_actions_act_multi` |

## 3. Configure the addons path

Add the repository and each submodule to `addons_path` in the Odoo configuration file, after Odoo's own addons. Replace `/path/to` with where you cloned the repository:

```ini
addons_path =
    /path/to/odoo/addons,
    /path/to/Pet-Care-Management,
    /path/to/Pet-Care-Management/oca/partner-contact,
    /path/to/Pet-Care-Management/oca/calendar,
    /path/to/Pet-Care-Management/oca/sale-workflow,
    /path/to/Pet-Care-Management/oca/web
```

## 4. Install the module

Create a new database with the module:

```sh
odoo-bin -c /path/to/odoo.conf -d pet_care -i pet_care_management --without-demo=all
```

The modules it depends on are installed with it. Leave out `--without-demo=all` if you want Odoo's sample data to try things out. There is no upgrade path from the Odoo 17.0 version: use a new database.

## 5. Give staff their roles

Each role brings the standard Odoo and OCA access it needs. A user can have more than one role.

| Role | Access it brings |
| --- | --- |
| Doctor | Registering, editing and archiving pets, their health details, and appointments |
| Groomer | Viewing pets, and appointments |
| Receptionist | Registering, editing and archiving pets, appointments, contacts, sales orders, invoices and payments |
| Manager | Everything a receptionist has, deleting pets, reading medical notes, and the configuration of species, breeds and vaccination types, appointment types, sales and invoicing |

**Do this first.** By default, Odoo makes every new user an administrator of Sales and Invoicing, and a role does not take that away. A doctor created this way could issue invoices.

1. Go to **Settings > General Settings > Permissions**, untick **Default Access Rights** and save. New users now start with basic access only.
2. Go to **Settings > Users & Companies > Users** and create the user.
3. On the **Access Rights** tab, choose the user's roles under **Pet Care Management** and save. Odoo fills in the access that each role needs.

For users created before step 1, check that **Sales** and **Invoicing** are empty for doctors and groomers.

The administrator gets the Manager role when the module is installed.

Only managers can delete a pet. Internal users without a role can only view pets, like groomers, but see no health details.

Only doctors can change health details. Who can read them depends on the role:

| Health detail | Doctor | Manager | Receptionist | Groomer |
| --- | --- | --- | --- | --- |
| Allergies and handling notes | Yes | Yes | Yes | Yes |
| Microchip number and vaccinations | Yes | Yes | Yes | No |
| Medical notes | Yes | Yes | No | No |

A manager who also treats pets, including the administrator, needs the Doctor role as well.

Two limits for now:

- Only managers can book an appointment for an owner. Booking by receptionists comes with [#6](https://github.com/georgegozal/Pet-Care-Management/issues/6).
- Only the administrator can change staff working schedules, because Odoo keeps those to users with **Administration: Settings**.

## 6. Check species and breeds

Every pet needs a species and a breed, and only managers can add them. The module comes with birds, cats and dogs, but breeds only for dogs.

1. As a manager, go to **Pets > Configuration > Species** and add any other species you handle.
2. Go to **Pets > Configuration > Breeds** and add the breeds that are missing. Add one such as "Mixed" or "Unknown" for each species, so that receptionists can register pets whose breed is not known.

## 7. Add vaccination types

Every vaccination needs a type. Only managers can add them, and the module comes with none.

As a manager, go to **Pets > Configuration > Vaccination Types** and add the ones you give, such as "Rabies".

The next due date is suggested as one year after the vaccination. Doctors change it on the vaccination when a vaccine lasts longer or shorter.

## Running the tests

```sh
odoo-bin -c /path/to/odoo.conf -d pet_care_test -i pet_care_management --test-tags /pet_care_management --stop-after-init
```

GitHub runs the same tests on every push.
