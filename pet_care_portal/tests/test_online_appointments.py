from ast import literal_eval

from freezegun import freeze_time
from lxml import html

from odoo.exceptions import AccessError
from odoo.http import Request
from odoo.tests import tagged

from .common import PortalAppointmentCase

PAGE = "/my/bookings/new"


class OnlineAppointmentCase(PortalAppointmentCase):
    """Owners can make a check-up online, with the doctor or the groomer.

    It is Wednesday 13:00 in Rome. Check-ups take 30 minutes and are possible on
    weekdays from 8:00 to 17:00 in Rome, but not closer than 24 hours. The doctor
    and groomer start at 9:00. On Thursday at 14:00 the doctor has Rex.

    All times below are in UTC, one hour earlier.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.check_up.with_user(cls.manager).bookable_online = True
        cls.surgery = cls.check_up.copy({"name": "Surgery", "bookable_online": False})
        cls.grooming = cls.check_up.copy(
            {
                "name": "Grooming",
                "bookable_online": True,
                "combination_rel_ids": [
                    (0, 0, {"combination_id": cls.groomer_combination.id})
                ],
            }
        )
        cls.env.flush_all()

    def _page(self, user=None, **choices):
        """The page where this owner chooses, with what was chosen so far."""
        query = "&".join(f"{name}={value}" for name, value in choices.items())
        return html.fromstring(
            self._open(f"{PAGE}?{query}", user or self.owner_user).text
        )

    def _choices(self, page, name):
        return page.xpath(f"//select[@name='{name}']/option[@value!='']/text()")

    def _times(self, person=None, **choices):
        """All times that the page offers for Rex, over all its weeks."""
        choices = {
            "pet_id": self.pet.id,
            "type_id": self.check_up.id,
            "combination_id": person.id if person else "",
            **choices,
        }
        page = self._page(**choices)
        times = []
        while True:
            times += page.xpath("//input[@name='start']/@value")
            following = page.xpath("//a[@rel='next']/@href")
            if not following:
                return times
            page = html.fromstring(self._open(following[0], self.owner_user).text)

    def _submit(self, user=None, person=None, **values):
        """Send the form like a browser would, or with changed values."""
        user = user or self.owner_user
        self.authenticate(user.login, user.login)
        return self.url_open(
            PAGE,
            data={
                "csrf_token": Request.csrf_token(self),
                "pet_id": self.pet.id,
                "type_id": self.check_up.id,
                "combination_id": person.id if person else "",
                "start": "2030-01-14 09:00:00",
                "note": "",
                **values,
            },
        )

    def _all(self):
        return self.env["resource.booking"].with_context(active_test=False).search([])

    def _made(self, *args, **values):
        """The appointment that is there after sending the form."""
        before = self._all()
        response = self._submit(*args, **values)
        self.env.invalidate_all()
        made = self._all() - before
        for alert in html.fromstring(response.text).xpath("//*[@role='alert']"):
            self.fail(alert.text_content())
        self.assertEqual(len(made), 1, response.url)
        self.assertIn(self._url(made), response.url)
        return made


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestOnlineChoices(OnlineAppointmentCase):
    """What owners can choose from."""

    def test_types_are_not_bookable_online_by_default(self):
        new = self.env["resource.booking.type"].with_user(self.manager)
        self.assertFalse(
            new.create(
                {"name": "New", "resource_calendar_id": self.working_hours.id}
            ).bookable_online
        )

    def test_owner_chooses_from_their_own_pets_and_marked_types(self):
        self.env["animal"].create(self._pet_values(name="Old Bob", active=False))
        page = self._page()
        self.assertEqual(self._choices(page, "pet_id"), ["Rex"])
        self.assertEqual(self._choices(page, "type_id"), ["Check-up", "Grooming"])
        page = self._page(self.colleague_user)
        self.assertEqual(self._choices(page, "pet_id"), ["Argo"])

    def test_types_without_anyone_who_does_them_are_not_offered(self):
        self.groomer.active = False
        self.assertEqual(self._choices(self._page(), "type_id"), ["Check-up"])

    def test_owner_chooses_who_does_the_type_or_anyone(self):
        def people(type_):
            links = self._page(pet_id=self.pet.id, type_id=type_.id).xpath(
                "//*[@id='who']//a"
            )
            return [
                (one.text_content().strip(), one.get("aria-current")) for one in links
            ]

        anyone = ("Anyone who is free", "true")
        self.assertEqual(
            people(self.check_up),
            [anyone, (self.doctor.name, None), (self.groomer.name, None)],
        )
        self.assertEqual(people(self.grooming), [anyone, (self.groomer.name, None)])

    def test_someone_with_two_rooms_is_one_choice(self):
        rooms = self.env["resource.resource"].create(
            [{"name": name, "resource_type": "material"} for name in ("A", "B")]
        )
        rooms.calendar_id = self.working_hours
        in_b = self.doctor_combination.copy(
            {"resource_ids": self.doctor_combination.resource_ids + rooms[1]}
        )
        self.doctor_combination.resource_ids += rooms[0]
        self.check_up.combination_rel_ids = [(0, 0, {"combination_id": in_b.id})]
        links = self._page(pet_id=self.pet.id, type_id=self.check_up.id).xpath(
            "//*[@id='who']//a/text()"
        )
        self.assertEqual(links.count(self.doctor.name), 1)
        # Room A is taken by someone else, so the doctor uses B.
        self._book(
            self.receptionist,
            self.env["resource.booking.combination"].create(
                {"resource_ids": self.groomer_combination.resource_ids + rooms[0]}
            ),
            start="2030-01-14 09:00:00",
        )
        self.assertIn("2030-01-14 09:00:00", self._times(self.doctor_combination))
        made = self._made(person=self.doctor_combination)
        self.assertEqual(made.combination_id, in_b)

    def test_only_times_when_that_person_works_and_is_free(self):
        times = self._times(self.doctor_combination)
        # Not before 13:00 in Rome on Thursday, because of the 24 hours. Then the
        # doctor has Rex, and the last check-up ends when they close.
        self.assertEqual(
            [one for one in times if one.startswith("2030-01-10")],
            [
                f"2030-01-10 {time}:00"
                for time in (
                    "12:00",
                    "12:30",
                    "13:30",
                    "14:00",
                    "14:30",
                    "15:00",
                    "15:30",
                )
            ],
        )
        # The kennel has Friday at 10:00 in Rome. Nobody works in the weekend.
        self.assertNotIn("2030-01-11 07:00:00", times)
        self.assertIn("2030-01-11 08:00:00", times)
        self.assertNotIn("2030-01-11 09:00:00", times)
        self.assertFalse([one for one in times if one.startswith("2030-01-12")])
        self.assertIn("2030-01-14 08:00:00", times)

    def test_anyone_offers_a_time_when_one_of_them_is_free(self):
        self.assertIn("2030-01-10 13:00:00", self._times())
        self._book(
            self.receptionist, self.groomer_combination, start="2030-01-10 13:00:00"
        )
        self.assertNotIn("2030-01-10 13:00:00", self._times())

    def test_anyone_offers_no_time_that_two_of_them_would_have_to_share(self):
        # The doctor is free in the first half, the groomer in the second.
        self.check_up.with_user(self.manager).slot_duration = 0.25
        for person, start, stop in (
            (self.doctor, "2030-01-15 10:15:00", "2030-01-15 10:45:00"),
            (self.groomer, "2030-01-15 09:15:00", "2030-01-15 10:15:00"),
        ):
            self.env["calendar.event"].with_user(person).create(
                {"name": "Busy", "start": start, "stop": stop}
            )
        self.assertNotIn("2030-01-15 10:00:00", self._times())
        self.assertIn("2030-01-15 09:45:00", self._times())

    def test_page_says_which_time_zone(self):
        choices = f"pet_id={self.pet.id}&type_id={self.check_up.id}"
        text = self._text(f"{PAGE}?{choices}", self.owner_user)
        self.assertIn("Europe/Rome", text)
        self.assertIn("Thursday 01/10/2030 13:00 13:30", text)

    def test_deadline_of_the_type_counts(self):
        self.check_up.with_user(self.manager).modifications_deadline = 48
        self.assertEqual(self._times()[0], "2030-01-11 12:00:00")

    def test_page_without_anything_to_choose_says_to_call(self):
        self.assertIn("call us", self._text(PAGE, self.other_user))
        (self.check_up | self.grooming).bookable_online = False
        self.assertIn("call us", self._text(PAGE, self.owner_user))
        self.assertNotIn(PAGE, self._open("/my/bookings", self.owner_user).text)

    def test_pages_lead_to_an_online_appointment(self):
        self.assertIn(PAGE, self._open("/my/bookings", self.owner_user).text)
        page = self._open(f"/my/pets/{self.pet.id}", self.owner_user).text
        self.assertIn(f"{PAGE}?pet_id={self.pet.id}", page)
        # Also to the first one, as soon as there is a pet to come with.
        self.assertNotIn(PAGE, self._open("/my", self.other_user).text)
        self.env["animal"].create(
            self._pet_values(owner_id=self.other_user.partner_id.id)
        )
        self.assertIn(PAGE, self._open("/my", self.other_user).text)

    def test_page_is_only_for_owners(self):
        self.assertIn("/web/login", self._open(PAGE).url)
        response = self._open(PAGE, self.receptionist)
        self.assertTrue(response.url.endswith("/my/bookings"))

    def test_page_offers_nothing_for_a_changed_address(self):
        for changed in (
            {"pet_id": self.kennel_pet.id},
            {"type_id": self.surgery.id},
            {"pet_id": "x"},
            {"type_id": "9" * 30},
        ):
            with self.subTest(changed=changed):
                self.assertFalse(self._times(**changed))
        # Someone who does not do that type: as if nobody was chosen.
        self.assertEqual(
            self._times(self.doctor_combination, type_id=self.grooming.id),
            self._times(type_id=self.grooming.id),
        )
        self.assertTrue(self._times(week="x"))


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestMakeOnlineAppointment(OnlineAppointmentCase):
    """What becomes of the choices of the owner."""

    def test_appointment_is_confirmed_and_in_the_calendar(self):
        made = self._made(person=self.doctor_combination)
        self.assertEqual(made.state, "confirmed")
        self.assertEqual(made.pet_id, self.pet)
        self.assertEqual(made.type_id, self.check_up)
        self.assertEqual(made.combination_id, self.doctor_combination)
        self.assertEqual(str(made.start), "2030-01-14 09:00:00")
        self.assertEqual(made.duration, 0.5)
        self.assertTrue(made.is_online)
        # The doctor finds it in their own calendar, as its organizer.
        event = made.meeting_id.with_user(self.doctor)
        self.assertEqual(event.user_id, self.doctor)
        self.assertEqual(str(event.start), "2030-01-14 09:00:00")
        self.assertEqual(event.partner_ids, self.owner | self.doctor.partner_id)
        self.assertEqual(made.user_id, self.doctor)

    def test_owner_sees_that_it_is_confirmed(self):
        response = self._submit(person=self.doctor_combination)
        for text in (
            "Your appointment is confirmed.",
            "01/14/2030 10:00",
            self.doctor.name,
        ):
            self.assertIn(text, response.text)
        self.assertIn("01/14/2030 10:00", self._text("/my/bookings", self.owner_user))

    def test_anyone_gets_whoever_is_free(self):
        made = self._made(start="2030-01-10 13:00:00")
        self.assertEqual(made.combination_id, self.groomer_combination)
        self.assertEqual(made.user_id, self.groomer)
        self.assertEqual(made.state, "confirmed")

    def test_colleague_makes_one_for_a_pet_of_the_company(self):
        made = self._made(self.colleague_user, pet_id=self.kennel_pet.id)
        self.assertEqual(made.partner_ids, self.kennel)
        self.assertEqual(made.state, "confirmed")

    def test_staff_read_the_note_and_owners_do_not(self):
        made = self._made(
            person=self.doctor_combination, note="  He limps <b>a lot</b> "
        )
        for user in self.doctor | self.receptionist:
            self.assertEqual(
                made.with_user(user).owner_note, "He limps <b>a lot</b>"
            )
        # The pet can get another owner, who sees its appointments.
        with self.assertRaises(AccessError):
            made.with_user(self.owner_user).read(["owner_note"])

    def test_time_that_was_taken_in_the_meantime(self):
        self._book(self.receptionist, start="2030-01-14 09:00:00")
        before = self._all(), self.env["calendar.event"].search([])
        response = self._submit(
            person=self.doctor_combination, note="He limps", week="2030-01-14"
        )
        self.assertIn("This time is not free any more.", response.text)
        self.assertEqual(before, (self._all(), self.env["calendar.event"].search([])))
        # The owner goes on from there.
        page = html.fromstring(response.text)
        self.assertEqual(page.xpath("//textarea[@name='note']/text()"), ["He limps"])
        times = page.xpath("//input[@name='start']/@value")
        self.assertIn("2030-01-14 09:30:00", times)
        self.assertNotIn("2030-01-14 09:00:00", times)
        self.assertEqual(
            page.xpath("//*[@id='who']//a[@aria-current]/text()"), [self.doctor.name]
        )

    def test_changed_form_makes_nothing(self):
        archived = self.env["animal"].create(self._pet_values(active=False))
        before = self._all()
        for name, value in (
            ("pet_id", self.kennel_pet.id),
            ("pet_id", archived.id),
            ("pet_id", ""),
            ("type_id", self.surgery.id),
            ("type_id", "9" * 30),
            # Does not do that type, or is not a person who can be chosen.
            ("combination_id", 0),
            ("combination_id", "x"),
            # In the past, closer than 24 hours, taken, in the weekend, before they
            # start, between two times, too far ahead, and not a time.
            ("start", "2030-01-08 10:00:00"),
            ("start", "2030-01-10 11:30:00"),
            ("start", "2030-01-12 09:00:00"),
            ("start", "2030-01-14 07:00:00"),
            ("start", "2030-01-14 09:10:00"),
            ("start", "2031-01-14 09:00:00"),
            ("start", "tomorrow"),
            ("start", ""),
        ):
            with self.subTest(name=name, value=value):
                response = self._submit(**{name: value})
                self.assertIn("alert-danger", response.text)
                self.assertEqual(self._all(), before)
        response = self._submit(
            person=self.doctor_combination, type_id=self.grooming.id
        )
        self.assertIn("alert-danger", response.text)
        self.assertEqual(self._all(), before)

    def test_only_owners_make_online_appointments(self):
        before = self._all()
        for user in self.receptionist | self.doctor:
            self._submit(user)
            self.assertEqual(self._all(), before)
        # Another site cannot send the form for them.
        response = self._submit(csrf_token="x")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self._all(), before)

    def test_it_stays_online_when_staff_move_it(self):
        made = self._made(person=self.doctor_combination)
        made.with_user(self.receptionist).start = "2030-01-15 09:00:00"
        self.assertTrue(made.is_online)
        self.assertEqual(made.state, "confirmed")
        copy = made.with_user(self.receptionist).copy(
            {"start": "2030-01-16 09:00:00", "combination_id": made.combination_id.id}
        )
        self.assertFalse(copy.is_online)
        self.assertFalse(copy.owner_note)

    def test_whoever_gets_it_later_becomes_the_organizer(self):
        self.check_up.with_user(self.manager).combination_assignment = "sorted"
        made = self._made().with_user(self.receptionist)
        self.assertEqual(made.meeting_id.user_id, self.doctor)
        # Moved to a time when only the groomer is free, and then given back.
        self._book(self.receptionist, start="2030-01-15 09:00:00")
        self.env.flush_all()
        made.start = "2030-01-15 09:00:00"
        self.assertEqual(made.combination_id, self.groomer_combination)
        self.assertEqual((made.user_id, made.meeting_id.user_id), (self.groomer,) * 2)
        made.write(
            {
                "start": "2030-01-16 09:00:00",
                "combination_auto_assign": False,
                "combination_id": self.doctor_combination.id,
            }
        )
        self.assertEqual((made.user_id, made.meeting_id.user_id), (self.doctor,) * 2)
        self.assertEqual(made.state, "confirmed")

    def test_time_zone_of_the_owner_does_not_matter(self):
        self.owner_user.tz = "Asia/Tokyo"
        self.env["calendar.event"].with_user(self.doctor).create(
            {
                "name": "Away",
                "allday": True,
                "start_date": "2030-01-16",
                "stop_date": "2030-01-16",
                "show_as": "busy",
            }
        )
        # Tuesday afternoon in Rome, but already Wednesday in Tokyo.
        made = self._made(person=self.doctor_combination, start="2030-01-15 15:30:00")
        self.assertEqual(made.state, "confirmed")

    def test_staff_filter_and_group_online_appointments(self):
        made = self._made(person=self.doctor_combination)
        self.assertFalse(self.coming.is_online)
        appointments = self.env["resource.booking"].with_user(self.receptionist)
        view = html.fromstring(appointments.get_view(view_type="search")["arch"])
        online = view.xpath("//filter[@name='is_online']/@domain")[0]
        self.assertEqual(appointments.search(literal_eval(online)), made)
        group = view.xpath("//filter[@name='groupby_is_online']/@context")[0]
        counts = appointments.read_group(
            [], ["is_online"], [literal_eval(group)["group_by"]]
        )
        self.assertEqual(
            {one["is_online"]: one["is_online_count"] for one in counts},
            {False: 3, True: 1},
        )
