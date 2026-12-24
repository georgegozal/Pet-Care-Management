from odoo import _, api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    resource_booking_ids = fields.Many2many(string="Appointments")
    resource_booking_count = fields.Integer(string="Appointment Count")

    def action_open_resource_bookings(self):
        return {**super().action_open_resource_bookings(), "name": _("Appointments")}


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.model
    def _add_or_cancel_bookings(self, bookings, qty, values):
        # Staff book the appointment first, for a pet. The order does not know
        # the pet, so it never creates the missing ones.
        return super()._add_or_cancel_bookings(
            bookings, min(qty, len(bookings)), values
        )
