import re

from markupsafe import Markup, escape

from odoo import api, models

INVITATION_LINK = re.compile(r'(?<=href=")[^"]*/calendar/meeting/view\?[^"]*(?=")')


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    def _get_appointment_sudo(self):
        """The appointment that this event is for, if it is for one."""
        return self.sudo().resource_booking_ids[:1]

    @api.model
    def _get_appointment_of_link_sudo(self, token):
        """Same, for a link to join the event or its video call."""
        event = self.sudo().search([("access_token", "=", token)], limit=1)
        return event._get_appointment_sudo()

    def message_notify(self, *, body="", **kwargs):
        # Emails of the calendar lead to our page. Done here instead of in their
        # templates, so that it also holds for translated and changed ones.
        appointment = self._get_appointment_sudo()
        if appointment and isinstance(body, Markup):
            url = str(escape(appointment.get_base_url() + appointment.get_portal_url()))
            body = Markup(INVITATION_LINK.sub(lambda _match: url, body))
        return super().message_notify(body=body, **kwargs)
