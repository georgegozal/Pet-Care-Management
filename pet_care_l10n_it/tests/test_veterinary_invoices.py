from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.account_edi_proxy_client.models.account_edi_proxy_user import (
    AccountEdiProxyClientUser,
)
from odoo.addons.l10n_it_edi.models.account_move import AccountMove

from .common import ItalianCase


@tagged("post_install", "-at_install")
class TestVeterinaryInvoices(ItalianCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        address = {
            "street": "Via Roma 1",
            "zip": "20121",
            "city": "Milano",
            "country_id": cls.env.ref("base.it").id,
        }
        cls.company.write(
            {
                **address,
                "vat": "IT01234560157",
                "l10n_it_codice_fiscale": "01234560157",
                "l10n_it_tax_system": "RF01",
            }
        )
        # Demo mode registers without contacting anyone.
        cls.env["account_edi_proxy_client.user"]._register_proxy_user(
            cls.company, "l10n_it_edi", "demo"
        )
        cls.owner.write(
            {
                **address,
                "email": "owner@example.com",
                "l10n_it_codice_fiscale": "MRTMTT91D08F205J",
            }
        )
        cls.kennel = cls.env["res.partner"].create(
            {
                **address,
                "name": "Kennel",
                "is_company": True,
                "vat": "IT00465840031",
                "email": "kennel@example.com",
            }
        )
        cls.examination = cls._new_service("Check", 40, is_veterinary=True)
        cls.bath = cls._new_service("Bath", 30)

    def setUp(self):
        super().setUp()
        self.sent = self.env["account.move"]

        def upload(move, files):
            self.sent |= move
            return {file["filename"]: {"id_transaction": "test"} for file in files}

        self.startPatcher(patch.object(AccountMove, "_l10n_it_edi_upload", upload))
        # Nothing may reach SdI, not even by another way than the one above.
        self.startPatcher(
            patch.object(
                AccountEdiProxyClientUser,
                "_make_request",
                side_effect=AssertionError("A test contacted SdI"),
            )
        )

    def _by_hand(self, *services, owner=None, **values):
        """A draft that the receptionist makes without an order."""
        return (
            self.env["account.move"]
            .with_user(self.receptionist)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": (owner or self.owner).id,
                    "invoice_line_ids": [
                        Command.create({"product_id": service.id})
                        for service in services
                    ],
                    **values,
                }
            )
        )

    def _posted(self, *services, owner=None):
        invoice = self._by_hand(*services, owner=owner)
        invoice.action_post()
        return invoice

    def _services(self, invoices):
        return [invoice.invoice_line_ids.product_id for invoice in invoices]

    # Separate invoices

    def test_mixed_order_of_a_private_owner_gives_two_invoices(self):
        order = self._sell(self.examination, self.bath)
        invoices = order._create_invoices()
        self.assertCountEqual(self._services(invoices), [self.examination, self.bath])
        self.assertCountEqual(invoices.mapped("amount_total"), [40, 30])
        self.assertEqual(order.invoice_ids, invoices)
        self.assertEqual(order.invoice_status, "invoiced")
        self.assertEqual(set(invoices.mapped("invoice_origin")), {order.name})
        invoices.action_post()

    def test_one_kind_of_service_gives_one_invoice(self):
        for service in (self.examination, self.bath):
            with self.subTest(service=service.name):
                self.assertEqual(len(self._sell(service)._create_invoices()), 1)

    def test_mixed_order_of_a_company_gives_one_invoice(self):
        order = self._sell(self.examination, self.bath, owner=self.kennel)
        invoice = order._create_invoices()
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.amount_total, 70)
        invoice.action_post()

    def test_contact_of_a_company_is_billed_as_the_company(self):
        contact = self.env["res.partner"].create(
            {"name": "Contact", "parent_id": self.kennel.id}
        )
        order = self._sell(self.examination, self.bath, owner=contact)
        self.assertEqual(len(order._create_invoices()), 1)

    def test_orders_invoiced_together(self):
        orders = self._sell(self.examination, self.bath) | self._sell(
            self.examination
        )
        orders |= self._sell(self.examination, self.bath, owner=self.kennel)
        invoices = orders._create_invoices()
        private = invoices.filtered(lambda one: one.partner_id == self.owner)
        self.assertCountEqual(private.mapped("amount_total"), [80, 30])
        self.assertEqual((invoices - private).amount_total, 70)

    def test_sections_and_notes_stay_with_their_services(self):
        order = (
            self.env["sale.order"]
            .with_user(self.receptionist)
            .create(
                {
                    "partner_id": self.owner.id,
                    "order_line": [
                        Command.create({"display_type": "line_section", "name": "Rex"}),
                        Command.create({"product_id": self.examination.id}),
                        Command.create({"display_type": "line_note", "name": "Calm"}),
                        Command.create({"product_id": self.bath.id}),
                        Command.create(
                            {"display_type": "line_section", "name": "Bella"}
                        ),
                        Command.create({"product_id": self.bath.id}),
                    ],
                }
            )
        )
        order.action_confirm()
        invoices = order._create_invoices().sorted("amount_total")
        self.assertEqual(
            [invoice.invoice_line_ids.mapped("name") for invoice in invoices],
            [["Rex", "Check", "Calm"], ["Rex", "Bath", "Bella", "Bath"]],
        )

    def test_down_payment_and_the_rest(self):
        for method, values, paid, rest in (
            ("percentage", {"amount": 50}, [20, 15], [20, 15]),
            ("fixed", {"fixed_amount": 35.01}, [20.01, 15], [19.99, 15]),
        ):
            with self.subTest(method=method):
                order = self._sell(self.examination, self.bath)
                wizard = self.env["sale.advance.payment.inv"].with_user(
                    self.receptionist
                )
                wizard.create(
                    {
                        "sale_order_ids": order.ids,
                        "advance_payment_method": method,
                        **values,
                    }
                ).create_invoices()
                down = order.invoice_ids
                self.assertCountEqual(down.mapped("amount_total"), paid)
                down.action_post()
                wizard.create({"sale_order_ids": order.ids}).create_invoices()
                final = order.invoice_ids - down
                self.assertCountEqual(final.mapped("amount_total"), rest)
                final.action_post()
                # Those have no service to tell what they are for.
                self.assertEqual(
                    sorted(order.invoice_ids.mapped("is_private_veterinary")),
                    [False, False, True, True],
                )

    def test_down_payment_needs_enpav_on_veterinary_services(self):
        # Ordered before it was marked: the order keeps its old taxes.
        surgery = self._new_service("Surgery", 90)
        orders = [self._sell(surgery), self._sell(surgery, self.bath)]
        company = self._sell(surgery, owner=self.kennel)
        surgery.is_veterinary = True
        for order in [*orders, company]:
            wizard = (
                self.env["sale.advance.payment.inv"]
                .with_user(self.receptionist)
                .create(
                    {
                        "sale_order_ids": order.ids,
                        "advance_payment_method": "percentage",
                        "amount": 50,
                    }
                )
            )
            with self.subTest(owner=order.partner_id.name):
                if order == company:
                    wizard.create_invoices()
                    self.assertEqual(order.invoice_ids.amount_total, 45)
                else:
                    with self.assertRaisesRegex(UserError, "(?s)ENPAV.*Surgery"):
                        wizard.create_invoices()
        # Without a down payment the service itself tells what it is.
        invoices = orders[1]._create_invoices()
        self.assertCountEqual(self._services(invoices), [surgery, self.bath])

    def test_notes_of_a_section_stay_in_it(self):
        order = self._sell(self.examination)
        order.order_line = [
            Command.create({"display_type": "line_section", "name": "Grooming"}),
            Command.create({"display_type": "line_note", "name": "Short"}),
            Command.create({"product_id": self.bath.id}),
            Command.create({"display_type": "line_section", "name": "Remarks"}),
            Command.create({"display_type": "line_note", "name": "Thanks"}),
        ]
        names = [
            invoice.invoice_line_ids.mapped("name")
            for invoice in order._create_invoices().sorted("amount_total")
        ]
        self.assertEqual(names[1], ["Check"])
        self.assertEqual(names[0][:3], ["Grooming", "Short", "Bath"])
        self.assertIn("Thanks", names[0])

    # Refusal

    def test_mixed_invoice_of_a_private_owner_is_refused(self):
        invoice = self._by_hand(self.examination, self.bath)
        with self.assertRaisesRegex(UserError, "(?s)separate invoice.*Bath"):
            invoice.action_post()
        self.assertEqual(invoice.state, "draft")
        invoice.invoice_line_ids[1].unlink()
        invoice.action_post()
        self.assertEqual(invoice.state, "posted")

    def test_other_mixed_or_separate_invoices_are_accepted(self):
        for services, owner in (
            ([self.examination, self.bath], self.kennel),
            ([self.examination], self.owner),
            ([self.bath], self.owner),
        ):
            with self.subTest(owner=owner.name, services=len(services)):
                self.assertEqual(self._posted(*services, owner=owner).state, "posted")

    def test_service_marked_after_the_draft_was_made(self):
        invoice = self._by_hand(self.examination, self.bath)
        other = self._new_service("Surgery", 90)
        late = self._by_hand(other)
        other.is_veterinary = True
        late.action_post()
        self.assertTrue(late.is_private_veterinary)
        self.bath.is_veterinary = True
        invoice.action_post()

    def test_invoice_keeps_its_kind_when_things_change_later(self):
        invoice = self._posted(self.examination)
        other = self._posted(self.bath)
        self.examination.is_veterinary = False
        self.bath.is_veterinary = True
        self.owner.is_company = True
        for one, expected in ((invoice, True), (other, False)):
            credit = one._reverse_moves()
            credit.action_post()
            self.assertEqual(one.is_private_veterinary, expected)
            self.assertEqual(credit.is_private_veterinary, expected)

    # SdI

    def _send_with_wizard(self, invoice, **values):
        wizard = (
            self.env["account.move.send.wizard"]
            .with_user(self.receptionist)
            .create({"move_id": invoice.id, "sending_methods": ["manual"], **values})
        )
        wizard.action_send_and_print()

    def _send_in_batch(self, invoices):
        self.env["account.move.send.batch.wizard"].with_user(self.receptionist).create(
            {"move_ids": invoices.ids}
        ).action_send_and_print()
        self.env["account.move"]._cron_account_move_send()

    def test_veterinary_invoice_is_not_sent_with_the_wizard(self):
        invoice = self._posted(self.examination)
        self._send_with_wizard(invoice)
        self.assertFalse(self.sent)
        self.assertFalse(invoice.l10n_it_edi_attachment_id)
        # The owner still gets the invoice itself.
        self.assertTrue(invoice.invoice_pdf_report_id)

    def test_veterinary_invoice_is_not_sent_when_forced(self):
        invoice = self._posted(self.examination)
        with self.assertRaisesRegex(UserError, "Sistema Tessera Sanitaria"):
            self.env["account.move.send"]._generate_and_send_invoices(
                invoice, sending_methods=["manual"], extra_edis={"it_edi_send"}
            )
        self.assertFalse(self.sent)

    def test_veterinary_invoice_is_not_sent_with_an_existing_file(self):
        invoice = self._posted(self.examination)
        self.env["ir.attachment"].create(
            # Made before the service was marked, or by another module.
            invoice.sudo()._l10n_it_edi_get_attachment_values(pdf_values=None)
        )
        invoice.invalidate_recordset()
        with self.assertRaisesRegex(UserError, "Sistema Tessera Sanitaria"):
            self.env["account.move.send"]._generate_and_send_invoices(
                invoice, sending_methods=["manual"], extra_edis={"it_edi_send"}
            )
        self.assertFalse(self.sent)

    def test_veterinary_invoice_is_not_sent_with_the_button(self):
        invoice = self._posted(self.examination)
        invoice.with_user(self.receptionist).action_l10n_it_edi_send()
        self.assertFalse(self.sent)
        self.assertIn("Sistema Tessera Sanitaria", invoice.l10n_it_edi_header)

    def test_batch_sends_only_what_it_may(self):
        veterinary = self._posted(self.examination)
        other = self._posted(self.bath)
        company = self._posted(self.examination, self.bath, owner=self.kennel)
        self._send_in_batch(veterinary | other | company)
        self.assertEqual(self.sent, other | company)
        self.assertFalse(veterinary.l10n_it_edi_state)
        self.assertTrue(veterinary.is_move_sent)

    def test_other_invoices_are_sent_with_the_wizard(self):
        for services, owner in (
            ([self.bath], self.owner),
            ([self.examination], self.kennel),
            ([self.examination, self.bath], self.kennel),
        ):
            with self.subTest(owner=owner.name, services=len(services)):
                invoice = self._posted(*services, owner=owner)
                self._send_with_wizard(invoice)
                self.assertIn(invoice, self.sent)
                self.assertEqual(invoice.l10n_it_edi_state, "processing")

    def test_credit_note_follows_its_invoice(self):
        for service, may_send in ((self.examination, False), (self.bath, True)):
            with self.subTest(service=service.name):
                credit = self._posted(service)._reverse_moves()
                credit.action_post()
                self._send_with_wizard(credit)
                self.assertEqual(credit in self.sent, may_send)

    def test_service_added_to_a_credit_note(self):
        for invoiced, added, refused in (
            (self.bath, self.examination, True),
            (self.examination, self.bath, True),
            (self.bath, self.bath, False),
        ):
            with self.subTest(invoiced=invoiced.name, added=added.name):
                credit = self._posted(invoiced)._reverse_moves()
                credit.invoice_line_ids = [Command.create({"product_id": added.id})]
                if refused:
                    with self.assertRaisesRegex(UserError, "separate"):
                        credit.action_post()
                else:
                    credit.action_post()
        credit = self._posted(self.bath)._reverse_moves()
        credit.invoice_line_ids = [
            Command.clear(),
            Command.create({"product_id": self.examination.id}),
        ]
        credit.action_post()
        self.assertTrue(credit.is_private_veterinary)

    # Sistema Tessera Sanitaria

    def test_filter_finds_only_veterinary_invoices_to_private_owners(self):
        veterinary = self._posted(self.examination)
        others = self._posted(self.bath) | self._posted(
            self.examination, owner=self.kennel
        )
        found = (
            self.env["account.move"]
            .with_user(self.manager)
            .search([("is_private_veterinary", "=", True)])
        )
        self.assertIn(veterinary, found)
        self.assertFalse(others & found)

    def test_export_has_what_the_accountant_needs(self):
        invoice = self._by_hand(self.examination, invoice_date="2026-03-02")
        invoice.action_post()
        cash = self.env["account.journal"].search(
            [("type", "=", "cash"), ("company_id", "=", self.company.id)], limit=1
        )
        self.env["account.payment.register"].with_user(self.receptionist).with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({"journal_id": cash.id, "payment_date": "2026-03-05"})._create_payments()

        # A payment can be for several invoices, so its amount would mislead.
        self.assertTrue(self.manager.has_group("base.group_allow_export"))
        template = self.env.ref("pet_care_l10n_it.export_tessera_sanitaria")
        self.assertEqual(template.resource, "account.move")
        names = template.with_user(self.manager).export_fields.mapped("name")
        # Like the export dialog does, unless the file is meant for importing.
        rows = (
            invoice.with_user(self.manager)
            .with_context(import_compat=False)
            .export_data(names)["datas"]
        )
        self.assertEqual(len(rows), 1)
        row = {
            name: str(value) for name, value in zip(names, rows[0], strict=True)
        }
        for name, expected in {
            "name": invoice.name,
            "invoice_date": "2026-03-02",
            "commercial_partner_id/l10n_it_codice_fiscale": "MRTMTT91D08F205J",
            "amount_total_signed": "40.0",
            "invoice_line_ids/price_total": "40.0",
            "invoice_line_ids/l10n_it_vat_rate": "22%",
            "reconciled_payment_ids/date": "2026-03-05",
            "reconciled_payment_ids/journal_id": cash.display_name,
            "amount_residual_signed": "0.0",
        }.items():
            with self.subTest(field=name):
                self.assertEqual(row[name], expected)
