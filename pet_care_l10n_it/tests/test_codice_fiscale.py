from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import ItalianCase


@tagged("post_install", "-at_install")
class TestCodiceFiscale(ItalianCase):
    def test_receptionist_records_it(self):
        with Form(self.owner.with_user(self.receptionist)) as form:
            form.l10n_it_codice_fiscale = "MRTMTT91D08F205J"
        self.assertEqual(self.owner.l10n_it_codice_fiscale, "MRTMTT91D08F205J")

    def test_wrong_one_is_refused(self):
        with self.assertRaises(UserError):
            # The last character is a check on the others.
            self.owner.with_user(
                self.receptionist
            ).l10n_it_codice_fiscale = "MRTMTT91D08F205A"
