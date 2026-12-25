from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    online_days_ahead = fields.Integer(
        related="company_id.online_days_ahead", readonly=False
    )
    online_appointment_limit = fields.Integer(
        related="company_id.online_appointment_limit", readonly=False
    )
