from odoo import api, fields, models
from odoo.tools import float_compare


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    l10n_it_enpav_tax_id = fields.Many2one(
        related="company_id.root_id.l10n_it_enpav_tax_id"
    )
    l10n_it_enpav_rate = fields.Float(
        string="ENPAV Rate",
        compute="_compute_l10n_it_enpav_rate",
        inverse="_inverse_l10n_it_enpav_rate",
    )

    @api.depends("company_id")
    def _compute_l10n_it_enpav_rate(self):
        for settings in self:
            settings.l10n_it_enpav_rate = settings.l10n_it_enpav_tax_id.amount

    def _inverse_l10n_it_enpav_rate(self):
        for settings in self:
            tax = settings.l10n_it_enpav_tax_id
            rate = settings.l10n_it_enpav_rate
            if tax and float_compare(tax.amount, rate, precision_digits=4):
                settings.company_id.root_id._set_enpav_rate(rate)
