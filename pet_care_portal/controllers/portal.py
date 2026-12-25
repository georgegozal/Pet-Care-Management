import pytz
from werkzeug.urls import url_encode

from odoo import fields
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request, route

from odoo.addons.portal.controllers.portal import pager as portal_pager
from odoo.addons.resource_booking.controllers import portal

# In characters. More belongs in a message.
NOTE_LENGTH = 500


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

    def _can_make_appointments(self):
        types = request.env["resource.booking.type"]
        return bool(self._get_portal_pets() and types._get_bookable_online_sudo())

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
        if not counters:
            # The page itself. Odoo hides what it counts while there is none, so
            # the first appointment needs a card of its own.
            values["can_make_appointments"] = self._can_make_appointments()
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
        values.update(
            {
                "page_name": "pet",
                "pet": pet,
                "coming": coming,
                "past": past,
                "can_make_appointments": self._can_make_appointments(),
            }
        )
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
                "can_make_appointments": self._can_make_appointments(),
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
        values.update(
            {
                "page_name": "appointment",
                "appointment": appointment,
                # Staff do it in the app.
                "is_owner": request.env.user._is_portal(),
                "just_confirmed": kwargs.get("confirmed"),
                "just_moved": kwargs.get("moved"),
                "just_canceled": kwargs.get("canceled"),
            }
        )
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

    @route("/my/bookings/new", type="http", auth="user", website=True)
    def portal_make_appointment(self, **choices):
        if not request.env.user._is_portal():
            return request.redirect("/my/bookings")
        if request.httprequest.method != "POST":
            return self._show_online_choices(choices)
        try:
            # What fails half-way leaves nothing behind.
            with request.env.cr.savepoint():
                appointment = self._make_online_appointment(choices)
        except UserError as error:
            return self._show_online_choices(choices, error=error.args[0])
        return request.redirect(f"/my/bookings/{appointment.id}?confirmed=1")

    def _parse_start(self, choices):
        try:
            return fields.Datetime.to_datetime(choices.get("start"))
        except ValueError:
            return None

    def _make_online_appointment(self, choices):
        """The form as the browser sent it: the model checks what is in it."""

        def to_id(name):
            value = choices.get(name) or ""
            return int(value) if value.isdecimal() else 0

        return request.env["resource.booking"]._make_online_appointment(
            to_id("pet_id"),
            to_id("type_id"),
            to_id("combination_id") if choices.get("combination_id") else None,
            self._parse_start(choices),
            (choices.get("note") or "").strip()[:NOTE_LENGTH],
        )

    def _show_online_choices(self, choices, error=None):
        """First the pet and the type, then the person and the time.

        Whatever was not offered counts as not chosen.
        """

        def chosen(name, offered):
            return offered.filtered(lambda one: str(one.id) == choices.get(name))

        pets = self._get_portal_pets()
        types = request.env["resource.booking.type"]._get_bookable_online_sudo()
        pet, type_ = chosen("pet_id", pets), chosen("type_id", types)
        values = self._prepare_portal_layout_values()
        values.update(
            {
                "page_name": "new_appointment",
                "pets": pets,
                "types": types,
                "pet": pet,
                "type": type_,
                "error": error,
                "note": choices.get("note"),
                "note_length": NOTE_LENGTH,
            }
        )
        choose_time = pet and type_ and not choices.get("change")
        # Before a type is chosen, only when none of them is possible.
        to_check = type_ if choose_time else types
        refusals = [one._get_online_refusal() for one in to_check]
        if pets and refusals and all(refusals):
            # Instead of the error: choosing something else does not help.
            values.update({"refusal": refusals[0], "error": None})
        elif choose_time:
            people = type_._get_online_people()
            person = chosen("combination_id", people)
            keep = {
                "pet_id": pet.id,
                "type_id": type_.id,
                "combination_id": person.id or None,
            }
            values.update(
                {
                    "people": people,
                    "person": person,
                    "get_url": lambda **changes: "/my/bookings/new?"
                    + url_encode({**keep, **changes}),
                    **self._get_week(
                        type_._get_online_times(person),
                        type_.resource_calendar_id.tz,
                        choices.get("week"),
                    ),
                }
            )
        return request.render("pet_care_portal.portal_make_appointment", values)

    def _get_week(self, times, tz_name, week):
        """One week of free times by day, and the weeks before and after it.

        Weeks without free times are left out.
        """
        tz = pytz.timezone(tz_name)
        weeks = {}
        for start in times:
            day = pytz.utc.localize(start).astimezone(tz).date()
            monday = str(fields.Date.start_of(day, "week"))
            weeks.setdefault(monday, {}).setdefault(day, []).append(start)
        mondays = list(weeks)
        place = mondays.index(week) if week in weeks else 0
        return {
            "tz": tz.zone,
            "week": mondays[place] if weeks else None,
            "days": list(weeks[mondays[place]].values()) if weeks else [],
            "previous_week": mondays[place - 1] if place else None,
            "next_week": mondays[place + 1] if place + 1 < len(mondays) else None,
        }

    def _get_appointment_to_change(self, booking_id):
        """The appointment in sudo, if the logged-in owner can still change it.

        Otherwise its own page says why not.
        """
        if not request.env.user._is_portal():
            return None
        try:
            appointment = self._document_check_access("resource.booking", booking_id)
        except (AccessError, MissingError):
            return None
        return None if appointment._get_online_change_refusal() else appointment

    @route(
        "/my/bookings/<int:booking_id>/move", type="http", auth="user", website=True
    )
    def portal_move_appointment(self, booking_id, **choices):
        page = f"/my/bookings/{booking_id}"
        appointment = self._get_appointment_to_change(booking_id)
        if not appointment:
            return request.redirect(page)
        error = None
        if request.httprequest.method == "POST":
            try:
                # What fails half-way leaves the appointment as it was. As the owner,
                # so that the model checks again whose it is.
                with request.env.cr.savepoint():
                    appointment.with_env(request.env)._move_online(
                        self._parse_start(choices)
                    )
                return request.redirect(f"{page}?moved=1")
            except UserError as refused:
                error = refused.args[0]
        values = self._prepare_portal_layout_values()
        values.update(
            {
                "page_name": "move_appointment",
                "appointment": appointment,
                "error": error,
                "get_url": lambda **changes: f"{page}/move?" + url_encode(changes),
                **self._get_week(
                    appointment._get_online_move_times(),
                    appointment.type_id.resource_calendar_id.tz,
                    choices.get("week"),
                ),
            }
        )
        return request.render("pet_care_portal.portal_move_appointment", values)

    # The OCA module lets anyone with the link change an appointment by only opening
    # an address, also after the deadline or the visit. Ours need a login and a form.

    @route(auth="user")
    def portal_booking_cancel(self, booking_id, **kwargs):
        page = f"/my/bookings/{booking_id}"
        appointment = self._get_appointment_to_change(booking_id)
        if not appointment:
            return request.redirect(page)
        if request.httprequest.method == "POST":
            appointment.with_env(request.env)._cancel_online()
            return request.redirect(f"{page}?canceled=1")
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "cancel_appointment", "appointment": appointment})
        return request.render("pet_care_portal.portal_cancel_appointment", values)

    @route()
    def portal_booking_schedule(self, booking_id, **kwargs):
        return request.redirect(f"/my/bookings/{booking_id}")

    @route()
    def portal_booking_confirm(self, booking_id, **kwargs):
        return request.redirect(f"/my/bookings/{booking_id}")
