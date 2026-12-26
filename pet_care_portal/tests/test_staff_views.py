from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestStaffViews(TransactionCase):
    def test_what_is_closed_to_owners_gives_no_warnings(self):
        """Odoo checks the views again when it updates the modules, and warns when
        something is shown to more people than the fields that it needs."""
        views = self.env["ir.ui.view"].search(
            [("model", "in", ["animal", "pet.vaccination", "resource.booking"])]
        )
        self.assertTrue(views)
        for view in views:
            with (
                self.subTest(view=view.xml_id),
                self.assertNoLogs("odoo.addons.base.models.ir_ui_view", "WARNING"),
            ):
                view._check_xml()
