from freezegun import freeze_time

from odoo.exceptions import AccessError
from odoo.fields import Date
from odoo.tests import Form, new_test_user, tagged

from .common import PetCareCase


@tagged("post_install", "-at_install")
class TestVaccinations(PetCareCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rabies = cls.env["pet.vaccination.type"].create({"name": "Rabies"})
        cls.pet = cls.env["animal"].create(cls._pet_values())
        cls.vaccination = cls.env["pet.vaccination"].create(cls._vaccination_values())

    @classmethod
    def _vaccination_values(cls, **values):
        return {
            "pet_id": cls.pet.id,
            "type_id": cls.rabies.id,
            "date": "2025-01-15",
            "doctor_id": cls.doctor.id,
            **values,
        }

    @freeze_time("2026-03-10")
    def test_doctor_records_a_vaccination_on_the_pet(self):
        pet = self.env["animal"].create(self._pet_values())
        pet_form = Form(pet.with_user(self.doctor))
        with pet_form.vaccination_ids.new() as line:
            line.type_id = self.rabies
        pet_form.save()
        vaccination = pet.vaccination_ids
        self.assertEqual(vaccination.type_id, self.rabies)
        self.assertEqual(vaccination.date, Date.to_date("2026-03-10"))
        self.assertEqual(vaccination.doctor_id, self.doctor)
        self.assertEqual(vaccination.next_due_date, Date.to_date("2027-03-10"))

    def test_next_due_date_is_suggested_and_can_be_changed(self):
        pet_form = Form(self.pet.with_user(self.doctor))
        with pet_form.vaccination_ids.new() as line:
            line.type_id = self.rabies
            line.date = "2024-02-29"
            self.assertEqual(line.next_due_date, Date.to_date("2025-02-28"))
            line.next_due_date = "2027-02-28"
        pet_form.save()
        vaccination = self.pet.vaccination_ids - self.vaccination
        self.assertEqual(vaccination.next_due_date, Date.to_date("2027-02-28"))
        vaccination.with_user(self.doctor).next_due_date = False
        self.assertFalse(vaccination.next_due_date)

    def test_doctor_corrects_and_removes_a_colleagues_vaccination(self):
        colleague = new_test_user(
            self.env,
            login="other_doctor",
            groups="pet_care_management.group_doctor",
        )
        vaccination = self.vaccination.with_user(colleague)
        vaccination.next_due_date = "2025-07-15"
        self.assertEqual(vaccination.next_due_date, Date.to_date("2025-07-15"))
        vaccination.unlink()
        self.assertFalse(self.pet.vaccination_ids)

    def test_doctor_manager_and_receptionist_read_vaccinations(self):
        for user in self.doctor | self.manager | self.receptionist:
            with self.subTest(role=user.login):
                self.env.invalidate_all()
                vaccination = self.pet.with_user(user).vaccination_ids
                self.assertEqual(vaccination, self.vaccination)
                self.assertEqual(vaccination.type_id.name, "Rabies")
                self.assertEqual(
                    len(Form(self.pet.with_user(user)).vaccination_ids), 1
                )

    def test_groomer_and_users_without_a_role_cannot_read_vaccinations(self):
        for user in self.groomer | self.no_role:
            with self.subTest(user=user.login):
                self.env.invalidate_all()
                with self.assertRaises(AccessError):
                    self.vaccination.with_user(user).read(["date"])
                with self.assertRaises(AccessError):
                    self.env["pet.vaccination"].with_user(user).search([])
                with self.assertRaises(AccessError):
                    self.pet.with_user(user).read(["vaccination_ids"])
                for condition in (
                    ("vaccination_ids.type_id", "=", self.rabies.id),
                    ("vaccination_ids", "=", False),
                    ("vaccination_ids", "!=", False),
                    ("vaccination_ids", "in", self.vaccination.ids),
                ):
                    with self.subTest(condition=condition):
                        with self.assertRaises(AccessError):
                            self.env["animal"].with_user(user).search([condition])
                with self.assertRaises(AssertionError):
                    Form(self.pet.with_user(user)).vaccination_ids

    def test_only_doctor_changes_vaccinations(self):
        for user in (self.staff - self.doctor) | self.no_role:
            pet = self.pet.with_user(user)
            vaccination = self.vaccination.with_user(user)
            line = {"type_id": self.rabies.id, "doctor_id": self.doctor.id}
            attempts = {
                "create": lambda: vaccination.create(self._vaccination_values()),
                "edit": lambda: vaccination.write({"date": "2025-02-01"}),
                "delete": lambda: vaccination.unlink(),
                "add on the pet": lambda: pet.write(
                    {"vaccination_ids": [(0, 0, line)]}
                ),
                "remove from the pet": lambda: pet.write(
                    {"vaccination_ids": [(2, self.vaccination.id)]}
                ),
            }
            for name, attempt in attempts.items():
                with self.subTest(user=user.login, attempt=name):
                    with self.assertRaises(AccessError):
                        attempt()

    def test_other_roles_cannot_edit_vaccinations_on_the_pet_screen(self):
        for user in self.manager | self.receptionist:
            with self.subTest(role=user.login):
                pet_form = Form(self.pet.with_user(user))
                with self.assertRaises(AssertionError):
                    pet_form.vaccination_ids.new()

    def test_manager_deletes_a_pet_with_vaccinations(self):
        self.pet.with_user(self.manager).unlink()
        self.assertFalse(self.vaccination.exists())

    def test_only_manager_configures_vaccination_types(self):
        types = self.env["pet.vaccination.type"]
        types.with_user(self.manager).create({"name": "Leptospirosis"})
        for user in (self.staff - self.manager) | self.no_role:
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                types.with_user(user).create({"name": "Leptospirosis"})
