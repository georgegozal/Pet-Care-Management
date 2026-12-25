from werkzeug.urls import url_encode

from odoo import fields
from odoo.exceptions import AccessError, MissingError
from odoo.http import request, route

from odoo.addons.portal.controllers.portal import pager as portal_pager
from odoo.addons.resource_booking.controllers import portal


class CustomerPortal(portal.CustomerPortal):
    def _get_portal_pets(self):
        """The pets of the logged-in owner, without the archived ones.

        The record rule limits owners to their own pets. Staff see all pets, but
        in the app: these pages are only for owners.
        """
        pets = request.env["animal"].with_context(bin_size=True)
        return pets.search([]) if request.env.user._is_portal() else pets

    def _get_portal_appointments(self):
        """The appointments of the logged-in owner, to search in.

        The record rule limits owners to those of their own pets. Staff find
        theirs in the app.
        """
        appointments = request.env["resource.booking"]
        if request.env.user._is_portal():
            return appointments.search([])
        return appointments

    def _split_coming_and_past_sudo(self, appointments):
        """Both in sudo: owners cannot read appointment types and staff."""
        now = fields.Datetime.now()
        past = appointments.filtered_domain([("start", "<=", now)])
        coming = appointments - past
        return coming.sorted("start").sudo(), past.sorted("start", reverse=True).sudo()

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "pet_count" in counters:
            values["pet_count"] = len(self._get_portal_pets())
        if "booking_count" in counters:
            values["booking_count"] = len(self._get_portal_appointments())
        return values

    @route("/my/pets", type="http", auth="user", website=True)
    def portal_my_pets(self, **kwargs):
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "pets", "pets": self._get_portal_pets()})
        return request.render("pet_care_portal.portal_my_pets", values)

    @route("/my/pets/<int:pet_id>", type="http", auth="user", website=True)
    def portal_my_pet(self, pet_id, **kwargs):
        # Not in sudo, so that the page cannot show what the owner may not read.
        pet = self._get_portal_pets().filtered(lambda pet: pet.id == pet_id)
        if not pet:
            return request.redirect("/my/pets")
        coming, past = self._split_coming_and_past_sudo(
            self._get_portal_appointments().filtered(lambda one: one.pet_id == pet)
        )
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "pet", "pet": pet, "coming": coming, "past": past})
        return request.render("pet_care_portal.portal_my_pet", values)

    # The pages below have the addresses of the OCA module, because links in
    # emails lead there. The pages themselves are ours.

    @route()
    def portal_my_bookings(self, page=1, **kwargs):
        coming, past = self._split_coming_and_past_sudo(self._get_portal_appointments())
        pager = portal_pager(
            url="/my/bookings", total=len(past), page=page, step=self._items_per_page
        )
        values = self._prepare_portal_layout_values()
        values.update(
            {
                "page_name": "appointments",
                "coming": coming,
                "past": past[pager["offset"] :][: self._items_per_page],
                "pager": pager,
            }
        )
        return request.render("pet_care_portal.portal_my_appointments", values)

    @route()
    def portal_booking_page(self, booking_id, access_token=None, **kwargs):
        try:
            appointment = self._document_check_access("resource.booking", booking_id)
        except (AccessError, MissingError):
            return self._show_only_basics(booking_id, access_token)
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "appointment", "appointment": appointment})
        return request.render("pet_care_portal.portal_my_appointment", values)

    def _show_only_basics(self, booking_id, access_token):
        """For whoever has the link, but may not read the appointment.

        Without a valid token there is nothing to show, only a login.
        """
        page = f"/my/bookings/{booking_id}"
        login_url = "/web/login?" + url_encode({"redirect": page})
        is_public = request.env.user._is_public()
        try:
            appointment = self._document_check_access(
                "resource.booking", booking_id, access_token
            )
        except (AccessError, MissingError):
            return request.redirect(login_url if is_public else "/my/bookings")
        values = {
            "appointment": appointment,
            "login_url": is_public and login_url,
            "no_breadcrumbs": True,
        }
        return request.render("pet_care_portal.appointment_basics", values)

    # Owners cannot change appointments online. The OCA module lets anyone with
    # the link do so, also after the deadline or the visit.

    @route()
    def portal_booking_schedule(self, booking_id, **kwargs):
        return request.redirect(f"/my/bookings/{booking_id}")

    @route()
    def portal_booking_confirm(self, booking_id, **kwargs):
        return request.redirect(f"/my/bookings/{booking_id}")

    @route()
    def portal_booking_cancel(self, booking_id, **kwargs):
        return request.redirect(f"/my/bookings/{booking_id}")
