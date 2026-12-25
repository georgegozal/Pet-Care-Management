from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import AppointmentCase, activate_italian, untranslated


@tagged("post_install", "-at_install")
class TestItalian(AppointmentCase):
    """What staff and owners who use Italian read."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_italian(cls.env)
        cls.staff.lang = "it_IT"
        cls.owner.lang = "it_IT"

    def test_every_text_of_the_module_is_in_italian(self):
        self.assertFalse(untranslated(self.env, "pet_care_management"))

    def test_menus_are_in_italian(self):
        menus = self.env["ir.ui.menu"].with_user(self.manager)
        for xmlid, name in (
            ("animal.menu_root", "Animali"),
            ("animal.menu_animal", "Animali"),
            ("resource_booking.resource_booking_main_menu", "Appuntamenti"),
            ("resource_booking.resource_booking_menu", "Appuntamenti"),
            ("pet_care_management.appointment_analysis_menu", "Analisi"),
            ("pet_care_management.menu_pet_vaccination_type", "Tipi di vaccinazione"),
        ):
            with self.subTest(xmlid=xmlid):
                menu = self.env.ref(xmlid).with_env(menus.env)
                self.assertEqual(menu.with_context(lang="it_IT").name, name)

    def test_our_words_replace_those_of_the_oca_modules(self):
        # Their Italian says "Prenotazione" where ours says "Appuntamento".
        appointments = (
            self.env["resource.booking"]
            .with_user(self.receptionist)
            .with_context(lang="it_IT")
        )
        labels = appointments.fields_get(attributes=["string", "help", "selection"])
        for name, label in (
            ("partner_ids", "Proprietario"),
            ("type_id", "Tipo di appuntamento"),
            ("combination_id", "Veterinario o toelettatore"),
            ("outcome", "Esito della visita"),
        ):
            with self.subTest(field=name):
                self.assertEqual(labels[name]["string"], label)
                self.assertNotIn("prenotazion", labels[name].get("help", "").lower())
        self.assertEqual(
            dict(labels["state"]["selection"]),
            {
                "pending": "In attesa",
                "scheduled": "Programmato",
                "confirmed": "Confermato",
                "canceled": "Annullato",
            },
        )
        activity = self.env.ref("resource_booking.mail_activity_data_resource_booking")
        self.assertEqual(activity.with_context(lang="it_IT").name, "Appuntamento")
        action = self.env["ir.actions.act_window"].with_context(lang="it_IT")
        action = action._for_xml_id("resource_booking.resource_booking_action")
        self.assertEqual(action["name"], "Appuntamenti")
        self.assertIn("Fissa un appuntamento", action["help"])

    def test_no_screen_of_an_appointment_says_booking(self):
        appointments = (
            self.env["resource.booking"]
            .with_user(self.manager)
            .with_context(lang="it_IT")
        )
        views = [(False, kind) for kind in ("form", "list", "search", "calendar")]
        for kind, view in appointments.get_views(views)["views"].items():
            with self.subTest(view=kind):
                self.assertNotIn("prenotazion", view["arch"].lower())

    def test_messages_are_in_italian(self):
        appointment = self._book(self.receptionist)
        with self.assertRaisesRegex(UserError, "Registra prima le prestazioni"):
            appointment.with_context(lang="it_IT").action_bill()

    def test_age_is_in_italian(self):
        with Form(self.env["animal"].with_context(lang="it_IT")) as pet:
            pet.name = "Luna"
            pet.owner_id = self.owner
            pet.species_id = self.dog
            pet.breed_id = self.beagle
            pet.birth_date = "2020-01-01"
            self.assertIn("anni", pet.age)

    def test_owner_gets_the_vaccination_reminder_in_italian(self):
        vaccination = self.env["pet.vaccination"].create(
            self._vaccination_values(self.pet, next_due_date="2026-06-20")
        )
        template = self.env.ref(
            "pet_care_management.mail_template_vaccination_reminder"
        )
        mail = self.env["mail.mail"].browse(template.send_mail(vaccination.id))
        self.assertIn("scade il 20/06/2026", mail.subject)
        for text in ("Gentile", "20/06/2026", "contattarci per fissare"):
            self.assertIn(text, mail.body_html)

    def test_owner_gets_the_printed_appointments_in_italian(self):
        self._book(self.receptionist)
        html = self.env["ir.actions.report"]._render_qweb_html(
            "pet_care_management.report_pet_appointments", self.pet.ids
        )[0].decode()
        for text in ("Appuntamenti di", "Tipo di appuntamento", "Esito della visita"):
            self.assertIn(text, html)
