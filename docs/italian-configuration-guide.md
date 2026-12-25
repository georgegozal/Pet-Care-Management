# Configuring Pet Care Management for Italy

For the person who configures Odoo: an analyst, a consultant or the manager of the clinic. Everything is done on the screen, without code. Follow the steps in order. It takes about half an hour.

You need Odoo with the module **Pet Care Management - Italy** installed, and a user who is an administrator. To install it, and to set up staff, pets and appointments, see the [setup guide](setup-guide.md).

## What the module does for you

| Subject | What happens |
| --- | --- |
| **ENPAV** | The contribution to the veterinarians' pension fund, 3%, is added to every veterinary service |
| **VAT** | 22% on all services, included in the price |
| **Separate invoices** | A private owner who has an examination and a bath gets two invoices |
| **SdI** | Veterinary invoices to private owners are never sent to it. Other invoices can be |

You do not create any tax yourself. They come with step 2.

## Step 1: Set the country of the company

1. Look at the company name at the top right. With more than one company, choose the Italian one, and only that one.
2. Go to **Settings > Users & Companies > Companies** and open it.
3. Set **Country** to **Italy**. Fill in the address, **Tax ID**, **Codice Fiscale** and **Tax System** too: electronic invoices need them.
4. Save.

## Step 2: Choose the Italian accounting data

**Do this before the first invoice. It cannot be changed afterwards.**

1. Go to **Invoicing > Configuration > Settings**.
2. Under **Fiscal Localization**, set **Package** to **Italy**.
3. Save.

This creates the Italian taxes and the 3% ENPAV, and puts them on the services that come with the module.

## Step 3: Check the rates

Go to **Settings > Pets**, section **Italian Taxes**.

| Field | Should be |
| --- | --- |
| **VAT on Services** | 22% |
| **ENPAV** | 3.00 |

If ENPAV shows 2.00, the database was made with an earlier version of the module. Change it to 3 and save.

## Step 4: Check the services

1. Go to **Sales > Products > Products** and open each service.
2. Set the **Sales Price** to what the owner pays in total. VAT and ENPAV are already in it.
3. Tick **Veterinary Service** if only a doctor can perform it, such as a visit, a vaccination or surgery. Leave it empty for grooming.
4. Save, and look at **Sales Taxes**:

| Kind of service | Sales Taxes |
| --- | --- |
| Veterinary | 22% and 3% ENPAV |
| Other | 22% |

Do not add or remove ENPAV by hand. It follows **Veterinary Service**.

Do not sell veterinary medicines yet: [the module does not handle them](https://github.com/georgegozal/Pet-Care-Management/issues/12).

## Step 5: Check the owners

On each contact, choose at the top:

- **Individual** for a private owner. Fill in the **Codice Fiscale**.
- **Company** for a business, such as a kennel. Fill in the **Tax ID**.

This decides which rules apply, so check it before you invoice. An individual whose contact belongs to a company is billed as that company.

## Step 6: Test it

Use a test database, or do this before going live. The amounts are for the sample prices, €40 and €30.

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

## Step 7: Electronic invoicing

Leave **Fattura Elettronica mode** on **Demo** in **Invoicing > Configuration > Settings** until the accountant has confirmed the rules. In that mode nothing is really sent. **Official** cannot be undone.

The steps for going live, and for the yearly report to Sistema Tessera Sanitaria, are in [step 13 of the setup guide](setup-guide.md#13-set-up-electronic-invoicing-and-sistema-tessera-sanitaria).

## When a rate changes

ENPAV becomes 4% in 2030. It does not change by itself.

1. The day before, confirm or delete all draft invoices. Drafts keep the old rate.
2. On the day itself, before the first invoice, go to **Settings > Pets > Italian Taxes**, enter the new rate and save.

| What | After the change |
| --- | --- |
| Services | Have the new rate |
| Open orders | Are invoiced with the new ENPAV, but keep their old VAT |
| Existing invoices and their credit notes | Keep the old rate |
| Prices | Stay the same. Raise them yourself if the owner should pay the difference |

For a new VAT rate, choose it in **VAT on Services** in the same place.

## When something is wrong

| What you see | Why | What to do |
| --- | --- | --- |
| **Italian Taxes** is not in the settings | You are in a company without the Italian accounting data | Choose the Italian company at the top right. If there is only one, do steps 1 and 2 |
| ENPAV is 2% | The database was made with an earlier version | Do step 3 |
| A service has no VAT | It was added before step 2 | Add 22% to its **Sales Taxes** |
| A veterinary service has no ENPAV | **Veterinary Service** is not ticked | Tick it and save |
| A private owner got one invoice for both kinds of service | The contact is a **Company** or belongs to one, or the service is not ticked as veterinary | Correct it, delete the draft invoice and create it again |
| An invoice is refused because it mixes services | It is for a private owner | Move the services it names to a separate invoice |
| A down payment is refused because of ENPAV | The order is from before the service was ticked as veterinary | Delete the line on the order and add it again |
| **Send to Tax Agency** is not offered | It is a veterinary invoice to a private owner | Nothing: this is correct |
| A user cannot choose the Italian company | They have no access to it | In **Settings > Users & Companies > Users**, add it to their **Allowed Companies** |

## Ask the accountant

Before the first real invoice, have the accountant confirm:

- that veterinary invoices to private owners stay out of SdI
- the VAT on grooming, and that its invoices go through SdI
- the ENPAV rate and the VAT on veterinary services
- that the clinic charges VAT. The module is not made for the **forfettario** tax regime.
