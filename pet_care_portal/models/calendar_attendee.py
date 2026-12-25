from odoo import api, models


class CalendarAttendee(models.Model):
    _inherit = "calendar.attendee"

    @api.model
    def _get_appointment_of_invitation_sudo(self, token):
        """The appointment that this invitation is for, if it is for one."""
        attendee = self.sudo().search([("access_token", "=", token)], limit=1)
        return attendee.event_id._get_appointment_sudo()
