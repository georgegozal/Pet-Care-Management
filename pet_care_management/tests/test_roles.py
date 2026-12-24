from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

ROLES = ("doctor", "groomer", "receptionist", "manager")


@tagged("post_install", "-at_install")
class TestRoles(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.env.company.chart_template:
            cls.env["account.chart.template"].try_loading(
                "generic_coa", company=cls.env.company, install_demo=False
            )
        cls.doctor = cls._new_staff("doctor")
        cls.groomer = cls._new_staff("groomer")
        cls.receptionist = cls._new_staff("receptionist")
        cls.manager = cls._new_staff("manager")
        cls.staff = cls.doctor | cls.groomer | cls.receptionist | cls.manager
        cls.owner = cls.env["res.partner"].create({"name": "Pet Owner"})
        cls.service = cls.env["product.product"].create(
            {"name": "Check-up", "type": "service", "list_price": 40.0}
        )

    @classmethod
    def _new_staff(cls, role):
        # Only the role is given: it must bring all other access by itself.
        return new_test_user(
            cls.env, login=role, groups=f"pet_care_management.group_{role}"
        )

    def _create_order(self, user):
        return (
            self.env["sale.order"]
            .with_user(user)
            .create(
                {
                    "partner_id": self.owner.id,
                    "order_line": [
                        (0, 0, {"product_id": self.service.id, "product_uom_qty": 1})
                    ],
                }
            )
        )

    def test_administrator_gives_roles_on_the_user_form(self):
        # Outside developer mode, the form hides groups shown as checkboxes.
        admin = self.env.ref("base.user_admin")
        for role in ROLES:
            with self.subTest(role=role):
                group = self.env.ref(f"pet_care_management.group_{role}")
                form = Form(
                    self.env["res.users"].with_user(admin), view="base.view_users_form"
                )
                form.name = form.login = f"new_{role}"
                form[f"sel_groups_{group.id}"] = group.id
                self.assertIn(group, form.save().groups_id)

    def test_every_role_reaches_pets_and_appointments(self):
        for user in self.staff:
            with self.subTest(role=user.login):
                self.assertTrue(user._is_internal())
                self.env["animal"].with_user(user).search([])
                self.env["resource.booking"].with_user(user).search([])
                self.env["resource.booking.type"].with_user(user).search([])

    def test_receptionist_and_manager_bill_an_owner(self):
        for user in self.receptionist | self.manager:
            with self.subTest(role=user.login):
                owner = (
                    self.env["res.partner"].with_user(user).create({"name": "Owner"})
                )
                self.assertTrue(owner.exists())
                order = self._create_order(user)
                order.action_confirm()
                invoice = order._create_invoices()
                invoice.action_post()
                self.assertEqual(invoice.state, "posted")
                self.env["account.payment.register"].with_user(user).with_context(
                    active_model="account.move", active_ids=invoice.ids
                ).create({}).action_create_payments()
                self.assertIn(invoice.payment_state, ("paid", "in_payment"))

    def test_receptionist_works_on_a_colleagues_order(self):
        order = self._create_order(self.manager)
        order.with_user(self.receptionist).action_confirm()
        self.assertEqual(order.state, "sale")

    def test_doctor_and_groomer_cannot_bill(self):
        order = self._create_order(self.manager)
        order.with_user(self.manager).action_confirm()
        invoice = order.with_user(self.manager)._create_invoices()
        for user in self.doctor | self.groomer:
            with self.subTest(role=user.login):
                with self.assertRaises(AccessError):
                    self._create_order(user)
                with self.assertRaises(AccessError):
                    invoice.with_user(user).copy()
                with self.assertRaises(AccessError):
                    self.env["account.payment"].with_user(user).create({"amount": 10})

    def test_only_manager_configures_the_business(self):
        configuration = {
            "animal.species": {"name": "Ferret"},
            "resource.booking.type": {"name": "Grooming"},
            "product.template": {"name": "Bath"},
            "account.journal": {"name": "Till", "code": "TILL", "type": "cash"},
        }
        for model, values in configuration.items():
            with self.subTest(role="manager", model=model):
                self.env[model].with_user(self.manager).create(values)
            for user in self.staff - self.manager:
                with self.subTest(role=user.login, model=model):
                    with self.assertRaises(AccessError):
                        self.env[model].with_user(user).create(values)

    def test_portal_and_public_users_get_no_access(self):
        portal = new_test_user(
            self.env, login="pet_owner_portal", groups="base.group_portal"
        )
        pet = self.env["animal"].create(
            {
                "name": "Rex",
                "species_id": self.env.ref("animal.dog").id,
                "breed_id": self.env.ref("animal.beagle").id,
            }
        )
        for user in portal | self.env.ref("base.public_user"):
            for role in ROLES:
                with self.subTest(user=user.login, role=role):
                    group = f"pet_care_management.group_{role}"
                    self.assertFalse(user.has_group(group))
                    with self.assertRaises(ValidationError):
                        user.groups_id = [(4, self.env.ref(group).id)]
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                pet.with_user(user).read(["name"])
