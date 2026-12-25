from odoo.exceptions import AccessError
from odoo.tests import JsonRpcException, tagged

from .common import STAFF_NOTES, PortalCase


@tagged("post_install", "-at_install")
class TestPetAccess(PortalCase):
    """What owners can do when they go around the pages.

    Anyone who is logged in can call the methods of Odoo directly.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vaccination = cls.env["pet.vaccination"].create(
            cls._vaccination_values(cls.pet)
        )

    def _pets(self, user):
        return self.env["animal"].with_user(user)

    def test_owner_cannot_read_notes_of_staff(self):
        for name, value in STAFF_NOTES.items():
            pet = self.pet.with_user(self.owner_user)
            for way, read in {
                "read": lambda name=name: pet.read([name]),
                "search": lambda name=name, value=value: pet.search(
                    [(name, "=", value)]
                ),
                "group": lambda name=name: pet.read_group([], [name], [name]),
                "sort": lambda name=name: pet.search([], order=name),
                "through the vaccination": lambda name=name, value=value: (
                    self.vaccination.with_user(self.owner_user).search(
                        [(f"pet_id.{name}", "=", value)]
                    )
                ),
            }.items():
                with self.subTest(field=name, way=way):
                    self.env.invalidate_all()
                    with self.assertRaises(AccessError):
                        read()
            with self.subTest(field=name, way="all fields"):
                self.assertNotIn(name, pet.read()[0])

    def test_owner_finds_only_pets_and_vaccinations_of_their_own(self):
        for user, pets, vaccinations in (
            (self.owner_user, self.pet, self.vaccination),
            (self.other_user, self.pet.browse(), self.vaccination.browse()),
            (self.kennel_user, self.kennel_pet, self.vaccination.browse()),
            (self.colleague_user, self.kennel_pet, self.vaccination.browse()),
        ):
            with self.subTest(user=user.login):
                self.assertEqual(self._pets(user).search([]), pets)
                found = self.env["pet.vaccination"].with_user(user).search([])
                self.assertEqual(found, vaccinations)
        for record in (self.pet | self.kennel_pet, self.vaccination):
            with self.subTest(model=record._name), self.assertRaises(AccessError):
                record.with_user(self.other_user).read(["display_name"])

    def test_owner_cannot_look_up_the_name_of_another_pet(self):
        # Odoo reads the names for a form that is being filled in without rules.
        spec = {"pet_id": {"fields": {"display_name": {}}}}
        for model in ("pet.vaccination", "resource.booking"):
            records = self.env[model].with_user(self.owner_user)
            for names in ([], ["pet_id"]):
                with self.subTest(model=model, changed=names):
                    try:
                        result = records.onchange(
                            {"pet_id": self.kennel_pet.id}, names, spec
                        )
                    except AccessError:
                        continue
                    self.assertNotIn("Argo", str(result))

    def test_visitor_without_login_has_no_access(self):
        public = self.env.ref("base.public_user")
        for record in (self.pet, self.vaccination):
            with self.subTest(model=record._name), self.assertRaises(AccessError):
                record.with_user(public).read(["display_name"])

    def test_owner_cannot_change_anything(self):
        pet = self.pet.with_user(self.owner_user)
        vaccination = self.vaccination.with_user(self.owner_user)
        for way, change in {
            "write": lambda: pet.write({"name": "Max"}),
            "health details": lambda: pet.write({"allergies": "None"}),
            "archive": pet.action_archive,
            "delete": pet.unlink,
            "duplicate": pet.copy,
            "create": lambda: pet.create(self._pet_values()),
            "message": lambda: pet.message_post(body="Hello"),
            "vaccination": lambda: vaccination.write({"date": "2026-01-01"}),
            "delete vaccination": vaccination.unlink,
            "add vaccination": lambda: vaccination.create(
                self._vaccination_values(self.pet)
            ),
        }.items():
            with self.subTest(way=way), self.assertRaises(AccessError):
                change()

    def test_owner_cannot_follow_a_pet(self):
        # Followers are emailed what staff write to each other, and would still
        # be when the pet has another owner.
        partner = self.owner_user.partner_id
        self.pet.with_user(self.owner_user).message_subscribe(partner.ids)
        self.assertNotIn(partner, self.pet.message_partner_ids)

    def test_owner_cannot_read_messages_on_a_pet(self):
        messages = self.pet.with_user(self.doctor).message_post(
            body="Tell them about the murmur",
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
        ) | self.pet.with_user(self.doctor).message_post(body="Murmur is worse")
        found = self.env["mail.message"].with_user(self.owner_user)
        self.assertFalse(found.search([("id", "in", messages.ids)]))
        for message in messages:
            with self.assertRaises(AccessError):
                message.with_user(self.owner_user).read(["body"])

        self.authenticate(self.owner_user.login, self.owner_user.login)
        for url in ("/mail/chatter_fetch", "/mail/thread/messages"):
            with self.subTest(url=url):
                try:
                    result = self.make_jsonrpc_request(
                        url, {"thread_model": "animal", "thread_id": self.pet.id}
                    )
                except JsonRpcException:
                    continue
                self.assertNotIn("murmur", str(result).lower())

    def test_owner_cannot_guess_what_staff_write_about_a_pet(self):
        pet = self.pet.with_user(self.doctor)
        pet.message_post(body="Murmur is worse", message_type="comment")
        pet.activity_schedule(
            "mail.mail_activity_data_todo", note="Murmur", user_id=self.doctor.id
        )
        for path in ("message_ids.body", "website_message_ids.body", "activity_ids.note"):
            domain = [(path, "ilike", "murmur")]
            with self.subTest(path=path):
                self.assertEqual(self._pets(self.doctor).search(domain), self.pet)
                try:
                    found = self._pets(self.owner_user).search(domain)
                except AccessError:
                    continue
                self.assertFalse(found)

    def test_staff_still_read_and_write_messages_on_a_pet(self):
        for user in self.doctor | self.receptionist | self.manager:
            with self.subTest(user=user.login):
                pet = self.pet.with_user(user)
                message = pet.message_post(body="Hello")
                self.assertIn(message, pet.message_ids)
                pet.message_subscribe(user.partner_id.ids)
                self.assertIn(user.partner_id, self.pet.message_partner_ids)

    def test_colleague_who_leaves_the_company_no_longer_sees_its_pets(self):
        pets = self._pets(self.colleague_user)
        self.assertEqual(pets.search([]), self.kennel_pet)
        self.colleague_user.partner_id.with_user(self.receptionist).parent_id = False
        self.assertFalse(pets.search([]))
        self.assertEqual(self._pets(self.kennel_user).search([]), self.kennel_pet)
