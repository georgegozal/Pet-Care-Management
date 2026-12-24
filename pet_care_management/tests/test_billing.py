from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .common import AppointmentCase


@tagged("post_install", "-at_install")
@freeze_time("2030-01-08 12:00:00")  # after the appointments
class TestBilling(AppointmentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up_accounting()
        cls.examination, cls.bath = cls.env["product.product"].create(
            [
                {"name": "Examination", "type": "service", "list_price": 40.0},
                {"name": "Bath", "type": "service", "list_price": 25.0},
            ]
        )
        (cls.examination | cls.bath).taxes_id = False
        with freeze_time("2030-01-07 08:00:00"):  # a Monday
            cls.with_doctor = cls._book(cls.receptionist)
            cls.with_groomer = cls._book(cls.receptionist, cls.groomer_combination)
        cls.env.invalidate_all()

    def _record(self, user, appointment, service=None, quantity=1):
        return (
            self.env["pet.appointment.service"]
            .with_user(user)
            .create(
                {
                    "appointment_id": appointment.id,
                    "product_id": (service or self.examination).id,
                    "quantity": quantity,
                }
            )
        )

    def _bill(self, appointments, user=None):
        """The orders that open when billing these appointments."""
        appointments = appointments.with_user(user or self.receptionist)
        action = appointments.action_bill()
        orders = self.env[action["res_model"]].with_user(user or self.receptionist)
        if action.get("res_id"):
            return orders.browse(action["res_id"])
        return orders.search(action["domain"])

    # Services

    def test_doctor_records_services_on_the_form(self):
        with Form(self.with_doctor.with_user(self.doctor)) as form:
            with form.service_ids.new() as line:
                line.product_id = self.examination
            with form.service_ids.new() as line:
                line.product_id = self.bath
                line.quantity = 2
        self.assertEqual(
            [(one.product_id, one.quantity) for one in self.with_doctor.service_ids],
            [(self.examination, 1), (self.bath, 2)],
        )

    def test_doctor_and_groomer_record_only_on_their_own(self):
        for user, own, other in (
            (self.doctor, self.with_doctor, self.with_groomer),
            (self.groomer, self.with_groomer, self.with_doctor),
        ):
            with self.subTest(role=user.login):
                mine = self._record(user, own)
                theirs = self._record(self.receptionist, other)
                with self.assertRaises(AccessError):
                    self._record(user, other)
                with self.assertRaises(AccessError):
                    mine.appointment_id = other
                with self.assertRaises(AccessError):
                    theirs.with_user(user).quantity = 5
                with self.assertRaises(AccessError):
                    theirs.with_user(user).read(["quantity"])
                (mine | theirs.with_user(self.receptionist)).sudo().unlink()

    def test_users_without_a_role_have_no_access_to_services(self):
        service = self._record(self.doctor, self.with_doctor)
        with self.assertRaises(AccessError):
            service.with_user(self.no_role).read(["quantity"])

    def test_quantity_is_positive(self):
        for quantity in (0, -1):
            with self.subTest(quantity=quantity), self.assertRaises(ValidationError):
                self._record(self.doctor, self.with_doctor, quantity=quantity)

    # Sales order

    def test_receptionist_and_manager_create_the_order(self):
        for user, appointment in (
            (self.receptionist, self.with_doctor),
            (self.manager, self.with_groomer),
        ):
            with self.subTest(role=user.login):
                self._record(self.receptionist, appointment)
                self._record(self.receptionist, appointment, self.bath, 2)
                order = self._bill(appointment, user)
                self.assertEqual(order.partner_id, self.owner)
                self.assertEqual(
                    [(o.product_id, o.product_uom_qty) for o in order.order_line],
                    [(self.examination, 1), (self.bath, 2)],
                )
                self.assertEqual(order.amount_total, 90)
                self.assertEqual(order.resource_booking_ids, appointment)

    def test_doctor_and_groomer_cannot_create_the_order(self):
        for user, appointment in (
            (self.doctor, self.with_doctor),
            (self.groomer, self.with_groomer),
        ):
            self._record(user, appointment)
            with self.subTest(role=user.login), self.assertRaises(AccessError):
                appointment.with_user(user).action_bill()

    def test_second_attempt_opens_the_existing_order(self):
        self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        self.assertEqual(self._bill(self.with_doctor, self.manager), order)
        order.action_confirm()
        self.assertEqual(self._bill(self.with_doctor), order)

    def test_deleting_the_first_line_does_not_bill_the_rest_twice(self):
        self._record(self.doctor, self.with_doctor)
        self._record(self.doctor, self.with_doctor, self.bath)
        order = self._bill(self.with_doctor)
        order.order_line[0].unlink()
        self.assertEqual(self._bill(self.with_doctor), order)
        order.order_line.unlink()
        self.assertNotEqual(self._bill(self.with_doctor), order)

    def test_canceled_order_can_be_replaced(self):
        self._record(self.doctor, self.with_doctor)
        self._record(self.doctor, self.with_doctor, self.bath)
        order = self._bill(self.with_doctor)
        order._action_cancel()
        new = self._bill(self.with_doctor)
        self.assertNotEqual(new, order)
        self.assertEqual(len(new.order_line), 2)

    def test_canceled_order_set_back_to_quotation_bills_the_visit_again(self):
        self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        order._action_cancel()
        order.action_draft()
        self.assertEqual(self.with_doctor.sale_order_id, order)
        self.assertEqual(self._bill(self.with_doctor), order)

    def test_replaced_order_cannot_be_reopened(self):
        self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        order._action_cancel()
        new = self._bill(self.with_doctor)
        with self.assertRaises(UserError):
            order.action_draft()
        self.assertEqual(self.with_doctor.sale_order_id, new)

    def test_canceling_an_invoiced_order_does_not_bill_twice(self):
        self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        order.action_confirm()
        order._create_invoices().action_post()
        order._action_cancel()
        self.assertEqual(self._bill(self.with_doctor), order)

    def test_invoiced_services_cannot_be_deleted(self):
        for delete in (
            lambda order: order.order_line[0].with_user(self.receptionist).unlink(),
            lambda order: order.with_user(self.manager).unlink(),
        ):
            self._record(self.receptionist, self.with_doctor)
            self._record(self.receptionist, self.with_doctor, self.bath)
            order = self._bill(self.with_doctor)
            order.action_confirm()
            invoice = order._create_invoices()
            invoice.action_post()
            order._action_cancel()
            order.action_draft()
            with self.assertRaises(UserError):
                delete(order)
            self.assertEqual(self._bill(self.with_doctor), order)
            # Without the invoice, nothing stands in the way.
            invoice.button_draft()
            invoice.button_cancel()
            order.order_line.unlink()
            self.assertFalse(self.with_doctor.sale_order_id)
            self.with_doctor.service_ids.unlink()

    def test_order_is_not_reopened_after_the_services_changed(self):
        service = self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        for change in (
            lambda: self._record(self.doctor, self.with_doctor, self.bath),
            lambda: service.write({"quantity": 2}),
        ):
            order._action_cancel()
            change()
            with self.assertRaises(UserError):
                order.action_draft()
            order = self._bill(self.with_doctor)
        self.assertEqual(order.amount_total, 105)

    def test_two_orders_of_one_visit_are_not_both_reopened(self):
        self._record(self.doctor, self.with_doctor)
        first = self._bill(self.with_doctor)
        first._action_cancel()
        second = self._bill(self.with_doctor)
        second._action_cancel()
        with self.assertRaises(UserError):
            (first | second).action_draft()

    def test_discount_does_not_hold_an_appointment(self):
        self._record(self.doctor, self.with_doctor)
        self._record(self.groomer, self.with_groomer, self.bath)
        order = self._bill(self.with_doctor | self.with_groomer)
        self.env["sale.order.discount"].create(
            {
                "sale_order_id": order.id,
                "discount_type": "so_discount",
                "discount_percentage": 0.1,
            }
        ).action_apply_discount()
        self.assertEqual(len(order.order_line), 3)
        order.order_line.filtered(lambda one: one.product_id == self.bath).unlink()
        self.assertFalse(self.with_groomer.sale_order_id)

    def test_replacing_the_lines_does_not_bill_twice(self):
        self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        order.order_line = [(0, 0, {"product_id": self.bath.id})]
        order.order_line[0].unlink()
        self.assertEqual(self._bill(self.with_doctor), order)

    def test_appointment_taken_off_a_shared_order_can_be_billed(self):
        self._record(self.doctor, self.with_doctor)
        self._record(self.groomer, self.with_groomer, self.bath)
        order = self._bill(self.with_doctor | self.with_groomer)
        order.order_line.filtered(lambda one: one.product_id == self.bath).unlink()
        self.assertEqual(order.resource_booking_ids, self.with_doctor)
        self.assertNotEqual(self._bill(self.with_groomer), order)

    def test_one_order_for_several_appointments_of_an_owner(self):
        self._record(self.doctor, self.with_doctor)
        self._record(self.groomer, self.with_groomer, self.bath)
        order = self._bill(self.with_doctor | self.with_groomer)
        self.assertEqual(len(order), 1)
        self.assertEqual(
            order.resource_booking_ids, self.with_doctor | self.with_groomer
        )
        self.assertEqual(order.amount_total, 65)

    def test_each_owner_gets_their_own_order(self):
        other_owner = self.env["res.partner"].create({"name": "Other Owner"})
        luna = self.env["animal"].create(
            self._pet_values(name="Luna", owner_id=other_owner.id)
        )
        self.with_groomer.pet_id = luna
        self._record(self.doctor, self.with_doctor)
        self._record(self.groomer, self.with_groomer)
        orders = self._bill(self.with_doctor | self.with_groomer)
        self.assertEqual(orders.partner_id, self.owner | other_owner)
        self.assertEqual(len(orders), 2)

    def test_appointment_without_services_is_not_billed(self):
        self._record(self.doctor, self.with_doctor)
        with self.assertRaises(UserError):
            self._bill(self.with_doctor | self.with_groomer)
        self.assertFalse(self.with_doctor.sale_order_id)

    def test_services_on_an_order_are_changed_on_the_order(self):
        service = self._record(self.doctor, self.with_doctor)
        order = self._bill(self.with_doctor)
        with self.assertRaises(UserError):
            self._record(self.doctor, self.with_doctor, self.bath)
        with self.assertRaises(UserError):
            service.quantity = 3
        with self.assertRaises(UserError):
            service.unlink()
        order._action_cancel()
        service.quantity = 3
        self.assertEqual(self._bill(self.with_doctor).order_line.product_uom_qty, 3)

    def test_order_does_not_change_the_appointment(self):
        # Not even when the service is sold for another type of appointment.
        self.examination.resource_booking_type_id = self.check_up.copy(
            {"name": "Surgery", "duration": 3}
        )
        self._record(self.doctor, self.with_doctor, quantity=2)
        order = self._bill(self.with_doctor)
        # The owner agreed to the time, whatever happens to the quotation.
        self.assertEqual(self.with_doctor.state, "confirmed")
        # No dialog to invite the owner to choose a time
        self.assertIs(order.action_confirm(), True)
        self.assertEqual(self.with_doctor.state, "confirmed")
        self.assertEqual(self.with_doctor.type_id, self.check_up)
        self.assertEqual(self.with_doctor.duration, 0.5)
        self.assertEqual(self.env["resource.booking"].search_count([]), 2)

    def test_order_keeps_its_prices(self):
        self._record(self.doctor, self.with_doctor)
        quotation = self._bill(self.with_doctor)
        self.examination.with_user(self.manager).list_price = 100
        self.assertEqual(quotation.amount_total, 40)
        quotation.action_confirm()
        self.assertEqual(quotation.amount_total, 40)

    # Payment

    def test_from_appointment_to_paid_invoice(self):
        for journal_type, appointment in (
            ("cash", self.with_doctor),
            ("bank", self.with_groomer),
        ):
            with self.subTest(journal=journal_type):
                self._record(self.receptionist, appointment)
                order = self._bill(appointment)
                order.action_confirm()
                self.env["sale.advance.payment.inv"].with_user(
                    self.receptionist
                ).with_context(
                    active_model="sale.order", active_ids=order.ids
                ).create({}).create_invoices()
                invoice = order.invoice_ids
                invoice.action_post()
                self.assertEqual(invoice.amount_residual, 40)
                self.assertEqual(invoice.payment_state, "not_paid")
                journal = self.env["account.journal"].search(
                    [
                        ("type", "=", journal_type),
                        ("company_id", "=", self.env.company.id),
                    ],
                    limit=1,
                )
                self.env["account.payment.register"].with_user(
                    self.receptionist
                ).with_context(
                    active_model="account.move", active_ids=invoice.ids
                ).create({"journal_id": journal.id}).action_create_payments()
                self.assertEqual(invoice.payment_state, "paid")
                self.assertEqual(invoice.amount_residual, 0)

    def test_receptionist_reaches_orders_and_invoices(self):
        for user in self.receptionist | self.manager:
            visible = self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
            for menu in (
                "sale.menu_sale_order",
                "account.menu_action_move_out_invoice_type",
            ):
                with self.subTest(role=user.login, menu=menu):
                    # The app it is in has to be visible too
                    record = self.env.ref(menu)
                    while record:
                        self.assertIn(record.id, visible)
                        record = record.parent_id

    def test_sample_services_have_a_price(self):
        samples = self.env.ref("pet_care_management.product_category_services")
        services = self.env["product.product"].search([("categ_id", "=", samples.id)])
        self.assertTrue(services)
        for service in services:
            self.assertEqual(service.type, "service")
            self.assertGreater(service.list_price, 0)
