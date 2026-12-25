from odoo import models


class ResourceBookingCombination(models.Model):
    _inherit = "resource.booking.combination"

    def _get_staff_names(self):
        """The doctor or groomer, also when they left. Rooms are not mentioned."""
        resources = self.with_context(active_test=False).resource_ids
        return ", ".join(
            resources.filtered(lambda one: one.resource_type == "user").mapped("name")
        )

    def _get_online_user(self):
        """The doctor or groomer to come to, if there is one."""
        self.ensure_one()
        return self.resource_ids.user_id.filtered("active")[:1]

    def _filter_same_staff(self, person):
        """Those with the same doctor or groomer, in whichever rooms."""
        staff = person.resource_ids.user_id
        return self.filtered(lambda one: one.resource_ids.user_id == staff)

    def _is_possible_online(self):
        """Whether someone is there to come to, and nothing that it needs is gone."""
        self.ensure_one()
        resources = self.with_context(active_test=False).resource_ids
        return bool(
            self.active and all(resources.mapped("active")) and self._get_online_user()
        )
