from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    l10n_it_vat_rate = fields.Char(
        string="VAT Rate or Exemption",
        compute="_compute_l10n_it_vat_rate",
        help="As Sistema Tessera Sanitaria asks for it: without ENPAV.",
    )

    @api.depends("tax_ids")
    def _compute_l10n_it_vat_rate(self):
        for line in self:
            line.l10n_it_vat_rate = ", ".join(
                tax.l10n_it_exempt_reason or f"{tax.amount:g}%"
                for tax in line.tax_ids._l10n_it_filter_kind("vat")
            )
