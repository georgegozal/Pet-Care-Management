from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.service.model import retrying
from odoo.tests import BaseCase, get_db_name, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestOnlineAppointmentRace(BaseCase):
    """Two owners choose the same last free time at the same moment.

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
            doctor = self._new_user(
                env, "race_doctor", "pet_care_management.group_doctor"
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
            type_ = self._keep(
                env["resource.booking.type"].create(
                    {
                        "name": "Check-up",
                        "resource_calendar_id": calendar.id,
                        "bookable_online": True,
                        "combination_rel_ids": [
                            (0, 0, {"combination_id": combination.id})
                        ],
                    }
                )
            )
            self.type_id = type_.id
            self.start = next(iter(type_._get_online_times()))
            self.owners = [
                self._new_owner(env, login) for login in ("race_1", "race_2")
            ]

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
        return env["resource.booking"].search([("type_id", "=", self.type_id)])

    def _make(self, cr, owner):
        user_id, pet_id = owner
        env = api.Environment(cr, user_id, {})
        return env["resource.booking"]._make_online_appointment(
            pet_id, self.type_id, None, self.start, ""
        )

    def test_only_one_of_them_gets_it(self):
        first, second = self.owners
        tries = []
        with self.registry.cursor() as cr:

            def make_second():
                # From here on, this one only sees what was there already.
                cr.execute("SELECT 1")
                tries.append(second)
                if len(tries) == 1:
                    with self.registry.cursor() as other_cr:
                        self._make(other_cr, first)
                self._make(cr, second)

            # The same that Odoo does with every request.
            with self.assertRaisesRegex(UserError, "This time is not free any more"):
                retrying(make_second, api.Environment(cr, second[0], {}))
            cr.rollback()
        self.assertEqual(len(tries), 2)
        with self.registry.cursor() as cr:
            made = self._appointments(api.Environment(cr, SUPERUSER_ID, {}))
            self.assertEqual(made.pet_id.id, first[1])
