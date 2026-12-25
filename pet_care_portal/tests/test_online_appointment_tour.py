from odoo.tests import tagged

from odoo.addons.pet_care_management.tests.common import AppointmentCase

from .common import PortalCase


@tagged("post_install", "-at_install")
class TestOnlineAppointmentTour(PortalCase, AppointmentCase):
    def test_owner_makes_an_appointment_in_the_browser(self):
        """From login to the confirmation, on the day that the test runs."""
        self.check_up.with_user(self.manager).bookable_online = True
        self.owner_user.password = "Rex-and-Argo"
        self.start_tour("/web/login", "pet_care_online_appointment")
        made = self.env["resource.booking"].search([("pet_id", "=", self.pet.id)])
        self.assertEqual(len(made), 1)
        self.assertEqual(made.state, "confirmed")
        self.assertEqual(made.combination_id, self.doctor_combination)
        self.assertEqual((made.start.hour, made.start.minute), (10, 0))
        self.assertEqual(made.owner_note, "He limps")
        self.assertTrue(made.is_online)
