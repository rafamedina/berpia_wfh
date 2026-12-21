"""Día de teletrabajo: validaciones, campos calculados y vista calendario."""

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.service.model import _as_validation_error
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import MONDAY, TUESDAY, WEDNESDAY, WfhCommon


@tagged("post_install", "-at_install", "berpia_wfh")
class TestCalendar(WfhCommon):
    def test_request_requires_reason(self):
        with self.assertRaises(ValidationError):
            self._request(reason=False)

    def test_swap_rejects_foreign_day(self):
        target = self._request(employee=self.coworker, state="approved")
        with self.assertRaises(ValidationError):
            self.Calendar.with_user(self.user_employee).create(
                {
                    "employee_id": self.employee.id,
                    "date": WEDNESDAY,
                    "reason": "Motivo",
                    "request_type": "swap",
                    "swap_calendar_record_id": target.id,
                }
            )

    def test_swap_rejects_unapproved_or_missing_day(self):
        with self.assertRaises(ValidationError):
            self._swap(self._request(MONDAY))
        with self.assertRaises(ValidationError):
            self._swap(self.Calendar)

    def test_pattern_change_validations(self):
        with self.assertRaises(ValidationError):  # martes no es día base
            self._request(
                request_type="pattern_change",
                day_to_replace_id=self.env.ref("berpia_wfh.weekday_1").id,
            )
        self.config.write({"wfh_tue": True})
        with self.assertRaises(ValidationError):  # hay varios y no se indica cuál
            self._request(request_type="pattern_change")
        self.config.write({"wfh_mon": False, "wfh_tue": False})
        with self.assertRaises(ValidationError):  # sin días base
            self._request(request_type="pattern_change")

    def test_duplicate_date_shows_friendly_message(self):
        self._request()
        with (
            mute_logger("odoo.sql_db"),
            self.assertRaises(IntegrityError) as error,
            self.env.cr.savepoint(),
        ):
            self.Calendar.with_user(self.user_employee).create(
                {
                    "employee_id": self.employee.id,
                    "date": str(MONDAY),
                    "reason": "Duplicado",
                }
            )
        message = str(_as_validation_error(self.env, error.exception))
        self.assertIn(
            "A remote work record already exists for this employee on that date",
            message,
        )

    def test_manager_follows_hierarchy(self):
        record = self._request()
        self.assertEqual(record.manager_id, self.manager)
        self.employee.parent_id = self.role_employee
        self.assertEqual(record.manager_id, self.role_employee)

    def test_calendar_style_by_state(self):
        """Mismo criterio que Ausencias: aprobado sólido, pendiente rayado, rechazado
        tachado.
        """
        expected = {
            "draft": (True, False),
            "requested": (True, False),
            "approved": (False, False),
            "rejected": (False, True),
        }
        record = self._request()
        for state, style in expected.items():
            record.state = state
            with self.subTest(state=state):
                self.assertEqual((record.is_hatched, record.is_striked), style)

    def test_calendar_view_loads_style_fields(self):
        arch = self.Calendar.get_view(view_type="calendar")["arch"]
        self.assertIn('name="is_hatched"', arch)
        self.assertIn('name="is_striked"', arch)

    def test_computed_helpers(self):
        record = self._request(manual_request_type="extra")
        self.assertEqual(record.name, self.employee.name)
        self.assertEqual(record.display_name, self.employee.name)
        self.assertEqual(
            record.with_context(show_date=True).display_name,
            MONDAY.strftime("%d/%m/%Y"),
        )
        self.assertEqual(
            self.Calendar.new({}).with_context(show_date=True).display_name, False
        )
        self.assertEqual(record.manual_request_type, "extra")
        self.assertEqual(
            record.available_weekday_ids, self.env.ref("berpia_wfh.weekday_0")
        )
        self.assertFalse(record.with_user(self.user_manager).can_edit_employee_id)
        self.assertTrue(record.with_user(self.user_admin).can_edit_employee_id)
        base = self._request(TUESDAY, request_type="base", reason=False)
        self.assertFalse(base.manual_request_type)
        base.manual_request_type = False
        self.assertEqual(base.request_type, "base")
