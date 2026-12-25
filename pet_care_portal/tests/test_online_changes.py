from datetime import timedelta

from freezegun import freeze_time
from lxml import html

from odoo import fields
from odoo.http import Request
from odoo.tests import tagged

from odoo.addons.mail.tests.common import MailCase

from .common import PortalAppointmentCase


class OnlineChangeCase(PortalAppointmentCase):
    """Rex has a check-up with the doctor on Thursday at 14:00 in Rome.

    Staff made it, and its type is not bookable online. It is Wednesday 13:00.
    Owners can change it until 24 hours before, so for one more hour.

    All times below are in UTC, one hour earlier.
    """

    TOO_LATE = "It is too late to move or cancel this appointment online."

    def _state(self, appointment):
        """Everything that a change could touch."""
        self.env.invalidate_all()
        event = appointment.meeting_id
        return (
            appointment.read(
                ["active", "start", "stop", "state", "combination_id", "outcome"]
            ),
            event.read(["start", "stop", "partner_ids", "user_id"]),
            event.attendee_ids.mapped("state"),
            len(appointment.message_ids),
        )

    def _page(self, action, appointment=None, user=None):
        appointment = appointment or self.coming
        url = f"{self._url(appointment)}/{action}"
        return html.fromstring(self._open(url, user or self.owner_user).text)

    def _submit(self, action, appointment=None, user=None, **values):
        """Send the form like a browser would, or with changed values."""
        user = user or self.owner_user
        self.authenticate(user.login, user.login)
        response = self.url_open(
            f"{self._url(appointment or self.coming)}/{action}",
            data={"csrf_token": Request.csrf_token(self), **values},
        )
        self.env.invalidate_all()
        return response


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestCancelOnline(OnlineChangeCase):
    def test_owner_cancels_an_appointment(self):
        event = self.coming.meeting_id
        response = self._submit("cancel")
        self.assertIn("Your appointment is canceled.", response.text)
        self.assertEqual(self.coming.state, "canceled")
        self.assertFalse(event.exists())

    def test_opening_the_link_only_asks_for_confirmation(self):
        before = self._state(self.coming)
        page = self._page("cancel")
        self.assertEqual(self._state(self.coming), before)
        form = page.xpath("//div[@id='wrap']//form[@method='post']")
        self.assertEqual(len(form), 1)
        self.assertEqual(form[0].get("action"), f"{self._url(self.coming)}/cancel")
        # The owner sees what they are about to cancel.
        text = " ".join(page.xpath("//div[@id='wrap']")[0].text_content().split())
        self.assertIn("Rex", text)
        self.assertIn("01/10/2030 14:00 (Europe/Rome)", text)

    def test_type_that_is_bookable_online_makes_no_difference(self):
        self.check_up.bookable_online = True
        self._submit("cancel")
        self.assertEqual(self.coming.state, "canceled")

    def test_colleague_cancels_for_the_company(self):
        self._submit("cancel", self.kennel_appointment, self.colleague_user)
        self.assertEqual(self.kennel_appointment.state, "canceled")


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestMoveOnline(OnlineChangeCase):
    def _times(self, appointment=None):
        """All times that the page offers, over all its weeks."""
        page = self._page("move", appointment)
        times = []
        while True:
            times += page.xpath("//input[@name='start']/@value")
            following = page.xpath("//a[@rel='next']/@href")
            if not following:
                return times
            page = html.fromstring(self._open(following[0], self.owner_user).text)

    def _assert_refused(self, **values):
        before = self._state(self.coming)
        response = self._submit("move", **values)
        self.assertIn("This time is not free any more.", response.text)
        self.assertEqual(self._state(self.coming), before)
        return response

    def test_owner_moves_an_appointment(self):
        event = self.coming.meeting_id
        response = self._submit("move", start="2030-01-14 09:00:00")
        self.assertIn("Your appointment was moved.", response.text)
        self.assertIn("01/14/2030 10:00", response.text)
        self.assertEqual(str(self.coming.start), "2030-01-14 09:00:00")
        self.assertEqual(str(self.coming.stop), "2030-01-14 09:30:00")
        self.assertEqual(self.coming.state, "confirmed")
        self.assertEqual(self.coming.combination_id, self.doctor_combination)
        # The same event in the calendar, still of the receptionist who made it.
        self.assertEqual(self.coming.meeting_id, event)
        self.assertEqual(str(event.start), "2030-01-14 09:00:00")
        self.assertEqual(event.user_id, self.receptionist)
        self.assertEqual(event.partner_ids, self.owner | self.doctor.partner_id)

    def test_only_free_times_of_the_same_doctor_are_offered(self):
        times = self._times()
        # From 24 hours ahead. The time it has now is not another one.
        self.assertEqual(
            times[:4],
            [f"2030-01-10 {time}:00" for time in ("12:00", "12:30", "13:30", "14:00")],
        )
        # The kennel has the doctor then, although the groomer is free.
        self.assertNotIn("2030-01-11 09:00:00", times)
        self.assertIn("2030-01-11 09:30:00", times)
        # No weekend, and no more than 60 days ahead.
        self.assertFalse([one for one in times if one.startswith("2030-01-12")])
        self.assertEqual(times[-1], "2030-03-08 15:30:00")

    def test_longer_appointment_needs_a_longer_free_time(self):
        self.coming.with_user(self.receptionist).duration = 1
        times = self._times()
        self.assertNotIn("2030-01-11 08:30:00", times)
        self.assertIn("2030-01-11 08:00:00", times)
        # Its own time is not in its way.
        self.assertIn("2030-01-10 13:30:00", times)
        self._submit("move", start="2030-01-10 13:30:00")
        self.assertEqual(str(self.coming.start), "2030-01-10 13:30:00")
        self.assertEqual(self.coming.duration, 1)

    def test_with_anyone_it_stays_with_the_same_person_if_possible(self):
        self.check_up.with_user(self.manager).combination_assignment = "sorted"
        self.coming.with_user(self.receptionist).write(
            {
                "combination_auto_assign": False,
                "combination_id": self.groomer_combination.id,
            }
        )
        self.coming.combination_auto_assign = True
        self._submit("move", start="2030-01-14 09:00:00")
        self.assertEqual(self.coming.combination_id, self.groomer_combination)
        # Only the doctor is free then.
        self._book(
            self.receptionist, self.groomer_combination, start="2030-01-15 09:00:00"
        )
        event = self.coming.meeting_id
        response = self._submit("move", start="2030-01-15 09:00:00")
        self.assertIn(self.doctor.name, response.text)
        self.assertEqual(self.coming.combination_id, self.doctor_combination)
        self.assertEqual(event.partner_ids, self.owner | self.doctor.partner_id)
        self.assertEqual(self.coming.state, "confirmed")

    def test_with_anyone_the_same_person_can_get_another_room(self):
        self.check_up.with_user(self.manager).combination_assignment = "sorted"
        rooms = self.env["resource.resource"].create(
            [{"name": name, "resource_type": "material"} for name in ("A", "B")]
        )
        rooms.calendar_id = self.working_hours
        in_b = self.doctor_combination.copy(
            {"resource_ids": self.doctor_combination.resource_ids + rooms[1]}
        )
        self.doctor_combination.resource_ids += rooms[0]
        # The groomer comes before the doctor in room B.
        self.check_up.combination_rel_ids = [
            (0, 0, {"combination_id": in_b.id, "sequence": 999})
        ]
        self._book(
            self.receptionist,
            self.env["resource.booking.combination"].create(
                {"resource_ids": rooms[0].ids}
            ),
            start="2030-01-14 09:00:00",
        )
        self.coming.combination_auto_assign = True
        self._submit("move", start="2030-01-14 09:00:00")
        self.assertEqual(str(self.coming.start), "2030-01-14 09:00:00")
        self.assertEqual(self.coming.combination_id, in_b)

    def test_page_says_when_it_can_become_someone_else(self):
        url = f"{self._url(self.coming)}/move"
        warning = "someone else will take the appointment"
        self.assertNotIn(warning, self._text(url, self.owner_user))
        self.coming.combination_auto_assign = True
        self.assertIn(warning, self._text(url, self.owner_user))

    def test_times_that_were_not_offered_leave_it_as_it_was(self):
        for start in (
            # In the past, closer than 24 hours, taken, in the weekend, before the
            # doctor starts, between two times, too far ahead, and not a time.
            "2030-01-08 10:00:00",
            "2030-01-10 11:30:00",
            "2030-01-11 09:00:00",
            "2030-01-12 09:00:00",
            "2030-01-14 07:00:00",
            "2030-01-14 09:10:00",
            "2030-03-11 09:00:00",
            "tomorrow",
            "",
        ):
            with self.subTest(start=start):
                self._assert_refused(start=start)

    def test_time_that_was_taken_in_the_meantime(self):
        self._book(self.receptionist, start="2030-01-14 09:00:00")
        response = self._assert_refused(start="2030-01-14 09:00:00", week="2030-01-14")
        # The owner goes on from there.
        times = html.fromstring(response.text).xpath("//input[@name='start']/@value")
        self.assertIn("2030-01-14 09:30:00", times)
        self.assertNotIn("2030-01-14 09:00:00", times)

    def test_changed_form_changes_nothing_else(self):
        self._submit(
            "move",
            start="2030-01-14 09:00:00",
            combination_id=self.groomer_combination.id,
            pet_id=self.kennel_pet.id,
        )
        self.assertEqual(self.coming.combination_id, self.doctor_combination)
        self.assertEqual(self.coming.pet_id, self.pet)

    def test_opening_the_page_moves_nothing(self):
        before = self._state(self.coming)
        self._page("move?start=2030-01-14 09:00:00")
        self.assertEqual(self._state(self.coming), before)

    def test_page_without_free_times_says_to_call(self):
        self.doctor_combination.resource_ids.active = False
        text = self._text(f"{self._url(self.coming)}/move", self.owner_user)
        self.assertIn("call us", text)
        self.assertFalse(self._times())

    def test_previous_time_is_free_again(self):
        self._submit("move", start="2030-01-14 09:00:00")
        again = self._book(self.receptionist, start="2030-01-10 13:00:00")
        self.assertEqual(again.state, "confirmed")

    def test_sending_it_twice_is_no_error(self):
        for _count in range(2):
            response = self._submit("move", start="2030-01-14 09:00:00")
            self.assertIn("Your appointment was moved.", response.text)


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestReminderOfMoved(OnlineChangeCase, MailCase):
    def _reminded(self, now):
        """The owner's reminders in the hour before this moment."""
        now = fields.Datetime.to_datetime(now)
        with freeze_time(now), self.mock_mail_gateway():
            self.env["calendar.alarm_manager"].with_context(
                lastcall=now - timedelta(hours=1)
            )._send_reminder()
        return [one for one in self._mails if self.owner.email in str(one["email_to"])]

    def test_reminder_follows_the_new_time(self):
        self._submit("move", start="2030-01-15 09:00:00")
        self.assertFalse(self._reminded("2030-01-09 13:05:00"))
        self.assertEqual(len(self._reminded("2030-01-14 09:05:00")), 1)


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestChangeDeadline(OnlineChangeCase):
    """Until when owners can move and cancel, and who else cannot."""

    def _assert_no_change(self, user=None, appointment=None):
        appointment = appointment or self.coming
        before = self._state(appointment)
        token = appointment._portal_ensure_token()
        when = "2030-01-21T09:00:00Z"
        for url in (
            "move",
            "cancel",
            "schedule",
            "schedule/2030/1",
            f"confirm?when={when}",
        ):
            url += f"{'&' if '?' in url else '?'}access_token={token}"
            for method in ("GET", "POST"):
                with self.subTest(url=url, method=method, user=user and user.login):
                    if method == "GET":
                        self._open(f"{self._url(appointment)}/{url}", user)
                    elif user:
                        self._submit(
                            url, appointment, user, start="2030-01-21 09:00:00"
                        )
                    else:
                        self.authenticate(None, None)
                        self.url_open(
                            f"{self._url(appointment)}/{url}",
                            data={
                                "csrf_token": Request.csrf_token(self),
                                "start": "2030-01-21 09:00:00",
                            },
                        )
                    self.assertEqual(self._state(appointment), before)

    def _links(self, page):
        return page.xpath(
            "//div[@id='wrap']//a[contains(@href, '/move')"
            " or contains(@href, '/cancel')]"
        )

    def _coming_page(self, user=None):
        page = self._open(self._url(self.coming), user or self.owner_user)
        page = html.fromstring(page.text)
        text = " ".join(page.xpath("//div[@id='wrap']")[0].text_content().split())
        return page, text

    def test_page_says_until_when(self):
        page, text = self._coming_page()
        self.assertIn(
            "You can move or cancel this appointment until "
            "01/09/2030 14:00 (Europe/Rome)",
            text,
        )
        self.assertNotIn(self.TOO_LATE, text)
        self.assertEqual(len(self._links(page)), 2)

    @freeze_time("2030-01-09 13:00:00")
    def test_until_the_deadline_itself(self):
        self._submit("cancel")
        self.assertEqual(self.coming.state, "canceled")

    @freeze_time("2030-01-09 13:00:01")
    def test_after_the_deadline_owners_are_told_to_call(self):
        page, text = self._coming_page()
        self.assertIn(f"{self.TOO_LATE} Please call us.", text)
        self.assertNotIn("You can move or cancel", text)
        self.assertFalse(self._links(page))
        self._assert_no_change(self.owner_user)

    def test_deadline_is_that_of_the_type(self):
        self.check_up.with_user(self.manager).modifications_deadline = 48
        self.env.flush_all()
        self.assertIn(self.TOO_LATE, self._coming_page()[1])
        self._assert_no_change(self.owner_user)

    @freeze_time("2030-01-10 13:00:00")
    def test_once_it_started(self):
        # Also when the type has no deadline.
        self.check_up.with_user(self.manager).modifications_deadline = 0
        self.env.flush_all()
        page, text = self._coming_page()
        self.assertFalse(self._links(page))
        self.assertNotIn("call us", text)
        self._assert_no_change(self.owner_user)

    def test_once_it_has_an_outcome(self):
        self._assert_no_change(self.owner_user, self.past)

    def test_canceled_one_stays_canceled(self):
        self.coming.with_user(self.receptionist).action_cancel()
        page, _text = self._coming_page()
        self.assertFalse(self._links(page))
        self._assert_no_change(self.owner_user)

    def test_others_change_nothing(self):
        for user in (self.other_user, self.kennel_user, None):
            self._assert_no_change(user)

    def test_staff_do_it_in_the_app(self):
        page, _text = self._coming_page(self.doctor)
        self.assertFalse(self._links(page))
        self._assert_no_change(self.doctor)

    def test_another_site_cannot_send_the_form(self):
        before = self._state(self.coming)
        for action in ("move", "cancel"):
            response = self._submit(
                action, start="2030-01-14 09:00:00", csrf_token="x"
            )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(self._state(self.coming), before)

    @freeze_time("2030-01-10 12:50:00")
    def test_staff_still_move_and_cancel(self):
        coming = self.coming.with_user(self.receptionist)
        coming.start = "2030-01-10 14:00:00"
        self.assertEqual(coming.state, "confirmed")
        coming.action_cancel()
        self.assertEqual(coming.state, "canceled")
