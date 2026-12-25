from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    online_days_ahead = fields.Integer(default=60, required=True)
    online_appointment_limit = fields.Integer(default=5, required=True)

    _sql_constraints = [
        (
            "online_days_ahead_positive",
            "CHECK (online_days_ahead > 0)",
            "Owners must be able to make online appointments at least one day ahead.",
        ),
        (
            "online_appointment_limit_positive",
            "CHECK (online_appointment_limit > 0)",
            "Owners must be able to have at least one coming online appointment.",
        ),
    ]
