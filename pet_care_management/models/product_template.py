from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    resource_booking_type_id = fields.Many2one(
        string="Appointment Type",
        help="Type of appointment this is sold for. Appointments are booked separately.",
    )
    resource_booking_type_combination_rel_id = fields.Many2one(
        string="Doctor or Groomer",
        help="Who the appointment is with.",
    )
