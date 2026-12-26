from freezegun import freeze_time
from lxml import html

from odoo.tests import tagged

from odoo.addons.mail.tests.common import MailCase
from odoo.addons.pet_care_management.tests.common import activate_italian

from .common import PortalAppointmentCase
from .test_online_appointments import OnlineAppointmentCase
from .test_online_changes import OnlineChangeCase


class OnlineEmailCase(MailCase):
    """Who gets which email. In the tests, those of a page wait in the queue."""

    def _emails(self, change):
        """What this change sends to whom. Nobody may get more than one."""
        with self.mock_mail_gateway():
            change()
            self.env.flush_all()
        emails = {}
        for mail in self._new_mails.exists():
            self.assertFalse(mail.email_to)
            for partner in mail.recipient_ids:
                self.assertNotIn(partner, emails, "Two emails about the same change")
                emails[partner] = mail
        return emails

    def _email_text(self, mail):
        return " ".join(html.fromstring(mail.body_html).text_content().split())

    def _links(self, mail):
        return html.fromstring(mail.body_html).xpath("//a/@href")


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestEmailsAboutNew(OnlineAppointmentCase, OnlineEmailCase):
    def test_owner_and_doctor_are_told(self):
        made = []
        emails = self._emails(
            lambda: made.append(self._made(person=self.doctor_combination))
        )
        self.assertEqual(set(emails), {self.owner, self.doctor.partner_id})
        for partner, email in emails.items():
            text = self._email_text(email)
            for detail in (
                "Rex",
                "Check-up",
                "Monday 14 January 2030, 10:00 (Europe/Rome)",
            ):
                with self.subTest(to=partner.name, detail=detail):
                    self.assertIn(detail, text)
            self.assertIn("Rex", email.subject)
        self.assertIn("is confirmed", self._email_text(emails[self.owner]))
        self.assertIn(
            f"{self.owner.name} made an appointment online",
            self._email_text(emails[self.doctor.partner_id]),
        )
        self.assertIn(
            made[0].get_base_url() + made[0].get_portal_url(),
            self._links(emails[self.owner]),
        )

    def test_owner_without_an_email_address_is_no_error(self):
        self.owner.email = False
        emails = self._emails(lambda: self._made(person=self.doctor_combination))
        self.assertEqual(set(emails), {self.doctor.partner_id})


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestEmailsAboutChanged(OnlineChangeCase, OnlineEmailCase):
    NEW_TIME = "Monday 14 January 2030, 10:00 (Europe/Rome)"
    OLD_TIME = "Thursday 10 January 2030, 14:00"

    def _move(self, start="2030-01-14 09:00:00"):
        return self._emails(lambda: self._submit("move", start=start))

    def _let_anyone_do_it(self):
        """Only the groomer is free on Monday at 10:00 in Rome."""
        self._book(self.receptionist, start="2030-01-14 09:00:00")
        self.check_up.with_user(self.manager).combination_assignment = "sorted"
        self.coming.combination_auto_assign = True
        self.env.flush_all()

    def test_owner_and_doctor_are_told_about_a_move(self):
        emails = self._move()
        self.assertEqual(set(emails), {self.owner, self.doctor.partner_id})
        for partner, email in emails.items():
            text = self._email_text(email)
            for detail in ("Rex", "Check-up", self.NEW_TIME, f"Before: {self.OLD_TIME}"):
                with self.subTest(to=partner.name, detail=detail):
                    self.assertIn(detail, text)
            self.assertNotIn("instead of", text)
        self.assertIn("was moved", self._email_text(emails[self.owner]))
        self.assertIn(
            f"{self.owner.name} moved an appointment online",
            self._email_text(emails[self.doctor.partner_id]),
        )
        self.assertIn(
            self.coming.get_base_url() + self.coming.get_portal_url(),
            self._links(emails[self.owner]),
        )

    def test_both_are_told_when_someone_else_gets_it(self):
        self._let_anyone_do_it()
        emails = self._move()
        self.assertEqual(self.coming.combination_id, self.groomer_combination)
        self.assertEqual(
            set(emails),
            {self.owner, self.doctor.partner_id, self.groomer.partner_id},
        )
        for email in emails.values():
            self.assertIn(
                f"It is now with {self.groomer.name} instead of {self.doctor.name}.",
                self._email_text(email),
            )

    def test_owner_and_doctor_are_told_about_a_cancellation(self):
        emails = self._emails(lambda: self._submit("cancel"))
        self.assertEqual(self.coming.state, "canceled")
        self.assertEqual(set(emails), {self.owner, self.doctor.partner_id})
        for partner, email in emails.items():
            text = self._email_text(email)
            for detail in ("Rex", "Check-up", f"{self.OLD_TIME} (Europe/Rome)"):
                with self.subTest(to=partner.name, detail=detail):
                    self.assertIn(detail, text)
        self.assertIn("is canceled", self._email_text(emails[self.owner]))
        self.assertIn(
            f"{self.owner.name} canceled an appointment online",
            self._email_text(emails[self.doctor.partner_id]),
        )
        self.assertIn(
            self.coming.get_base_url() + self._url(self.coming),
            self._links(emails[self.owner]),
        )

    def test_nothing_changed_sends_nothing(self):
        self._move()
        # The form was sent twice, and a time that is not free.
        self.assertFalse(self._move())
        self.assertFalse(self._move("2030-01-12 09:00:00"))
        self._submit("cancel")
        self.assertFalse(self._emails(lambda: self._submit("cancel")))

    def test_whoever_else_staff_invited_is_still_told_by_the_calendar(self):
        guest = self.env["res.partner"].create(
            {"name": "Trainee", "email": "trainee@example.com"}
        )
        self.coming.meeting_id.partner_ids += guest
        emails = self._move()
        self.assertEqual(set(emails), {self.owner, self.doctor.partner_id, guest})
        self.assertIn("Date updated", emails[guest].subject)

    def test_someone_who_left_is_not_told(self):
        self.doctor.active = False
        emails = self._emails(lambda: self._submit("cancel"))
        self.assertEqual(set(emails), {self.owner})

    def test_someone_who_takes_no_more_appointments_gets_one_email(self):
        self._let_anyone_do_it()
        self.doctor_combination.resource_ids.active = False
        emails = self._move()
        self.assertEqual(
            set(emails),
            {self.owner, self.doctor.partner_id, self.groomer.partner_id},
        )
        text = self._email_text(emails[self.doctor.partner_id])
        self.assertIn("moved an appointment online", text)

    def test_changes_by_staff_send_the_same_as_before(self):
        coming = self.coming.with_user(self.receptionist)
        moved = self._emails(lambda: coming.write({"start": "2030-01-14 09:00:00"}))
        self.assertEqual(set(moved), {self.owner, self.doctor.partner_id})
        for email in moved.values():
            self.assertIn("Date updated", email.subject)
        self.assertFalse(self._emails(coming.action_cancel))

    def test_each_reads_it_in_their_own_language_and_the_time_of_the_business(self):
        activate_italian(self.env)
        self.doctor.lang = "it_IT"
        self.owner_user.tz = self.doctor.tz = "Asia/Tokyo"
        emails = self._move()
        self.assertIn(self.NEW_TIME, self._email_text(emails[self.owner]))
        email = emails[self.doctor.partner_id]
        self.assertIn("appuntamento spostato al 14 gennaio 2030, 10:00", email.subject)
        text = self._email_text(email)
        self.assertIn(f"{self.owner.name} ha spostato un appuntamento online", text)
        self.assertIn("lunedì 14 gennaio 2030, 10:00 (Europe/Rome)", text)
        # And the other way round.
        self.doctor.lang, self.owner_user.lang = "en_US", "it_IT"
        emails = self._emails(lambda: self._submit("cancel"))
        self.assertIn(
            "Il tuo appuntamento è annullato.", self._email_text(emails[self.owner])
        )
        self.assertIn(
            "canceled an appointment online",
            self._email_text(emails[self.doctor.partner_id]),
        )

    def test_texts_can_be_changed(self):
        template = self.env.ref("pet_care_portal.mail_template_online_canceled_owner")
        template.write({"subject": "Goodbye", "body_html": "<p>See you, Rex!</p>"})
        email = self._emails(lambda: self._submit("cancel"))[self.owner]
        self.assertEqual(email.subject, "Goodbye")
        self.assertIn("See you, Rex!", self._email_text(email))

    def test_owner_does_not_find_the_email_to_staff_on_the_page(self):
        self._move()
        messages = self.env["mail.message"].with_user(self.owner_user)
        found = messages.search(
            [("model", "=", "resource.booking"), ("res_id", "=", self.coming.id)]
        )
        self.assertFalse(found)
