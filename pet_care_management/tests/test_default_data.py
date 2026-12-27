from odoo.exceptions import AccessError
from odoo.tests import Form, tagged
from odoo.tools import convert_file

from .common import PetCareCase, activate_italian

MODELS = ("animal.species", "animal.breed", "animal.color", "pet.vaccination.type")


@tagged("post_install", "-at_install")
class TestDefaultData(PetCareCase):
    """What managers find in the configuration of pets, and can change there."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.black = cls.env.ref("pet_care_management.color_black")

    def _update_data(self, module, *files):
        """Load the files again, as an update of the module does."""
        for file in files:
            convert_file(self.env, module, file, {}, mode="update", kind="data")

    def test_every_default_species_has_a_breed_for_when_it_is_not_known(self):
        species = self.env["ir.model.data"].search(
            [
                ("model", "=", "animal.species"),
                ("module", "in", ("animal", "pet_care_management")),
            ]
        )
        self.assertEqual(len(species), 8)
        for one in self.env["animal.species"].browse(species.mapped("res_id")):
            with self.subTest(species=one.name):
                self.assertIn("Mixed or Unknown", one.breed_ids.mapped("name"))

    def test_names_of_the_oca_module_are_corrected(self):
        for xmlid, name, italian in (
            ("animal.german_shepard", "German Shepherd", "Pastore tedesco"),
            (
                "animal.cocker",
                "American Cocker Spaniel",
                "Cocker Spaniel americano",
            ),
        ):
            with self.subTest(xmlid=xmlid):
                activate_italian(self.env)
                breed = self.env.ref(xmlid)
                self.assertEqual(breed.name, name)
                self.assertEqual(breed.with_context(lang="it_IT").name, italian)

    def test_default_data_is_in_italian(self):
        activate_italian(self.env)
        for xmlid, name in (
            ("species_rabbit", "Coniglio"),
            ("breed_miniature_poodle", "Barboncino nano"),
            ("color_black", "Nero"),
            ("vaccination_type_rabies", "Rabbia"),
        ):
            with self.subTest(xmlid=xmlid):
                record = self.env.ref(f"pet_care_management.{xmlid}")
                self.assertEqual(record.with_context(lang="it_IT").name, name)

    def test_an_update_keeps_the_names_that_managers_give(self):
        records = [
            self.env.ref(xmlid).with_user(self.manager)
            for xmlid in (
                "animal.dog",
                "animal.bulldog",
                "animal.german_shepard",
                "animal.salt",
                "pet_care_management.species_rabbit",
                "pet_care_management.breed_siamese",
                "pet_care_management.color_black",
                "pet_care_management.vaccination_type_rabies",
            )
        ]
        for record in records:
            record.name = f"Our {record.name}"
        self._update_data(
            "animal",
            "data/animal.species.csv",
            "data/animal.breed.csv",
            "data/animal.color.csv",
        )
        self._update_data(
            "pet_care_management",
            "data/animal_data.xml",
            "data/pet_vaccination_type_data.xml",
        )
        self.env.invalidate_all()
        for record in records:
            with self.subTest(record=record.name):
                self.assertTrue(record.name.startswith("Our "))

    def test_a_color_needs_no_breed(self):
        with Form(self.env["animal.color"].with_user(self.manager)) as color:
            color.name = "Blue merle"

    def test_a_pet_keeps_its_color_when_its_breed_changes(self):
        with Form(self.env["animal"].with_user(self.receptionist)) as pet:
            pet.name = "Luna"
            pet.owner_id = self.owner
            pet.species_id = self.dog
            pet.breed_id = self.beagle
            pet.color_id = self.black
            pet.breed_id = self.env.ref("animal.boxer")
            self.assertEqual(pet.color_id, self.black)
            pet.species_id = self.env.ref("animal.cat")
            self.assertFalse(pet.breed_id)
            self.assertEqual(pet.color_id, self.black)
            pet.breed_id = self.env.ref("pet_care_management.breed_siamese")

    def test_every_color_is_offered_for_every_pet(self):
        arch = self.env["animal"].get_view(view_type="form")["arch"]
        self.assertNotIn("('breed_id', '=', breed_id)", arch)

    def test_manager_archives_what_the_business_does_not_use(self):
        for model in MODELS:
            with self.subTest(model=model):
                records = self.env[model].with_user(self.manager)
                record = records.search([], limit=1)
                name = record.name
                record.action_archive()
                self.assertNotIn(record.id, [i for i, _n in records.name_search(name)])
                view = records.get_view(view_type="search")["arch"]
                self.assertIn('name="inactive"', view)
                self.assertIn(record, records.search([("active", "=", False)]))
                with self.assertRaises(AccessError):
                    record.with_user(self.receptionist).action_unarchive()

    def test_pets_and_vaccinations_keep_what_is_archived(self):
        pet = self.env["animal"].create(self._pet_values(color_id=self.black.id))
        vaccination = self.env["pet.vaccination"].create(self._vaccination_values(pet))
        self.dog.action_archive()
        self.assertTrue(self.beagle.active)
        self.beagle.action_archive()
        self.black.action_archive()
        self.rabies.action_archive()
        self.env.invalidate_all()
        pet_form = Form(pet.with_user(self.doctor))
        self.assertEqual(pet_form.species_id, self.dog)
        self.assertEqual(pet_form.breed_id, self.beagle)
        self.assertEqual(pet_form.color_id, self.black)
        pet_form.name = "Max"
        pet_form.save()
        self.assertEqual(vaccination.with_user(self.doctor).type_id.name, "Rabies")
