from freezegun import freeze_time

from odoo.exceptions import AccessError
from odoo.tests import JsonRpcException, tagged

from .common import PortalAppointmentCase

# What owners never read, though the appointment is theirs.
STAFF_FIELDS = {
    "name",
    "description",
    "partner_id",
    "partner_ids",
    "user_id",
    "meeting_id",
    "categ_ids",
    "booking_activity_ids",
    "sale_order_line_id",
    "sale_order_id",
    "sale_order_state",
    "is_online",
    "owner_note",
}


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestAppointmentAccess(PortalAppointmentCase):
    """What owners can do when they go around the pages.

    Anyone who is logged in can call the methods of Odoo directly.
    """

    def _appointments(self, user):
        return self.env["resource.booking"].with_user(user)

    def test_owner_finds_only_appointments_of_their_own(self):
        for user, own in (
            (self.owner_user, self.past | self.coming),
            (self.other_user, self.past.browse()),
            (self.kennel_user, self.kennel_appointment),
            (self.colleague_user, self.kennel_appointment),
        ):
            with self.subTest(user=user.login):
                self.assertEqual(self._appointments(user).search([]), own)
                for other in self.appointments - own:
                    with self.assertRaises(AccessError):
                        other.with_user(user).read(["start"])

    def test_owner_follows_no_appointment_into_another_ones(self):
        # The OCA module shows a booking to everyone who follows it.
        self.past.message_subscribe(self.other_user.partner_id.ids)
        self.past.partner_ids |= self.other_user.partner_id
        self.assertFalse(self._appointments(self.other_user).search([]))

    def test_doctor_and_groomer_still_see_only_their_own(self):
        with freeze_time("2030-01-07 08:00:00"):
            grooming = self._book(
                self.receptionist, self.groomer_combination, start="2030-01-14 09:00:00"
            )
        for user, own in (
            (self.doctor, self.appointments),
            (self.groomer, grooming),
        ):
            with self.subTest(user=user.login):
                self.assertEqual(self._appointments(user).search([]), own.sorted())

    def test_visitor_without_login_has_no_access(self):
        with self.assertRaises(AccessError):
            self.past.with_user(self.env.ref("base.public_user")).read(["start"])

    def test_owner_cannot_read_what_is_for_staff(self):
        past = self.past.with_user(self.owner_user)
        for name in sorted(STAFF_FIELDS):
            with self.subTest(field=name, way="read"), self.assertRaises(AccessError):
                past.read([name])
        for name in ("name", "description", "sale_order_id", "user_id", "meeting_id"):
            with self.subTest(field=name, way="search"), self.assertRaises(AccessError):
                past.search([(name, "!=", False)])

    def test_owner_cannot_read_services_or_the_calendar_directly(self):
        # Services lead to prices, and the calendar event to names.
        for record in (self.past.service_ids, self.past.meeting_id):
            with self.subTest(model=record._name), self.assertRaises(AccessError):
                record.with_user(self.owner_user).read([])

    def test_owner_cannot_change_anything(self):
        coming = self.coming.with_user(self.owner_user)
        for way, change in {
            "write": lambda: coming.write({"start": "2030-01-14 09:00:00"}),
            "cancel": coming.action_cancel,
            "unschedule": coming.action_unschedule,
            "confirm": coming.action_confirm,
            "outcome": self.past.with_user(self.owner_user).action_mark_no_show,
            "archive": coming.action_archive,
            "delete": coming.unlink,
            "duplicate": coming.copy,
            "create": lambda: self._book(self.owner_user),
            "service": lambda: self.past.service_ids.with_user(self.owner_user).write(
                {"quantity": 1}
            ),
        }.items():
            with self.subTest(way=way), self.assertRaises(AccessError):
                change()

    def test_owner_cannot_guess_who_had_the_pet_before(self):
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        past = self._appointments(self.other_user)
        for path in ("partner_ids.name", "partner_id.name", "meeting_id.name"):
            with self.subTest(path=path):
                try:
                    found = past.search([(path, "ilike", self.owner.name)])
                except AccessError:
                    continue
                self.assertFalse(found)


@tagged("post_install", "-at_install")
@freeze_time(PortalAppointmentCase.NOW)
class TestAppointmentMessages(PortalAppointmentCase):
    """Owner and staff write to each other on the appointment."""

    def _rpc(self, url, user, **params):
        self.authenticate(user and user.login, user and user.login)
        return self.make_jsonrpc_request(url, params)

    def _thread(self, appointment, **params):
        return {
            "thread_model": "resource.booking",
            "thread_id": appointment.id,
            **params,
        }

    def _read(self, appointment, user, **params):
        return str(
            self._rpc("/mail/chatter_fetch", user, **self._thread(appointment, **params))
        )

    def _write(self, appointment, user, body, **params):
        return self._rpc(
            "/mail/message/post",
            user,
            **self._thread(appointment, **params),
            post_data={
                "body": body,
                "message_type": "comment",
                "subtype_xmlid": "mail.mt_comment",
            },
        )

    def _reply(self, appointment, body="Bring the booklet"):
        return appointment.with_user(self.doctor).message_post(
            body=body, message_type="comment", subtype_xmlid="mail.mt_comment"
        )

    def test_owner_reads_what_staff_write_to_them(self):
        self._reply(self.coming)
        self.assertIn("Bring the booklet", self._read(self.coming, self.owner_user))
        url = self._url(self.coming)
        self.assertIn(
            f'data-res_id="{self.coming.id}"', self._open(url, self.owner_user).text
        )

    def test_staff_read_what_the_owner_writes_and_are_notified(self):
        self._write(self.coming, self.owner_user, "Can he eat before?")
        message = self.coming.with_user(self.doctor).message_ids[0]
        self.assertIn("Can he eat before?", message.body)
        self.assertEqual(message.author_id, self.owner)
        self.assertFalse(message.is_internal)
        self.assertIn(self.doctor.partner_id, message.notified_partner_ids)
        self.assertIn("Can he eat before?", self._read(self.coming, self.owner_user))

    def test_owner_corrects_only_their_own_message(self):
        self._write(self.coming, self.owner_user, "Can she eat?")
        own = self.coming.message_ids[0]
        reply = self._reply(self.coming)
        values = {"body": "Can he eat?", "attachment_ids": []}
        url = "/mail/message/update_content"
        self._rpc(url, self.owner_user, message_id=own.id, **values)
        with self.assertRaises(JsonRpcException):
            self._rpc(url, self.owner_user, message_id=reply.id, **values)
        self.env.invalidate_all()
        self.assertIn("Can he eat?", own.body)
        self.assertIn("Bring the booklet", reply.body)

    def test_colleague_reads_and_writes_too(self):
        self._write(self.kennel_appointment, self.kennel_user, "We are late")
        self.assertIn(
            "We are late", self._read(self.kennel_appointment, self.colleague_user)
        )

    def test_internal_notes_stay_internal(self):
        attachment = (
            self.env["ir.attachment"]
            .with_user(self.doctor)
            .create(
                {
                    "name": "xray.txt",
                    "raw": b"Fracture",
                    "res_model": "mail.compose.message",
                }
            )
        )
        note = self.coming.with_user(self.doctor).message_post(
            body="Murmur is worse",
            subtype_xmlid="mail.mt_note",
            attachment_ids=attachment.ids,
        )
        activity, finished = (
            self.coming.with_user(self.doctor).activity_schedule(
                "mail.mail_activity_data_todo", note="Murmur", user_id=self.doctor.id
            )
            for _count in range(2)
        )
        finished.action_feedback(feedback="Murmur is stable")
        self.assertTrue(activity.exists())
        self.assertNotIn("Murmur", self._read(self.coming, self.owner_user))
        result = self._rpc(
            "/mail/thread/messages", self.owner_user, **self._thread(self.coming)
        )
        self.assertNotIn("Murmur", str(result))
        notes = self.coming.message_ids
        self.assertIn(note, notes)
        self.assertIn("Murmur is stable", str(notes.mapped("body")))
        for message in notes:
            with self.assertRaises(AccessError):
                message.with_user(self.owner_user).read(["body"])
        own = self.coming.with_user(self.owner_user)
        for path in ("message_ids.body", "website_message_ids.body", "activity_ids.note"):
            with self.subTest(path=path):
                try:
                    found = own.search([(path, "ilike", "murmur")])
                except AccessError:
                    continue
                self.assertFalse(found)
        self.assertEqual(attachment.res_id, self.coming.id)
        with self.assertRaises(AccessError):
            attachment.with_user(self.owner_user).read(["raw"])
        self.assertNotIn(
            b"Fracture",
            self.url_open(f"/web/content/{attachment.id}").content,
        )

    def test_others_neither_read_nor_write_messages(self):
        self._reply(self.coming)
        token = self.coming._portal_ensure_token()
        signed = {
            "pid": self.owner.id,
            "hash": self.coming._sign_token(self.owner.id),
        }
        count = len(self.coming.message_ids)
        for user in (self.other_user, self.kennel_user, None):
            for access in ({}, {"token": token}, signed):
                with self.subTest(user=user and user.login, access=list(access)):
                    with self.assertRaises(JsonRpcException):
                        self._read(self.coming, user, **access)
                    with self.assertRaises(JsonRpcException):
                        self._write(self.coming, user, "Hello", **access)
        self.env.invalidate_all()
        self.assertEqual(len(self.coming.message_ids), count)

    def test_owner_writes_only_on_the_page(self):
        # Called directly, Odoo would let them choose the sender and send the
        # message to anyone.
        coming = self.coming.with_user(self.owner_user)
        for way, send in {
            "post": lambda: coming.message_post(
                body="Hi", partner_ids=self.other_user.partner_id.ids
            ),
            "notify": lambda: coming.message_notify(
                body="Hi", partner_ids=self.other_user.partner_id.ids
            ),
        }.items():
            with self.subTest(way=way), self.assertRaises(AccessError):
                send()

    def test_owner_cannot_follow_an_appointment(self):
        # Followers would still be emailed when the pet has another owner.
        self.coming.with_user(self.owner_user).message_subscribe(self.owner.ids)
        self._write(self.coming, self.owner_user, "Hello")
        self.assertNotIn(self.owner, self.coming.message_partner_ids)

    def test_messages_stay_private_when_the_pet_changes_owner(self):
        for appointment in self.past | self.coming:
            self._write(appointment, self.owner_user, "My phone is 555")
            appointment.message_subscribe(self.owner.ids)
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        for appointment in self.past | self.coming:
            self.assertNotIn("555", self._read(appointment, self.other_user))
            with self.assertRaises(JsonRpcException):
                self._read(appointment, self.owner_user)
            self.assertNotIn(self.owner, appointment.message_partner_ids)
            self.assertIn(self.doctor.partner_id, appointment.message_partner_ids)
            # Staff keep the history.
            messages = appointment.with_user(self.receptionist).message_ids
            self.assertIn("555", str(messages.mapped("body")))
        self._reply(self.coming)
        self.assertIn("Bring the booklet", self._read(self.coming, self.other_user))

    def test_messages_stay_private_when_the_pet_was_a_mistake(self):
        self._write(self.coming, self.owner_user, "My phone is 555")
        self.coming.message_subscribe(self.owner.ids)
        self.coming.with_user(self.receptionist).pet_id = self.kennel_pet
        self.assertNotIn("555", self._read(self.coming, self.kennel_user))
        self.assertNotIn(self.owner, self.coming.message_partner_ids)

    def test_messages_do_not_tell_who_had_the_pet_before(self):
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        for name in ("Beware", False):
            self.past.name = name
            reply = self._reply(self.past)
            answers = {
                "post": self._write(self.past, self.other_user, "Hello"),
                "messages": self._rpc(
                    "/mail/thread/messages", self.other_user, **self._thread(self.past)
                ),
                "record name": reply.with_user(self.other_user).read(["record_name"]),
                "subject": self.past._message_compute_subject(),
            }
            for way, answer in answers.items():
                for secret in (self.owner.name, "Beware"):
                    with self.subTest(way=way, secret=secret):
                        self.assertNotIn(secret, str(answer))

    def test_staff_are_offered_to_write_to_the_current_owner(self):
        def suggested():
            past = self.past.with_user(self.receptionist)
            return {
                one["partner_id"] for one in past._message_get_suggested_recipients()
            }

        self.assertIn(self.owner.id, suggested())
        self.pet.with_user(self.receptionist).owner_id = self.other_user.partner_id
        self.env.invalidate_all()
        self.assertNotIn(self.owner.id, suggested())
        self.assertIn(self.other_user.partner_id.id, suggested())

    def test_messages_stay_when_the_pet_moves_within_the_company(self):
        self._write(self.kennel_appointment, self.kennel_user, "We are late")
        self.kennel_pet.with_user(
            self.receptionist
        ).owner_id = self.colleague_user.partner_id
        self.assertIn(
            "We are late", self._read(self.kennel_appointment, self.kennel_user)
        )
