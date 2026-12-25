from odoo import api, fields, models


class Animal(models.Model):
    _inherit = "animal"

    # Owners read these about their own pets. Handling notes and medical notes
    # stay with staff: never add owners there.
    microchip_number = fields.Char(
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist,"
        "base.group_portal",
    )
    allergies = fields.Text(
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_groomer,"
        "pet_care_management.group_receptionist,"
        "base.group_portal",
    )
    vaccination_ids = fields.One2many(
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist,"
        "base.group_portal",
    )

    # Staff write to each other here, also about the pet's previous owners. Joined
    # automatically, a search on these fields would not check access to what is
    # in them, so that owners could find out by guessing.
    message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    website_message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    activity_ids = fields.One2many(auto_join=False)

    @api.model
    def _get_mail_message_access(self, res_ids, operation, model_name=None):
        # Reading a pet is not enough to read its messages.
        if not self.env.user._is_internal():
            return "write"
        return super()._get_mail_message_access(res_ids, operation, model_name)

    @api.model
    def _get_thread_with_access(self, thread_id, mode="read", **kwargs):
        # The chatter of the portal reads messages in sudo after this check.
        if not self.env.user._is_internal():
            return self.browse()
        return super()._get_thread_with_access(thread_id, mode, **kwargs)

    def message_subscribe(self, partner_ids=None, subtype_ids=None):
        # Odoo lets everyone who can read a record follow it. Followers get the
        # messages by email, also when the pet has another owner.
        if not self.env.su and not self.env.user._is_internal():
            return False
        return super().message_subscribe(partner_ids, subtype_ids)

    def write(self, vals):
        previous = {pet: pet.sudo().owner_id for pet in self}
        res = super().write(vals)
        if "owner_id" in vals:
            # Sudo and archived ones: also those of colleagues, and canceled ones.
            appointments = (
                self.env["resource.booking"].sudo().with_context(active_test=False)
            )
            for pet, owner in previous.items():
                appointments.search([("pet_id", "=", pet.id)])._close_messages_with(
                    owner
                )
        return res
