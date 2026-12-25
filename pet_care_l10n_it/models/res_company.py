from odoo import Command, _, fields, models
from odoo.exceptions import ValidationError

from .account_chart_template import ENPAV_TYPE, enpav_rate_values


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
            self.env["product.template"]._search_services_of_all_companies(
                [("is_veterinary", "=", True)]
            )._update_enpav()
        return res

    def _is_italian_main_company(self):
        """It has the Italian accounting data, and is not a branch."""
        self.ensure_one()
        return self.chart_template == "it" and not self.parent_id

    def _bills_as_private_owner(self, partner):
        """Whether the Italian rules for private owners apply to billing them."""
        self.ensure_one()
        owner = partner.commercial_partner_id
        return (
            self.account_fiscal_country_id.code == "IT"
            and bool(owner)
            and not owner.is_company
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
            services = self.env["product.template"]._search_services_of_all_companies(
                [("taxes_id", "in", previous.ids)]
            )
            services.taxes_id = [Command.unlink(previous.id), Command.link(vat.id)]

    def _add_missing_vat_to_pet_services(self):
        """Services made before the accounting data, like the samples, have none."""
        self.ensure_one()
        category = self.env.ref(
            "pet_care_management.product_category_services", raise_if_not_found=False
        )
        if category and self.account_sale_tax_id:
            services = self.env["product.template"]._search_services_of_all_companies(
                [("categ_id", "child_of", category.id)]
            )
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
                # One that was added by hand may not be calculated the same way.
                *(
                    (name, "=", current[name])
                    for name in (
                        "amount_type",
                        "price_include",
                        "include_base_amount",
                        "sequence",
                    )
                ),
            ],
            limit=1,
        )
        if not tax:
            values = enpav_rate_values(rate)
            values["name"] = self._get_free_tax_name(values["name"])
            tax = current.copy(values)
        self.l10n_it_enpav_tax_id = tax

    def _get_free_tax_name(self, name):
        """Odoo refuses a second sales tax with the same name."""
        taken = (
            self.env["account.tax"]
            .sudo()
            .search(
                [("company_id", "child_of", self.id), ("type_tax_use", "=", "sale")]
            )
            .mapped("name")
        )
        candidate, number = name, 2
        while candidate in taken:
            candidate, number = f"{name} ({number})", number + 1
        return candidate
