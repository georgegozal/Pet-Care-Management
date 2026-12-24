from freezegun import freeze_time
from lxml import etree

from odoo.tests import HttpCase, tagged
from odoo.tools import html2plaintext
from odoo.tools.safe_eval import safe_eval

from .common import AppointmentCase

ANALYSIS = "pet_care_management.appointment_analysis_action"
REPORT = "pet_care_management.report_pet_appointments"


class AppointmentReportCase(AppointmentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with freeze_time("2030-01-07 08:00:00"):  # a Monday
            cls.with_doctor = cls._book(cls.receptionist)
            cls.with_groomer = cls._book(
                cls.receptionist, cls.groomer_combination, start="2030-01-08 15:30:00"
            )
            cls.upcoming = cls._book(cls.receptionist, start="2030-02-05 10:00:00")
        cls.env.invalidate_all()
        with freeze_time("2030-01-09 08:00:00"):
            cls.with_doctor.outcome = "done"
            cls.with_groomer.outcome = "no_show"


@tagged("post_install", "-at_install")
@freeze_time("2030-01-09 08:00:00")
class TestAppointmentAnalysis(AppointmentReportCase):
    def _open(self, user):
        """The analysis as this user opens it from its menu."""
        menu = self.env.ref("pet_care_management.appointment_analysis_menu")
        self.assertIn(menu.id, menu.with_user(user)._visible_menu_ids())
        action = self.env["ir.actions.actions"].with_user(user)._for_xml_id(ANALYSIS)
        model = self.env[action["res_model"]].with_user(user)
        views = model.get_views(
            [(False, mode) for mode in action["view_mode"].split(",")]
            + [(action["search_view_id"] and action["search_view_id"][0], "search")]
        )["views"]
        return model, views

    def _count_by(self, user, group):
        model, _views = self._open(user)
        return {
            (key.id if hasattr(key, "id") else key): count
            for key, count in model._read_group([], [group], ["__count"])
        }

    def test_manager_has_list_pivot_and_graph(self):
        _model, views = self._open(self.manager)
        self.assertLessEqual({"list", "pivot", "graph"}, set(views))

    def test_manager_groups_everyones_appointments(self):
        for group, expected in (
            ("outcome", {"done": 1, "no_show": 1, False: 1}),
            ("type_id", {self.check_up.id: 3}),
            (
                "combination_id",
                {self.doctor_combination.id: 2, self.groomer_combination.id: 1},
            ),
        ):
            with self.subTest(group=group):
                self.assertEqual(self._count_by(self.manager, group), expected)

    def test_doctor_and_groomer_analyse_only_their_own(self):
        self.assertEqual(
            self._count_by(self.doctor, "outcome"), {"done": 1, False: 1}
        )
        self.assertEqual(self._count_by(self.groomer, "outcome"), {"no_show": 1})

    def test_search_filters_and_groups(self):
        model, views = self._open(self.manager)
        filters = {
            node.get("name"): node
            for node in etree.fromstring(views["search"]["arch"]).iter("filter")
        }
        for name, expected in (
            ("outcome_done", self.with_doctor),
            ("outcome_no_show", self.with_groomer),
        ):
            with self.subTest(filter=name):
                domain = safe_eval(filters[name].get("domain"))
                self.assertEqual(model.search(domain), expected)
        grouped = {
            safe_eval(node.get("context"))["group_by"]
            for node in filters.values()
            if "group_by" in (node.get("context") or "")
        }
        self.assertLessEqual(
            {"outcome", "type_id", "combination_id", "start"},
            {group.split(":")[0] for group in grouped},
        )
        self.assertEqual(filters["filter_date"].get("date"), "start")


@tagged("post_install", "-at_install")
@freeze_time("2030-01-09 08:00:00")
class TestPetAppointmentsReport(AppointmentReportCase, HttpCase):
    def _print(self, user, pets=None, **context):
        """The text of the report."""
        html, _type = (
            self.env["ir.actions.report"]
            .with_user(user)
            .with_context(**context)
            ._render_qweb_html(REPORT, (pets or self.pet).ids)
        )
        return " ".join(html2plaintext(html).split())

    def test_receptionist_prints_from_the_pet(self):
        report = self.env["ir.actions.report"]._get_report(REPORT)
        for user, offered in (
            (self.receptionist, True),
            (self.manager, True),
            (self.doctor, False),
            (self.groomer, False),
        ):
            with self.subTest(role=user.login):
                bindings = self.env["ir.actions.actions"].with_user(user).get_bindings(
                    "animal"
                )
                reports = [one["id"] for one in bindings.get("report", ())]
                self.assertEqual(report.id in reports, offered)

    def test_report_lists_the_pets_appointments(self):
        luna = self.env["animal"].create(self._pet_values(name="Luna"))
        text = self._print(self.receptionist, tz="UTC")
        for expected in (
            self.pet.name,
            self.owner.name,
            "Check-up",
            self.doctor.name,
            self.groomer.name,
            "Done",
            "No-show",
            "01/08/2030",
            "02/05/2030",
        ):
            self.assertIn(expected, text)
        # Newest first
        self.assertLess(text.index("02/05/2030"), text.index("01/08/2030"))
        self.assertNotIn("Check-up", self._print(self.receptionist, luna))

    def test_canceled_and_unscheduled_appointments_are_not_printed(self):
        self.upcoming.with_user(self.receptionist).action_cancel()
        self._book(
            self.receptionist, self.groomer_combination, start=False, name="Later"
        )
        text = self._print(self.receptionist, tz="UTC")
        self.assertNotIn("02/05/2030", text)
        self.assertEqual(text.count("Check-up"), 2)

    def test_dates_are_in_the_time_zone_of_the_user(self):
        # 15:30 UTC
        for tz, expected in (
            ("Europe/Rome", "01/08/2030 16:30"),
            ("Asia/Tokyo", "01/09/2030 00:30"),
        ):
            with self.subTest(tz=tz):
                self.receptionist.tz = tz
                self.assertIn(expected, self._print(self.receptionist))

    def test_doctor_does_not_print_a_colleagues_appointments(self):
        text = self._print(self.doctor)
        self.assertIn(self.doctor.name, text)
        self.assertNotIn(self.groomer.name, text)

    def test_pdf_is_produced(self):
        pdf, kind = (
            self.env["ir.actions.report"]
            .with_user(self.receptionist)
            .with_context(force_report_rendering=True)
            ._render_qweb_pdf(REPORT, self.pet.ids)
        )
        self.assertEqual(kind, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF"))
