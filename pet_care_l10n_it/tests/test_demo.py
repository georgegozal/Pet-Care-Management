from odoo.tests import TransactionCase, tagged

from .common import taxes_by_rate


@tagged("-standard", "pet_care_demo", "post_install", "-at_install")
class TestDemo(TransactionCase):
    """The invoices in the demo. Only runs on a database with demo data."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = cls.env["res.users"].search([("login", "=", "demo_receptionist")])
        cls.env = cls.env(user=user)
        cls.invoices = cls.env["account.move"].search(
            [("move_type", "=", "out_invoice")]
        )

    def test_one_visit_is_still_to_bill(self):
        done = self.env["resource.booking"].search([("outcome", "=", "done")])
        self.assertTrue(all(one.service_ids for one in done))
        self.assertEqual(len(done.filtered(lambda one: not one.sale_order_id)), 1)

    def test_the_visit_that_is_left_is_billed_with_the_same_taxes(self):
        visit = self.env["resource.booking"].search(
            [("outcome", "=", "done"), ("sale_order_line_id", "=", False)]
        )
        visit.action_bill()
        visit.sale_order_id.action_confirm()
        invoice = visit.sale_order_id._create_invoices()
        self.assertEqual(invoice.amount_total, 35)
        self.assertEqual(invoice.amount_untaxed, 27.85)
        self.assertEqual(taxes_by_rate(invoice), {3: 0.84, 22: 6.31})

    def test_some_invoices_are_paid_and_some_are_not(self):
        self.assertEqual(set(self.invoices.mapped("state")), {"posted"})
        self.assertEqual(
            set(self.invoices.mapped("payment_state")) - {"in_payment"},
            {"paid", "not_paid"},
        )

    def test_private_owner_pays_enpav_and_vat_for_an_examination(self):
        # The worked example in step 8 of the setup guide.
        examination = self.invoices.filtered(
            lambda one: one.is_private_veterinary and one.amount_total == 40
        )[:1]
        self.assertEqual(examination.amount_untaxed, 31.84)
        self.assertEqual(taxes_by_rate(examination), {3: 0.95, 22: 7.21})

    def test_grooming_has_vat_only(self):
        grooming = self.invoices.filtered(
            lambda one: one.amount_total == 50 and not one.is_private_veterinary
        )[:1]
        self.assertEqual(taxes_by_rate(grooming), {22: 9.02})

    def test_one_visit_gave_a_private_owner_two_invoices(self):
        orders = self.invoices.line_ids.sale_line_ids.order_id
        self.assertIn(2, orders.mapped("invoice_count"))

    def test_the_company_gets_one_invoice_for_both_kinds_of_service(self):
        invoice = self.invoices.filtered(lambda one: one.partner_id.is_company)
        self.assertEqual(len(invoice), 1)
        self.assertEqual(
            set(invoice.invoice_line_ids.product_id.mapped("is_veterinary")),
            {True, False},
        )
