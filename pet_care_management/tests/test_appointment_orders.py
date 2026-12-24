from freezegun import freeze_time

from odoo.tests import tagged

from .common import AppointmentCase


@tagged("post_install", "-at_install")
@freeze_time("2030-01-08 12:00:00")
class TestAppointmentOrders(AppointmentCase):
    """What happens to a sales order never cancels or deletes an appointment."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with freeze_time("2030-01-07 08:00:00"):  # a Monday
            cls.visited = cls._book(cls.receptionist)
            cls.upcoming = cls._book(cls.receptionist, start="2030-01-09 09:00:00")
        cls.env.invalidate_all()
        cls.visited.action_mark_done()
        cls.appointments = cls.visited | cls.upcoming
        cls.with_type, cls.without_type = cls.env["product.product"].create(
            [
                {
                    "name": "Check-up",
                    "type": "service",
                    "resource_booking_type_id": cls.check_up.id,
                },
                {"name": "Nail trim", "type": "service"},
            ]
        )

    def _order(self, product):
        """A quotation with both appointments on its only line."""
        order = (
            self.env["sale.order"]
            .with_user(self.receptionist)
            .create(
                {
                    "partner_id": self.owner.id,
                    "order_line": [
                        (0, 0, {"product_id": product.id, "product_uom_qty": 2})
                    ],
                }
            )
        )
        self.appointments.with_user(
            self.receptionist
        ).sale_order_line_id = order.order_line
        return order

    def _assert_kept(self):
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(self.appointments.exists(), self.appointments)
        self.assertEqual(set(self.appointments.mapped("active")), {True})
        self.assertEqual(set(self.appointments.mapped("state")), {"confirmed"})
        self.assertEqual(len(self.appointments.meeting_id), 2)
        self.assertEqual(self.visited.outcome, "done")

    def test_canceling_an_order_keeps_and_frees_its_appointments(self):
        for product in self.with_type | self.without_type:
            with self.subTest(product=product.name):
                order = self._order(product)
                order.action_confirm()
                order._action_cancel()
                self.assertEqual(order.state, "cancel")
                self._assert_kept()
                self.assertFalse(self.appointments.sale_order_id)

    def test_deleting_an_order_or_its_line_keeps_its_appointments(self):
        for get_deleted in (lambda order: order, lambda order: order.order_line):
            order = self._order(self.with_type)
            get_deleted(order).with_user(self.manager).unlink()
            self._assert_kept()
            self.assertFalse(self.appointments.sale_order_id)

    def test_editing_a_line_keeps_its_appointments(self):
        for product in self.with_type | self.without_type:
            with self.subTest(product=product.name):
                order = self._order(product)
                order.action_confirm()
                order.order_line.product_uom_qty = 1
                self._assert_kept()
                self.assertEqual(self.appointments.sale_order_id, order)

    def test_order_does_not_revive_a_canceled_appointment(self):
        order = self._order(self.with_type)
        self.upcoming.action_cancel()
        order.action_confirm()
        self.assertFalse(self.upcoming.active)
        self.assertEqual(self.upcoming.state, "canceled")
