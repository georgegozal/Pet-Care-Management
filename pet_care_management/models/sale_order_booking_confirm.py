from odoo import fields, models


class SaleOrderBookingConfirm(models.TransientModel):
    _inherit = "sale.order.booking.confirm"
    _description = "Appointments of a Sales Order"

    resource_booking_ids = fields.Many2many(string="Appointments")
