"""Ficha del empleado: configuración automática, botones de teletrabajo y limpieza al
archivarlo.
"""

from freezegun import freeze_time

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import MONDAY, TUESDAY, WEEK, WfhCommon

# "Hoy" en los tests de archivado: el quinto lunes desde MONDAY.
TODAY = MONDAY + 4 * WEEK


@tagged("post_install", "-at_install", "berpia_wfh")
class TestHrEmployee(WfhCommon):
    def test_hr_officer_creates_employee(self):
        user_hr = self._create_user("tt_hr", self.env.ref("hr.group_hr_user"))
        employee = self.env["hr.employee"].with_user(user_hr).create({"name": "Nuevo"})
        self.assertTrue(self._config(employee))

    def test_config_button_opens_own_config(self):
        for record in (
            self.employee,
            self.env["hr.employee.public"].browse(self.employee.id),
        ):
            action = record.with_user(self.user_employee).action_view_wfh_config()
            self.assertEqual(action["res_id"], self.config.id)

    def test_config_button_recreates_missing_config_with_safe_defaults(self):
        self.config.unlink()
        public = (
            self.env["hr.employee.public"]
            .browse(self.employee.id)
            .with_user(self.user_employee)
        )
        public.with_context(
            default_max_wfh_days=7, default_wfh_state="validated"
        ).action_view_wfh_config()
        config = self._config(self.employee)
        self.assertEqual((config.max_wfh_days, config.wfh_state), (0, "draft"))

    def test_config_button_denied_for_other_employee(self):
        self.config.unlink()
        public = self.env["hr.employee.public"].browse(self.employee.id)
        with self.assertRaises(AccessError):
            public.with_user(self.user_coworker).action_view_wfh_config()
        self.assertFalse(self._config(self.employee))

    def test_calendar_button_and_counter(self):
        self._request()
        for record in (
            self.employee,
            self.env["hr.employee.public"].browse(self.employee.id),
        ):
            record = record.with_user(self.user_employee)
            action = record.action_view_wfh_calendar()
            self.assertEqual(record.wfh_count, 1)
            self.assertEqual(action["res_model"], "berpia.wfh.calendar")
            self.assertEqual(action["domain"], [("employee_id", "=", self.employee.id)])

    # Archivar

    def _archive(self, employee=None, user=None):
        employee = (employee or self.employee).with_context(no_wizard=True)
        if user:
            employee = employee.with_user(user)
        with freeze_time(TODAY):
            employee.action_archive()

    def test_archive_removes_future_days(self):
        self.config._apply_validation(MONDAY)
        self._request(TODAY + WEEK + (TUESDAY - MONDAY), state="requested")
        self._archive()
        self.assertEqual(self._days(), [MONDAY + n * WEEK for n in range(5)])
        self.assertEqual(self.config.wfh_state, "draft")
        self.assertFalse(self.config.wfh_generated_until)
        self.assertIn("Employee archived", self.config.message_ids[0].body)

    def test_archive_keeps_days_until_future_departure_date(self):
        self.config._apply_validation(MONDAY)
        self.employee.departure_date = TODAY + 2 * WEEK
        self._archive()
        self.assertEqual(self._days()[-1], TODAY + 2 * WEEK)

    def test_hr_officer_can_archive(self):
        """Quien archiva no necesita permisos sobre el teletrabajo del empleado."""
        user_hr = self._create_user("tt_hr", self.env.ref("hr.group_hr_user"))
        self.config._apply_validation(MONDAY)
        self._archive(user=user_hr)
        self.assertFalse(self.employee.active)
        self.assertEqual(self._days()[-1], TODAY)

    def test_reactivated_employee_needs_validation(self):
        self.config._apply_validation(MONDAY)
        self._archive()
        with freeze_time(TODAY):
            self.employee.action_unarchive()
        self.assertEqual(self._days()[-1], TODAY)
        self.assertEqual(self.config.wfh_state, "draft")
        with freeze_time(TODAY):
            self.config.with_user(self.user_manager).action_validate_wfh()
        self.assertGreater(self._days()[-1], TODAY + WEEK)

    def test_other_changes_keep_days(self):
        self.config._apply_validation(MONDAY)
        days = self._days()
        with freeze_time(TODAY):
            self.employee.write({"job_title": "Otro puesto", "active": True})
        self.assertEqual(self._days(), days)
        self.assertEqual(self.config.wfh_state, "validated")
