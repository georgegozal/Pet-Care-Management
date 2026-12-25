from odoo import models

from .account_chart_template import ENPAV_TYPE


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _is_billed_as_veterinary(self, taxes):
        """Whether a line with this product, if any, and these taxes is veterinary.

        Down payments and discounts have no veterinary product, but do have the
        ENPAV of the services they are for.
        """
        return self.is_veterinary or ENPAV_TYPE in taxes.mapped(
            "l10n_it_pension_fund_type"
        )
