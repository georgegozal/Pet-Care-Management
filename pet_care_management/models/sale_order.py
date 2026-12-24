from odoo import _, api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    resource_booking_ids = fields.Many2many(string="Appointments")
    resource_booking_count = fields.Integer(string="Appointment Count")

    def action_open_resource_bookings(self):
        return {**super().action_open_resource_bookings(), "name": _("Appointments")}

    def unlink(self):
        self.order_line._release_appointments()
        return super().unlink()


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def unlink(self):
        self._release_appointments()
        return super().unlink()

    def _release_appointments(self):
        """Unlink the appointments, so that they can go on another order."""
        # Sudo and archived ones, like the OCA module does to update them.
        lines = self.sudo().with_context(active_test=False)
        lines.resource_booking_ids.write({"sale_order_line_id": False})

    def _add_or_cancel_bookings(self, bookings, qty, values):
        # In the OCA module the order makes the bookings, and cancels those it
        # no longer needs. Here staff book first and bill afterwards, so an
        # order never creates, cancels or restores an appointment.
        if self.state == "cancel":
            self._release_appointments()
        elif values:
            bookings.filtered("active").write(values)
        return bookings
