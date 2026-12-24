from odoo import _, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    resource_booking_ids = fields.Many2many(string="Appointments")
    resource_booking_count = fields.Integer(string="Appointment Count")

    def action_open_resource_bookings(self):
        return {**super().action_open_resource_bookings(), "name": _("Appointments")}

    def action_confirm(self):
        # The OCA module then offers to invite the owners to choose a time.
        # Here staff already agreed it with them.
        res = super().action_confirm()
        actions = res.get("actions") if isinstance(res, dict) else None
        if actions and actions[-1].get("res_model") == "sale.order.booking.confirm":
            return {**res, "actions": actions[:-1]} if len(actions) > 1 else True
        return res

    def action_draft(self):
        # Canceling took the appointments off. The order bills them again,
        # unless another one already does.
        reopened = self.filtered(lambda order: order.state == "cancel")
        for order in reopened.sudo():
            for appointment in order.order_line.appointment_id:
                if appointment.sale_order_id - order:
                    raise UserError(
                        _(
                            "%(appointment)s is already on sales order %(order)s.",
                            appointment=appointment.display_name,
                            order=appointment.sale_order_id.name,
                        )
                    )
        res = super().action_draft()
        for order in reopened.sudo():
            for appointment in order.order_line.appointment_id:
                appointment.sale_order_line_id = order.order_line._get_line_billing(
                    appointment
                )
        return res

    def unlink(self):
        self.order_line._release_appointments()
        return super().unlink()


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # The OCA module links an appointment to one line only, but each of its
    # services has its own.
    appointment_id = fields.Many2one(
        "resource.booking",
        string="Appointment",
        copy=False,
        index=True,
        readonly=True,
        ondelete="set null",
        help="Appointment at which the service was performed.",
    )

    def unlink(self):
        self._release_appointments()
        return super().unlink()

    def _get_line_billing(self, appointment):
        """The line to link to this appointment, if any still bills it.

        Lines added by hand do not say which appointment they are for. They
        count, because billing a visit twice is worse than not offering to.
        """
        lines = self.filtered(
            lambda one: one.state != "cancel" and not one.display_type
        )
        own = lines.filtered(lambda one: one.appointment_id == appointment)
        return (own or lines.filtered(lambda one: not one.appointment_id))[:1]

    def _release_appointments(self):
        """Take these lines off their appointments.

        An appointment stays on the order while another line bills it. After
        that it can go on another order.
        """
        # Sudo and archived ones, like the OCA module does to update them.
        lines = self.sudo().with_context(active_test=False)
        for appointment in lines.resource_booking_ids:
            others = appointment.sale_order_id.order_line - lines
            appointment.sale_order_line_id = others._get_line_billing(appointment)

    def _add_or_cancel_bookings(self, bookings, qty, values):
        # In the OCA module the order makes the bookings, sets their type and
        # cancels those it no longer needs. Here staff book first and bill
        # afterwards, so an order never changes an appointment.
        # Canceling an order does not cancel its confirmed invoices: what they
        # bill stays on it.
        if self.state == "cancel" and not any(
            self.order_id.order_line.mapped("qty_invoiced")
        ):
            self._release_appointments()
        return bookings
