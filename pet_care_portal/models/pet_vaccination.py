from odoo import fields, models


class PetVaccination(models.Model):
    _name = "pet.vaccination"
    _inherit = ["pet.vaccination", "pet.care.no.owner.forms"]

    # Owners only find their own pets with it: a record rule limits both.
    pet_id = fields.Many2one(
        groups="pet_care_management.group_doctor,"
        "pet_care_management.group_receptionist,"
        "base.group_portal",
    )
