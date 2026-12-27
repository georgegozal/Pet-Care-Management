from odoo import fields, models


class AnimalSpecies(models.Model):
    _inherit = "animal.species"

    active = fields.Boolean(default=True)


class AnimalBreed(models.Model):
    _inherit = "animal.breed"

    active = fields.Boolean(default=True)


class AnimalColor(models.Model):
    _inherit = "animal.color"
    _order = "name"

    active = fields.Boolean(default=True)
    # The OCA module has colors for each breed. Here any pet can have any color,
    # so this is not used.
    breed_id = fields.Many2one(required=False)
