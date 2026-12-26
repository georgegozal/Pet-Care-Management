from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.service.model import retrying
from odoo.tests import BaseCase, get_db_name, new_test_user, tagged

# Also in a database that was made with another language.
ENGLISH = {"lang": "en_US"}


@tagged("post_install", "-at_install")
class TestOnlineAppointmentRace(BaseCase):
    """Two owners make or move an online appointment at the same moment.

    Other tests run in one transaction, in which everyone sees everything at once.
    This one needs several, so it commits, and deletes what it made afterwards.
    """

    def setUp(self):
        super().setUp()
        self.registry = Registry(get_db_name())
        # In the order in which they can be deleted.
        self.made = []
        self.addCleanup(self._delete_all)
        with self.registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            hours = [
                (0, 0, {"name": day, "dayofweek": day, "hour_from": 8, "hour_to": 17})
                for day in "0123456"
            ]
            calendar = self._keep(
                env["resource.calendar"].create(
                    {
                        "name": "Always open",
                        "tz": "UTC",
                        "attendance_ids": [(5, 0, 0), *hours],
                    }
                )
            )
            types = [self._new_type(env, calendar, name) for name in ("one", "two")]
            self.type_ids = [type_.id for type_ in types]
            self.start = next(iter(types[0]._get_online_times()))
            self.owners = [
                self._new_owner(env, login) for login in ("race_1", "race_2")
            ]

    def _new_type(self, env, calendar, name):
        """An appointment type with a doctor of its own."""
        doctor = self._new_user(
            env, f"race_doctor_{name}", "pet_care_management.group_doctor"
        )
        resource = self._keep(
            env["resource.resource"].create(
                {
                    "name": "Doctor",
                    "user_id": doctor.id,
                    "calendar_id": calendar.id,
                    "tz": "UTC",
                }
            )
        )
        combination = self._keep(
            env["resource.booking.combination"].create(
                {"resource_ids": [(6, 0, resource.ids)]}
            )
        )
        return self._keep(
            env["resource.booking.type"].create(
                {
                    "name": f"Check-up {name}",
                    "resource_calendar_id": calendar.id,
                    "bookable_online": True,
                    "combination_rel_ids": [
                        (0, 0, {"combination_id": combination.id})
                    ],
                }
            )
        )

    def _set_limit(self, limit):
        """Returns what it was before."""
        with self.registry.cursor() as cr:
            company = api.Environment(cr, SUPERUSER_ID, {}).company
            previous = company.online_appointment_limit
            company.online_appointment_limit = limit
        return previous

    def _keep(self, records):
        self.made.insert(0, (records._name, records.ids))
        return records

    def _new_user(self, env, login, group):
        user = new_test_user(env, login=login, groups=group)
        self._keep(user.partner_id)
        return self._keep(user)

    def _new_owner(self, env, login):
        user = self._new_user(env, login, "base.group_portal")
        pet = env["animal"].create(
            {
                "name": login,
                "owner_id": user.partner_id.id,
                "species_id": env.ref("animal.dog").id,
                "breed_id": env.ref("animal.beagle").id,
            }
        )
        return user.id, self._keep(pet).id

    def _delete_all(self):
        with self.registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {"active_test": False})
            self._appointments(env).unlink()
            for model, ids in self.made:
                env[model].browse(ids).unlink()

    def _appointments(self, env):
        return env["resource.booking"].search([("type_id", "in", self.type_ids)])

    def _make(self, cr, owner, type_id):
        user_id, pet_id = owner
        env = api.Environment(cr, user_id, ENGLISH)
        return env["resource.booking"]._make_online_appointment(
            pet_id, type_id, None, self.start, ""
        )

    def _move(self, cr, owner, appointment_id):
        env = api.Environment(cr, owner[0], ENGLISH)
        env["resource.booking"].browse(appointment_id)._move_online(self.start)

    def _assert_second_is_refused(self, first, second, message, change=None):
        """The second one makes an appointment too, or does this change instead."""
        change = change or self._make
        tries = []
        with self.registry.cursor() as cr:

            def do_second():
                # From here on, this one only sees what was there already.
                cr.execute("SELECT 1")
                tries.append(second)
                if len(tries) == 1:
                    with self.registry.cursor() as other_cr:
                        self._make(other_cr, *first)
                change(cr, *second)

            # The same that Odoo does with every request.
            with self.assertRaisesRegex(UserError, message):
                retrying(do_second, api.Environment(cr, second[0][0], {}))
            cr.rollback()
        self.assertEqual(len(tries), 2)
        with self.registry.cursor() as cr:
            made = self._appointments(api.Environment(cr, SUPERUSER_ID, {}))
            made = made.filtered(lambda one: one.start == self.start)
            self.assertEqual((made.pet_id.id, made.type_id.id), (first[0][1], first[1]))

    def test_only_one_of_two_owners_gets_the_last_free_time(self):
        one, _two = self.type_ids
        first, second = self.owners
        self._assert_second_is_refused(
            (first, one), (second, one), "This time is not free any more"
        )

    def test_moving_to_the_last_free_time_that_someone_else_takes(self):
        one, _two = self.type_ids
        first, second = self.owners
        with self.registry.cursor() as cr:
            env = api.Environment(cr, second[0], {})
            later = list(
                env["resource.booking.type"].sudo().browse(one)._get_online_times()
            )[-1]
            moving = env["resource.booking"]._make_online_appointment(
                second[1], one, None, later, ""
            )
        self._assert_second_is_refused(
            (first, one),
            (second, moving.id),
            "This time is not free any more",
            change=self._move,
        )
        with self.registry.cursor() as cr:
            appointment = moving.with_env(api.Environment(cr, SUPERUSER_ID, {}))
            self.assertEqual(appointment.start, later)

    def test_owner_cannot_pass_the_limit(self):
        self.addCleanup(self._set_limit, self._set_limit(1))
        # With another doctor, so that only the limit is in the way.
        owner = self.owners[0]
        one, two = self.type_ids
        self._assert_second_is_refused(
            (owner, one), (owner, two), "You have reached the limit"
        )
