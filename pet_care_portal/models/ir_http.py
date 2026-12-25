from odoo import models
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _auth_method_calendar(cls):
        # Odoo refuses an invitation to whoever is logged in as someone else, and
        # tells them the email address of the attendee. For an appointment, our
        # page decides what they see.
        token = request.httprequest.args.get("token", "")
        attendees = request.env["calendar.attendee"]
        if attendees._get_appointment_of_invitation_sudo(token):
            return cls._auth_method_public()
        return super()._auth_method_calendar()
