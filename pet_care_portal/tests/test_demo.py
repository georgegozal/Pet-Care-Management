from lxml import html
from werkzeug.urls import url_encode

from odoo.http import Request
from odoo.tests import tagged

from .common import PortalPageCase

PAGE = "/my/bookings/new"


@tagged("-standard", "pet_care_demo", "post_install", "-at_install")
class TestPortalDemo(PortalPageCase):
    """What a visitor of the demo finds as a pet owner, on the day it is installed.

    Only runs when asked for, like the demo tests of ``pet_care_management``.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner_user = cls.env["res.users"].search([("login", "=", "demo_owner")])

    def setUp(self):
        super().setUp()
        self.assertTrue(self.owner_user, "There is no pet owner who can log in")

    def _page(self, url):
        return html.fromstring(self._open(url, self.owner_user).text)

    def test_owner_sees_only_their_own_pets(self):
        text = self._text("/my/pets", self.owner_user)
        for name in ("Micio", "Titti"):
            self.assertIn(name, text)
        for name in ("Rex", "Ciro", "Biscotto", "Lilla"):
            self.assertNotIn(name, text)

    def test_owner_has_coming_and_past_appointments(self):
        text = self._text("/my/bookings", self.owner_user)
        self.assertNotIn("There are no coming appointments.", text)
        self.assertNotIn("There are no past appointments.", text)

    def test_owner_can_move_and_cancel_an_appointment(self):
        texts = [
            self._text(link, self.owner_user)
            for link in self._page("/my/bookings").xpath("//td/a/@href")
        ]
        for action in ("Move Appointment", "Cancel Appointment"):
            with self.subTest(action=action):
                self.assertTrue(any(action in text for text in texts))

    def test_owner_has_a_paid_invoice(self):
        if self.env["ir.module.module"]._get("pet_care_l10n_it").state != "installed":
            self.skipTest("The invoices come with the module for Italy")
        self.assertIn("Paid", self._text("/my/invoices", self.owner_user))

    def test_owner_can_make_an_appointment_of_every_type_but_surgery(self):
        page = self._page(PAGE)
        types = {
            option.text_content().strip(): option.get("value")
            for option in page.xpath("//select[@name='type_id']/option[@value!='']")
        }
        self.assertEqual(set(types), {"Check-up", "Grooming", "Vaccination"})
        pet_id = page.xpath("//select[@name='pet_id']/option[@value!='']/@value")[0]
        for name, type_id in types.items():
            with self.subTest(type=name):
                choices = {"pet_id": pet_id, "type_id": type_id}
                times = self._page(f"{PAGE}?{url_encode(choices)}").xpath(
                    "//input[@name='start']/@value"
                )
                self.assertTrue(times)
                response = self.url_open(
                    PAGE,
                    data={
                        **choices,
                        "csrf_token": Request.csrf_token(self),
                        "start": times[0],
                    },
                )
                self.assertIn("Your appointment is confirmed.", response.text)

    def test_receptionist_finds_an_online_appointment_with_a_note(self):
        receptionist = self.env["res.users"].search(
            [("login", "=", "demo_receptionist")]
        )
        online = (
            self.env["resource.booking"]
            .with_user(receptionist)
            .search([("is_online", "=", True)])
        )
        self.assertTrue(any(online.mapped("owner_note")))
