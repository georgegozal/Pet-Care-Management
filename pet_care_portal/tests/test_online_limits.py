import psycopg2
from freezegun import freeze_time

from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from .common import PortalAppointmentCase
from .test_online_appointments import OnlineAppointmentCase


class OnlineLimitCase(OnlineAppointmentCase):
    def _set(self, **limits):
        """Change the settings like an administrator does."""
        settings = Form(
            self.env["res.config.settings"].with_user(self.env.ref("base.user_admin"))
        )
        for name, value in limits.items():
            settings[name] = value
        settings.save().execute()
        self.env.flush_all()


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestDaysAhead(OnlineLimitCase):
    """How far ahead owners can make an online appointment."""

    def test_owners_can_make_one_60_days_ahead_by_default(self):
        # It is 9 January, so until 10 March, which is a Sunday.
        self.assertEqual(self._times()[-1], "2030-03-08 15:30:00")

    def test_administrator_changes_how_many_days(self):
        self._set(online_days_ahead=5)
        # All of Monday, although it is only 13:00 now.
        self.assertEqual(self._times()[-1], "2030-01-14 15:30:00")

    def test_one_day_ahead_leaves_the_rest_of_tomorrow(self):
        # Not closer than 24 hours, so from 13:00 in Rome.
        self._set(online_days_ahead=1)
        times = self._times()
        self.assertEqual(times[0], "2030-01-10 12:00:00")
        self.assertEqual(times[-1], "2030-01-10 15:30:00")

    def test_time_beyond_the_limit_is_refused(self):
        self._set(online_days_ahead=5)
        before = self._all()
        response = self._submit(start="2030-01-15 09:00:00")
        self.assertIn("This time is not free any more.", response.text)
        self.assertEqual(self._all(), before)
        self._set(online_days_ahead=6)
        self._made(start="2030-01-15 09:00:00")

    def test_staff_make_appointments_further_ahead(self):
        self._set(online_days_ahead=5)
        appointment = self._book(self.receptionist, start="2030-06-11 09:00:00")
        self.assertEqual(appointment.state, "confirmed")

    def test_each_company_has_its_own_number_of_days(self):
        other = self.env["res.company"].create({"name": "Other"})
        other.online_days_ahead = 5
        self.owner_user.company_ids += other
        self.grooming.company_id = other
        times = self._times(type_id=self.grooming.id)
        self.assertEqual(times[-1], "2030-01-14 15:30:00")
        self.assertEqual(self._times()[-1], "2030-03-08 15:30:00")

    @mute_logger("odoo.sql_db")
    def test_at_least_one_day(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.env.company.online_days_ahead = 0
            self.env.flush_all()


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestAppointmentLimit(OnlineLimitCase):
    """How many coming online appointments an owner can have."""

    LIMIT = "You have reached the limit of coming online appointments"

    def _make(self, day, *args, **values):
        return self._made(*args, start=f"2030-01-{day} 09:00:00", **values)

    def _assert_refused(self, *args, **values):
        before = self._all()
        response = self._submit(*args, start="2030-01-25 09:00:00", **values)
        self.assertIn(self.LIMIT, response.text)
        self.assertEqual(self._all(), before)

    def test_owner_can_have_5_by_default(self):
        for day in range(14, 19):
            self._make(day)
        self._assert_refused()

    def test_owner_is_told_before_choosing_a_time(self):
        self._set(online_appointment_limit=1)
        self.assertTrue(self._times())
        self._make(14)
        choices = f"?pet_id={self.pet.id}&type_id={self.check_up.id}"
        for query in ("", choices):
            text = self._text(f"/my/bookings/new{query}", self.owner_user)
            self.assertIn(f"{self.LIMIT}, which is 1. Please call us", text)
        self.assertFalse(self._times())

    def test_accounts_of_a_company_count_together(self):
        self._set(online_appointment_limit=1)
        self._make(14, self.kennel_user, pet_id=self.kennel_pet.id)
        self._assert_refused(self.colleague_user, pet_id=self.kennel_pet.id)
        # Other owners are not affected.
        self._make(15)

    def test_canceled_past_and_staff_appointments_do_not_count(self):
        # Rex already has a coming appointment that staff made.
        self._set(online_appointment_limit=1)
        self._make(14).with_user(self.receptionist).action_cancel()
        self._make(15)
        self._assert_refused()
        with freeze_time("2030-01-15 09:10:00"):
            self._make(17)

    def test_limit_does_not_apply_to_staff(self):
        self._set(online_appointment_limit=1)
        self._make(14)
        appointment = self._book(self.receptionist, start="2030-01-15 09:00:00")
        self.assertEqual(appointment.state, "confirmed")

    def test_each_company_has_its_own_limit(self):
        other = self.env["res.company"].create({"name": "Other"})
        self.owner_user.company_ids += other
        self.grooming.company_id = other
        self._set(online_appointment_limit=1)
        self._make(14)
        self._assert_refused()
        self._make(15, type_id=self.grooming.id)

    @mute_logger("odoo.sql_db")
    def test_at_least_one_appointment(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.env.company.online_appointment_limit = 0
            self.env.flush_all()
