from datetime import datetime, time, timedelta
from itertools import chain

from pytz import UTC, timezone

from odoo import _, api, fields, models
from odoo.exceptions import UserError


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

    def _get_online_company(self):
        """Whose settings count. Types without a company are for all of them."""
        self.ensure_one()
        return self.company_id or self.env.company

    def _get_online_refusal(self):
        """Why the logged-in owner cannot make one more appointment, if so.

        Everyone with an account at the same owner, such as a kennel, counts together.
        """
        company = self._get_online_company()
        owner = self.env.user.commercial_partner_id
        # Sudo: owners cannot read which appointments were made online. Canceled
        # ones are archived, so they are not found.
        count = (
            self.env["resource.booking"]
            .sudo()
            .search_count(
                [
                    ("is_online", "=", True),
                    ("start", ">", fields.Datetime.now()),
                    ("pet_id.owner_id.commercial_partner_id", "=", owner.id),
                    ("type_id.company_id", "in", [company.id, False]),
                ]
            )
        )
        if count < company.online_appointment_limit:
            return None
        return _(
            "You have reached the limit of coming online appointments, which is %s. "
            "Please call us to make another one.",
            company.online_appointment_limit,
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

    def _choose_online_combination(self, free, preferred=None):
        """Who of those that are free at a time gets the appointment.

        If possible the preferred one, or else the same person in another room.
        Refuses the time when there is nobody.
        """
        if not free:
            raise UserError(
                _("This time is not free any more. Please choose another one.")
            )
        if preferred:
            if preferred in free:
                return preferred
            free = free._filter_same_staff(preferred) or free
        # In the order that the manager chose for this type.
        in_order = self.with_context(using_portal=True)._get_combinations_priorized()
        return next(one for one in in_order if one in free)

    def _get_online_times(self, person=None, appointment=None):
        """When owners can come, in UTC, with who is free then.

        With a person, only theirs, in any of their rooms. With an appointment, when
        that one can be moved to: it can be longer than usual, and is not in its own
        way.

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
            combinations = combinations._filter_same_staff(person)
        # The last day counts as a whole, whatever time it is now.
        days_ahead = self._get_online_company().online_days_ahead
        end = timezone(self.resource_calendar_id.tz).localize(
            datetime.combine(now.date() + timedelta(days=days_ahead + 1), time.min)
        )
        times = {}
        for one in combinations:
            draft = appointments.new(
                {
                    "type_id": self.id,
                    "duration": (appointment or self).duration,
                    "combination_auto_assign": False,
                    "combination_id": one.id,
                },
                origin=appointment,
            )
            # Without those that are closer than the type allows.
            days = draft._get_available_slots(now, end)
            for start in chain(*days.values()):
                start = start.astimezone(UTC).replace(tzinfo=None)
                times[start] = times.get(start, one.browse()) | one
        return dict(sorted(times.items()))
