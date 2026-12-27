# Configuration and user guide

How to configure Pet Care Management and work with it every day. For an Odoo analyst, a consultant or the manager of the clinic: everything is done on the screen, without code.

The module must already be installed. That is a technical task, in steps 1 to 4 of the [setup guide](setup-guide.md).

- [Part 1: Configuration](#part-1-configuration): once, in this order
- [Part 2: Daily work](#part-2-daily-work): what each person does
- [Part 3: Test everything](#part-3-test-everything): before going live
- [Part 4: When something is wrong](#part-4-when-something-is-wrong)

## How it fits together

1. The receptionist registers the **owner** and the **pet**.
2. They book an **appointment** with a doctor or groomer.
3. The doctor or groomer sees the pet, records the **services performed** and marks the visit as **done**.
4. The receptionist makes the **sales order** and the **invoice**, and records the **payment**.

With the module **Pet Care Management - Owner Portal**, owners can have an account. They then see their pets online, and make, move and cancel appointments themselves.

| Role | Does |
| --- | --- |
| **Receptionist** | Owners, pets, appointments of everyone, invoices and payments |
| **Doctor** | Own appointments, services performed, health details and vaccinations |
| **Groomer** | Own appointments and services performed. Sees allergies and handling notes only |
| **Manager** | Everything a receptionist does, reads medical notes, and configures the business |

"Administrator" below means a user who can open **Settings**.

---

# Part 1: Configuration

| Step | Who | Needed for |
| --- | --- | --- |
| [1. Company](#1-company) | Administrator | Everything |
| [2. Accounting data](#2-accounting-data) | Administrator | Invoices |
| [3. Users and roles](#3-users-and-roles) | Administrator | Everything |
| [4. Emails](#4-emails) | Administrator | Reminders |
| [5. Species, breeds, colors and vaccination types](#5-species-breeds-colors-and-vaccination-types) | Manager | Pets |
| [6. Working hours and staff](#6-working-hours-and-staff) | Administrator, manager | Appointments |
| [7. Appointment types](#7-appointment-types) | Manager | Appointments |
| [8. Services and prices](#8-services-and-prices) | Manager | Invoices |
| [9. Italian taxes](#9-italian-taxes) | Administrator | Italy only |
| [10. Payment methods](#10-payment-methods) | Administrator | Payments |
| [11. Printed documents](#11-printed-documents) | Administrator | Printing |
| [12. Electronic invoicing](#12-electronic-invoicing) | Administrator | Italy only |
| [13. Online appointments](#13-online-appointments) | Administrator, manager | Owner portal only |

## 1. Company

1. Look at the company name at the top right. With more than one company, choose the one you configure, and only that one. Settings apply to that company.
2. Go to **Settings > Users & Companies > Companies** and open it.
3. Set the **Country**, address, **Tax ID** and **Email**. Reminders are sent from this address.
4. In Italy, fill in the **Codice Fiscale** and **Tax System** too.
5. Save.
6. To use the app in Italian, go to **Settings > General Settings > Languages**, choose **Add Languages** and add **Italian / Italiano**. Each user then chooses their **Language** under **My Profile > Preferences**.

## 2. Accounting data

**Do this before the first invoice. It cannot be changed afterwards.**

1. Go to **Invoicing > Configuration > Settings**.
2. Under **Fiscal Localization**, set **Package** to your country, for example **Italy**.
3. Save.

This creates the taxes and the accounts. For Italy it also creates the ENPAV tax and puts it on the veterinary services that come with the module.

## 3. Users and roles

First stop Odoo from giving every new user too much access:

1. Go to **Settings > General Settings > Permissions**.
2. Untick **Default Access Rights** and save.

Then for each person:

1. Go to **Settings > Users & Companies > Users** and create the user, with their email address.
2. With more than one company, set their **Allowed Companies** and **Default Company**.
3. On the **Access Rights** tab, under **Pet Care Management**, choose the role. A person can have more than one. A manager who also treats pets needs **Doctor** too.
4. Save. Odoo fills in the other access by itself.

For users that existed already, check that **Sales** and **Invoicing** are empty for doctors and groomers.

## 4. Emails

Owners get an email before an appointment and before a vaccination is due.

1. Go to **Settings > General Settings**, section **Emails**, tick **Use Custom Email Servers** and save.
2. Open **Outgoing Email Servers**, add your server and use **Test Connection**. Ask your email provider or system administrator for the details.
3. Go to **Settings > Pets**. **Vaccination Reminders** is the number of days before the due date. The default is 14.
4. Save.

## 5. Species, breeds, colors and vaccination types

The common ones are there. Add others in **Pets > Configuration**:

1. **Species**: add others that you handle.
2. **Breeds**: a pet cannot be registered without one. Add "Mixed or Unknown" to each species that you add. The others have it already.
3. **Colors**: every pet can have any color.
4. **Vaccination Types**: have a doctor check the list.

You can rename them all. Archive the ones you do not use: select them in the list and choose **Actions > Archive**. Do not delete them, because an update of the module creates them again. The **Archived** filter shows them.

## 6. Working hours and staff

An appointment is only accepted when the person works and is free. Odoo needs to know both.

**Working hours** (administrator)

1. Go to **Appointments > Configuration > Working Schedules**.
2. Create one with the opening hours of the clinic, and one for everyone with different hours.
3. Check the **Timezone** of each one. A wrong one shifts every appointment.

**Each doctor and groomer** (manager)

1. Go to **Appointments > Configuration > Resources** and create one:

| Field | Value |
| --- | --- |
| **Name** | The name of the person |
| **Type** | **Human** |
| **User** | Their Odoo user. It decides whose appointments they see |
| **Working Time** | Their working schedule |

2. Go to **Appointments > Combinations** and create one with that resource in it. Make one combination for each person.

For holidays and other absences, go to **Appointments > Configuration > Resource Time Off** and add one for the person, or for the whole clinic by leaving the resource empty. No appointments are possible then.

Add a second resource to a combination only if something else must be free at the same time, such as an operating room.

## 7. Appointment types

A type is a kind of visit, such as "Check-up" or "Grooming". It says how long the visit takes and who can do it. It is not what you bill: that is a service.

1. Go to **Appointments > Types** and create one:

| Field | Value | Example |
| --- | --- | --- |
| **Name** | The kind of visit | Check-up |
| **Duration** | How long it takes | 00:30 |
| **Slot duration** | Time between two possible start times | 00:30 |
| **Modifications Deadline** | For owners only. Staff can always change an appointment | 24:00 |
| **Availability Calendar** | The opening hours | Opening hours |
| **Default reminders** | Email to the owner | **Email - 1 Days** is already there |

2. Under **Resource combinations**, add everyone who does this kind of visit.
3. Save.

## 8. Services and prices

A service is what you do and bill, such as "Examination".

1. Go to **Sales > Products > Products**. These samples are there, in the category **Pet Services**:

| Service | Sample price | Veterinary |
| --- | --- | --- |
| Examination | €40 | Yes |
| Vaccination | €35 | Yes |
| Bath and Brush | €30 | No |
| Full Grooming | €50 | No |
| Nail Trim | €15 | No |

2. Set your own **Sales Price** on each one. **The sample prices are not real.**
3. Add missing services with **Product Type** set to **Service**.
4. Archive samples that you do not offer. Do not delete them: they come back when the module is updated.
5. Outside Italy, check the **Sales Taxes** of each service.

A new price is only used on new orders.

## 9. Italian taxes

Only with the module **Pet Care Management - Italy**. It does this for you:

| Subject | What happens |
| --- | --- |
| **ENPAV** | The contribution to the veterinarians' pension fund, 3%, is added to every veterinary service |
| **VAT** | 22% on all services |
| **Prices** | VAT and ENPAV are included: the owner pays the **Sales Price** |
| **Separate invoices** | A private owner who has an examination and a bath gets two invoices |
| **SdI** | Veterinary invoices to private owners are never sent to it. Other invoices can be |

**Check the rates.** Go to **Settings > Pets**, section **Italian Taxes**:

| Field | Should be |
| --- | --- |
| **VAT on Services** | 22% |
| **ENPAV** | 3.00 |

If ENPAV shows 2.00, the database was made with an earlier version. Change it to 3 and save.

**Check the services.** On each one, tick **Veterinary Service** if only a doctor can perform it. Save and look at **Sales Taxes**: a veterinary service has 22% and 3% ENPAV, any other only 22%. Do not add or remove ENPAV by hand.

Do not sell veterinary medicines yet: [the module does not handle them](https://github.com/georgegozal/Pet-Care-Management/issues/12).

## 10. Payment methods

1. Go to **Invoicing > Configuration > Journals**. **Cash** and **Bank** are there.
2. For card payments, create a journal called "Card" with the type **Bank**.

The receptionist chooses one of these for each payment. That is how you see later how an owner paid.

## 11. Printed documents

1. Go to **Settings > General Settings > Companies**, use **Configure Document Layout** and set the logo and contact details.
2. Each user who prints sets their **Timezone** under **My Profile > Preferences**.

## 12. Electronic invoicing

Italy only. Leave **Fattura Elettronica mode** on **Demo** in **Invoicing > Configuration > Settings** until the accountant has confirmed the rules. In that mode nothing is really sent. **Official cannot be undone.**

To simulate sending, tick **Allow Odoo to process invoices** there and save. The steps for going live are in [step 15 of the setup guide](setup-guide.md#15-set-up-electronic-invoicing-and-sistema-tessera-sanitaria).

## 13. Online appointments

Only with the module **Pet Care Management - Owner Portal**. Until you do this, owners with an account only see their data and cannot make appointments. They can already move and cancel those that staff made.

**What owners can book** (manager)

1. Go to **Appointments > Types** and open a type.
2. Tick **Bookable Online**, and save. Leave it off for what needs a call first, such as surgery.
3. Check the **Modifications Deadline**. With 24:00, owners can make, move and cancel an appointment until 24 hours before it.

**The limits** (administrator)

Go to **Settings > Pets**, section **Online Appointments**:

| Field | Meaning | Default |
| --- | --- | --- |
| **How Far Ahead** | Until how many days ahead owners can make an appointment | 60 |
| **Limit per Owner** | How many coming online appointments an owner can have at a time | 5 |

The invitations need the outgoing mail server of [step 4](#4-emails), and an address that owners can open from home. That is in [step 17 of the setup guide](setup-guide.md#17-set-up-the-owner-portal).

---

# Part 2: Daily work

## Register an owner

Receptionist or manager.

1. Go to **Sales > Orders > Customers** and create a contact. You can also do it while registering the pet: type the name in **Owner** and choose **Create and edit**.
2. At the top, choose **Individual** for a private person, or **Company** for a business such as a kennel. In Italy this decides how they are invoiced.
3. Fill in the name, address, phone and **Email**. Without an email address they get no reminders. With more than one language, check their **Language**: emails and printed appointments use it.
4. In Italy, fill in the **Codice Fiscale** of a private person, or the **Tax ID** of a company.
5. Save.

The button **Pets** on the contact shows all their pets.

## Give an owner an account

Receptionist or manager. Only with the owner portal. Owners cannot sign up by themselves.

1. Open the contact of the owner and check the **Email**. Each account needs an address of its own.
2. Use **Actions > Grant portal access**.
3. Use **Grant Access** next to the name. The owner gets an email with a link to choose a password. It works for 6 days.

| To do | How |
| --- | --- |
| The link is too old, or the email got lost | The same action, then **Re-Invite** |
| The owner may not log in any more | The same action, then **Revoke Access**. The contact and the pets stay |
| Several people of a company, such as a kennel, need an account | Create a contact for each person, with the kennel as their company, and invite those. They all see all pets of the kennel. Emails about its appointments go to the contact that is the **Owner** of the pet, so give the kennel an **Email** too |

### What owners see and can change

| | Owners see | Owners can change |
| --- | --- | --- |
| **Contact** | Their own | Their contact details, such as address and phone number |
| **Pets** | Photo, species, breed, sex, neutered or not, age, weight, microchip number, allergies and vaccinations | Nothing |
| **Coming appointments** | Type, time, and who it is with | Make, move and cancel them until the deadline, also those that staff made. Write messages on them |
| **Past appointments** | Also the outcome and the services performed, without prices | Only write messages |
| **Orders and invoices** | Their own, to download, and whether they are paid | Only accept or reject a quotation that you sent them |

**Owners never see medical notes, handling notes or internal notes.** They only see what belongs to them. If a pet gets a new owner, the previous one no longer sees it. Archived pets are not shown.

## Register a pet

Receptionist, doctor or manager.

1. Go to **Pets > Pets** and create one.
2. Fill in the name, **Owner**, **Species** and **Breed**. These are required.
3. Add the sex, **Neutered**, **Birth Date**, weight and a photo. The age follows from the birth date.
4. Save.

If the pet gets a new owner, change **Owner** on the pet. Coming appointments and reminders go to the new one.

If a pet has died or left, use **Actions > Archive**. Its history is kept. Only a manager can delete a pet.

## Record health details

Doctor only. Others can read some of it.

1. Open the pet, tab **Health Details**.
2. Fill in the **Microchip Number**, **Allergies**, **Handling Notes** and **Medical Notes**. Groomers see allergies and handling notes, so write there what they need to work safely.
3. For a vaccination, add a line with the type, date and doctor.
4. **Next Due Date** is filled in as one year later. Change it if the vaccine lasts longer or shorter.
5. Save.

The owner gets one email before the due date. **Reminder Sent On** shows when.

## Book an appointment

Receptionist or manager for everyone. Doctors and groomers for themselves.

1. Go to **Appointments > Appointments** and create one.
2. Choose the **Pet**. The owner is filled in.
3. Choose the **Appointment Type**.
4. Choose who it is with:
   - leave **Auto-assigned** ticked, and Odoo takes someone who is free
   - or untick it and choose the **Doctor or Groomer**
5. Choose the **Start**. The duration comes from the type.
6. Save.

The appointment is confirmed straight away and is in the calendar. If nobody is free or the clinic is closed, Odoo refuses it: choose another time.

An owner with two pets needs two appointments.

## Move or cancel an appointment

| To do | How |
| --- | --- |
| Move it | Change the **Start** and save |
| Give it to someone else | Untick **Auto-assigned**, change **Doctor or Groomer** and save |
| Take it out of the calendar until there is a new time | **Unschedule**. Later use **Schedule** to choose a time |
| Cancel it | **Cancel** |

## Follow online appointments

Only with the owner portal. An online appointment is confirmed straight away, by the same rules for working hours and free time as yours. Nobody has to approve it.

1. Go to **Appointments > Appointments**, switch from the calendar to the list at the top right, and use the filter **Online Appointments**. It finds those that owners made themselves, also when staff moved them later.
2. Open one. **Note from the Owner** says why they come, if they wrote something.

- When an owner makes, moves or cancels an appointment online, the owner and the doctor or groomer both get an email.
- Canceled appointments are archived, so the filter and the reporting leave them out.
- After the deadline the owner is told to call. Staff can still move or cancel it.
- To write to the owner, use **Send message** on the appointment. The owner reads it on the page of the appointment, and can answer there. **Log note** is only for staff.
- To see how many appointments were made online, go to **Appointments > Reporting** and group by **Online Appointment**.

## Treat or groom the pet

Doctor or groomer, on their own appointments. Receptionists and managers can do it on all.

1. Go to **Appointments > Appointments** and open the appointment.
2. Under **Services Performed**, add a line for each service, with the quantity. There are no prices here.
3. When the visit has started, use **Done**, or **No-show** if the owner did not come.

A mistake is corrected in the field **Visit Outcome**. To move or cancel an appointment that has an outcome, clear the outcome first.

## Bill the visit

Receptionist or manager.

1. Go to **Appointments > Appointments** and use the filter **To Bill**. It shows visits with services that have no order yet.
2. Open one and use **Create Sales Order**. Or select several in the list and use the same button: each owner gets one order.
3. Check the order and use **Confirm**.
4. Use **Create Invoice**, keep **Regular invoice** and create it.
5. Open the invoice, check it and use **Confirm**.

In Italy, a private owner with veterinary and other services gets **two invoices**. Confirm both.

After this the button on the appointment is **Open Sales Order**. A visit cannot be billed twice. Services are now changed on the order, not on the appointment.

For a deposit, choose a down payment in step 4. The rest is invoiced later in the same way.

## Send the invoice

1. On the confirmed invoice, use **Send**.
2. Choose how to send it, by email or as a download.
3. In Italy, **Send to Tax Agency** sends it to SdI. It is not offered on a veterinary invoice to a private owner: this is correct.
4. Use **Send**.

## Record a payment

1. On the confirmed invoice, use **Pay**.
2. Choose the **Journal**: Cash, Card or Bank.
3. Check the amount and the date, and use **Create Payment**.

With two invoices, record a payment on each one.

## Correct a mistake

| Mistake | What to do |
| --- | --- |
| Wrong service, not billed yet | Change it on the appointment |
| Wrong service, order not invoiced yet | Change it on the order |
| Order should not exist | Cancel the order. The appointment can then be billed again |
| Wrong invoice, still a draft | Change it, or delete it and create it again from the order |
| Wrong invoice, confirmed | Use **Credit Note** on it, then make a new one. If it was already sent to SdI or reported, tell the accountant first |

## Print a pet's appointments

Receptionist or manager. Open the pet and use **Print > Appointments**. Cancelled appointments are left out.

## See how the business is doing

- **Appointments > Reporting** shows appointments as a graph, table or list. Group by **Visit Outcome**, **Type**, **Doctor or Groomer** or **Start**. Doctors and groomers see only their own.
- In **Appointments > Appointments**, the filter **Outcome Not Recorded** finds visits that nobody marked as done or no-show. Check it every day.
- **Invoicing > Customers > Invoices** with the filter **Overdue** shows who still has to pay.

## Once a year: Sistema Tessera Sanitaria

Italy only. Veterinary invoices to private owners are reported by hand, by **16 March** for what was paid in the year before.

1. As a manager, go to **Invoicing > Customers > Invoices**.
2. Choose the filters **Veterinary to Private Owners** and **Posted**, and the period.
3. Select all, then **Actions > Export**, and choose the template **Sistema Tessera Sanitaria**.
4. Give the file to the accountant.

Which invoices to include, and what to check first, is in [step 15 of the setup guide](setup-guide.md#report-to-sistema-tessera-sanitaria).

## When a tax rate changes

Italy only. ENPAV becomes 4% in 2030. It does not change by itself.

1. The day before, confirm or delete all draft invoices. Drafts keep the old rate.
2. On the day itself, before the first invoice, go to **Settings > Pets > Italian Taxes**, enter the new rate and save. For VAT, choose the new one in **VAT on Services**.

| What | After the change |
| --- | --- |
| Services | Have the new rate |
| Open orders | Are invoiced with the new ENPAV, but keep their old VAT |
| Existing invoices and their credit notes | Keep the old rate |
| Prices | Stay the same. Raise them yourself if the owner should pay the difference |

---

# Part 3: Test everything

Use a test database. Log in as each role, not only as administrator: that is how you find missing access.

| | Log in as | Do | Check |
| --- | --- | --- | --- |
| 1 | Receptionist | Register an owner (**Individual**) and a dog | The owner shows 1 pet |
| 2 | Receptionist | Book a check-up with the doctor for a few minutes from now | It is **Confirmed** |
| 3 | Receptionist | Book a second one with the same doctor at the same time | Odoo refuses it |
| 4 | Doctor | Open the appointment and add **Examination** and **Bath and Brush** | They are saved. There is no button to bill |
| 5 | Doctor | Once it has started, use **Done** | **Visit Outcome** is Done |
| 6 | Doctor | Add a vaccination to the pet | The next due date is one year later |
| 7 | Groomer | Open the pet | Allergies are visible, medical notes and vaccinations are not |
| 8 | Receptionist | Use the filter **To Bill**, then **Create Sales Order** | The order has both services, €70 in total |
| 9 | Receptionist | **Confirm**, then **Create Invoice** | In Italy two invoices, elsewhere one |
| 10 | Receptionist | Confirm the invoices and use **Pay** | They are paid |
| 11 | Manager | Open **Appointments > Reporting** | The visit is counted as Done |

## Extra tests for the owner portal

Use an email address of your own for the owner, and a private window to log in as them.

| | Log in as | Do | Check |
| --- | --- | --- | --- |
| 1 | Receptionist | Use **Grant portal access** on the owner of the dog | The invitation arrives |
| 2 | Owner | Follow the link and choose a password | The dog is under **Pets**, without medical notes or handling notes |
| 3 | Owner | Use **Make an Appointment** | Only the types that are **Bookable Online** are offered |
| 4 | Owner | Choose a time of a day after tomorrow and add a note | It is confirmed, and two emails are sent: to the owner and to the doctor |
| 5 | Receptionist | Use the filter **Online Appointments** in the list of appointments | The appointment is there, with the note |
| 6 | Owner | Move the appointment, then cancel it | Both work, with an email each time |

## Extra tests for Italy

The amounts are for the sample prices.

**A private owner gets two invoices**

1. Go to **Sales** and create a quotation for a contact that is an **Individual**.
2. Add **Examination** and **Bath and Brush**.
3. Use **Confirm**, then **Create Invoice**, and create a regular invoice.
4. Check that there are two invoices:

| | Examination | Bath and Brush |
| --- | --- | --- |
| Untaxed amount | €31.84 | €24.59 |
| ENPAV 3% | €0.95 | none |
| VAT 22% | €7.21 | €5.41 |
| **Total** | **€40.00** | **€30.00** |

5. Open the Examination invoice, tab **Electronic Invoicing**. **Veterinary Invoice to a Private Owner** is ticked.

**A company gets one invoice**

Do the same for a contact that is a **Company**. There is one invoice of €70.00 with both services.

**A mixed invoice is refused**

Go to **Invoicing > Customers > Invoices** and create an invoice for the private owner with both services. Use **Confirm**. Odoo refuses, and names the service to move to another invoice.

---

# Part 4: When something is wrong

## Appointments and pets

| What you see | Why | What to do |
| --- | --- | --- |
| An appointment is refused | Outside working hours, during time off, or nobody is free | Choose another time. If the time should be possible, check the working schedule, its **Timezone** and the availability calendar of the type |
| A doctor cannot be chosen | They are not in the appointment type | Add their combination to the type |
| A doctor does not see their appointments | Their user is not on their resource | Set **User** in **Appointments > Configuration > Resources** |
| All appointments are an hour or more off | Wrong timezone | Check it on the working schedules and on the user |
| **Done** and **No-show** are missing | The appointment has not started yet, or has an outcome already | Wait, or change **Visit Outcome** |
| A pet cannot be saved | The breed is missing | Choose "Mixed or Unknown". For a species that you added yourself, add that breed first |
| Health details cannot be changed | Only doctors can | Give the user the **Doctor** role too |
| The owner got no email | No email address, no outgoing server, or booked less than a day ahead | Check the contact and [step 4](#4-emails) |

## Owner portal

| What you see | Why | What to do |
| --- | --- | --- |
| **Grant Access** is not offered | The email address is missing, not valid, or used by another user | Correct it on the contact |
| The invitation did not arrive | No outgoing server, or a wrong address | Check [step 4](#4-emails), then **Re-Invite** |
| The link in an email does not open | It leads to an address that only works inside the business | See [step 17 of the setup guide](setup-guide.md#17-set-up-the-owner-portal) |
| The owner sees no pets | The account is on another contact than the pets | Check **Owner** on the pet, and the company of the contact |
| **Make an Appointment** is missing | The owner has no pet, or no type can be booked online with someone who has a user | Check **Bookable Online**, the combinations of the type, and the **User** on their resource |
| There are no free times | Nobody works or is free between the deadline and the last day that owners can book | Check the working schedules, the **Modifications Deadline** and **How Far Ahead** |
| The owner reached the limit | They have too many coming online appointments | Make the appointment for them, or raise **Limit per Owner** |

## Billing

| What you see | Why | What to do |
| --- | --- | --- |
| **Create Sales Order** is missing | No services are recorded, or the user is not a receptionist or manager | Add the services, or check the role |
| Services on the appointment cannot be changed | There is an order already | Change them on the order |
| The price is old | The order was made before the price changed | Change it on the order |
| A user cannot choose a company | They have no access to it | Add it to their **Allowed Companies** |

## Italy

| What you see | Why | What to do |
| --- | --- | --- |
| **Italian Taxes** is not in the settings | You are in a company without the Italian accounting data | Choose the Italian company at the top right. If there is only one, do steps 1 and 2 of Part 1 |
| ENPAV is 2% | The database was made with an earlier version | Change it to 3 in **Settings > Pets > Italian Taxes** |
| A service has no VAT | It was added before the accounting data | Add 22% to its **Sales Taxes** |
| A veterinary service has no ENPAV | **Veterinary Service** is not ticked | Tick it and save |
| A private owner got one invoice for both kinds of service | The contact is a **Company** or belongs to one, or the service is not ticked as veterinary | Correct it, delete the draft invoice and create it again |
| An invoice is refused because it mixes services | It is for a private owner | Move the services it names to a separate invoice |
| A down payment is refused because of ENPAV | The order is from before the service was ticked as veterinary | Delete the line on the order and add it again |
| **Send to Tax Agency** is not offered | It is a veterinary invoice to a private owner | Nothing: this is correct |

---

# Ask the accountant

For Italy, go through the [questions for the accountant](setup-guide.md#18-ask-your-accountant-before-going-live) before the first real invoice.
