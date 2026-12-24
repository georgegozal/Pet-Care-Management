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
        # One by one: two of them can have billed the same appointment.
        for order in self:
            canceled = order.state == "cancel"
            if canceled:
                order._check_can_bill_again()
            super(SaleOrder, order).action_draft()
            if canceled:
                order.order_line.sudo().appointment_id._link_to_order(order)
        return True

    def _check_can_bill_again(self):
        """Canceling took the appointments off: see if they can come back."""
        self.ensure_one()
        lines = self.sudo().order_line
        for appointment in lines.appointment_id:
            if appointment.sale_order_id == self:
                continue  # Invoiced, so it never came off.
            if appointment.sale_order_id:
                raise UserError(
                    _(
                        "%(appointment)s is already on sales order %(order)s.",
                        appointment=appointment.display_name,
                        order=appointment.sale_order_id.name,
                    )
                )
            billed = lines.filtered(
                lambda line, appointment=appointment: line.appointment_id == appointment
            )
            if sorted(
                (line.product_id.id, line.product_uom_qty) for line in billed
            ) != sorted(
                (service.product_id.id, service.quantity)
                for service in appointment.service_ids
            ):
                raise UserError(
                    _(
                        "The services performed at %s are no longer those on this "
                        "order. Create a new sales order from the appointment.",
                        appointment.display_name,
                    )
                )

    def unlink(self):
        self.order_line._check_no_invoiced_appointment()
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
        self._check_no_invoiced_appointment()
        self._release_appointments()
        return super().unlink()

    def _check_no_invoiced_appointment(self):
        for line in self.sudo().with_context(active_test=False):
            if line.qty_invoiced > 0 and (
                line.appointment_id or line.resource_booking_ids
            ):
                raise UserError(
                    _(
                        "%s is already invoiced for an appointment. Cancel or credit "
                        "the invoice first.",
                        line.product_id.display_name,
                    )
                )

    def _get_line_billing(self, appointment):
        """The line to link to this appointment, if any still bills it.

        Lines added by hand do not say which appointment they are for. They
        count, because billing a visit twice is worse than not offering to.
        Discounts and down payments never bill a visit.
        """
        lines = self.filtered(
            lambda one: not one.display_type
            and (one.state != "cancel" or one.qty_invoiced > 0)
        )
        own = lines.filtered(lambda one: one.appointment_id == appointment)
        by_hand = lines.filtered(
            lambda one: not one.appointment_id
            and not one.is_downpayment
            and one.price_unit >= 0
        )
        return (own or by_hand)[:1]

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

    def _sync_resource_bookings(self):
        # In the OCA module the order makes the bookings, sets their type and
        # cancels those it no longer needs. Here staff book first and bill
        # afterwards, so an order never changes an appointment's time, type or
        # state. Canceling it only lets go of its appointments, unless there is
        # an invoice: that is not canceled with the order.
        self.filtered(
            lambda line: line.state == "cancel"
            and not any(line.order_id.order_line.mapped("qty_invoiced"))
        )._release_appointments()
