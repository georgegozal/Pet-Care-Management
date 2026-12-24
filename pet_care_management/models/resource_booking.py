from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResourceBooking(models.Model):
    _inherit = "resource.booking"
    _description = "Appointment"

    pet_id = fields.Many2one("animal", required=True, index=True, ondelete="restrict")
    # The OCA module's attendees: here always the owner of the pet.
    partner_ids = fields.Many2many(
        string="Owner",
        compute="_compute_partner_ids",
        store=True,
        readonly=False,
        help="Who is responsible for the pet and is reminded of the appointment.",
    )

    # The rest only replaces the OCA module's words with ours.
    name = fields.Char(help="Leave empty to name it after the pet, owner and type.")
    type_id = fields.Many2one(string="Appointment Type")
    combination_id = fields.Many2one(string="Doctor or Groomer")
    combination_auto_assign = fields.Boolean(
        help="When checked, someone who is free at the chosen time is assigned.",
    )
    meeting_id = fields.Many2one(
        string="Calendar Event", help="Where this appointment is in the calendar."
    )
    user_id = fields.Many2one(
        help="Who made this appointment. Emails to the owner are sent in their name."
    )
    state = fields.Selection(
        help="Pending: no time chosen yet.\n"
        "Scheduled: the owner has not confirmed the time, or declined it.\n"
        "Confirmed: the time is agreed with the owner.\n"
        "Canceled: removed from the calendar and archived."
    )
    booking_activity_ids = fields.One2many(string="Appointment Activities")
    sale_order_id = fields.Many2one(help="Sales order of this appointment.")
    sale_order_state = fields.Selection(
        help="An appointment on a quotation is only confirmed with the quotation."
    )

    @api.depends("pet_id")
    def _compute_partner_ids(self):
        for appointment in self:
            appointment.partner_ids = appointment.pet_id.owner_id

    @api.depends("pet_id.name")
    def _compute_display_name(self):
        res = super()._compute_display_name()
        if not self.env.context.get("using_portal"):
            for appointment in self.filtered(lambda one: one.id and not one.name):
                appointment.display_name = appointment._add_pet_name(
                    appointment.display_name
                )
        return res

    def _add_pet_name(self, name):
        return f"{self.pet_id.name} - {name}" if self.pet_id else name

    def _prepare_meeting_vals(self):
        vals = super()._prepare_meeting_vals()
        if not self.name:
            vals["name"] = self._add_pet_name(vals["name"])
        # Our access rules decide who sees it. If the organizer keeps their own
        # calendar private, colleagues could not reschedule it.
        vals["privacy"] = "public"
        return vals

    @api.depends_context("uid", "using_portal")
    def _compute_is_modifiable(self):
        # The change deadline is for owners. Staff can always reschedule or
        # cancel, like the OCA module's managers.
        res = super()._compute_is_modifiable()
        if not self.env.context.get("using_portal") and self.env.user.has_group(
            "resource_booking.group_user"
        ):
            self.is_modifiable = True
        return res

    @api.constrains("combination_id", "meeting_id", "type_id")
    def _check_scheduling(self):
        # Same check, explained in our own words.
        failed = self.browse()
        for appointment in self:
            try:
                super(ResourceBooking, appointment)._check_scheduling()
            except ValidationError:
                failed |= appointment
        if failed:
            raise ValidationError(
                _(
                    "These appointments cannot be scheduled, because the time is "
                    "outside working hours or nobody is free:\n\n- %s",
                    "\n- ".join(failed.mapped("display_name")),
                )
            )

    def _get_attendees(self):
        return self.partner_ids | self.combination_id.resource_ids.user_id.partner_id

    def _replace_attendees(self, previous):
        """Update the calendar event after its owner, doctor or groomer changed.

        The OCA module only adds attendees. Without this, the previous doctor
        stays busy and the previous owner still gets the reminder.
        """
        self.ensure_one()
        partners = self.meeting_id.partner_ids
        attendees = (partners - previous) | self._get_attendees()
        if self.meeting_id and attendees != partners:
            self.meeting_id.partner_ids = attendees

    def write(self, vals):
        previous = {one: (one.partner_ids, one._get_attendees()) for one in self}
        res = super().write(vals)
        for appointment, (owner, attendees) in previous.items():
            appointment._replace_attendees(attendees)
            if appointment.partner_ids != owner:
                appointment.action_confirm()
        return res

    def action_archive(self):
        # An archived appointment would keep its place in the calendar and its
        # reminder. Past ones keep them, as history.
        now = fields.Datetime.now()
        upcoming = self.filtered(lambda one: one.start and one.start > now)
        upcoming.action_cancel()
        return super(ResourceBooking, self - upcoming).action_archive()

    def action_schedule(self):
        return {**super().action_schedule(), "name": _("Schedule Appointment")}
