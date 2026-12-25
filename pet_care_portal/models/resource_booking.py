from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class ResourceBooking(models.Model):
    _name = "resource.booking"
    _inherit = ["resource.booking", "pet.care.no.owner.forms"]

    # Owners read their own appointments. These fields stay with staff: they hold
    # notes, or the name of a previous owner of the pet, or lead to other records.
    # Check every new field here.
    name = fields.Char(groups="base.group_user")
    description = fields.Html(groups="base.group_user")
    partner_id = fields.Many2one(groups="base.group_user")
    partner_ids = fields.Many2many(groups="base.group_user")
    user_id = fields.Many2one(groups="base.group_user")
    meeting_id = fields.Many2one(groups="base.group_user")
    categ_ids = fields.Many2many(groups="base.group_user")
    booking_activity_ids = fields.One2many(groups="base.group_user")
    sale_order_line_id = fields.Many2one(groups="base.group_user")
    sale_order_id = fields.Many2one(groups="base.group_user")
    sale_order_state = fields.Selection(groups="base.group_user")

    # Same as for pets: joined automatically, a search on these fields would not
    # check access to what is in them.
    message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    website_message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    activity_ids = fields.One2many(auto_join=False)

    # Owners write on the page of the appointment, without any other access to it.
    _mail_post_access = "read"

    def _get_name_for_owners(self):
        """Without the previous owner of the pet, or a name that staff chose."""
        self.ensure_one()
        return f"{self.pet_id.name} - {self.type_id.name}"

    @api.depends_context("uid")
    def _compute_display_name(self):
        # Also in sudo: Odoo reads the name that way to show it with a message.
        if self.env.user._is_internal():
            return super()._compute_display_name()
        for appointment in self:
            appointment.display_name = appointment.sudo()._get_name_for_owners()

    def write(self, vals):
        previous = {one: one.sudo().pet_id.owner_id for one in self}
        res = super().write(vals)
        if "pet_id" in vals:
            for appointment, owner in previous.items():
                appointment._close_messages_with(owner)
        return res

    def _get_staff_names(self):
        """Who the appointment is with, also when they left since then."""
        self.ensure_one()
        resources = self.combination_id.with_context(active_test=False).resource_ids
        return ", ".join(
            resources.filtered(lambda one: one.resource_type == "user").mapped("name")
        )

    @api.model
    def _get_thread_with_access(self, thread_id, mode="read", **kwargs):
        # Without the token or signature of a link: whoever got the link forwarded
        # could read and write messages with it.
        return super()._get_thread_with_access(thread_id, mode)

    def _check_can_send(self):
        # The page of the appointment posts in sudo. Called directly, owners could
        # write to anyone, and in any name.
        if not self.env.su and not self.env.user._is_internal():
            raise AccessError(_("Write your message on the page of the appointment."))

    def message_post(self, **kwargs):
        self._check_can_send()
        # Stored with the message, which owners read.
        kwargs.setdefault("record_name", self.sudo()._get_name_for_owners())
        return super().message_post(**kwargs)

    def _message_compute_subject(self):
        return self.sudo()._get_name_for_owners()

    def message_notify(self, **kwargs):
        self._check_can_send()
        return super().message_notify(**kwargs)

    def message_subscribe(self, partner_ids=None, subtype_ids=None):
        # See the same method of pets.
        if not self.env.su and not self.env.user._is_internal():
            return False
        return super().message_subscribe(partner_ids, subtype_ids)

    def _message_get_suggested_recipients(self):
        # The OCA module suggests who had the pet at the time of the visit. Only
        # the owner it has now can open the appointment and answer.
        previous = self.partner_ids - self.pet_id.owner_id
        recipients = [
            one
            for one in super()._message_get_suggested_recipients()
            if one.get("partner_id") not in previous.ids
        ]
        return self._message_add_suggested_recipient(
            recipients,
            partner=self.pet_id.owner_id,
            reason=self._fields["partner_ids"].string,
        )

    def _close_messages_with(self, owner):
        """Keep what the previous owner and staff wrote from the current owner.

        Staff still read it. The previous owner no longer gets messages by email.
        Nothing changes when the pet stays with the same person or company.
        """
        company = owner.sudo().commercial_partner_id
        # Sudo: staff cannot change messages of others.
        for appointment in self.sudo():
            if appointment.pet_id.owner_id.commercial_partner_id == company:
                continue
            appointment.message_ids.filtered(
                lambda one: not one.is_internal
            ).is_internal = True
            appointment.message_unsubscribe(
                appointment.message_partner_ids.filtered(
                    lambda one: one.partner_share
                    and one.commercial_partner_id == company
                ).ids
            )
