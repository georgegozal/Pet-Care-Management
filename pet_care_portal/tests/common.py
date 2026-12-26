from freezegun import freeze_time
from lxml import html

from odoo.tests import HttpCase, new_test_user

from odoo.addons.pet_care_management.tests.common import AppointmentCase, PetCareCase

# What owners never read.
STAFF_NOTES = {
    "handling_notes": "Bites when scared",
    "medical_notes": "Heart murmur",
}


class PortalPageCase(HttpCase):
    """Reads pages of the portal, as users whose password is their login."""

    def _open(self, url, user=None):
        """The page that this user, or a visitor without login, ends up on."""
        self.authenticate(user and user.login, user and user.login)
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        return response

    def _text(self, url, user=None):
        """What the page says, without the layout around it."""
        page = html.fromstring(self._open(url, user).text)
        content = page.xpath("//div[@id='wrap']")
        self.assertTrue(content, "This is not a page of the portal")
        return " ".join(content[0].text_content().split())


class PortalCase(PortalPageCase, PetCareCase):
    """Owners with an account: a private one, another one, and two at a kennel."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kennel = cls.env["res.partner"].create(
            {"name": "Kennel", "is_company": True}
        )
        cls.owner_user = cls._new_owner_user("anna")
        cls.other_user = cls._new_owner_user("marco")
        cls.kennel_user = cls._new_owner_user("kennel_1", parent=cls.kennel)
        cls.colleague_user = cls._new_owner_user("kennel_2", parent=cls.kennel)
        cls.owner = cls.owner_user.partner_id
        cls.pet = cls.env["animal"].create(
            cls._pet_values(
                gender="male",
                neutered=True,
                weight=12.5,
                microchip_number="380260000000001",
                allergies="Chicken",
                **STAFF_NOTES,
            )
        )
        cls.kennel_pet = cls.env["animal"].create(
            cls._pet_values(name="Argo", owner_id=cls.kennel.id)
        )

    @classmethod
    def _new_owner_user(cls, login, parent=None):
        user = new_test_user(cls.env, login=login, groups="base.group_portal")
        if parent:
            user.partner_id.parent_id = parent
        return user


class PortalAppointmentCase(PortalCase, AppointmentCase):
    """Rex had a check-up on Tuesday 8 January 2030 and has another one on Thursday.

    The kennel has one for Argo on Friday. Use it on Wednesday 9 January: decorate
    the class with ``freeze_time(NOW)``.
    """

    NOW = "2030-01-09 12:00:00"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The business is in Rome, one hour ahead of the server.
        cls.working_hours.tz = "Europe/Rome"
        with freeze_time("2030-01-07 08:00:00"):
            cls.past = cls._book(cls.receptionist, start="2030-01-08 09:00:00")
            cls.coming = cls._book(cls.receptionist, start="2030-01-10 13:00:00")
            cls.kennel_appointment = cls._book(
                cls.receptionist, pet_id=cls.kennel_pet.id, start="2030-01-11 09:00:00"
            )
            cls.env.flush_all()
        cls.env.invalidate_all()
        cls.appointments = cls.past | cls.coming | cls.kennel_appointment
        cls.nail_trim = cls.env["product.product"].create(
            {
                "name": "Nail trim",
                "default_code": "INTERNAL-7",
                "type": "service",
                "list_price": 37,
            }
        )
        cls.past.with_user(cls.doctor).write(
            {
                "outcome": "done",
                "service_ids": [
                    (0, 0, {"product_id": cls.nail_trim.id, "quantity": 2})
                ],
            }
        )

    @classmethod
    def _url(cls, appointment):
        return f"/my/bookings/{appointment.id}"
