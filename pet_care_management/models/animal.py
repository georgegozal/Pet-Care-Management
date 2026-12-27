from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

# Only doctors write these. Add every new health field here.
HEALTH_FIELDS = {
    "microchip_number",
    "allergies",
    "handling_notes",
    "medical_notes",
    "vaccination_ids",
}


class Animal(models.Model):
    _inherit = "animal"
    _description = "Pet"

    owner_id = fields.Many2one(
        "res.partner", required=True, index=True, ondelete="restrict"
    )
    neutered = fields.Boolean()
    age = fields.Char(compute="_compute_age")
    # Users without a role can read pets, but have no access to appointments.
    appointment_ids = fields.One2many(
        "resource.booking",
        "pet_id",
        string="Appointments",
        groups="resource_booking.group_user",
    )

    # Health details. The groups here limit who reads: managers are also
    # receptionists. Only doctors write, see _can_write_health_details.
    # They describe one pet, so they are not copied to a duplicate.
    microchip_number = fields.Char(
        copy=False,
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist",
    )
    allergies = fields.Text(
        copy=False,
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_groomer,"
        "pet_care_management.group_receptionist",
    )
    handling_notes = fields.Text(
        copy=False,
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_groomer,"
        "pet_care_management.group_receptionist",
    )
    medical_notes = fields.Text(
        copy=False,
        groups="pet_care_management.group_doctor,pet_care_management.group_manager",
    )
    vaccination_ids = fields.One2many(
        "pet.vaccination",
        "pet_id",
        string="Vaccinations",
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist",
    )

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

    def onchange_breed(self):
        """Keep the color: here it does not depend on the breed.

        Without the decorator of the OCA method, Odoo does not call this.
        """

    @api.constrains("gender")
    def _check_gender_is_not_neutered(self):
        # The OCA module offers "Neutered" as a sex, which would lose the sex.
        # Odoo has no way to remove a selection value without a warning.
        if any(pet.gender == "neutered" for pet in self):
            raise ValidationError(
                _("Choose the pet's sex, and record Neutered in its own field.")
            )

    @api.model
    def _can_write_health_details(self):
        return self.env.su or self.env.user.has_group(
            "pet_care_management.group_doctor"
        )

    @api.model
    def _raise_only_doctors_write(self):
        raise AccessError(_("Only doctors can change a pet's health details."))

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        # Makes the fields read-only in every view.
        res = super().fields_get(allfields, attributes)
        if not self._can_write_health_details() and (
            not attributes or "readonly" in attributes
        ):
            for name in HEALTH_FIELDS & res.keys():
                res[name]["readonly"] = True
        return res

    @api.model
    def check_field_access_rights(self, operation, field_names):
        res = super().check_field_access_rights(operation, field_names)
        if (
            operation == "write"
            and not HEALTH_FIELDS.isdisjoint(field_names or ())
            and not self._can_write_health_details()
        ):
            self._raise_only_doctors_write()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        # Odoo does not check field access here. Checking the result instead of
        # the values also covers defaults given in the context.
        pets = super().create(vals_list)
        if not self._can_write_health_details() and any(
            pet[name] for pet in pets.sudo() for name in HEALTH_FIELDS
        ):
            self._raise_only_doctors_write()
        return pets

    def write(self, vals):
        res = super().write(vals)
        if "owner_id" in vals:
            # Remind the new owner. Past appointments keep the owner they had.
            # Sudo: they can be with a colleague of this user.
            upcoming = (
                self.env["resource.booking"]
                .sudo()
                .search(
                    [
                        ("pet_id", "in", self.ids),
                        "|",
                        ("start", "=", False),
                        ("start", ">", fields.Datetime.now()),
                    ]
                )
            )
            for appointment in upcoming:
                if appointment.partner_ids != appointment.pet_id.owner_id:
                    appointment.partner_ids = appointment.pet_id.owner_id
        return res
