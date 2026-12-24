from odoo import _, fields, models


class ResourceBookingType(models.Model):
    _inherit = "resource.booking.type"
    _description = "Appointment Type"

    alarm_ids = fields.Many2many(default=lambda self: self._default_alarm_ids())

    # The rest only replaces the OCA module's words with ours.
    booking_count = fields.Integer(string="Appointment Count")
    booking_ids = fields.One2many(
        string="Appointments", help="Appointments of this type."
    )
    combination_rel_ids = fields.One2many(
        help="Who can be chosen for this type of appointment."
    )
    company_id = fields.Many2one(help="Company that offers this appointment type.")
    duration = fields.Float(help="Default duration of an appointment.")
    slot_duration = fields.Float(help="Time between two possible start times.")
    modifications_deadline = fields.Float(
        help="How many hours before the start an owner can no longer change the "
        "appointment. Staff always can."
    )
    resource_calendar_id = fields.Many2one(
        help="Appointments are only possible within these hours."
    )

    def _default_alarm_ids(self):
        return self.env.ref(
            "pet_care_management.alarm_day_before", raise_if_not_found=False
        )

    def _get_combinations_priorized(self):
        # Doctors and groomers only have access to their own appointments, so
        # one of theirs is never assigned to a colleague.
        combinations = super()._get_combinations_priorized()
        user = self.env.user
        if self.env.context.get("using_portal") or user.has_group(
            "pet_care_management.group_receptionist"
        ):
            return combinations
        return combinations.filtered(lambda one: user in one.resource_ids.user_id)

    def action_open_bookings(self):
        return {**super().action_open_bookings(), "name": _("Appointments")}
