"""Ficha del empleado: configuración automática y botones de teletrabajo."""

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import WfhCommon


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
