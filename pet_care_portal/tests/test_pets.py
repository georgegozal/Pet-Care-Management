import base64

from odoo.tests import tagged

from .common import STAFF_NOTES, PortalCase

# A dot of one pixel.
IMAGE = (
    b"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestPets(PortalCase):
    """What owners find on the pages about their pets, and who finds it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pet_url = f"/my/pets/{cls.pet.id}"

    def test_owner_finds_their_own_pets(self):
        text = self._text("/my/pets", self.owner_user)
        self.assertIn("Rex", text)
        self.assertNotIn("Argo", text)

    def test_home_page_leads_to_the_pets(self):
        self.assertIn('href="/my/pets"', self._open("/my", self.owner_user).text)
        for user, count in ((self.owner_user, 1), (self.other_user, 0)):
            with self.subTest(user=user.login):
                self.authenticate(user.login, user.login)
                counters = self.make_jsonrpc_request(
                    "/my/counters", {"counters": ["pet_count"]}
                )
                self.assertEqual(counters["pet_count"], count)

    def test_owner_without_pets_is_told_so(self):
        text = self._text("/my/pets", self.other_user)
        self.assertIn("There are no pets in your account.", text)

    def test_page_shows_the_details_and_vaccinations_of_the_pet(self):
        self.pet.birth_date = "2020-01-01"
        self.env["pet.vaccination"].create(
            self._vaccination_values(self.pet, next_due_date="2026-02-20")
        )
        text = self._text(self.pet_url, self.owner_user)
        for detail in (
            "Species Dog",
            "Breed Beagle",
            "Sex Male",
            "Neutered Yes",
            "Weight 12.5 kg",
            "Microchip Number 380260000000001",
            "Allergies Chicken",
            "Rabies 01/15/2025 02/20/2026",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, text)
        self.assertRegex(text, r"Age \d+ years")

    def test_page_says_what_is_not_recorded(self):
        text = self._text(f"/my/pets/{self.kennel_pet.id}", self.kennel_user)
        for detail in (
            "Neutered No",
            "Age Not recorded",
            "Weight Not recorded",
            "Microchip Number Not recorded",
            "Allergies Not recorded",
            "There are no vaccinations on record.",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, text)

    def test_only_the_owner_gets_the_photo(self):
        self.pet.image = IMAGE
        url = f"/web/image/animal/{self.pet.id}/image"
        self.assertIn(url, self._open("/my/pets", self.owner_user).text)
        self.assertIn(url, self._open(self.pet_url, self.owner_user).text)
        photo = self._open(url, self.owner_user).content
        self.assertEqual(photo, base64.b64decode(IMAGE))
        for user in (self.other_user, None):
            with self.subTest(user=user and user.login):
                self.assertNotEqual(self._open(url, user).content, photo)

    def test_pages_never_contain_notes_of_staff(self):
        for url in ("/my/pets", self.pet_url):
            page = self._open(url, self.owner_user).text
            for note in STAFF_NOTES.values():
                with self.subTest(url=url, note=note):
                    self.assertNotIn(note, page)

    def test_direct_link_shows_nothing_to_others(self):
        for user in self.other_user | self.kennel_user:
            with self.subTest(user=user.login):
                response = self._open(self.pet_url, user)
                self.assertTrue(response.url.endswith("/my/pets"))
                self.assertNotIn("Rex", response.text)

    def test_link_to_a_pet_that_does_not_exist_answers_the_same(self):
        response = self._open("/my/pets/999999999", self.other_user)
        self.assertTrue(response.url.endswith("/my/pets"))

    def test_pages_need_a_login(self):
        for url in ("/my/pets", self.pet_url):
            with self.subTest(url=url):
                response = self._open(url)
                self.assertIn("/web/login", response.url)
                self.assertNotIn("Rex", response.text)

    def test_only_the_new_owner_sees_a_pet_that_changed_owner(self):
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        self.assertIn("380260000000001", self._text(self.pet_url, self.other_user))
        self.assertNotIn("Rex", self._text("/my/pets", self.owner_user))
        self.assertNotIn("Rex", self._open(self.pet_url, self.owner_user).text)

    def test_everyone_at_a_company_sees_all_its_pets(self):
        # One of them is registered on a colleague instead of the company.
        self.env["animal"].create(
            self._pet_values(name="Kira", owner_id=self.colleague_user.partner_id.id)
        )
        for user in self.kennel_user | self.colleague_user:
            with self.subTest(user=user.login):
                text = self._text("/my/pets", user)
                self.assertIn("Argo", text)
                self.assertIn("Kira", text)
                url = f"/my/pets/{self.kennel_pet.id}"
                self.assertIn("Argo", self._text(url, user))

    def test_archived_pet_is_not_in_the_list(self):
        self.pet.with_user(self.receptionist).action_archive()
        self.assertNotIn("Rex", self._text("/my/pets", self.owner_user))

    def test_pages_are_not_a_way_for_staff_to_see_more(self):
        # A groomer does not see microchip numbers.
        self.assertNotIn("Rex", self._text("/my/pets", self.groomer))
        self.assertNotIn("380260000000001", self._open(self.pet_url, self.groomer).text)
