from datetime import timedelta
from itertools import chain

from pytz import UTC

from odoo import api, fields, models

# How far ahead owners can make an appointment.
DAYS_AHEAD = 60


class ResourceBookingType(models.Model):
    _inherit = "resource.booking.type"

    bookable_online = fields.Boolean(
        help="Pet owners can make appointments of this type themselves, online.",
    )

    @api.model
    def _get_bookable_online_sudo(self):
        """What owners can choose from. In sudo: they cannot read types."""
        companies = [*self.env.companies.ids, False]
        return (
            self.sudo()
            .search([("bookable_online", "=", True), ("company_id", "in", companies)])
            .filtered(lambda one: one._get_online_combinations())
            .sorted("name")
        )

    def _get_online_combinations(self):
        """Who can have an online appointment of this type, and in which room."""
        self.ensure_one()
        return self.combination_rel_ids.combination_id.filtered(
            lambda one: one._is_possible_online()
        )

    def _get_online_people(self):
        """Who owners can choose: each person once, in whichever rooms they work."""
        combinations = self._get_online_combinations()
        return combinations.browse(
            one[:1].id for one in combinations.grouped(
                lambda one: one.resource_ids.user_id
            ).values()
        )

    def _get_online_times(self, person=None):
        """When owners can come, in UTC, with who is free then.

        With a person, only theirs, in any of their rooms.

        Asked for each person apart: for all of them together, the OCA module also
        gives times when one is free in the first half and another in the second.
        """
        self.ensure_one()
        appointments = self.env["resource.booking"].with_context(
            tz=self.resource_calendar_id.tz
        )
        now = fields.Datetime.context_timestamp(appointments, fields.Datetime.now())
        combinations = self._get_online_combinations()
        if person:
            staff = person.resource_ids.user_id
            combinations = combinations.filtered(
                lambda one: one.resource_ids.user_id == staff
            )
        times = {}
        for one in combinations:
            appointment = appointments.new(
                {
                    "type_id": self.id,
                    "duration": self.duration,
                    "combination_auto_assign": False,
                    "combination_id": one.id,
                }
            )
            # Without those that are closer than the type allows.
            days = appointment._get_available_slots(
                now, now + timedelta(days=DAYS_AHEAD)
            )
            for start in chain(*days.values()):
                start = start.astimezone(UTC).replace(tzinfo=None)
                times[start] = times.get(start, one.browse()) | one
        return dict(sorted(times.items()))
