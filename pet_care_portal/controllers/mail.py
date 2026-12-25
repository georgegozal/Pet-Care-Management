from odoo.http import request, route

from odoo.addons.portal.controllers.mail import MailController


class AppointmentMailController(MailController):
    @route()
    def mail_action_unfollow(self, model, res_id, pid, token, **kwargs):
        # Emails to staff have this link. Forwarded, it would tell anyone the name
        # of the appointment, and stop the messages to the one who forwarded it.
        if model in ("resource.booking", "calendar.event"):
            record = request.env[model].browse(int(res_id))
            appointment = record.sudo().exists()
            if model == "calendar.event":
                appointment = appointment._get_appointment_sudo()
            if appointment and not record.has_access("read"):
                if request.env.user._is_public():
                    return request.redirect_query(
                        "/web/login", {"redirect": request.httprequest.full_path}
                    )
                return request.redirect("/my")
        return super().mail_action_unfollow(model, res_id, pid, token, **kwargs)
