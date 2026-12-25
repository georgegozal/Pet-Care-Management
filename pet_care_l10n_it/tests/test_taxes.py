from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged

from .common import ItalianCase


@tagged("post_install", "-at_install")
class TestTaxes(ItalianCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.examination = cls._new_service("Check", 40, is_veterinary=True)
        cls.bath = cls._new_service("Bath", 30)

    # What the owner pays

    def test_veterinary_service_costs_its_price(self):
        invoice = self._invoice(self.examination)
        self.assertEqual(invoice.amount_total, 40)
        # 40 / 1.02 / 1.22 = 32.14, and VAT is also due on the ENPAV.
        self.assertEqual(self._taxes(invoice), {2: 0.64, 22: 7.21})
        self.assertEqual(invoice.amount_untaxed, 32.15)

    def test_other_service_costs_its_price(self):
        invoice = self._invoice(self.bath)
        self.assertEqual(invoice.amount_total, 30)
        self.assertEqual(self._taxes(invoice), {22: 5.41})
        self.assertEqual(invoice.amount_untaxed, 24.59)

    def test_order_shows_what_the_owner_pays(self):
        order = self._sell(self.examination, self.bath)
        self.assertEqual(order.order_line.mapped("price_total"), [40, 30])
        self.assertEqual(order.amount_total, 70)

    def test_totals_are_exact_for_any_price(self):
        for price in (0.99, 15, 33.33, 35, 49.9, 50, 127.35):
            veterinary = self._new_service("Visit", price, is_veterinary=True)
            other = self._new_service("Grooming", price)
            for services, total in (
                (veterinary, price),
                (veterinary | self.examination, price + 40),
                (veterinary | other | self.bath, price * 2 + 30),
            ):
                # On the order: they will not always share an invoice.
                with self.subTest(price=price, services=len(services)):
                    self.assertAlmostEqual(self._sell(*services).amount_total, total)
            self.assertAlmostEqual(self._invoice(veterinary).amount_total, price)
            self.assertAlmostEqual(self._invoice(other).amount_total, price)

    def test_quantity(self):
        order = self._sell(self.examination)
        order.order_line.product_uom_qty = 3
        self.assertEqual(order.amount_total, 120)

    # Which services have ENPAV

    def test_marking_a_service_changes_its_taxes(self):
        self.bath.is_veterinary = True
        invoice = self._invoice(self.bath)
        self.assertEqual(invoice.amount_total, 30)
        self.assertEqual(self._taxes(invoice).keys(), {2, 22})
        self.bath.is_veterinary = False
        self.assertEqual(self._taxes(self._invoice(self.bath)).keys(), {22})

    def test_enpav_follows_the_marker_whatever_taxes_are_chosen(self):
        enpav = self.company.l10n_it_enpav_tax_id
        self.examination.taxes_id -= enpav
        self.assertIn(enpav, self.examination.taxes_id)
        self.bath.taxes_id |= enpav
        self.assertNotIn(enpav, self.bath.taxes_id)

    def test_archived_enpav_tax(self):
        self.company.l10n_it_enpav_tax_id.active = False
        self.examination.is_veterinary = False
        self.examination.is_veterinary = True

    def test_only_services_are_veterinary(self):
        with Form(self.examination.product_tmpl_id.with_user(self.manager)) as form:
            form.type = "consu"
        self.assertFalse(self.examination.is_veterinary)
        self.assertEqual(self.examination.taxes_id.mapped("amount"), [22])

    def test_enpav_uses_the_pension_fund_type_of_odoo(self):
        enpav = self._enpav(self.examination)
        self.assertEqual(enpav.l10n_it_pension_fund_type, "TC11")

    # Accounting data loaded after the module, as the setup guide says

    def test_sample_services_have_their_taxes(self):
        for name, rates in (
            ("examination", [2, 22]),
            ("vaccination", [2, 22]),
            ("bath", [22]),
            ("full_grooming", [22]),
            ("nail_trim", [22]),
        ):
            with self.subTest(service=name):
                service = self.env.ref(f"pet_care_management.service_{name}")
                self.assertCountEqual(service.taxes_id.mapped("amount"), rates)

    # Settings

    def _change_settings(self, **values):
        self.env["res.config.settings"].create(values).execute()

    def test_new_enpav_rate(self):
        before = self._invoice(self.examination)
        self._change_settings(l10n_it_enpav_rate=3)
        after = self._invoice(self.examination)
        self.assertEqual(after.amount_total, 40)
        self.assertEqual(self._taxes(after), {3: 0.95, 22: 7.21})
        self.assertEqual(self._taxes(self._invoice(self.bath)), {22: 5.41})
        new = self._new_service("Surgery", 100, is_veterinary=True)
        self.assertEqual(self._taxes(self._invoice(new)).keys(), {3, 22})
        # A credit note must take back what was invoiced.
        credit = before._reverse_moves()
        credit.action_post()
        self.assertEqual(self._taxes(credit), {2: 0.64, 22: 7.21})

    # ENPAV follows the date of the invoice, not that of the order

    def _down_payment(self, order):
        self.env["sale.advance.payment.inv"].with_user(self.receptionist).create(
            {
                "sale_order_ids": order.ids,
                "advance_payment_method": "percentage",
                "amount": 50,
            }
        ).create_invoices()
        return order.invoice_ids

    def test_order_from_before_the_new_enpav_rate(self):
        order = self._sell(self.examination, self.bath)
        locked = self._sell(self.examination)
        locked.action_lock()
        self._change_settings(l10n_it_enpav_rate=3)
        for one in (order, locked):
            with self.subTest(locked=one.locked):
                was_locked = one.locked
                invoice = one._create_invoices().filtered("is_private_veterinary")
                invoice.action_post()
                self.assertEqual(invoice.amount_total, 40)
                self.assertEqual(self._taxes(invoice), {3: 0.95, 22: 7.21})
                self.assertEqual(one.locked, was_locked)
        self.assertEqual(order.amount_total, 70)

    def test_new_enpav_rate_after_a_down_payment(self):
        order = self._sell(self.examination)
        down = self._down_payment(order)
        down.action_post()
        self._change_settings(l10n_it_enpav_rate=3)
        final = order._create_invoices(final=True)
        final.action_post()
        self.assertEqual(down.amount_total, 20)
        self.assertEqual(final.amount_total, 20)
        # What was paid is taken off with the rate that it was invoiced with.
        self.assertEqual(self._taxes(final)[2], -self._taxes(down)[2])
        self.assertEqual(self._taxes(final)[3], 0.95)

    def test_down_payment_after_the_new_enpav_rate(self):
        order = self._sell(self.examination)
        self._change_settings(l10n_it_enpav_rate=3)
        down = self._down_payment(order)
        down.action_post()
        self.assertEqual(self._taxes(down).keys(), {3, 22})
        final = order._create_invoices(final=True)
        self.assertEqual(self._taxes(final).keys(), {3, 22})
        self.assertEqual(final.amount_total, 20)

    def test_invoiced_services_keep_their_enpav_rate(self):
        order = self._sell(self.examination)
        order._create_invoices().action_post()
        self._change_settings(l10n_it_enpav_rate=3)
        order.order_line.product_uom_qty = 0
        credit = order._create_invoices(final=True)
        self.assertEqual(credit.move_type, "out_refund")
        self.assertEqual(self._taxes(credit), {2: 0.64, 22: 7.21})

    def test_new_enpav_rate_ignores_a_tax_that_is_calculated_differently(self):
        for number, name in enumerate(("Pension fund", "3% ENPAV")):
            rate = 3 + number
            with self.subTest(name=name):
                # Added in the Taxes menu, with what Odoo fills in there.
                by_hand = self.env["account.tax"].create(
                    {
                        "name": name.replace("3", str(rate)),
                        "amount": rate,
                        "type_tax_use": "sale",
                        "l10n_it_pension_fund_type": "TC11",
                    }
                )
                self._change_settings(l10n_it_enpav_rate=rate)
                self.assertNotEqual(self._enpav(self.examination), by_hand)
                invoice = self._invoice(self.examination)
                self.assertEqual(invoice.amount_total, 40)
                self.assertEqual(self._taxes(invoice)[22], 7.21)

    def test_enpav_rate_can_be_changed_back(self):
        enpav = self.company.l10n_it_enpav_tax_id
        self._change_settings(l10n_it_enpav_rate=3)
        self._change_settings(l10n_it_enpav_rate=2)
        self.assertEqual(self.company.l10n_it_enpav_tax_id, enpav)
        self.assertCountEqual(self.examination.taxes_id.mapped("amount"), [2, 22])

    def test_branches_share_the_enpav_of_their_company(self):
        self._change_settings(l10n_it_enpav_rate=3)
        branch = self.env["res.company"].create(
            {"name": "Branch", "parent_id": self.company.id}
        )
        self.env["account.chart.template"].try_loading(
            "it", company=branch, install_demo=False
        )
        new = self._new_service("Surgery", 100, is_veterinary=True)
        for service in (self.examination, new):
            enpav = self._enpav(service)
            self.assertEqual(enpav.mapped("amount"), [3])
        self.env["res.config.settings"].with_company(branch).create(
            {"l10n_it_enpav_rate": 4}
        ).execute()
        enpav = self._enpav(self.examination)
        self.assertEqual(enpav.mapped("amount"), [4])

    def test_enpav_rate_must_make_sense(self):
        for rate in (0, -2, 100):
            with self.subTest(rate=rate), self.assertRaises(ValidationError):
                self._change_settings(l10n_it_enpav_rate=rate)

    def test_new_vat(self):
        reduced = self.env["account.chart.template"].ref("10v")
        exempt = self._new_service("Course", 10)
        exempt.taxes_id = False
        self._change_settings(sale_tax_id=reduced.id)
        for service, rates in ((self.examination, {2, 10}), (self.bath, {10})):
            invoice = self._invoice(service)
            self.assertEqual(invoice.amount_total, service.list_price)
            self.assertEqual(self._taxes(invoice).keys(), rates)
        # It had no VAT, so there is none to replace.
        self.assertFalse(exempt.taxes_id)

    def test_unrelated_settings_leave_the_taxes_alone(self):
        self.bath.taxes_id = self.env["account.chart.template"].ref("10v")
        enpav = self.company.l10n_it_enpav_tax_id
        self._change_settings(vaccination_reminder_days=20)
        self.assertEqual(self.bath.taxes_id.mapped("amount"), [10])
        self.assertEqual(self.company.l10n_it_enpav_tax_id, enpav)
