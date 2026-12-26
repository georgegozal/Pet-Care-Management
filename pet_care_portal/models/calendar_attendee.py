from odoo import api, models


class CalendarAttendee(models.Model):
    _inherit = "calendar.attendee"

    @api.model
    def _get_appointment_of_invitation_sudo(self, token):
        """The appointment that this invitation is for, if it is for one."""
        attendee = self.sudo().search([("access_token", "=", token)], limit=1)
        return attendee.event_id._get_appointment_sudo()

    def _send_mail_to_attendees(self, mail_template, force_send=False):
        # The owner, doctor and groomer get our own email about an online change.
        # Whoever else staff invited still gets the one of the calendar.
        others = self
        if self.env.context.get("is_online_change"):
            previous_ids = self.env.context.get("previous_attendee_ids", ())
            others = self.filtered(
                lambda one: one.partner_id.id not in previous_ids
                and one.partner_id
                not in one.event_id._get_appointment_sudo()._get_attendees()
            )
        if not others:
            return False
        return super(CalendarAttendee, others)._send_mail_to_attendees(
            mail_template, force_send=force_send
        )
