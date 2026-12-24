from odoo import _, fields, models


class ResourceBookingCombination(models.Model):
    _inherit = "resource.booking.combination"

    booking_count = fields.Integer(string="Appointment Count")
    booking_ids = fields.One2many(string="Appointments")
    type_count = fields.Integer(string="Appointment Types")
    type_rel_ids = fields.One2many(
        string="Available Appointment Types",
        help="Appointment types this combination can be chosen for.",
    )

    def action_open_bookings(self):
        return {**super().action_open_bookings(), "name": _("Appointments")}

    def action_open_resource_booking_types(self):
        return {
            **super().action_open_resource_booking_types(),
            "name": _("Appointment Types"),
        }
