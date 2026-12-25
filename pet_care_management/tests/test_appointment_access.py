from freezegun import freeze_time

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import AppointmentCase


@tagged("post_install", "-at_install")
@freeze_time("2030-01-07 08:00:00")  # a Monday
class TestAppointmentAccess(AppointmentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with freeze_time("2030-01-07 08:00:00"):
            cls.with_doctor = cls._book(cls.receptionist)
            cls.with_groomer = cls._book(cls.receptionist, cls.groomer_combination)
        cls.appointments = cls.with_doctor | cls.with_groomer

    def _visible(self, records, user):
        """The records this user finds, whatever screen they use."""
        found = records.with_user(user).search([("id", "in", records.ids)])
        self.assertEqual(records.with_user(user)._filtered_access("read"), found)
        return found

    def test_doctor_and_groomer_see_only_their_own(self):
        for user, own in (
            (self.doctor, self.with_doctor),
            (self.groomer, self.with_groomer),
        ):
            other = self.appointments - own
            with self.subTest(role=user.login):
                self.assertEqual(self._visible(self.appointments, user), own)
                # The Calendar app
                self.assertEqual(
                    self._visible(self.appointments.meeting_id, user), own.meeting_id
                )
                self.assertEqual(
                    self._visible(self.appointments.meeting_id.attendee_ids, user),
                    own.meeting_id.attendee_ids,
                )
                for record in (other, other.meeting_id):
                    with self.assertRaises(AccessError):
                        record.with_user(user).read(["name"])

    def test_doctor_and_groomer_edit_only_their_own(self):
        for user, own in (
            (self.doctor, self.with_doctor),
            (self.groomer, self.with_groomer),
        ):
            other = self.appointments - own
            with self.subTest(role=user.login):
                own.with_user(user).start = "2030-01-08 10:00:00"
                self.assertEqual(own.meeting_id.start, own.start)
                for record in (other, other.meeting_id):
                    with self.assertRaises(AccessError):
                        record.with_user(user).start = "2030-01-08 11:00:00"
                with self.assertRaises(AccessError):
                    other.with_user(user).action_cancel()
                with self.assertRaises(AccessError):
                    other.meeting_id.attendee_ids.with_user(user).unlink()

    def test_receptionist_and_manager_see_and_edit_everyones(self):
        for user, start in (
            (self.receptionist, "2030-01-08 10:00:00"),
            (self.manager, "2030-01-08 11:00:00"),
        ):
            with self.subTest(role=user.login):
                self.assertEqual(
                    self._visible(self.appointments, user), self.appointments
                )
                self.assertEqual(
                    self._visible(self.appointments.meeting_id, user),
                    self.appointments.meeting_id,
                )
                self.appointments.with_user(user).write({"start": start})
                self.assertEqual(
                    set(self.appointments.mapped("state")), {"confirmed"}
                )

    def test_users_without_a_role_see_no_appointments(self):
        portal = new_test_user(
            self.env, login="owner_portal", groups="base.group_portal"
        )
        portal.partner_id = self.owner
        # With pet_care_portal, owners do see their own. Its tests cover that.
        has_portal = "pet.care.no.owner.forms" in self.env
        for user in self.no_role | portal | self.env.ref("base.public_user"):
            records = [self.with_doctor.meeting_id]
            if user != portal or not has_portal:
                records.append(self.with_doctor)
            with self.subTest(user=user.login):
                for record in records:
                    with self.assertRaises(AccessError):
                        record.with_user(user).read(["name"])

    def test_other_calendar_events_stay_visible(self):
        event = (
            self.env["calendar.event"]
            .with_user(self.manager)
            .create(
                {
                    "name": "Staff meeting",
                    "start": "2030-01-09 09:00:00",
                    "stop": "2030-01-09 10:00:00",
                }
            )
        )
        for user in self.staff | self.no_role:
            with self.subTest(user=user.login):
                self.assertEqual(self._visible(event, user), event)

    def test_previous_doctor_no_longer_sees_a_reassigned_appointment(self):
        colleague = self._new_combination(self.manager)
        self.check_up.combination_rel_ids = [(0, 0, {"combination_id": colleague.id})]
        self.with_doctor.combination_id = colleague
        self.assertFalse(self._visible(self.with_doctor, self.doctor))
        self.assertFalse(self._visible(self.with_doctor.meeting_id, self.doctor))

    def test_archived_appointment_stays_hidden_in_the_calendar(self):
        self.with_doctor.active = False
        self.assertFalse(self._visible(self.with_doctor.meeting_id, self.groomer))

    def test_doctor_books_only_with_themselves(self):
        # Automatic assignment never gives the appointment to a colleague.
        for hour in range(10, 14):
            appointment = self._book(
                self.doctor,
                combination_auto_assign=True,
                start=f"2030-01-08 {hour}:00:00",
            )
            self.assertEqual(appointment.combination_id, self.doctor_combination)
            self.assertEqual(appointment.state, "confirmed")
        with self.assertRaises(AccessError):
            self._book(
                self.doctor, self.groomer_combination, start="2030-01-08 14:00:00"
            )

    def test_doctor_cannot_take_a_room_used_in_a_colleagues_appointment(self):
        room = self.env["resource.resource"].create(
            {
                "name": "Room 1",
                "resource_type": "material",
                "calendar_id": self.working_hours.id,
                "tz": "UTC",
            }
        )
        self.groomer_combination.resource_ids |= room
        with_room = self.doctor_combination.copy(
            {"resource_ids": [(6, 0, (self.doctor_combination.resource_ids | room).ids)]}
        )
        with self.assertRaises(ValidationError):
            self.with_doctor.with_user(self.doctor).combination_id = with_room

    def test_private_calendar_of_the_organizer_does_not_lock_appointments(self):
        self.receptionist.with_user(
            self.receptionist
        ).calendar_default_privacy = "private"
        appointment = self._book(self.receptionist, start="2030-01-08 10:00:00")
        appointment = appointment.with_user(self.manager)
        appointment.start = "2030-01-08 11:00:00"
        self.assertIn(self.pet.name, appointment.meeting_id.name)
