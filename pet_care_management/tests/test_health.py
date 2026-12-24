from odoo.exceptions import AccessError
from odoo.tests import Form, tagged

from .common import PetCareCase


@tagged("post_install", "-at_install")
class TestHealth(PetCareCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.health_details = {
            "microchip_number": "380260000000001",
            "allergies": "Chicken",
            "handling_notes": "Bites when scared",
            "medical_notes": "Heart murmur",
        }
        cls.pet = cls.env["animal"].create(cls._pet_values(**cls.health_details))
        cls.readable = {
            cls.doctor: set(cls.health_details),
            cls.manager: set(cls.health_details),
            cls.receptionist: set(cls.health_details) - {"medical_notes"},
            cls.groomer: {"allergies", "handling_notes"},
            cls.no_role: set(),
        }

    def test_doctor_records_health_details_on_the_pet(self):
        # The pet was registered by someone else.
        pet_form = Form(self.pet.with_user(self.doctor))
        for name in self.health_details:
            pet_form[name] = f"New {name}"
        pet_form.save()
        for name in self.health_details:
            self.assertEqual(self.pet[name], f"New {name}")

    def test_each_role_reads_only_the_health_details_it_needs(self):
        for user, readable in self.readable.items():
            pet = self.pet.with_user(user)
            for name, value in self.health_details.items():
                with self.subTest(user=user.login, field=name):
                    self.env.invalidate_all()
                    domain = [("id", "=", pet.id), (name, "=", value)]
                    if name in readable:
                        self.assertEqual(pet.read([name])[0][name], value)
                        self.assertEqual(pet.search(domain), pet)
                        continue
                    with self.assertRaises(AccessError):
                        pet.read([name])
                    with self.assertRaises(AccessError):
                        pet.search(domain)
                    with self.assertRaises(AccessError):
                        pet.read_group([], [name], [name])
                    with self.assertRaises(AccessError):
                        self.owner.with_user(user).search(
                            [(f"pet_ids.{name}", "=", value)]
                        )

    def test_only_doctor_changes_health_details(self):
        for user in (self.staff - self.doctor) | self.no_role:
            for name in self.health_details:
                with self.subTest(user=user.login, field=name):
                    with self.assertRaises(AccessError):
                        self.pet.with_user(user).write({name: "Changed"})
                    with self.assertRaises(AccessError):
                        self.env["animal"].with_user(user).create(
                            self._pet_values(**{name: "Changed"})
                        )
                    with self.assertRaises(AccessError):
                        self.env["animal"].with_user(user).with_context(
                            **{f"default_{name}": "Changed"}
                        ).create(self._pet_values())

    def test_screens_show_each_role_only_what_it_needs(self):
        for user, readable in self.readable.items():
            with self.subTest(user=user.login):
                pet_form = Form(self.pet.with_user(user))
                for name, value in self.health_details.items():
                    if name not in readable:
                        with self.assertRaises(AssertionError):
                            pet_form[name]
                        continue
                    self.assertEqual(pet_form[name], value)
                    if user != self.doctor:
                        with self.assertRaises(AssertionError):
                            pet_form[name] = "Changed"

    def test_receptionist_and_manager_still_edit_and_duplicate_pets(self):
        for user in self.receptionist | self.manager:
            with self.subTest(role=user.login):
                pet_form = Form(self.pet.with_user(user))
                pet_form.weight = 9.5
                pet = pet_form.save()
                self.assertEqual(pet.weight, 9.5)
                # Health details belong to one pet.
                self.assertFalse(pet.copy().sudo().microchip_number)
        self.assertEqual(self.pet.medical_notes, "Heart murmur")
