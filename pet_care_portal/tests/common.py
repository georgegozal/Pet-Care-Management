from lxml import html

from odoo.tests import HttpCase, new_test_user

from odoo.addons.pet_care_management.tests.common import PetCareCase

# What owners never read.
STAFF_NOTES = {
    "handling_notes": "Bites when scared",
    "medical_notes": "Heart murmur",
}


class PortalCase(HttpCase, PetCareCase):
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
