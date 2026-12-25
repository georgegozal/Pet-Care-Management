from odoo.tests import tagged

from .common import PortalCase


@tagged("post_install", "-at_install")
class TestInvoices(PortalCase):
    """Odoo's own invoice pages, with the accounts and roles of this module."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up_accounting()
        cls.service = cls.env["product.product"].create(
            {"name": "Nail trim", "type": "service", "list_price": 40, "taxes_id": False}
        )
        cls.invoice = cls._invoice(cls.owner)
        cls.kennel_invoice = cls._invoice(cls.kennel)

    @classmethod
    def _invoice(cls, owner):
        """The posted invoice of a receptionist."""
        order = (
            cls.env["sale.order"]
            .with_user(cls.receptionist)
            .create(
                {
                    "partner_id": owner.id,
                    "order_line": [(0, 0, {"product_id": cls.service.id})],
                }
            )
        )
        order.action_confirm()
        invoice = order._create_invoices()
        invoice.action_post()
        return invoice

    def _pay(self, invoice):
        self.env["account.payment.register"].with_user(self.receptionist).with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({})._create_payments()

    def _url(self, invoice):
        return f"/my/invoices/{invoice.id}"

    def test_owner_sees_their_invoices_and_whether_they_are_paid(self):
        text = self._text("/my/invoices", self.owner_user)
        self.assertIn(self.invoice.name, text)
        self.assertNotIn(self.kennel_invoice.name, text)
        self.assertIn("Waiting for Payment", text)
        self._pay(self.invoice)
        text = self._text("/my/invoices", self.owner_user)
        self.assertIn("Paid", text)
        self.assertNotIn("Waiting for Payment", text)
        page = self._open(f"{self._url(self.invoice)}?report_type=html", self.owner_user)
        self.assertIn("Nail trim", page.text)

    def test_owner_downloads_their_invoice(self):
        url = f"{self._url(self.invoice)}?report_type=pdf&download=true"
        response = self._open(url, self.owner_user)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertTrue(response.content)

    def test_draft_is_not_shown(self):
        self.invoice.button_draft()
        page = self._open(self._url(self.invoice), self.owner_user)
        self.assertNotIn("Nail trim", page.text)

    def test_everyone_at_a_company_sees_its_invoices(self):
        for user in self.kennel_user | self.colleague_user:
            with self.subTest(user=user.login):
                text = self._text("/my/invoices", user)
                self.assertIn(self.kennel_invoice.name, text)
                self.assertNotIn(self.invoice.name, text)

    def test_direct_link_shows_nothing_to_others(self):
        for user in (self.other_user, self.kennel_user, None):
            for query in ("", "?report_type=pdf&download=true"):
                with self.subTest(user=user and user.login, query=query):
                    response = self._open(self._url(self.invoice) + query, user)
                    self.assertNotIn("/my/invoices", response.url)
                    self.assertNotIn(self.invoice.name, response.text)

    def test_previous_owner_keeps_the_invoice_of_a_pet(self):
        # It was billed to them, and is none of the new owner's business.
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        self.assertIn(self.invoice.name, self._text("/my/invoices", self.owner_user))
        self.assertNotIn(self.invoice.name, self._text("/my/invoices", self.other_user))
