from odoo import models


class MailMessage(models.Model):
    _inherit = "mail.message"

    def _get_forbidden_access(self, operation):
        # Odoo hides internal notes from owners, but not what it logs itself by
        # its number, such as a finished activity with the notes of staff.
        forbidden = super()._get_forbidden_access(operation)
        if self.env.user._is_internal():
            return forbidden
        internal = self.sudo().filtered(
            lambda one: one.model == "resource.booking"
            and (one.is_internal or not one.subtype_id or one.subtype_id.internal)
        )
        return forbidden | internal.with_env(self.env)
