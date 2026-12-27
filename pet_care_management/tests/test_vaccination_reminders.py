import psycopg2
from freezegun import freeze_time

from odoo.fields import Date
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from .common import PetCareCase


@tagged("post_install", "-at_install")
class TestVaccinationReminders(PetCareCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner.email = "owner@example.com"
        cls.pet = cls.env["animal"].create(cls._pet_values())

    @classmethod
    def _vaccinate(cls, date="2025-06-20", **values):
        return cls.env["pet.vaccination"].create(
            cls._vaccination_values(cls.pet, date=date, **values)
        )

    def _run_job(self, today):
        """Run the scheduled action on a day and return the emails it queued."""
        mails = self.env["mail.mail"].search([])
        with freeze_time(f"{today} 08:00:00"):
            self.env.ref(
                "pet_care_management.ir_cron_vaccination_reminders"
            ).method_direct_trigger()
        return self.env["mail.mail"].search([]) - mails

    def test_owner_is_told_the_pet_the_vaccination_and_the_due_date(self):
        self._vaccinate()
        mail = self._run_job("2026-06-10")
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.recipient_ids, self.owner)
        self.assertEqual(mail.state, "outgoing")
        for text in ("Rex", "Rabies", "06/20/2026"):
            self.assertIn(text, mail.body_html)

    def test_only_one_email_however_often_the_job_runs(self):
        vaccination = self._vaccinate()
        self.assertEqual(len(self._run_job("2026-06-10")), 1)
        self.assertEqual(
            vaccination.with_user(self.receptionist).reminder_sent_date,
            Date.to_date("2026-06-10"),
        )
        for today in ("2026-06-10", "2026-06-11", "2026-06-20"):
            with self.subTest(today=today):
                self.assertFalse(self._run_job(today))
        # Correcting the date does not make it another vaccination.
        vaccination.with_user(self.doctor).next_due_date = "2026-06-25"
        self.assertFalse(self._run_job("2026-06-21"))

    def test_email_is_sent_from_14_days_before_until_the_due_date(self):
        for due, early, first in (
            ("2026-06-20", "2026-06-05", "2026-06-06"),
            # Month ends, in a common and a leap year
            ("2026-03-05", "2026-02-18", "2026-02-19"),
            ("2028-03-05", "2028-02-19", "2028-02-20"),
            ("2026-05-01", "2026-04-16", "2026-04-17"),
            # Year end
            ("2027-01-05", "2026-12-21", "2026-12-22"),
        ):
            with self.subTest(due=due):
                pet = self.env["animal"].create(self._pet_values())
                self._vaccinate(pet_id=pet.id, next_due_date=due)
                self.assertFalse(self._run_job(early))
                self.assertEqual(len(self._run_job(first)), 1)

    def test_missed_days_are_caught_up_until_the_due_date(self):
        self._vaccinate(next_due_date="2026-12-31")
        self.assertFalse(self._run_job("2027-01-01"))
        self.assertEqual(len(self._run_job("2026-12-31")), 1)

    def test_vaccination_without_a_due_date_gets_no_email(self):
        self._vaccinate(next_due_date=False)
        self.assertFalse(self._run_job("2026-06-10"))

    def test_administrator_changes_how_many_days_before(self):
        self._vaccinate(next_due_date="2026-03-01")
        settings = Form(
            self.env["res.config.settings"].with_user(self.env.ref("base.user_admin"))
        )
        self.assertEqual(settings.vaccination_reminder_days, 14)
        settings.vaccination_reminder_days = 30
        settings.save().execute()
        self.assertFalse(self._run_job("2026-01-29"))
        self.assertEqual(len(self._run_job("2026-01-30")), 1)

    @mute_logger("odoo.sql_db")
    def test_days_before_cannot_be_negative(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.env.company.vaccination_reminder_days = -1
            self.env.flush_all()

    def test_archived_pets_get_no_email(self):
        self._vaccinate()
        self.pet.action_archive()
        self.assertFalse(self._run_job("2026-06-10"))
        self.pet.action_unarchive()
        self.assertEqual(len(self._run_job("2026-06-10")), 1)

    def test_vaccinations_of_an_archived_type_still_get_an_email(self):
        self._vaccinate()
        self.rabies.action_archive()
        self.assertEqual(len(self._run_job("2026-06-10")), 1)

    def test_owners_without_an_email_address_get_no_email(self):
        self._vaccinate()
        for email in (False, "", "unknown"):
            with self.subTest(email=email):
                self.owner.email = email
                self.assertFalse(self._run_job("2026-06-10"))
        # They get it once the address is known.
        self.owner.email = "owner@example.com"
        self.assertEqual(len(self._run_job("2026-06-11")), 1)

    def test_no_email_when_a_newer_vaccination_of_the_type_is_recorded(self):
        self._vaccinate()
        newer = self._vaccinate(date="2026-06-01")
        self.assertFalse(self._run_job("2026-06-10"))
        newer.next_due_date = False
        self.assertFalse(self._run_job("2026-06-10"))

    def test_same_vaccination_recorded_twice_gets_one_email(self):
        self._vaccinate()
        self._vaccinate()
        self.assertEqual(len(self._run_job("2026-06-10")), 1)

    def test_other_vaccinations_do_not_replace_the_reminder(self):
        self._vaccinate()
        other_type = self.env["pet.vaccination.type"].create({"name": "Leptospirosis"})
        other_pet = self.env["animal"].create(self._pet_values(name="Luna"))
        self._vaccinate(date="2024-06-20", next_due_date="2025-06-20")
        self._vaccinate(date="2026-06-01", type_id=other_type.id)
        self._vaccinate(date="2026-06-01", pet_id=other_pet.id)
        mail = self._run_job("2026-06-10")
        self.assertEqual(len(mail), 1)
        self.assertIn("Rabies", mail.body_html)
        self.assertIn("Rex", mail.body_html)
