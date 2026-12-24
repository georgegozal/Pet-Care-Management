from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    vaccination_reminder_days = fields.Integer(default=14, required=True)

    _sql_constraints = [
        (
            "vaccination_reminder_days_not_negative",
            "CHECK (vaccination_reminder_days >= 0)",
            "The number of days before a vaccination is due cannot be negative.",
        )
    ]
