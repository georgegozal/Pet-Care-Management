from odoo import models

# Only the names that users see in messages change: "Pet" instead of "Animal".


class AnimalSpecies(models.Model):
    _inherit = "animal.species"
    _description = "Pet Species"


class AnimalBreed(models.Model):
    _inherit = "animal.breed"
    _description = "Pet Breed"


class AnimalColor(models.Model):
    _inherit = "animal.color"
    _description = "Pet Color"
