from odoo import fields, models


class ResourceBookingSale(models.TransientModel):
    _inherit = "resource.booking.sale"
    _description = "Quotation for an Appointment Type"

    type_id = fields.Many2one(string="Appointment Type")
