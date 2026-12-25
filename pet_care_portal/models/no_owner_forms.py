from odoo import _, models
from odoo.exceptions import AccessError


class PetCareNoOwnerForms(models.AbstractModel):
    _name = "pet.care.no.owner.forms"
    _description = "No Forms for Pet Owners"

    def onchange(self, values, field_names, fields_spec):
        # In a form that is being filled in, Odoo shows the name of any pet without
        # checking access to it. Owners only use our pages, not these forms.
        if not self.env.su and not self.env.user._is_internal():
            raise AccessError(_("Only staff can use this form."))
        return super().onchange(values, field_names, fields_spec)
