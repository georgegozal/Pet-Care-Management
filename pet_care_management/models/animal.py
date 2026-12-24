from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class Animal(models.Model):
    _inherit = "animal"
    _description = "Pet"

    owner_id = fields.Many2one(
        "res.partner", required=True, index=True, ondelete="restrict"
    )
    gender = fields.Selection(string="Sex")
    neutered = fields.Boolean()
    age = fields.Char(compute="_compute_age")
    image = fields.Binary(string="Photo", help="Photo of the pet.")

    @api.depends("birth_date")
    @api.depends_context("tz")
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for pet in self:
            if not pet.birth_date or pet.birth_date > today:
                pet.age = False
                continue
            age = relativedelta(today, pet.birth_date)
            if age.years:
                pet.age = (
                    _("1 year") if age.years == 1 else _("%s years", age.years)
                )
            elif age.months:
                pet.age = (
                    _("1 month") if age.months == 1 else _("%s months", age.months)
                )
            else:
                pet.age = _("1 day") if age.days == 1 else _("%s days", age.days)

    @api.constrains("gender")
    def _check_gender_is_not_neutered(self):
        # The OCA module offers "Neutered" as a sex, which would lose the sex.
        # Odoo has no way to remove a selection value without a warning.
        if any(pet.gender == "neutered" for pet in self):
            raise ValidationError(
                _("Choose the pet's sex, and record Neutered in its own field.")
            )

    def toggle_active(self):
        # Groomers archive pets, but have no write access to edit them.
        if self.env.user.has_group("pet_care_management.group_groomer"):
            self.check_access("read")
            self = self.sudo()
        return super().toggle_active()
