from datetime import timedelta

from psycopg2.extensions import AsIs

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError


def _refuse_at_the_same_moment(records):
    """Let only one transaction at a time go on with these records.

    Two at the same moment do not see what the other one does. This makes both
    change the same records, which the database refuses to the second one. Odoo
    then tries that one again, and it sees the first.
    """
    records.env.cr.execute(
        "UPDATE %s SET write_date = write_date WHERE id IN %s",
        [AsIs(records._table), tuple(records.ids)],
        log_exceptions=False,
    )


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

    # The note is from whoever had the pet at the time.
    is_online = fields.Boolean(
        string="Online Appointment",
        readonly=True,
        copy=False,
        groups="base.group_user",
        help="The owner made this appointment themselves, online.",
    )
    owner_note = fields.Text(
        string="Note from the Owner",
        readonly=True,
        copy=False,
        groups="base.group_user",
        help="What the owner wrote when they made this appointment online.",
    )

    # Same as for pets: joined automatically, a search on these fields would not
    # check access to what is in them.
    message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    website_message_ids = fields.One2many(groups="base.group_user", auto_join=False)
    activity_ids = fields.One2many(auto_join=False)

    # Owners write on the page of the appointment, without any other access to it.
    _mail_post_access = "read"

    @api.model
    def _make_online_appointment(self, pet_id, type_id, combination_id, start, note):
        """Make an appointment as the logged-in owner, or explain why not.

        Nothing here is trusted: all of it comes from the browser. Without a
        ``combination_id`` it is with anyone who is free.
        """
        pets = self.env["animal"]
        if self.env.user._is_portal():
            pets = pets.search([])
        pet = pets.filtered(lambda one: one.id == pet_id)
        types = self.env["resource.booking.type"]._get_bookable_online_sudo()
        type_ = types.filtered(lambda one: one.id == type_id)
        person = self.env["resource.booking.combination"]
        if type_ and combination_id is not None:
            person = type_._get_online_combinations().filtered(
                lambda one: one.id == combination_id
            )
        if not pet or not type_ or (combination_id is not None and not person):
            raise UserError(_("This choice is not possible. Please choose again."))
        _refuse_at_the_same_moment(self.env.user.commercial_partner_id)
        if refusal := type_._get_online_refusal():
            raise UserError(refusal)
        combination = type_._choose_online_combination(
            type_._get_online_times(person).get(start)
        )
        # Sudo: owners only have read access. They do not follow it either, like
        # those that staff make.
        appointment = (
            self.sudo()
            .with_context(
                mail_create_nosubscribe=True, tz=type_.resource_calendar_id.tz
            )
            ._without_emails_of_odoo()
            .create(
                {
                    "pet_id": pet.id,
                    "type_id": type_.id,
                    "categ_ids": [Command.set(type_.categ_ids.ids)],
                    "start": start,
                    "combination_id": combination.id,
                    "combination_auto_assign": combination_id is None,
                    "user_id": combination._get_online_user().id,
                    "is_online": True,
                    "owner_note": note,
                }
            )
        )
        appointment._email_about_online_change("made")
        return appointment.with_env(self.env)

    def _without_emails_of_odoo(self):
        """For an online change, about which we send our own emails."""
        # Also those who do not take appointments any more.
        previous = self.with_context(active_test=False)._get_attendees()
        return self.with_context(
            is_online_change=True,
            previous_attendee_ids=previous.ids,
            mail_auto_subscribe_no_notify=True,
        )

    def _get_staff_to_email(self):
        """The doctor or groomer it is with, unless they left."""
        resources = self.combination_id.with_context(active_test=False).resource_ids
        return resources.user_id.filtered("active").partner_id

    def _email_about_online_change(self, change, previous_staff=None, **context):
        """Tell the owner and the doctor or groomer, each in their own language.

        ``previous_staff`` is who had it before: they are told too, also when they
        no longer have it. The rest is for the templates.
        """
        self.ensure_one()
        owner = self.pet_id.owner_id
        staff = self._get_staff_to_email()
        if previous_staff:
            staff |= previous_staff
        mails = self.env["mail.mail"]
        for name, partners in (("owner", owner), ("staff", staff - owner)):
            template = self.env.ref(
                f"pet_care_portal.mail_template_online_{change}_{name}",
                raise_if_not_found=False,
            )
            if not template:
                continue
            # With the logo and address of the company that the email is from.
            template = template.with_company(self.type_id._get_online_company())
            for partner in partners.filtered("email_normalized"):
                mails |= mails.browse(
                    template.with_context(lang=partner.lang, **context).send_mail(
                        self.id,
                        email_values={"recipient_ids": [Command.link(partner.id)]},
                    )
                )
        # Not for a change that fails after all.
        mails.send_after_commit()

    def _get_online_deadline(self):
        """Until when its owner can move or cancel it, in UTC."""
        self.ensure_one()
        return self.start - timedelta(hours=self.type_id.modifications_deadline)

    def _is_still_to_come(self):
        self.ensure_one()
        return bool(
            self.active and self.start and not self.has_started and not self.outcome
        )

    def _get_online_change_refusal(self):
        """Why its owner cannot move or cancel it any more, if so."""
        self.ensure_one()
        if not self._is_still_to_come():
            return _("This appointment cannot be moved or canceled any more.")
        if fields.Datetime.now() > self._get_online_deadline():
            return _(
                "It is too late to move or cancel this appointment online. "
                "Please call us."
            )
        return None

    def _check_online_change(self):
        """Refuse a change by whoever is logged in, unless it is theirs to make.

        Returns the appointment in sudo: owners only have read access.
        """
        if not self.env.user._is_portal() or not self.sudo(False).has_access("read"):
            raise AccessError(_("Only the owner of the pet can do this online."))
        appointment = self.sudo()
        if refusal := appointment._get_online_change_refusal():
            raise UserError(refusal)
        return appointment.with_context(
            tz=appointment.type_id.resource_calendar_id.tz
        )

    def _get_online_move_times(self):
        """When its owner can move it to, in UTC, with who is free then.

        It stays with the doctor or groomer that was chosen for it, if there is one.
        """
        self.ensure_one()
        person = None if self.combination_auto_assign else self.combination_id
        times = self.type_id._get_online_times(person, appointment=self)
        times.pop(self.start, None)
        return times

    def _move_online(self, start):
        """Move it as the logged-in owner, or explain why not.

        The time comes from the browser, so it is not trusted.
        """
        appointment = self._check_online_change()._without_emails_of_odoo()
        if start == appointment.start:
            # The form was sent twice.
            return
        combination = appointment.type_id._choose_online_combination(
            appointment._get_online_move_times().get(start),
            preferred=appointment.combination_id,
        )
        previous_start = appointment.start
        previous_staff_names = appointment._get_staff_names()
        previous_staff = appointment._get_staff_to_email()
        appointment.write({"start": start, "combination_id": combination.id})
        if appointment.state != "confirmed":
            # Whoever chooses a time also agrees with it.
            appointment.action_confirm()
        is_same_staff = previous_staff_names == appointment._get_staff_names()
        appointment._email_about_online_change(
            "moved",
            previous_staff=previous_staff,
            previous_start=previous_start,
            previous_staff_names=None if is_same_staff else previous_staff_names,
        )

    def _cancel_online(self):
        """Cancel it as the logged-in owner, or explain why not."""
        appointment = self._check_online_change()._without_emails_of_odoo()
        # First, because canceling removes the time.
        appointment._email_about_online_change("canceled")
        appointment.action_cancel()

    def _replace_attendees(self, previous):
        res = super()._replace_attendees(previous)
        # No one of the staff made it, so whoever it is with stays its organizer.
        appointment = self.sudo()
        if (
            appointment.is_online
            and appointment.meeting_id
            and appointment._get_attendees() != previous
        ):
            user = appointment.combination_id._get_online_user()
            if user and user != appointment.meeting_id.user_id:
                appointment.meeting_id.user_id = user
        return res

    @api.constrains("combination_id", "meeting_id", "type_id")
    def _check_scheduling(self):
        """Also keep two people from taking the same time at the same moment."""
        # In the time zone in which the times are offered, whoever is logged in:
        # events of a whole day are on another time in another time zone.
        for tz, appointments in self.grouped(
            lambda one: one.sudo().type_id.resource_calendar_id.tz
        ).items():
            super(
                ResourceBooking, appointments.with_context(tz=tz)
            )._check_scheduling()
        now = fields.Datetime.now()
        coming = self.filtered(lambda one: one.meeting_id and one.stop >= now)
        if resources := coming.sudo().combination_id.resource_ids:
            _refuse_at_the_same_moment(resources)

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
        return self.combination_id._get_staff_names()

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
