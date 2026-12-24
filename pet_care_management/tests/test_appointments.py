from datetime import timedelta

import psycopg2
from freezegun import freeze_time
from lxml import etree

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from odoo.addons.mail.tests.common import MailCase

from .common import AppointmentCase

VISIBLE_ATTRIBUTES = ("string", "help", "placeholder", "title", "confirm")


@tagged("post_install", "-at_install")
@freeze_time("2030-01-07 08:00:00")  # a Monday
class TestAppointments(AppointmentCase, MailCase):
    def test_receptionist_books_an_appointment_on_the_form(self):
        form = Form(self.env["resource.booking"].with_user(self.receptionist))
        form.pet_id = self.pet
        self.assertEqual(form.partner_ids[:], self.owner)
        form.type_id = self.check_up
        form.combination_auto_assign = False
        form.combination_id = self.doctor_combination
        form.start = "2030-01-08 09:00:00"
        appointment = form.save()

        self.assertEqual(appointment.partner_ids, self.owner)
        self.assertEqual(appointment.state, "confirmed")
        self.assertIn(self.pet.name, appointment.display_name)
        self.assertIn(self.pet.name, appointment.meeting_id.name)

    def test_every_role_books_confirmed_appointments(self):
        for user, combination in (
            (self.receptionist, self.doctor_combination),
            (self.manager, self.groomer_combination),
            (self.doctor, self.doctor_combination),
            (self.groomer, self.groomer_combination),
        ):
            with self.subTest(role=user.login):
                appointment = self._book(user, combination)
                self.assertEqual(appointment.state, "confirmed")
                appointment.action_cancel()

    def test_appointment_scheduled_later_in_the_calendar_is_confirmed(self):
        appointment = self._book(self.receptionist, start=False)
        self.assertEqual(appointment.state, "pending")
        action = appointment.action_schedule()
        form = Form(
            self.env["calendar.event"]
            .with_user(self.receptionist)
            .with_context(
                **action["context"],
                default_start="2030-01-08 09:00:00",
                default_stop="2030-01-08 09:30:00",
            )
        )
        form.save()
        self.assertEqual(appointment.state, "confirmed")
        self.assertEqual(str(appointment.start), "2030-01-08 09:00:00")

    def test_appointment_survives_the_change_deadline(self):
        appointment = self._book(self.receptionist)
        with freeze_time("2030-01-08 08:30:00"):
            appointment.invalidate_recordset()
            self.assertTrue(appointment.is_overdue)
            self.env.add_to_compute(appointment._fields["state"], appointment)
            self.assertEqual(appointment.state, "confirmed")
            self.assertTrue(appointment.active)
            self.assertTrue(appointment.meeting_id)

    def test_staff_reschedule_and_cancel_after_the_change_deadline(self):
        for user in (self.receptionist, self.doctor):
            with self.subTest(role=user.login):
                appointment = self._book(user)
                with freeze_time("2030-01-08 08:30:00"):
                    appointment.invalidate_recordset()
                    appointment.start = "2030-01-08 14:00:00"
                    self.assertEqual(
                        str(appointment.meeting_id.start), "2030-01-08 14:00:00"
                    )
                    self.assertEqual(appointment.state, "confirmed")
                    appointment.action_cancel()
                    self.assertEqual(appointment.state, "canceled")
                    self.assertFalse(appointment.meeting_id)

    def test_only_free_slots_are_accepted(self):
        self._book(self.receptionist)
        for reason, start in (
            ("doctor is busy", "2030-01-08 09:00:00"),
            ("outside working hours", "2030-01-08 20:00:00"),
        ):
            for values in (
                {},
                {"combination_auto_assign": True},
            ):
                with self.subTest(reason=reason, **values):
                    if values and reason == "doctor is busy":
                        self._book(self.receptionist, self.groomer_combination)
                    # Not assertRaisesRegex: Odoo only rolls back for this one.
                    with self.assertRaises(ValidationError) as refusal:
                        self._book(self.receptionist, start=start, **values)
                    self.assertNotIn("booking", str(refusal.exception).lower())

    def test_two_pets_of_one_owner_have_their_own_appointments(self):
        luna = self.env["animal"].create(self._pet_values(name="Luna"))
        first = self._book(self.receptionist)
        second = self._book(
            self.receptionist, pet_id=luna.id, start="2030-01-08 09:30:00"
        )
        self.assertEqual(first.partner_ids | second.partner_ids, self.owner)
        self.assertEqual(first.pet_id | second.pet_id, self.pet | luna)
        self.assertEqual({first.state, second.state}, {"confirmed"})

    @mute_logger("odoo.sql_db")
    def test_appointment_needs_a_pet(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self._book(self.receptionist, pet_id=False)

    def test_owner_follows_the_pet_when_opened_from_another_contact(self):
        other = self.env["res.partner"].create({"name": "Someone else"})
        action = other.with_user(self.receptionist).action_view_resource_booking()
        form = Form(
            self.env[action["res_model"]]
            .with_user(self.receptionist)
            .with_context(**action["context"])
        )
        form.pet_id = self.pet
        form.type_id = self.check_up
        form.start = "2030-01-08 09:00:00"
        self.assertEqual(form.save().partner_ids, self.owner)

    def test_changing_the_pet_replaces_the_owner(self):
        appointment = self._book(self.receptionist)
        new_owner = self.env["res.partner"].create(
            {"name": "New Owner", "email": "new@example.com"}
        )
        appointment.pet_id = self.env["animal"].create(
            self._pet_values(name="Luna", owner_id=new_owner.id)
        )
        self.assertEqual(appointment.partner_ids, new_owner)
        self.assertIn(new_owner, appointment.meeting_id.partner_ids)
        self.assertNotIn(self.owner, appointment.meeting_id.partner_ids)
        self.assertEqual(appointment.state, "confirmed")

    def test_reassigning_frees_the_previous_doctor(self):
        appointment = self._book(self.receptionist)
        appointment.combination_id = self.groomer_combination
        self.assertNotIn(self.doctor.partner_id, appointment.meeting_id.partner_ids)
        self.assertIn(self.groomer.partner_id, appointment.meeting_id.partner_ids)
        self.assertEqual(self._book(self.receptionist).state, "confirmed")

    def test_moving_in_the_calendar_can_change_who_is_busy(self):
        self._book(self.receptionist, start="2030-01-08 10:00:00")
        appointment = self._book(self.receptionist, combination_auto_assign=True)
        appointment.combination_id = self.doctor_combination
        self.assertIn(self.doctor.partner_id, appointment.meeting_id.partner_ids)
        # The doctor is busy at 10:00, so the groomer takes over.
        appointment.meeting_id.write(
            {"start": "2030-01-08 10:00:00", "stop": "2030-01-08 10:30:00"}
        )
        self.assertEqual(appointment.combination_id, self.groomer_combination)
        self.assertIn(self.groomer.partner_id, appointment.meeting_id.partner_ids)
        self.assertNotIn(self.doctor.partner_id, appointment.meeting_id.partner_ids)

    def test_upcoming_appointments_follow_the_pet_to_a_new_owner(self):
        past = self._book(self.receptionist)
        upcoming = self._book(self.receptionist, start="2030-01-10 09:00:00")
        new_owner = self.env["res.partner"].create({"name": "New Owner"})
        with freeze_time("2030-01-09 08:00:00"):
            self.pet.with_user(self.doctor).owner_id = new_owner
        self.assertEqual(past.partner_ids, self.owner)
        self.assertEqual(upcoming.partner_ids, new_owner)
        self.assertNotIn(self.owner, upcoming.meeting_id.partner_ids)
        self.assertEqual(upcoming.state, "confirmed")

    def test_archiving_an_upcoming_appointment_cancels_it(self):
        past = self._book(self.receptionist)
        upcoming = self._book(self.receptionist, start="2030-01-10 09:00:00")
        with freeze_time("2030-01-09 08:00:00"):
            (past | upcoming).action_archive()
        self.assertEqual(set((past | upcoming).mapped("active")), {False})
        self.assertTrue(past.meeting_id)
        self.assertFalse(upcoming.meeting_id)

    def test_orders_do_not_create_appointments(self):
        # They are booked by staff, for a pet the order knows nothing about.
        service = self.env["product.product"].create(
            {
                "name": "Check-up",
                "type": "service",
                "resource_booking_type_id": self.check_up.id,
            }
        )
        order = (
            self.env["sale.order"]
            .with_user(self.receptionist)
            .create(
                {
                    "partner_id": self.owner.id,
                    "order_line": [(0, 0, {"product_id": service.id})],
                }
            )
        )
        order.action_confirm()
        self.assertEqual(order.state, "sale")
        self.assertFalse(order.resource_booking_ids)

    def test_owner_is_reminded_the_day_before(self):
        self._book(self.receptionist, start="2030-01-10 09:00:00")
        cron = self.env.ref("calendar.ir_cron_scheduler_alarm")
        reminders = {}
        for now in ("2030-01-09 08:00:00", "2030-01-09 09:05:00"):
            with freeze_time(now), self.mock_mail_gateway():
                lastcall = fields.Datetime.now() - timedelta(hours=1)
                self.env["calendar.alarm_manager"].with_user(
                    cron.user_id
                ).with_context(lastcall=lastcall)._send_reminder()
                reminders[now] = [
                    mail for mail in self._mails if "owner@example.com" in str(mail["email_to"])
                ]
        self.assertFalse(reminders["2030-01-09 08:00:00"])
        self.assertEqual(len(reminders["2030-01-09 09:05:00"]), 1)

    def _date_updates_sent_by(self, change):
        """Who is told that the date changed."""
        with self.mock_mail_gateway():
            change()
            self.env.flush_all()
        mails = self._new_mails.filtered(
            lambda mail: "Date updated" in (mail.subject or "")
        )
        return mails.recipient_ids

    def test_edits_that_keep_the_time_do_not_announce_a_new_date(self):
        appointment = self._book(self.receptionist)
        service = self.env["product.product"].create(
            {"name": "Examination", "type": "service"}
        )
        for user, values in (
            (self.doctor, {"service_ids": [(0, 0, {"product_id": service.id})]}),
            (self.receptionist, {"description": "Bring the vaccination papers"}),
            (self.receptionist, {"start": "2030-01-08 09:00:00"}),
        ):
            with self.subTest(values=values):
                self.assertFalse(
                    self._date_updates_sent_by(
                        lambda user=user, values=values: appointment.with_user(
                            user
                        ).write(values)
                    )
                )
        self.assertEqual(str(appointment.meeting_id.start), "2030-01-08 09:00:00")

    def test_rounded_times_do_not_announce_a_new_date(self):
        # Moving 20 minutes in the month view: Odoo rounds them to 0.33 hours.
        appointment = self._book(self.receptionist, duration=1 / 3)
        appointment.meeting_id.write(
            {"start": "2030-01-09 09:00:00", "stop": "2030-01-09 09:20:00"}
        )
        self.env.flush_all()
        self.assertFalse(
            self._date_updates_sent_by(lambda: appointment.write({"description": "x"}))
        )
        self.assertEqual(str(appointment.meeting_id.stop), "2030-01-09 09:20:00")

    def test_owner_is_told_when_the_time_changes(self):
        appointment = self._book(self.receptionist)
        for values in ({"start": "2030-01-08 10:00:00"}, {"duration": 1}):
            with self.subTest(values=values):
                self.assertIn(
                    self.owner,
                    self._date_updates_sent_by(
                        lambda values=values: appointment.write(values)
                    ),
                )
        self.assertEqual(str(appointment.meeting_id.stop), "2030-01-08 11:00:00")

    def test_screens_say_appointment_instead_of_booking(self):
        env = self.env(user=self.manager)
        texts = {}
        for model in (
            "resource.booking",
            "resource.booking.type",
            "resource.booking.combination",
            "resource.booking.sale",
            "sale.order.booking.confirm",
            "res.partner",
            "product.template",
            "sale.order",
            "calendar.event",
            "mail.activity",
            "mail.activity.schedule",
        ):
            texts[f"{model} name"] = env["ir.model"]._get(model).sudo().name
            for name, field in env[model].fields_get().items():
                texts[f"{model}.{name}"] = " ".join(
                    [field["string"], field.get("help") or ""]
                    + [str(label) for _value, label in field.get("selection", ())]
                )
            views = env["ir.ui.view"].sudo().search(
                [
                    ("model", "=", model),
                    ("mode", "=", "primary"),
                    ("type", "!=", "qweb"),
                ]
            )
            for view in views:
                # As the user sees it, with every inherited view applied
                arch = etree.fromstring(
                    env[model].get_view(view.id, view.type)["arch"]
                )
                texts[f"{model} view {view.xml_id}"] = " ".join(
                    value
                    for element in arch.iter(etree.Element)
                    for value in (
                        *(element.get(name) for name in VISIBLE_ATTRIBUTES),
                        element.text,
                        element.tail,
                    )
                    if value
                )
        for action in self.env["ir.actions.act_window"].search([]):
            if (action.xml_id or "").startswith(("resource_booking.", "sale_resource")):
                texts[action.xml_id] = f"{action.name} {action.help}"
        for menu in env["ir.ui.menu"].load_menus(debug=False).values():
            texts[f"menu {menu['id']}"] = menu["name"]
        for activity_type in env["mail.activity.type"].search([]):
            texts[f"activity type {activity_type.id}"] = activity_type.name
        for group in self.env["res.groups"].search([]):
            texts[f"group {group.id}"] = group.full_name
        appointment = self._book(self.receptionist)
        for name, opened in {
            "schedule": appointment.action_schedule(),
            "type": self.check_up.action_open_bookings(),
            "combination": self.doctor_combination.action_open_bookings(),
            "combination types": (
                self.doctor_combination.action_open_resource_booking_types()
            ),
            "owner": self.owner.action_view_resource_booking(),
            "order": env["sale.order"].action_open_resource_bookings(),
        }.items():
            texts[f"action {name}"] = opened["name"]
        wrong = {
            place: " ".join(text.split())
            for place, text in texts.items()
            if "booking" in text.lower()
        }
        self.assertFalse(wrong, "\n".join(f"{k}: {v}" for k, v in wrong.items()))
