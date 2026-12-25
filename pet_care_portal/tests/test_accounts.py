import re

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.auth_signup.models.res_partner import SignupError
from odoo.addons.mail.tests.common import MockEmail

from .common import PortalCase


@tagged("post_install", "-at_install")
class TestAccounts(MockEmail, PortalCase):
    """Accounts exist by invitation of a receptionist only."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.new_owner = cls.env["res.partner"].create(
            {"name": "Elena Ferrari", "email": "elena@example.com"}
        )
        cls.new_pet = cls.env["animal"].create(
            cls._pet_values(name="Bella", owner_id=cls.new_owner.id)
        )

    def _access_of(self, owner, user):
        """What the action on the contact offers this user."""
        wizard = (
            self.env["portal.wizard"]
            .with_user(user)
            .with_context(active_ids=owner.ids)
            .create({})
        )
        return wizard.user_ids

    def test_receptionist_invites_an_owner_and_withdraws_the_access(self):
        with self.mock_mail_gateway():
            self._access_of(self.new_owner, self.receptionist).action_grant_access()
        mail = self._new_mails
        self.assertEqual(len(mail), 1)
        link = re.search(r'href="([^"]*/web/signup[^"]*)"', mail.body_html)
        self.assertTrue(link, "The invitation has no link to set a password")

        # The owner follows the link, and lands on their pages.
        url = link[1].replace("&amp;", "&")
        path = url[url.index("/web/signup") :]
        page = self._open(path)
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
        response = self.url_open(
            path,
            data={
                "csrf_token": token[1],
                "login": "elena@example.com",
                "name": "Elena Ferrari",
                "password": "a-long-password",
                "confirm_password": "a-long-password",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.authenticate("elena@example.com", "a-long-password")
        self.assertIn("Bella", self.url_open("/my/pets").text)

        self._access_of(self.new_owner, self.receptionist).action_revoke_access()
        response = self.url_open("/my/pets")
        self.assertIn("/web/login", response.url)
        self.assertNotIn("Bella", response.text)

    def test_doctor_and_groomer_do_not_give_access(self):
        for user in self.doctor | self.groomer:
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self._access_of(self.new_owner, user)

    def test_nobody_signs_up_without_an_invitation(self):
        self.authenticate(None, None)
        self.assertNotIn("/web/signup", self.url_open("/web/login").text)
        self.assertEqual(self.url_open("/web/signup").status_code, 404)
        with self.assertRaises(SignupError):
            self.env["res.users"].sudo().signup(
                {"login": "x@example.com", "name": "X", "password": "a-long-password"}
            )
