from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PetAppointmentService(models.Model):
    _name = "pet.appointment.service"
    _description = "Service Performed"
    _order = "id"
    _rec_name = "product_id"

    appointment_id = fields.Many2one(
        "resource.booking", required=True, index=True, ondelete="cascade"
    )
    product_id = fields.Many2one(
        "product.product",
        string="Service",
        required=True,
        ondelete="restrict",
        domain=[("type", "=", "service"), ("sale_ok", "=", True)],
    )
    quantity = fields.Float(
        default=1.0, required=True, digits="Product Unit of Measure"
    )

    @api.constrains("quantity")
    def _check_quantity(self):
        if any(service.quantity <= 0 for service in self):
            raise ValidationError(_("The quantity of a service must be above zero."))

    def _check_not_on_an_order(self):
        # Otherwise the change would never reach the owner's bill.
        # Sudo: doctors and groomers have no access to orders.
        for order in self.appointment_id.sudo().sale_order_id:
            raise UserError(
                _(
                    "This appointment is already on sales order %s. Ask a "
                    "receptionist to change the services there.",
                    order.name,
                )
            )

    @api.model_create_multi
    def create(self, vals_list):
        services = super().create(vals_list)
        services._check_not_on_an_order()
        return services

    def write(self, vals):
        self._check_not_on_an_order()
        res = super().write(vals)
        if "appointment_id" in vals:
            # Odoo checks access before writing only: here it is another one's.
            self.check_access("write")
            self._check_not_on_an_order()
        return res

    def unlink(self):
        self._check_not_on_an_order()
        return super().unlink()
