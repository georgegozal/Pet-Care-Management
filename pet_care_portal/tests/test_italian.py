from odoo.tests import tagged

from odoo.addons.pet_care_management.tests.common import (
    activate_italian,
    untranslated,
)

from .common import PortalCase


@tagged("post_install", "-at_install")
class TestItalian(PortalCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_italian(cls.env)
        cls.owner_user.lang = "it_IT"

    def test_every_text_of_the_module_is_in_italian(self):
        self.assertFalse(untranslated(self.env, "pet_care_portal"))

    def test_owner_reads_the_pages_in_italian(self):
        self.env["pet.vaccination"].create(self._vaccination_values(self.pet))
        self.assertIn("Animali", self._text("/my/pets", self.owner_user))
        text = self._text(f"/my/pets/{self.pet.id}", self.owner_user)
        for detail in (
            "Specie Cane",
            "Razza Beagle",
            "Sesso Maschio",
            "Sterilizzato Sì",
            "Età Non registrato",
            "Peso 12,5 kg",
            "Numero di microchip 380260000000001",
            "Allergie Chicken",
            "Prossima scadenza",
            "15/01/2025 15/01/2026",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, text)
