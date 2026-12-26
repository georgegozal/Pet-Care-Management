from odoo import fields
from odoo.tests import TransactionCase, tagged

from .common import is_demo_wanted

ROLES = ("doctor", "groomer", "receptionist", "manager")


@tagged("-standard", "pet_care_demo", "post_install", "-at_install")
class TestDemo(TransactionCase):
    """What a visitor of the demo finds, on the day it is installed.

    Only runs when asked for, on a database with demo data. It fails when Odoo
    left the demo data out, which Odoo itself only logs.
    """

    def _as(self, role):
        user = self.env["res.users"].search([("login", "=", f"demo_{role}")])
        self.assertTrue(user, f"There is no {role}")
        return self.env(user=user)

    def test_each_role_has_a_user(self):
        for role in ROLES:
            with self.subTest(role=role):
                user = self._as(role).user
                credential = {
                    "login": user.login,
                    "password": user.login,
                    "type": "password",
                }
                user._check_credentials(credential, {"interactive": True})
                self.assertEqual(
                    [
                        one
                        for one in ROLES
                        if user.has_group(f"pet_care_management.group_{one}")
                    ],
                    ["receptionist", "manager"] if role == "manager" else [role],
                )

    def test_the_business_has_a_logo_of_its_own(self):
        self.assertFalse(self._as("manager").company.uses_default_logo)

    def test_there_are_private_owners_and_a_company(self):
        owners = self._as("receptionist")["animal"].search([]).owner_id
        self.assertIn(True, owners.mapped("is_company"))
        self.assertGreater(len(owners.filtered(lambda one: not one.is_company)), 1)

    def test_every_pet_has_a_picture(self):
        pets = self._as("receptionist")["animal"].search([])
        self.assertTrue(pets)
        self.assertFalse(pets.filtered(lambda one: not one.image).mapped("name"))

    def test_pets_have_health_details_and_vaccinations(self):
        pets = self._as("doctor")["animal"].search([])
        for name in (
            "microchip_number",
            "allergies",
            "handling_notes",
            "medical_notes",
            "vaccination_ids",
        ):
            with self.subTest(field=name):
                self.assertTrue(pets.filtered(name))

    def test_appointments_lie_around_today(self):
        appointments = self._as("receptionist")["resource.booking"].search([])
        now = fields.Datetime.now()
        past = appointments.filtered(lambda one: one.start < now)
        coming = appointments - past
        self.assertGreater(len(past.filtered(lambda one: one.outcome == "done")), 1)
        self.assertEqual(len(past.filtered(lambda one: one.outcome == "no_show")), 1)
        self.assertTrue(all(past.mapped("outcome")))
        self.assertGreater(len(coming), 1)
        self.assertEqual(set(appointments.mapped("state")), {"confirmed"})
        for appointment in appointments:
            self.assertLess(abs((appointment.start - now).days), 9)
            # On the hour, whatever the time of the installation.
            self.assertEqual(
                appointment.start,
                appointment.start.replace(minute=0, second=0, microsecond=0),
            )

    def test_appointment_types_have_working_hours_and_staff(self):
        types = self._as("receptionist")["resource.booking.type"].search([])
        self.assertGreater(len(types), 1)
        for one in types:
            with self.subTest(type=one.name):
                self.assertTrue(one.resource_calendar_id.attendance_ids)
                self.assertTrue(one.combination_rel_ids)

    def test_doctor_and_groomer_have_appointments_of_their_own(self):
        for role in ("doctor", "groomer"):
            with self.subTest(role=role):
                self.assertTrue(self._as(role)["resource.booking"].search([]))

    def test_receptionist_can_make_another_appointment(self):
        """The working hours leave room for a visitor to try it."""
        env = self._as("receptionist")
        coming = env["resource.booking"].search(
            [("start", ">", fields.Datetime.now())], order="start", limit=1
        )
        appointment = coming.copy(
            {
                "start": fields.Datetime.add(coming.start, weeks=1),
                "combination_id": coming.combination_id.id,
            }
        )
        self.assertEqual(appointment.state, "confirmed")


@tagged("post_install", "-at_install")
class TestNoDemo(TransactionCase):
    def test_a_database_without_demo_data_has_none_of_it(self):
        if is_demo_wanted(self.env):
            self.skipTest("This database was made with demo data")
        demo = self.env["ir.model.data"].search(
            [("module", "=like", "pet_care_%"), ("name", "=like", "demo_%")]
        )
        self.assertFalse(demo.mapped("complete_name"))
        self.assertFalse(self.env["animal"].search([]))
