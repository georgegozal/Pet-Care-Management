from freezegun import freeze_time

from odoo.tests import tagged

from odoo.addons.pet_care_management.tests.common import (
    activate_italian,
    untranslated,
)

from .common import PortalAppointmentCase


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestItalian(PortalAppointmentCase):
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

    def test_owner_reads_about_appointments_in_italian(self):
        for url, details in (
            ("/my", ("Appuntamenti",)),
            (
                "/my/bookings",
                ("Prossimi appuntamenti", "Appuntamenti passati", "10/01/2030 14:00"),
            ),
            (
                self._url(self.past),
                (
                    "Tipo di appuntamento Check-up",
                    "Data e ora 08/01/2030 10:00 (Europe/Rome)",
                    f"Veterinario o toelettatore {self.doctor.name}",
                    "Durata 30 minuti",
                    "Esito della visita Svolta",
                    "Nail trim 2,00",
                ),
            ),
            (self._url(self.coming), ("Stato Confermato",)),
        ):
            text = self._text(url, self.owner_user)
            self.assertNotIn("prenotazion", text.lower())
            for detail in details:
                with self.subTest(url=url, detail=detail):
                    self.assertIn(detail, text)

    def test_owner_makes_an_appointment_in_italian(self):
        self.check_up.bookable_online = True
        page = "/my/bookings/new"
        self.assertIn("Mostra gli orari liberi", self._text(page, self.owner_user))
        text = self._text(
            f"{page}?pet_id={self.pet.id}&type_id={self.check_up.id}", self.owner_user
        )
        for detail in (
            "Prendi un appuntamento",
            "Chiunque sia libero",
            "Fuso orario: Europe/Rome",
            "giovedì 10/01/2030 13:00 13:30",
            "Nota (facoltativa)",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, text)
        self.assertNotIn("prenotazion", text.lower())

    def test_owner_moves_and_cancels_in_italian(self):
        url = self._url(self.coming)
        for page, detail in (
            (
                url,
                "Puoi spostare o annullare questo appuntamento fino al "
                "09/01/2030 14:00 (Europe/Rome)",
            ),
            (f"{url}/move", "Nuova data e ora"),
            (f"{url}/cancel", "Vuoi annullare questo appuntamento?"),
        ):
            with self.subTest(page=page):
                text = self._text(page, self.owner_user)
                self.assertIn(detail, text)
                self.assertNotIn("prenotazion", text.lower())
        with freeze_time("2030-01-09 13:00:01"):
            self.assertIn("Chiamaci.", self._text(url, self.owner_user))

    def test_link_without_access_is_in_italian(self):
        self.other_user.lang = "it_IT"
        text = self._text(self.coming.get_portal_url(), self.other_user)
        self.assertIn("Tipo di appuntamento Check-up", text)
        self.assertIn("Questo appuntamento non appartiene al tuo account.", text)
