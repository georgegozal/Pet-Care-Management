from unittest.mock import patch

from freezegun import freeze_time

from odoo.tests import tagged

from odoo.addons.portal.controllers.portal import CustomerPortal

from .common import STAFF_NOTES, PortalAppointmentCase


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestAppointments(PortalAppointmentCase):
    """What owners find on the pages about their appointments, and who finds it."""

    def test_owner_finds_their_coming_and_past_appointments(self):
        text = self._text("/my/bookings", self.owner_user)
        coming, past = text.split("Past Appointments")
        self.assertIn("Coming Appointments", coming)
        self.assertIn("01/10/2030 14:00", coming)
        self.assertNotIn("01/08/2030", coming)
        self.assertIn("01/08/2030 10:00", past)
        self.assertIn("Done", past)
        self.assertNotIn("Argo", text)

    def test_page_of_a_pet_lists_its_appointments_only(self):
        cat = self.env["animal"].create(self._pet_values(name="Luna"))
        self._book(self.receptionist, pet_id=cat.id, start="2030-01-14 09:00:00")
        text = self._text(f"/my/pets/{self.pet.id}", self.owner_user)
        coming, past = text.split("Past Appointments")
        self.assertIn("01/10/2030 14:00", coming)
        self.assertIn("01/08/2030 10:00", past)
        self.assertNotIn("01/14/2030", text)
        page = self._open(f"/my/pets/{self.pet.id}", self.owner_user).text
        self.assertIn(self._url(self.past), page)
        self.assertIn(self._url(self.coming), page)

    def test_home_page_leads_to_the_appointments(self):
        page = self._open("/my", self.owner_user).text
        self.assertIn('href="/my/bookings"', page)
        for user, count in ((self.owner_user, 2), (self.other_user, 0)):
            with self.subTest(user=user.login):
                self.authenticate(user.login, user.login)
                counters = self.make_jsonrpc_request(
                    "/my/counters", {"counters": ["booking_count"]}
                )
                self.assertEqual(counters["booking_count"], count)

    def test_owner_without_appointments_is_told_so(self):
        text = self._text("/my/bookings", self.other_user)
        self.assertIn("There are no coming appointments.", text)
        self.assertIn("There are no past appointments.", text)

    def test_many_past_appointments_are_on_several_pages(self):
        with freeze_time("2030-01-07 08:00:00"):
            self._book(self.receptionist, start="2030-01-07 09:00:00")
        with patch.object(CustomerPortal, "_items_per_page", 1):
            first = self._text("/my/bookings", self.owner_user)
            second = self._text("/my/bookings/page/2", self.owner_user)
        for text, shown, hidden in (
            (first, "01/08/2030", "01/07/2030"),
            (second, "01/07/2030", "01/08/2030"),
        ):
            self.assertIn(shown, text)
            self.assertNotIn(hidden, text)

    def test_page_of_a_coming_appointment(self):
        text = self._text(self._url(self.coming), self.owner_user)
        for detail in (
            "Pet Rex",
            "Appointment Type Check-up",
            "Date and Time 01/10/2030 14:00 (Europe/Rome)",
            f"Doctor or Groomer {self.doctor.name}",
            "Duration 30 minutes",
            "Status Confirmed",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, text)
        for later in ("Visit Outcome", "Services Performed"):
            self.assertNotIn(later, text)

    def test_page_of_a_past_appointment_shows_what_was_done(self):
        text = self._text(self._url(self.past), self.owner_user)
        self.assertIn("Visit Outcome Done", text)
        self.assertIn("Nail trim 2.00", text)
        # No prices: the invoice has them. Nor what only staff use.
        for hidden in ("37", "INTERNAL-7"):
            self.assertNotIn(hidden, text.split("Messages")[0])

    def test_page_shows_a_no_show(self):
        self.past.service_ids.unlink()
        self.past.with_user(self.receptionist).action_mark_no_show()
        text = self._text(self._url(self.past), self.owner_user)
        self.assertIn("Visit Outcome No-show", text)
        self.assertIn("There are no services on record.", text)

    def test_page_says_when_the_outcome_is_not_recorded(self):
        self.past.outcome = False
        text = self._text(self._url(self.past), self.owner_user)
        self.assertIn("Visit Outcome Not recorded", text)

    def test_past_appointment_still_says_who_it_was_with(self):
        self.doctor_combination.resource_ids.active = False
        text = self._text(self._url(self.past), self.owner_user)
        self.assertIn(f"Doctor or Groomer {self.doctor.name}", text)

    def test_rooms_are_not_shown_as_a_doctor(self):
        room = self.env["resource.resource"].create(
            {"name": "Room 1", "resource_type": "material", "tz": "UTC"}
        )
        self.doctor_combination.resource_ids |= room
        self.assertNotIn("Room 1", self._text(self._url(self.past), self.owner_user))

    def test_canceled_appointment_is_no_longer_in_the_lists(self):
        self.coming.with_user(self.receptionist).action_cancel()
        for url in ("/my/bookings", f"/my/pets/{self.pet.id}"):
            self.assertNotIn(
                self._url(self.coming), self._open(url, self.owner_user).text
            )
        # An old link still says what became of it.
        text = self._text(self._url(self.coming), self.owner_user)
        self.assertIn("Status Canceled", text)

    def test_pages_never_contain_notes_of_staff(self):
        self.past.write({"description": "Difficult owner", "name": "Beware"})
        self.past.with_user(self.doctor).message_post(body="Murmur is worse")
        for url in ("/my/bookings", self._url(self.past), f"/my/pets/{self.pet.id}"):
            page = self._open(url, self.owner_user).text
            for note in (
                *STAFF_NOTES.values(),
                "Difficult owner",
                "Beware",
                "Murmur is worse",
            ):
                with self.subTest(url=url, note=note):
                    self.assertNotIn(note, page)

    def test_direct_link_shows_nothing_to_others(self):
        token = self.past._portal_ensure_token()
        for user in self.other_user | self.kennel_user | self.groomer:
            for query in ("", f"?access_token={token}"):
                with self.subTest(user=user.login, query=query):
                    response = self._open(self._url(self.past) + query, user)
                    self.assertTrue(response.url.endswith("/my/bookings"))
                    self.assertNotIn("Rex", response.text)

    def test_link_needs_a_login_and_then_opens_the_appointment(self):
        token = self.past._portal_ensure_token()
        for query in ("", f"?access_token={token}"):
            with self.subTest(query=query):
                response = self._open(self._url(self.past) + query)
                self.assertIn("/web/login", response.url)
                self.assertIn(f"bookings%2F{self.past.id}", response.url)
                self.assertNotIn("Rex", response.text)
        self.assertIn("/web/login", self._open("/my/bookings").url)

    def test_everyone_at_a_company_sees_all_its_appointments(self):
        for user in self.kennel_user | self.colleague_user:
            with self.subTest(user=user.login):
                self.assertIn("Argo", self._text("/my/bookings", user))
                url = self._url(self.kennel_appointment)
                self.assertIn("Pet Argo", self._text(url, user))

    def test_only_the_new_owner_sees_appointments_of_a_pet_that_changed_owner(self):
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        for appointment in self.past | self.coming:
            url = self._url(appointment)
            self.assertIn("Pet Rex", self._text(url, self.other_user))
            self.assertNotIn(self.owner.name, self._text(url, self.other_user))
            self.assertNotIn("Rex", self._open(url, self.owner_user).text)
        self.assertNotIn("Rex", self._text("/my/bookings", self.owner_user))

    def test_doctor_opens_their_own_from_a_link(self):
        self.assertIn("Pet Rex", self._text(self._url(self.past), self.doctor))

    def test_addresses_of_the_oca_module_change_nothing(self):
        # They ignore the deadline and whether the visit already took place.
        token = self.coming._portal_ensure_token()
        for user in (self.owner_user, self.other_user, None):
            for appointment in self.past | self.coming:
                before = appointment.read(["active", "start", "state", "meeting_id"])
                for action in (
                    "cancel",
                    "schedule",
                    "schedule/2030/2",
                    "confirm?when=2030-01-14T10:00:00Z",
                ):
                    url = f"{self._url(appointment)}/{action}"
                    url += f"{'&' if '?' in url else '?'}access_token={token}"
                    with self.subTest(user=user and user.login, url=url):
                        self.assertNotIn("Booking", self._open(url, user).text)
                        self.env.invalidate_all()
                        self.assertEqual(
                            appointment.read(
                                ["active", "start", "state", "meeting_id"]
                            ),
                            before,
                        )

    def test_no_page_says_booking(self):
        for url in (
            "/my",
            "/my/bookings",
            self._url(self.past),
            self._url(self.coming),
            f"/my/pets/{self.pet.id}",
        ):
            with self.subTest(url=url):
                self.assertNotIn("booking", self._text(url, self.owner_user).lower())
