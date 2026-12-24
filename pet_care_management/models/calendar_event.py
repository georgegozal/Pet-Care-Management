from odoo import api, fields, models


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    # Archived appointments too: otherwise their event would look like any other
    # one, visible to everyone.
    resource_booking_ids = fields.One2many(
        string="Appointment", context={"active_test": False}
    )

    @api.model_create_multi
    def create(self, vals_list):
        # Every appointment gets its calendar event here, whether it is booked
        # on its form or in the calendar. The owner agreed to the time with our
        # staff, so there is nothing left to confirm.
        events = super().create(vals_list)
        if not self.env.context.get("using_portal"):
            events.resource_booking_ids.action_confirm()
        return events

    def write(self, values):
        # Moving the event can assign someone else who is free.
        appointments = self.sudo().resource_booking_ids
        previous = {one: one._get_attendees() for one in appointments}
        res = super().write(values)
        for appointment, attendees in previous.items():
            appointment._replace_attendees(attendees)
        return res
