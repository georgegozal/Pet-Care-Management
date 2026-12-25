from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.pet_care_management.tests.common import (
    activate_italian,
    untranslated,
)

from .common import ItalianCase


@tagged("post_install", "-at_install")
class TestItalian(ItalianCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_italian(cls.env)

    def test_every_text_of_the_module_is_in_italian(self):
        self.assertFalse(untranslated(self.env, "pet_care_l10n_it"))

    def test_mixed_invoice_is_refused_in_italian(self):
        services = self.env.ref("pet_care_management.service_examination") | (
            self.env.ref("pet_care_management.service_bath")
        )
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.owner.id,
                "invoice_line_ids": [
                    (0, 0, {"product_id": service.id}) for service in services
                ],
            }
        )
        with self.assertRaisesRegex(UserError, "fattura separata"):
            invoice.with_context(lang="it_IT").action_post()
