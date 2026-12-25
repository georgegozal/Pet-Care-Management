from odoo import models


class ResourceBooking(models.Model):
    _name = "resource.booking"
    _inherit = ["resource.booking", "pet.care.no.owner.forms"]
