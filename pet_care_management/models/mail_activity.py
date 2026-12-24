from odoo import fields, models


class MailActivityType(models.Model):
    _inherit = "mail.activity.type"

    category = fields.Selection(selection_add=[("resource_booking", "Appointment")])


class MailActivity(models.Model):
    _inherit = "mail.activity"

    booking_id = fields.Many2one(string="Appointment")
