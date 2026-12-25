from odoo import models


class ResPartner(models.Model):
    _inherit = "res.partner"

    def write(self, vals):
        res = super().write(vals)
        if not {"parent_id", "is_company"}.isdisjoint(vals):
            # Odoo remembers for each user whose pets they see. Someone who left a
            # company would see its pets until the next restart.
            self.env.registry.clear_cache()
        return res
