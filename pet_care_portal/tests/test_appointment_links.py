from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from freezegun import freeze_time
from lxml import html

from odoo import fields
from odoo.tests import tagged

from odoo.addons.mail.tests.common import MailCase

from .common import STAFF_NOTES, PortalAppointmentCase

PASSWORD = "Rex-and-Argo"
BASICS = ("Check-up", "01/10/2030 14:00 (Europe/Rome)")
LOG_IN = "//div[@id='wrap']//a[starts-with(@href, '/web/login')]"


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestAppointmentLinks(PortalAppointmentCase, MailCase):
    """What a link to an appointment shows and does, whoever opens it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.check_up.location = "Via Roma 1"
        cls.coming.write(
            {
                "name": "Beware",
                "description": "Difficult owner",
                "location": "Via Roma 1",
                "service_ids": [(0, 0, {"product_id": cls.nail_trim.id})],
            }
        )
        cls.coming.with_user(cls.doctor).message_post(
            body="Bring the booklet", subtype_xmlid="mail.mt_comment"
        )
        cls.secrets = (
            cls.pet.name,
            cls.owner.name,
            cls.owner.email,
            cls.doctor.name,
            cls.nail_trim.name,
            "Beware",
            "Difficult owner",
            "Bring the booklet",
            "Via Roma 1",
            *STAFF_NOTES.values(),
        )
        cls.event = cls.coming.meeting_id
        cls.link = cls.coming.get_portal_url()

    def _invitation(self, partner, action="meeting/view", event=None):
        """The address in an email of Odoo's calendar to this attendee."""
        event = event or self.event
        attendee = event.attendee_ids.filtered(lambda one: one.partner_id == partner)
        return f"/calendar/{action}?token={attendee.access_token}&id={event.id}"

    def _new_other_event(self):
        return self.env["calendar.event"].create(
            {
                "name": "Team lunch",
                "start": "2030-01-10 11:00:00",
                "stop": "2030-01-10 12:00:00",
                "partner_ids": [(6, 0, self.owner.ids)],
            }
        )

    def _all_links(self):
        return {
            "ours": self.link,
            "message": f"/mail/view?model=resource.booking&res_id={self.coming.id}"
            f"&access_token={self.coming.access_token}",
            "invitation of the owner": self._invitation(self.owner),
            "invitation of the doctor": self._invitation(self.doctor.partner_id),
        }

    def _assert_only_basics(self, response):
        page = html.fromstring(response.text)
        text = " ".join(page.xpath("//div[@id='wrap']")[0].text_content().split())
        for detail in BASICS:
            self.assertIn(detail, text)
        # The whole page, also what a browser does not show.
        for secret in self.secrets:
            with self.subTest(secret=secret):
                self.assertNotIn(secret, response.text)
        return page

    def test_without_login_a_link_shows_only_the_basics(self):
        for name, url in self._all_links().items():
            with self.subTest(link=name):
                page = self._assert_only_basics(self._open(url))
                self.assertEqual(len(page.xpath(LOG_IN)), 1)

    def test_owner_lands_on_the_appointment_after_login(self):
        self.owner_user.password = PASSWORD
        page = html.fromstring(self._open(self.link).text)
        login = html.fromstring(self.url_open(page.xpath(LOG_IN)[0].get("href")).text)
        form = login.xpath("//form[.//input[@name='password']]")[0]
        response = self.url_open(
            "/web/login",
            data={
                **dict(form.form_values()),
                "login": self.owner_user.login,
                "password": PASSWORD,
            },
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 303)
        text = self._text(response.headers["Location"], self.owner_user)
        self.assertIn("Pet Rex", text)

    def test_owner_opens_the_appointment_from_every_link(self):
        for name, url in self._all_links().items():
            with self.subTest(link=name):
                self.assertIn("Pet Rex", self._text(url, self.owner_user))

    def test_others_see_no_more_than_without_login(self):
        for user in self.other_user | self.kennel_user | self.groomer:
            for name, url in self._all_links().items():
                if name == "message" and user == self.groomer:
                    continue  # Odoo sends staff to the app, which says no.
                with self.subTest(user=user.login, link=name):
                    self._assert_only_basics(self._open(url, user))

    def test_colleague_opens_the_appointment_from_an_invitation(self):
        event = self.kennel_appointment.meeting_id
        url = self._invitation(self.kennel, event=event)
        self.assertIn("Pet Argo", self._text(url, self.colleague_user))

    def test_staff_open_the_appointment_from_every_link(self):
        for user in self.doctor | self.receptionist:
            for name, url in self._all_links().items():
                if name == "message":
                    continue  # Leads to the form in the app.
                with self.subTest(user=user.login, link=name):
                    self.assertIn("Pet Rex", self._text(url, user))

    def test_wrong_link_shows_nothing(self):
        for query in (
            "",
            "?access_token=",
            "?access_token=wrong",
            f"?access_token={self.past._portal_ensure_token()}",
        ):
            with self.subTest(query=query):
                response = self._open(self._url(self.coming) + query)
                self.assertIn("/web/login", response.url)
                self.assertNotIn("Check-up", response.text)
        self.authenticate(None, None)
        response = self.url_open("/calendar/meeting/view?token=wrong&id=1")
        self.assertEqual(response.status_code, 400)

    def test_link_no_longer_works_after_canceling(self):
        self.coming.with_user(self.receptionist).action_cancel()
        response = self._open(self.link)
        self.assertIn("/web/login", response.url)
        self.assertNotIn("Check-up", response.text)

    def test_invitation_changes_nothing(self):
        self.event._set_discuss_videocall_location()
        self.env.flush_all()

        def state():
            self.env.invalidate_all()
            return (
                self.coming.read(["active", "start", "state", "meeting_id"]),
                self.event.partner_ids,
                self.event.attendee_ids.mapped("state"),
                self.event.videocall_channel_id,
                len(self.coming.message_ids),
                len(self.event.message_ids),
            )

        before = state()
        self.assertEqual(self.coming.state, "confirmed")
        for user in (None, self.other_user, self.owner_user, self.doctor):
            for partner in self.owner | self.doctor.partner_id:
                for action in (
                    "meeting/accept",
                    "meeting/decline",
                    "recurrence/accept",
                    "recurrence/decline",
                ):
                    with self.subTest(user=user and user.login, action=action):
                        self._open(self._invitation(partner, action), user)
                        self.assertEqual(state(), before)
        for user in (None, self.other_user):
            with self.subTest(user=user and user.login, action="join"):
                url = f"/calendar/meeting/join?token={self.event.access_token}"
                self._open(url, user)
                self.assertEqual(state(), before)

    def test_video_call_needs_access_to_the_appointment(self):
        self.event._set_discuss_videocall_location()
        self.env.flush_all()
        url = urlsplit(self.event.videocall_location).path
        response = self._open(url)
        self.assertIn("/web/login", response.url)
        self.assertEqual(parse_qs(urlsplit(response.url).query)["redirect"], [url])
        self.assertTrue(self._open(url, self.other_user).url.endswith("/my/bookings"))
        self.assertFalse(self.event.videocall_channel_id)
        self.authenticate(self.owner_user.login, self.owner_user.login)
        response = self.url_open(url, allow_redirects=False)
        self.env.invalidate_all()
        channel = self.event.sudo().videocall_channel_id
        self.assertTrue(channel)
        self.assertIn(channel.invitation_url, response.headers["Location"])

    def test_unfollowing_needs_access_to_the_appointment(self):
        # Odoo puts this link in the emails of staff. Its page shows the name.
        doctor = self.doctor.partner_id
        for record in (self.coming, self.event):
            record = record.sudo()
            record.message_subscribe(doctor.ids)
            self.env.flush_all()
            url = record._notify_get_action_link(
                "unfollow", model=record._name, res_id=record.id, pid=doctor.id
            )
            url = url.removeprefix(record.get_base_url())
            for user in (None, self.other_user):
                with self.subTest(model=record._name, user=user and user.login):
                    response = self._open(url, user)
                    self.assertNotIn("Beware", response.text)
                    self.assertNotIn("Rex", response.text)
                    self.assertEqual("/web/login" in response.url, not user)
                    self.env.invalidate_all()
                    self.assertIn(doctor, record.message_partner_ids)
            with self.subTest(model=record._name, user="doctor"):
                self._open(url, self.doctor)
                self.env.invalidate_all()
                self.assertNotIn(doctor, record.message_partner_ids)

    def test_other_events_keep_the_page_of_odoo(self):
        event = self._new_other_event()
        page = self._open(self._invitation(self.owner, event=event)).text
        self.assertIn("Calendar Invitation", page)
        self.assertIn("Team lunch", page)
        self._open(self._invitation(self.owner, "meeting/decline", event=event))
        self.env.invalidate_all()
        self.assertEqual(event.attendee_ids.state, "declined")
        self.authenticate(self.other_user.login, self.other_user.login)
        response = self.url_open(self._invitation(self.owner, event=event))
        self.assertEqual(response.status_code, 400)

    def _links_in_emails(self, send):
        """The links to pages of the calendar or ours, for each recipient."""
        with self.mock_mail_gateway():
            send()
        self.assertTrue(self._mails)
        links = {}
        for mail in self._mails:
            for href in html.fromstring(mail["body"]).xpath("//a/@href"):
                if "/calendar/" in href or "/my/" in href:
                    links.setdefault(str(mail["email_to"]), []).append(href)
        return links

    def test_calendar_emails_link_to_our_page(self):
        def remind():
            now = fields.Datetime.now()
            with freeze_time(now + timedelta(hours=1, minutes=5)):
                self.env["calendar.alarm_manager"].with_context(
                    lastcall=now
                )._send_reminder()

        for name, send in {
            "invitation": self.event.attendee_ids._send_invitation_emails,
            "new date": lambda: self.coming.with_user(self.receptionist).write(
                {"start": "2030-01-10 14:00:00"}
            ),
            "reminder": remind,
        }.items():
            if name == "reminder":
                self.coming.start = "2030-01-10 13:00:00"
            with self.subTest(email=name):
                links = self._links_in_emails(send)
                self.assertTrue([to for to in links if self.owner.email in to])
                for hrefs in links.values():
                    self.assertEqual(hrefs, [self.coming.get_base_url() + self.link])

    def test_emails_about_other_events_keep_their_link(self):
        event = self._new_other_event()
        links = self._links_in_emails(event.attendee_ids._send_invitation_emails)
        for href in sum(links.values(), []):
            self.assertIn("/calendar/meeting/view", href)
        self.assertTrue(links)
