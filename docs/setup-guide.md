# Setup guide

How to install Pet Care Management on Odoo 18.0 Community. Later features add their own manual steps here.

The [configuration and user guide](user-guide.md) has the configuration in short steps, how to work with the app every day, a test and solutions to common problems. This guide has the installation and the details.

## 1. Requirements

- A working Odoo 18.0 Community installation with PostgreSQL. See the [Odoo documentation](https://www.odoo.com/documentation/18.0/administration/on_premise.html).
- Git.
- [wkhtmltopdf](https://github.com/wkhtmltopdf/packaging/releases) 0.12.6 "with patched qt", to print PDFs. The version from many Linux distributions is not patched, and prints without the header and footer. `wkhtmltopdf --version` shows which one you have.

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
odoo-bin -c /path/to/odoo.conf -d pet_care -i pet_care_l10n_it --without-demo=all
```

`pet_care_l10n_it` adds the Italian taxes and installs `pet_care_management` with it. Outside Italy, use `-i pet_care_management` instead.

The modules it depends on are installed with it. Leave out `--without-demo=all` if you want Odoo's sample data to try things out. There is no upgrade path from the Odoo 17.0 version: use a new database.

## 5. Give staff their roles

Each role brings the standard Odoo and OCA access it needs. A user can have more than one role.

| Role | Access it brings |
| --- | --- |
| Doctor | Registering, editing and archiving pets, their health details, and appointments with the services performed |
| Groomer | Viewing pets, and appointments with the services performed |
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

Doctors and groomers see and edit only their own appointments, also in the Calendar app. Receptionists and managers see and edit everyone's.

Only the administrator can change staff working schedules, because Odoo keeps those to users with **Administration: Settings**.

## 6. Check species and breeds

Every pet needs a species and a breed, and only managers can add them. The module comes with birds, cats and dogs, but breeds only for dogs.

1. As a manager, go to **Pets > Configuration > Species** and add any other species you handle.
2. Go to **Pets > Configuration > Breeds** and add the breeds that are missing. Add one such as "Mixed" or "Unknown" for each species, so that receptionists can register pets whose breed is not known.

## 7. Add vaccination types

Every vaccination needs a type. Only managers can add them, and the module comes with none.

As a manager, go to **Pets > Configuration > Vaccination Types** and add the ones you give, such as "Rabies".

The next due date is suggested as one year after the vaccination. Doctors change it on the vaccination when a vaccine lasts longer or shorter.

## 8. Set up vaccination reminders

Pet owners get one email before each vaccination is due. Nothing is sent for archived pets, for owners without a valid email address, or when a newer vaccination of the same type is recorded. The vaccination on the pet shows when its reminder was sent. Changing the due date after that does not send another one.

Only the administrator can do these steps.

1. Go to **Settings > Users & Companies > Companies**, open your company and fill in its **Email**. Reminders are sent from this address, unless the outgoing mail server only accepts another one.
2. Go to **Settings > General Settings**, tick **Use Custom Email Servers** under **Emails** and save. Open **Outgoing Email Servers** there, add your server and use **Test Connection**. Do this before the first reminders are due: emails that failed are not sent again by themselves. Retry them from **Settings > Technical > Email > Emails**, in developer mode.
3. In **Settings**, open the **Pets** section and set how many days before the due date the email is sent. The default is 14. Save.

The reminders are prepared once a day, at 07:00 UTC. To change the time or stop them, turn on [developer mode](https://www.odoo.com/documentation/18.0/applications/general/developer_mode.html) and open **Pets: Send Vaccination Reminders** in **Settings > Technical > Automation > Scheduled Actions**. To change the text, open **Pets: Vaccination Reminder** in **Settings > Technical > Email > Email Templates**.

## 9. Set up appointments

An appointment is only accepted when the doctor or groomer is working and free. Do these steps in order.

1. As the administrator, go to **Appointments > Configuration > Working Schedules** and create one schedule with the opening hours and one for each doctor or groomer with different hours. Check the **Timezone** of each one: a wrong one shifts every appointment.
2. As a manager, go to **Appointments > Configuration > Resources** and create one for each doctor and groomer. Set **Type** to **Human**, choose their **User**, which decides whose appointments they see, and their **Working Time**.
3. Go to **Appointments > Combinations** and create one for each doctor and groomer, with their resource in it. Add a second resource only if something else, such as a room, must be free at the same time. Keep to one combination per person: the reporting groups appointments by combination.
4. Go to **Appointments > Types** and create one for each kind of visit, such as "Check-up". Set its **Duration**, choose the opening hours as its **Availability Calendar**, and add the combinations of everyone who does it.

Appointments made by staff are confirmed straight away. The **Modifications Deadline** of a type only limits owners: staff can always reschedule or cancel.

Owners get an email reminder one day before the appointment. New types have it under **Default reminders** as **Email - 1 Days**. Add it yourself to types that existed before, and change or remove it there. The doctor or groomer gets the same email. Nothing is sent to owners without an email address, or for appointments booked less than a day ahead. The emails need the outgoing mail server from step 8.

## 10. Set up visit outcomes and printed appointments

Once an appointment has started, **Done** and **No-show** appear on it. Doctors and groomers use them on their own appointments, receptionists and managers on everyone's. Correct or clear a wrong one in the **Visit Outcome** field. An appointment with an outcome cannot be moved to the future or canceled until the outcome is cleared. The filter **Outcome Not Recorded** in **Appointments** finds those that were forgotten.

**Appointments > Reporting** shows the results as a graph, pivot or list. Doctors and groomers see only their own appointments there.

Receptionists and managers print a pet's appointments for its owner from the pet: **Print > Appointments**. Canceled and archived appointments are left out, there and in the reporting. Do these steps before printing the first one:

1. As the administrator, go to **Settings > General Settings > Companies**, choose **Configure Document Layout** and set your logo, address and contact details. They are printed on every page.
2. Every user who prints sets their own **Timezone** under **My Profile > Preferences**. The times are printed in it.

## 11. Set up services and payments

Doctors and groomers record the **Services Performed** on their appointments, without prices. A receptionist or manager then uses **Create Sales Order** on the appointment. To bill several appointments together, select them in the list of **Appointments**, where the filter **To Bill** finds those still without an order: each owner gets one order. Once an order exists, **Open Sales Order** takes its place, and services are changed on the order. If the order is canceled, its appointments can be billed again. If it was already invoiced, cancel its invoice first, or credit it and use **Set to Quotation** on the order.

From the order, use **Confirm**, then **Create Invoice**. Confirm the invoice and use **Pay** on it.

Do these steps in order:

1. As the administrator, go to **Invoicing > Configuration > Settings**. Under **Fiscal Localization**, choose the package of your country, for Italy **Italy**, and save. Do this before the first invoice: it cannot be changed afterwards.
2. As a manager, go to **Sales > Products > Products**. The module comes with sample services in the category **Pet Services**. **Their prices are placeholders**: set your own **Sales Price** and **Sales Taxes** on each one, and add the services that are missing with **Product Type** set to **Service**. Archive the samples you do not offer: deleted ones come back when the module is updated.
3. Go to **Invoicing > Configuration > Journals**. **Cash** and **Bank** come with the accounting data. For card payments, add one called "Card" with the type **Bank**. Receptionists choose the journal when they register a payment, so that is how you see later how an owner paid.

A new price only applies to new orders. Existing ones keep theirs, unless someone changes the quantity on a line that is not invoiced yet.

## 12. Set up Italian taxes

This needs the module `pet_care_l10n_it` and the Italian accounting data from step 11.

The **Sales Price** of a service is what the owner pays, with VAT and ENPAV included. A veterinary service of €40 costs €40: €31.84, plus €0.95 ENPAV and €7.21 VAT. The module makes Odoo's 22%, 10%, 5% and 4% sales VAT included in the price for this. This holds for everything you sell with those taxes, so check the prices of other products too. Quotations, order screens and invoices show the full unit price and total, but the amount of each line is without taxes.

Install the module before you start invoicing. If the database already has orders or invoices with Italian VAT, open orders and credit notes for old invoices would treat their old prices as VAT included.

The ENPAV tax and its rate are set up by themselves when the company gets the Italian accounting data, in step 11. If it already had that data, this happens when the module is installed. Check it in **Settings > Pets > Italian Taxes**. If that section is missing, the current company does not have the Italian accounting data: choose the Italian company at the top right, or do step 11 first.

1. As a manager, go to **Sales > Products > Products** and open each service. Tick **Veterinary Service** if only a doctor can perform it. ENPAV is then added to its **Sales Taxes** when you save, and removed when you untick it. The samples "Examination" and "Vaccination" are already ticked. The filter **Veterinary Services** shows them all.
2. Check that each service has the right VAT in **Sales Taxes**. The samples have 22%. Services you added before choosing the Italian accounting data may have none.
3. As the administrator, go to **Settings > Pets > Italian Taxes** and check **VAT on Services** and **ENPAV** against the rates your accountant confirms:

| Rate | Set by default | To confirm |
| --- | --- | --- |
| VAT on veterinary services | 22%, [the rate according to FNOVI and ENPAV](https://fnovi.it/sites/default/files/Aprile%202026%20-%20IVA%20sulle%20prestazioni%20veterinarie%20-%20FNOVI%20-%20ENPAV_0.pdf) | That it applies to every veterinary service you offer |
| VAT on grooming and other services | 22% | That it applies to grooming |
| ENPAV on veterinary services | 3% | That your database has this rate: one made with an earlier version of the module keeps 2% until you change it |

**ENPAV is 3% from 1 January 2027 and becomes 4% in 2030**, [as ENPAV announced](https://www.enpav.it/attachments/com_content.article/Contributo-Integrativo-Presentazione-Liberi-Professionisti.pdf). The module does not change it by itself. [FNOVI](https://fnovi.it/node/52083) says that invoices issued from the day of a change need the new rate, whenever the visit was. So confirm or delete all draft invoices the day before, and change the rate before making the first new invoice. If you start invoicing before 1 January 2027, set 2% first.

To change a rate later, change it in the same place on the day it takes effect. The prices stay the same, so change those too if the owner should pay the difference.

- A new **ENPAV** rate applies to all veterinary services, and to everything that is invoiced from then on, also from older orders. The owner still pays the price on the order.
- A new **VAT on Services** replaces the previous one on every service that had it, and leaves services with another VAT alone. It is the same setting as the default **Sales Tax** in the Invoicing settings. If the rate you need is not in the list, a manager adds it in **Invoicing > Configuration > Taxes**: duplicate the current one, and set its name and amount.

Existing invoices keep the old rates, also drafts, and so do credit notes for them. Existing quotations and orders keep the old VAT. On a quotation that should have the new one, delete the lines and add them again, or cancel it and create a new sales order from the appointment.

Record an owner's **Codice Fiscale** on their contact, near the **Tags**. Odoo refuses one that is not valid.

## 13. Set up electronic invoicing and Sistema Tessera Sanitaria

This needs the module `pet_care_l10n_it` and the taxes from step 12.

**Ask your accountant to confirm this rule before you send the first invoice.** The module follows it as we understand it from the sources below:

| Invoice | Sent to SdI | Reported to Sistema Tessera Sanitaria |
| --- | --- | --- |
| Veterinary services to a private owner | Never | Yes, by hand |
| Other services to a private owner | Yes | No |
| Anything to a company | Yes | No |

The ban is [permanent since 2025](https://www.mysolution.it/fisco/informazioni/news/2026/01/13/prestazioni-sanitarie-a-regime-il-divieto-di-fatturazione-elettronica-ai-privati/), and [covers veterinarians](https://www.ecnews.it/fiscale/fisco-e-patrimonio/iva/veterinari-esclusi-dalla-fattura-elettronica/) whether they invoice as a person or as a company. An invoice that mixes both kinds of service may not go through SdI either, which is why the module separates them. We found no source about grooming in particular, so ask about that too.

**Do not sell veterinary medicines with this module yet.** They are also reported to Sistema Tessera Sanitaria, but only services can be marked as veterinary, so their invoices could be sent to SdI. See [issue #12](https://github.com/georgegozal/Pet-Care-Management/issues/12).

An owner is private when their contact is an **Individual**. A **Company**, and an individual whose contact belongs to a company, is billed as a company. Check this on the contact before invoicing. What an invoice is, is decided when it is confirmed.

An order with both kinds of service for a private owner gives two invoices, also for a down payment. A down payment is refused when a veterinary service on an older order has no ENPAV yet: delete its line and add it again. An invoice made by hand that mixes them is refused when you confirm it: move the services it names to a separate invoice.

### Register with SdI

As the administrator:

1. Go to **Settings > Users & Companies > Companies** and open your company. Fill in its address, **Tax ID**, **Codice Fiscale** and **Tax System**.
2. Go to **Invoicing > Configuration > Settings**, section **Italian Electronic Invoicing**. Leave the mode on **Demo** first, tick **Allow Odoo to process invoices** and save. Sending is then only simulated.
3. Confirm a grooming invoice, use **Send** and check that **Send to Tax Agency** is offered. It is not offered on a veterinary invoice to a private owner: **Send** then only gives the invoice to the owner.
4. When all is well, choose **Official**, tick **Allow Odoo to process invoices** again and save. **This cannot be undone.** Odoo sends the invoices through its own server, so also ask your accountant whether you must register Odoo's recipient code with the Agenzia delle Entrate to receive vendor bills.

Every invoice sent to SdI needs the full address of the owner and their Codice Fiscale or VAT number.

### Report to Sistema Tessera Sanitaria

The module does not report by itself. The veterinarian, or an accountant they authorised, does it on the [Sistema TS website](https://www.sistemats.it). This is once a year, by **16 March** of the year after the payment, according to the [calendar for 2026](https://www.fiscoetasse.com/files/21115/spese-2026-nota-calendario-2026-v1.pdf). Other health expenses have an earlier deadline. Check the calendar each year.

A manager makes the file for the accountant. For this the role can export data, from any list it can read:

1. Go to **Invoicing > Customers > Invoices**. Choose the filters **Veterinary to Private Owners** and **Posted**, and the year under **Invoice Date**. The year of the **payment** counts, so also include older invoices that were paid in that year, and leave out those that were paid after it.
2. Select all invoices, then **Actions > Export**. Leave **I want to update data** unticked, choose the template **Sistema Tessera Sanitaria** and export.
3. Do the same in **Invoicing > Customers > Credit Notes**. Ask the accountant how to report them.

The file has what the [decree of 19 October 2020](https://www.fiscoetasse.com/files/10790/decreto-del-mef-del-19102020.pdf) asks for: the number, date, owner, Codice Fiscale and total of each invoice, its services with their price and VAT, and the date and journal of its payments, and the amount still due. An invoice with several services or payments takes several rows: the services and the payments are listed below each other, and those on the same row do not belong together.

Before you hand it over:

- Fill in any missing **Codice Fiscale** on the contact and export again.
- Look at the invoices with an amount due or with several payments, and ask the accountant how to report them. The amount of each payment is on the invoice itself.
- Give the accountant the list of your payment journals. The report says whether each payment was traceable: card and bank are, cash is not.

If a wrong invoice was already reported, tell the accountant before you credit it.

## Changing the default ENPAV rate

For developers. The rate that new databases start with is in `pet_care_l10n_it/models/account_chart_template.py`, in `_get_it_pet_care_account_tax`:

```python
"enpav_v": {
    **enpav_rate_values(3.0),
```

Change it there when the law changes, together with the amounts in `pet_care_l10n_it/tests/test_taxes.py` and in step 12. Companies that already have the tax keep their rate, also when the module is updated: change it in their settings.

## Running the tests

```sh
odoo-bin -c /path/to/odoo.conf -d pet_care_test -i pet_care_l10n_it --test-tags /pet_care_management,/pet_care_l10n_it --stop-after-init
```

Use a new database: the tests of `pet_care_l10n_it` load the Italian accounting data. To check that `pet_care_management` works on its own, install and test only that one.

GitHub runs the same tests on every push.
