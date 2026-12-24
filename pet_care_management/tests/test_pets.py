import re

import psycopg2
from freezegun import freeze_time

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger

from .common import PetCareCase


@tagged("post_install", "-at_install")
class TestPets(PetCareCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.no_role = new_test_user(
            cls.env, login="no_role", groups="base.group_user"
        )

    def test_receptionist_registers_an_owner_and_their_pets(self):
        env = self.env(user=self.receptionist)
        owner_form = Form(env["res.partner"])
        owner_form.name = "Anna Rossi"
        owner = owner_form.save()
        action = owner.action_view_pets()
        for name in ("Rex", "Luna"):
            pet_form = Form(env["animal"].with_context(**action["context"]))
            pet_form.name = name
            pet_form.species_id = self.dog
            pet_form.breed_id = self.beagle
            pet_form.birth_date = "2024-03-10"
            pet_form.gender = "male"
            pet_form.weight = 12.5
            self.assertEqual(pet_form.save().owner_id, owner)
        env["animal"].create(self._pet_values(name="Someone else's pet"))

        pets = env[action["res_model"]].search(action["domain"])
        self.assertEqual(set(pets.mapped("name")), {"Rex", "Luna"})
        self.assertEqual(owner.pet_count, 2)

    @mute_logger("odoo.sql_db")
    def test_pet_needs_an_owner(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.env["animal"].with_user(self.receptionist).create(
                self._pet_values(owner_id=False)
            )

    @mute_logger("odoo.sql_db")
    def test_owner_with_pets_cannot_be_deleted(self):
        pet = self.env["animal"].create(self._pet_values())
        with self.assertRaises(psycopg2.IntegrityError):
            self.owner.with_user(self.receptionist).unlink()
        self.assertTrue(pet.exists())

    def test_neutered_is_recorded_separately_from_sex(self):
        pet = (
            self.env["animal"]
            .with_user(self.doctor)
            .create(self._pet_values(gender="male", neutered=True))
        )
        self.assertEqual(pet.gender, "male")
        self.assertTrue(pet.neutered)
        with self.assertRaises(ValidationError):
            pet.gender = "neutered"

    def test_age_follows_from_the_birth_date(self):
        pet = (
            self.env["animal"]
            .with_user(self.doctor)
            .create(self._pet_values(birth_date="2024-03-10"))
        )
        for today, age in (
            ("2024-03-10", "0 days"),
            ("2024-03-11", "1 day"),
            ("2024-04-09", "30 days"),
            ("2024-04-10", "1 month"),
            ("2025-03-09", "11 months"),
            ("2025-03-10", "1 year"),
            ("2027-03-09", "2 years"),
        ):
            with self.subTest(today=today), freeze_time(today):
                pet.invalidate_recordset(["age"])
                self.assertEqual(pet.age, age)

    def test_age_is_empty_without_a_past_birth_date(self):
        for birth_date in (False, "2024-03-10"):
            with self.subTest(birth_date=birth_date), freeze_time("2024-03-09"):
                pet = (
                    self.env["animal"]
                    .with_user(self.doctor)
                    .create(self._pet_values(birth_date=birth_date))
                )
                self.assertFalse(pet.age)

    def test_age_is_not_typed_in(self):
        pet_form = Form(self.env["animal"].with_user(self.receptionist))
        with self.assertRaises(AssertionError):
            pet_form.age = "3 years"

    def test_receptionist_doctor_and_manager_create_and_edit_pets(self):
        for user in self.receptionist | self.doctor | self.manager:
            with self.subTest(role=user.login):
                pet = self.env["animal"].with_user(user).create(self._pet_values())
                pet.weight = 9.5
                self.assertEqual(pet.weight, 9.5)

    def test_groomer_and_users_without_a_role_only_read_pets(self):
        pet = self.env["animal"].create(self._pet_values())
        for user in self.groomer | self.no_role:
            with self.subTest(user=user.login):
                self.assertEqual(pet.with_user(user).name, "Rex")
                with self.assertRaises(AccessError):
                    self.env["animal"].with_user(user).create(self._pet_values())
                with self.assertRaises(AccessError):
                    pet.with_user(user).weight = 9.5
                with self.assertRaises(AccessError):
                    pet.with_user(user).active = False

    def test_every_role_archives_and_restores_pets(self):
        for user in self.staff:
            with self.subTest(role=user.login):
                pet = self.env["animal"].create(self._pet_values()).with_user(user)
                pet.action_archive()
                self.assertFalse(pet.active)
                self.assertNotIn(pet, self.env["animal"].with_user(user).search([]))
                pet.action_unarchive()
                self.assertTrue(pet.active)

    def test_user_without_a_role_cannot_archive_pets(self):
        pet = self.env["animal"].create(self._pet_values())
        with self.assertRaises(AccessError):
            pet.with_user(self.no_role).action_archive()

    def test_only_manager_deletes_pets(self):
        for user in (self.staff - self.manager) | self.no_role:
            with self.subTest(user=user.login):
                pet = self.env["animal"].create(self._pet_values())
                with self.assertRaises(AccessError):
                    pet.with_user(user).unlink()
        pet = self.env["animal"].create(self._pet_values())
        pet.with_user(self.manager).unlink()
        self.assertFalse(pet.exists())

    def test_screens_say_pet_instead_of_animal(self):
        env = self.env(user=self.manager)
        action = env["ir.actions.act_window"]._for_xml_id("animal.action_animal")
        views = env["animal"].get_views(
            [(False, view) for view in ("kanban", "list", "form", "search")]
        )
        fields = env["animal"].fields_get(attributes=["string", "help"])
        menus = env["ir.ui.menu"].load_menus(debug=False)
        texts = {
            "action": f"{action['name']} {action['help']}",
            # Shown in access errors
            "models": " ".join(
                env["ir.model"]._get(model).sudo().name
                for model in (
                    "animal",
                    "animal.species",
                    "animal.breed",
                    "animal.color",
                )
            ),
            "menus": " ".join(menu["name"] for menu in menus.values()),
            "fields": " ".join(
                f"{field['string']} {field.get('help') or ''}"
                for field in fields.values()
            ),
            # Technical names in views are lowercase.
            **{
                view: " ".join(re.findall("Animals?", values["arch"]))
                for view, values in views["views"].items()
            },
        }
        for place, text in texts.items():
            with self.subTest(place=place):
                self.assertNotIn("animal", text.lower())
        self.assertEqual(action["name"], "Pets")
