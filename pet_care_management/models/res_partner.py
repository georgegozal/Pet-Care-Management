from odoo import _, api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Portal users can read their own contact, but not find pets through it.
    pet_ids = fields.One2many(
        "animal", "owner_id", string="Pets", groups="base.group_user"
    )
    pet_count = fields.Integer(compute="_compute_pet_count", groups="base.group_user")

    resource_booking_ids = fields.Many2many(string="Appointments")
    resource_booking_count = fields.Integer(string="Appointment Count")

    @api.depends("pet_ids")
    def _compute_pet_count(self):
        counts = dict(
            self.env["animal"]._read_group(
                [("owner_id", "in", self.ids)], ["owner_id"], ["__count"]
            )
        )
        for partner in self:
            partner.pet_count = counts.get(partner._origin, 0)

    def action_view_pets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Pets"),
            "res_model": "animal",
            "view_mode": "kanban,list,form",
            "domain": [("owner_id", "=", self.id)],
            "context": {"default_owner_id": self.id},
        }

    def action_view_resource_booking(self):
        action = super().action_view_resource_booking()
        # The owner of a new appointment follows from its pet.
        action["context"].pop("default_partner_ids", None)
        return action
