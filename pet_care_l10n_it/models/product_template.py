from odoo import Command, api, fields, models

from .account_chart_template import ENPAV_TYPE


class ProductTemplate(models.Model):
    _inherit = "product.template"

    is_veterinary = fields.Boolean(
        string="Veterinary Service",
        compute="_compute_is_veterinary",
        store=True,
        readonly=False,
        help="Only a doctor can perform it. The ENPAV contribution is added to its "
        "taxes, and is included in its price.",
    )

    @api.depends("type")
    def _compute_is_veterinary(self):
        for product in self:
            product.is_veterinary = product.is_veterinary and product.type == "service"

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        products._update_enpav()
        return products

    def write(self, vals):
        res = super().write(vals)
        if vals.keys() & {"is_veterinary", "type", "taxes_id", "company_id"}:
            self._update_enpav()
        return res

    @api.model
    def _search_services_of_all_companies(self, domain):
        # Sudo: whoever changes the settings may not be allowed to sell.
        # Archived ones too: they can come back.
        return (
            self.sudo()
            .with_context(active_test=False)
            .search([("type", "=", "service"), *domain])
        )

    def _update_enpav(self):
        """Put the current ENPAV tax on veterinary services, and on nothing else."""
        # Sudo: a service can be sold by companies the user has no access to.
        # Archived taxes too: they are on the service all the same.
        products = self.sudo().with_context(active_test=False)
        # Branches use the taxes of their main company.
        companies = self.env["res.company"].sudo().search([("parent_id", "=", False)])
        current = companies.l10n_it_enpav_tax_id
        for product in products:
            wanted = current.browse()
            if product.is_veterinary:
                wanted = current
                if product.company_id:
                    wanted = current._filter_taxes_by_company(product.company_id)
            enpav = product.taxes_id.filtered(
                lambda tax: tax.l10n_it_pension_fund_type == ENPAV_TYPE
            )
            if enpav != wanted:
                product.taxes_id = [
                    *(Command.unlink(tax.id) for tax in enpav - wanted),
                    *(Command.link(tax.id) for tax in wanted - enpav),
                ]
