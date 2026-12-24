from odoo import Command, _, fields, models
from odoo.exceptions import ValidationError

from .account_chart_template import ENPAV_TYPE


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_it_enpav_tax_id = fields.Many2one(
        "account.tax",
        string="ENPAV Tax",
        check_company=True,
        help="Contribution to the veterinarians' pension fund, on every "
        "veterinary service.",
    )

    def write(self, vals):
        previous = {company: company.account_sale_tax_id for company in self}
        res = super().write(vals)
        if "account_sale_tax_id" in vals:
            for company, vat in previous.items():
                company._replace_vat_on_services(vat)
        if "l10n_it_enpav_tax_id" in vals:
            self._get_services([("is_veterinary", "=", True)])._update_enpav()
        return res

    def _get_services(self, domain):
        # Sudo: whoever changes the settings may not be allowed to sell.
        # Archived ones too: they can come back.
        return (
            self.env["product.template"]
            .sudo()
            .with_context(active_test=False)
            .search([("type", "=", "service"), *domain])
        )

    def _replace_vat_on_services(self, previous):
        """Odoo only uses a new default VAT for new products."""
        self.ensure_one()
        vat = self.account_sale_tax_id
        if (
            self.account_fiscal_country_id.code == "IT"
            and previous
            and vat
            and vat != previous
        ):
            self._get_services([("taxes_id", "in", previous.ids)]).taxes_id = [
                Command.unlink(previous.id),
                Command.link(vat.id),
            ]

    def _add_missing_vat_to_pet_services(self):
        """Services made before the accounting data, like the samples, have none."""
        self.ensure_one()
        category = self.env.ref(
            "pet_care_management.product_category_services", raise_if_not_found=False
        )
        if category and self.account_sale_tax_id:
            services = self._get_services([("categ_id", "child_of", category.id)])
            services.filtered(
                lambda service: service.company_id <= self
                and not service.taxes_id._filter_taxes_by_company(self)
                - self.l10n_it_enpav_tax_id
            ).taxes_id = [Command.link(self.account_sale_tax_id.id)]

    def _set_enpav_rate(self, rate):
        """Use the ENPAV tax with this rate, and make it if there is none.

        The rate of the existing one is not changed: documents that have it, and
        their credit notes, must stay as they are.
        """
        self.ensure_one()
        if not 0 < rate < 100:
            raise ValidationError(_("The ENPAV rate must be between 0 and 100%."))
        current = self.l10n_it_enpav_tax_id.sudo()
        tax = current.search(
            [
                ("company_id", "=", current.company_id.id),
                ("type_tax_use", "=", "sale"),
                ("l10n_it_pension_fund_type", "=", ENPAV_TYPE),
                ("amount", "=", rate),
            ],
            limit=1,
        )
        self.l10n_it_enpav_tax_id = tax or current.copy(
            {
                "name": f"{rate:g}% ENPAV",
                "invoice_label": f"{rate:g}% Contributo ENPAV",
                "amount": rate,
            }
        )
