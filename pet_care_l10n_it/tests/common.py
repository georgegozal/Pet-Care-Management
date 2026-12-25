from odoo.addons.pet_care_management.tests.common import PetCareCase


def taxes_by_rate(invoice):
    """What each tax adds to the invoice, by its rate."""
    return {
        line.tax_line_id.amount: line.amount_currency * invoice.direction_sign
        for line in invoice.line_ids.filtered("tax_line_id")
    }


class ItalianCase(PetCareCase):
    """An Italian company, set up the way the setup guide says."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        if cls.company.chart_template != "it":
            cls.company.country_id = cls.env.ref("base.it")
            cls.env["account.chart.template"].try_loading(
                "it", company=cls.company, install_demo=False
            )
        cls.owner.country_id = cls.env.ref("base.it")

    @classmethod
    def _new_service(cls, name, price, **values):
        """A service that the manager adds."""
        return (
            cls.env["product.product"]
            .with_user(cls.manager)
            .create({"name": name, "type": "service", "list_price": price, **values})
        )

    def _sell(self, *services, owner=None):
        """The confirmed order for one of each of these services."""
        order = (
            self.env["sale.order"]
            .with_user(self.receptionist)
            .create(
                {
                    "partner_id": (owner or self.owner).id,
                    "order_line": [
                        (0, 0, {"product_id": service.id}) for service in services
                    ],
                }
            )
        )
        order.action_confirm()
        return order

    def _invoice(self, *services):
        invoice = self._sell(*services)._create_invoices()
        invoice.action_post()
        return invoice

    def _enpav(self, service):
        return service.taxes_id.filtered("l10n_it_pension_fund_type")

    def _taxes(self, invoice):
        return taxes_by_rate(invoice)
