from datetime import timedelta

from odoo import api, fields, models


TIME_FIELDS = {"start", "stop", "duration"}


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

    def _changes_time(self, values):
        """Whether these values move or resize any of the events.

        Less than a minute does not count: Odoo rounds durations to hundredths
        of an hour, so 20 minutes come back as 19 minutes and 48 seconds.
        """
        for name in TIME_FIELDS & values.keys():
            new = self._fields[name].convert_to_cache(values[name], self)
            for event in self:
                old = event[name]
                if not old or not new:
                    if old != new:
                        return True
                elif name == "duration":
                    if abs(old - new) * 60 >= 1:
                        return True
                elif abs(old - new) >= timedelta(minutes=1):
                    return True
        return False

    def write(self, values):
        # The OCA module writes the time on every change to an appointment, and
        # Odoo then tells everyone that the date was updated.
        if self.sudo().resource_booking_ids and not self._changes_time(values):
            values = {
                name: value
                for name, value in values.items()
                if name not in TIME_FIELDS
            }
        # Moving the event can assign someone else who is free.
        appointments = self.sudo().resource_booking_ids
        previous = {one: one._get_attendees() for one in appointments}
        res = super().write(values)
        for appointment, attendees in previous.items():
            appointment._replace_attendees(attendees)
        return res
