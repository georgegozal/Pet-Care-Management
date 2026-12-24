from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    vaccination_reminder_days = fields.Integer(
        related="company_id.vaccination_reminder_days", readonly=False
    )
