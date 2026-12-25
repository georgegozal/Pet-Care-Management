from odoo.http import request, route

from odoo.addons.calendar.controllers.main import CalendarController


class AppointmentCalendarController(CalendarController):
    """Odoo's calendar shows and changes an event for anyone with its link.

    When the event is an appointment, all these addresses only lead to our page,
    which checks who may see it. Other events keep Odoo's pages.
    """

    def _get_appointment_url(self, token):
        attendees = request.env["calendar.attendee"]
        appointment = attendees._get_appointment_of_invitation_sudo(token)
        return appointment and appointment.get_portal_url()

    @route()
    def accept_meeting(self, token, id, **kwargs):
        if url := self._get_appointment_url(token):
            return request.redirect(url)
        return super().accept_meeting(token, id, **kwargs)

    @route()
    def accept_recurrence(self, token, id, **kwargs):
        if url := self._get_appointment_url(token):
            return request.redirect(url)
        return super().accept_recurrence(token, id, **kwargs)

    @route()
    def decline_meeting(self, token, id, **kwargs):
        if url := self._get_appointment_url(token):
            return request.redirect(url)
        return super().decline_meeting(token, id, **kwargs)

    @route()
    def decline_recurrence(self, token, id, **kwargs):
        if url := self._get_appointment_url(token):
            return request.redirect(url)
        return super().decline_recurrence(token, id, **kwargs)

    @route()
    def view_meeting(self, token, id, **kwargs):
        if url := self._get_appointment_url(token):
            return request.redirect(url)
        return super().view_meeting(token, id, **kwargs)

    @route()
    def calendar_join_meeting(self, token, **kwargs):
        # Odoo would add whoever opens this to the appointment.
        events = request.env["calendar.event"]
        if appointment := events._get_appointment_of_link_sudo(token):
            return request.redirect(appointment.access_url)
        return super().calendar_join_meeting(token, **kwargs)

    @route()
    def calendar_join_videocall(self, access_token):
        # The call has the name of the pet and its owner, and a chat.
        events = request.env["calendar.event"]
        appointment = events._get_appointment_of_link_sudo(access_token)
        if appointment and not appointment.sudo(False).has_access("read"):
            if request.env.user._is_public():
                return request.redirect_query(
                    "/web/login", {"redirect": request.httprequest.path}
                )
            return request.redirect(appointment.access_url)
        return super().calendar_join_videocall(access_token)
