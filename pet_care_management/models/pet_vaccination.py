from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class PetVaccinationType(models.Model):
    _name = "pet.vaccination.type"
    _description = "Vaccination Type"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)


class PetVaccination(models.Model):
    _name = "pet.vaccination"
    _description = "Vaccination"
    _order = "date desc, id desc"
    _rec_name = "type_id"

    # Searching pets by vaccination only checks access to this field. Without
    # groups here, anyone could find out which pets have vaccinations.
    pet_id = fields.Many2one(
        "animal",
        required=True,
        index=True,
        ondelete="cascade",
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist",
    )
    type_id = fields.Many2one(
        "pet.vaccination.type", required=True, ondelete="restrict"
    )
    date = fields.Date(required=True, default=fields.Date.context_today)
    doctor_id = fields.Many2one(
        "res.users",
        required=True,
        ondelete="restrict",
        default=lambda self: self._default_doctor_id(),
        domain=lambda self: [
            ("groups_id", "in", self.env.ref("pet_care_management.group_doctor").ids)
        ],
    )
    next_due_date = fields.Date(
        compute="_compute_next_due_date", store=True, readonly=False
    )
    reminder_sent_date = fields.Date(
        string="Reminder Sent On",
        readonly=True,
        copy=False,
        help="When the owner was emailed that the next vaccination is due.",
    )

    @api.model
    def _default_doctor_id(self):
        user = self.env.user
        return user if user.has_group("pet_care_management.group_doctor") else False

    @api.depends("date")
    def _compute_next_due_date(self):
        for vaccination in self:
            vaccination.next_due_date = (
                vaccination.date and vaccination.date + relativedelta(years=1)
            )

    def _is_latest_of_type(self):
        self.ensure_one()
        latest = self.search(
            [("pet_id", "=", self.pet_id.id), ("type_id", "=", self.type_id.id)],
            order="date desc, id desc",
            limit=1,
        )
        return self == latest

    @api.model
    def _send_due_reminders(self):
        """Email the owners of pets whose vaccination is due soon."""
        today = fields.Date.context_today(self)
        last_due_date = today + relativedelta(
            days=self.env.company.vaccination_reminder_days
        )
        due = self.search(
            [
                ("reminder_sent_date", "=", False),
                ("next_due_date", ">=", today),
                ("next_due_date", "<=", last_due_date),
                ("pet_id.active", "=", True),
                ("pet_id.owner_id.email_normalized", "!=", False),
            ]
        ).filtered(lambda vaccination: vaccination._is_latest_of_type())
        self.env.ref(
            "pet_care_management.mail_template_vaccination_reminder"
        ).send_mail_batch(due.ids)
        due.reminder_sent_date = today
