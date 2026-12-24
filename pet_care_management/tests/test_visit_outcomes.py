from freezegun import freeze_time

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import AppointmentCase


@tagged("post_install", "-at_install")
@freeze_time("2030-01-08 12:00:00")  # after the appointments
class TestVisitOutcomes(AppointmentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with freeze_time("2030-01-07 08:00:00"):  # a Monday
            cls.with_doctor = cls._book(cls.receptionist)
            cls.with_groomer = cls._book(cls.receptionist, cls.groomer_combination)
            cls.upcoming = cls._book(cls.receptionist, start="2030-01-09 09:00:00")
        cls.env.invalidate_all()

    def test_doctor_and_groomer_mark_only_their_own(self):
        for user, own, other in (
            (self.doctor, self.with_doctor, self.with_groomer),
            (self.groomer, self.with_groomer, self.with_doctor),
        ):
            with self.subTest(role=user.login):
                own.with_user(user).action_mark_done()
                self.assertEqual(own.outcome, "done")
                own.with_user(user).action_mark_no_show()
                self.assertEqual(own.outcome, "no_show")
                with self.assertRaises(AccessError):
                    other.with_user(user).action_mark_done()
                own.outcome = False

    def test_receptionist_and_manager_mark_everyones(self):
        past = self.with_doctor | self.with_groomer
        for user in self.receptionist | self.manager:
            with self.subTest(role=user.login):
                past.with_user(user).action_mark_no_show()
                self.assertEqual(set(past.mapped("outcome")), {"no_show"})
                past.outcome = False

    def test_users_without_a_role_cannot_mark(self):
        with self.assertRaises(AccessError):
            self.with_doctor.with_user(self.no_role).action_mark_done()

    def test_outcome_does_not_change_the_state(self):
        for mark in ("action_mark_done", "action_mark_no_show"):
            getattr(self.with_doctor.with_user(self.doctor), mark)()
            self.assertEqual(self.with_doctor.state, "confirmed")
            self.assertEqual(str(self.with_doctor.start), "2030-01-08 09:00:00")
            self.assertTrue(self.with_doctor.meeting_id)

    def test_outcome_keeps_who_was_assigned_automatically(self):
        with freeze_time("2030-01-07 08:00:00"):
            appointment = self._book(
                self.receptionist,
                combination_auto_assign=True,
                start="2030-01-08 10:00:00",
            )
        assigned = appointment.combination_id.sudo()
        # Since then, this person's working hours changed. Anyone can have been
        # assigned, and an upcoming appointment would not allow the change.
        self.upcoming.action_cancel()
        assigned.resource_ids.calendar_id = self.working_hours.copy(
            {"attendance_ids": [(5, 0, 0)]}
        )
        self.env.invalidate_all()
        appointment.with_user(self.receptionist).action_mark_done()
        self.assertEqual(appointment.combination_id, assigned)
        self.assertEqual(appointment.outcome, "done")

    def test_wrong_outcome_is_corrected_on_the_form(self):
        self.with_doctor.with_user(self.doctor).action_mark_no_show()
        with Form(self.with_doctor.with_user(self.doctor)) as form:
            form.outcome = False
        self.assertFalse(self.with_doctor.outcome)

    def test_only_started_appointments_have_an_outcome(self):
        with freeze_time("2030-01-07 08:00:00"):
            unscheduled = self._book(self.receptionist, start=False)
        for appointment in self.upcoming | unscheduled:
            with self.assertRaises(ValidationError):
                appointment.with_user(self.receptionist).action_mark_done()
        with freeze_time("2030-01-09 09:00:00"):
            self.upcoming.invalidate_recordset()
            self.upcoming.with_user(self.doctor).action_mark_done()
        self.assertEqual(self.upcoming.outcome, "done")

    def test_appointment_with_an_outcome_is_not_moved_or_canceled(self):
        appointment = self.with_doctor.with_user(self.receptionist)
        appointment.action_mark_no_show()
        with self.assertRaises(ValidationError):
            appointment.start = "2030-01-10 09:00:00"
        with self.assertRaises(ValidationError):
            appointment.meeting_id.write(
                {"start": "2030-01-10 09:00:00", "stop": "2030-01-10 09:30:00"}
            )
        with self.assertRaises(ValidationError):
            appointment.action_cancel()
        self.assertEqual(appointment.outcome, "no_show")
        self.assertEqual(str(appointment.start), "2030-01-08 09:00:00")

    def test_duplicate_has_no_outcome(self):
        self.with_doctor.with_user(self.doctor).action_mark_done()
        self.assertFalse(self.with_doctor.with_user(self.receptionist).copy().outcome)
