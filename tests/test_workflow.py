from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.service.model import _as_validation_error
from odoo.tests import tagged
from odoo.tools import mute_logger
from psycopg2 import IntegrityError

from .common import MONDAY, TeletrabajoCommon

TUESDAY, WEDNESDAY, THURSDAY, FRIDAY = (MONDAY + timedelta(days=n) for n in range(1, 5))
WEEK = timedelta(days=7)


@tagged("post_install", "-at_install")
class TestRequestWorkflow(TeletrabajoCommon):
    def _swap(self, target, day=WEDNESDAY, **values):
        return self._request(day, request_type="swap", swap_calendar_record_id=target.id, **values)

    def test_full_cycle(self):
        record = self._request().with_user(self.user_employee)
        record.action_requested()
        self.assertEqual(record.state, "requested")
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")

    def test_actions_respect_current_state(self):
        for state in ("requested", "approved", "rejected"):
            with self.subTest(action="request", state=state), self.assertRaises(ValidationError):
                self._request(state=state).action_requested()
        for state in ("draft", "approved", "rejected"):
            record = self._request(state=state, rejection_reason="x").with_user(self.user_manager)
            with self.subTest(action="approve", state=state), self.assertRaises(ValidationError):
                record.action_approve()
            with self.subTest(action="reject", state=state), self.assertRaises(ValidationError):
                record.action_reject()
            record.sudo().unlink()

    def test_reject_requires_reason(self):
        with self.assertRaises(ValidationError):
            self._request(state="requested").with_user(self.user_manager).action_reject()

    def test_request_requires_reason(self):
        with self.assertRaises(ValidationError):
            self._request(reason=False)

    def test_processing_closes_own_activity(self):
        record = self._request(state="requested")
        record.activity_schedule("mail.mail_activity_data_todo", user_id=self.user_manager.id)
        record.activity_schedule("mail.mail_activity_data_todo", user_id=self.user_admin.id)
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.activity_ids.user_id, self.user_admin)

    def test_extra_day_can_exceed_weekly_limit(self):
        self._base_day(MONDAY)
        self._base_day(TUESDAY)
        extras = self._request(THURSDAY, state="requested") + self._request(FRIDAY, state="requested")
        extras.with_user(self.user_manager).action_approve()
        self.assertEqual(self._days(state="approved"), [MONDAY, TUESDAY, THURSDAY, FRIDAY])

    def test_swap_replaces_day(self):
        target = self._base_day(MONDAY)
        self._base_day(TUESDAY)
        record = self._swap(target, state="requested")
        record.with_user(self.user_manager).action_approve()
        self.assertFalse(target.exists())
        self.assertEqual(self._days(state="approved"), [TUESDAY, WEDNESDAY])

    def test_swap_to_full_week_is_up_to_the_manager(self):
        target = self._base_day(MONDAY + WEEK)
        self._base_day(MONDAY)
        self._base_day(TUESDAY)
        self._swap(target, state="requested").with_user(self.user_manager).action_approve()
        self.assertEqual(self._days(state="approved"), [MONDAY, TUESDAY, WEDNESDAY])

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

    def test_swap_rechecked_on_request_and_approval(self):
        target = self._request(MONDAY, state="approved")
        draft = self._swap(target)
        requested = self._swap(target, day=THURSDAY, state="requested")
        target.state = "rejected"
        with self.assertRaises(ValidationError):
            draft.with_user(self.user_employee).action_requested()
        with self.assertRaises(ValidationError):
            requested.with_user(self.user_manager).action_approve()

    def test_pending_swap_survives_revalidation(self):
        self.config._apply_validation(MONDAY)
        target = self.Calendar.search([("employee_id", "=", self.employee.id), ("date", "=", MONDAY)])
        record = self._swap(target, state="requested")
        self.config._apply_validation(MONDAY)
        self.assertEqual(record.swap_calendar_record_id, target)
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")

    def test_pattern_change_moves_base_day(self):
        self.config.write({"max_telework_days": 1})
        self.config._apply_validation(MONDAY)
        record = self._request(WEDNESDAY, request_type="pattern_change", state="requested")
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")
        self.assertEqual((self.config.telework_mon, self.config.telework_wed), (False, True))
        self.assertEqual(self.config.telework_state, "validated")
        self.assertEqual(self._days()[:3], [MONDAY, WEDNESDAY, WEDNESDAY + WEEK])

    def test_pattern_change_keeps_other_base_days(self):
        self.config.write({"telework_tue": True})
        self.config._apply_validation(MONDAY)
        record = self._request(
            THURSDAY,
            request_type="pattern_change",
            state="requested",
            day_to_replace_id=self.env.ref("Teletrabajo2.weekday_0").id,
        )
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(self._days()[:5], [MONDAY, TUESDAY, THURSDAY, TUESDAY + WEEK, THURSDAY + WEEK])

    def test_pattern_change_validations(self):
        with self.assertRaises(ValidationError):  # martes no es día base
            self._request(request_type="pattern_change", day_to_replace_id=self.env.ref("Teletrabajo2.weekday_1").id)
        self.config.write({"telework_tue": True})
        with self.assertRaises(ValidationError):  # hay varios y no se indica cuál
            self._request(request_type="pattern_change")
        self.config.write({"telework_mon": False, "telework_tue": False})
        with self.assertRaises(ValidationError):  # sin días base
            self._request(request_type="pattern_change")

    def test_pattern_change_rechecked_on_approval(self):
        record = self._request(WEDNESDAY, request_type="pattern_change", state="requested")
        self.config.write({"telework_mon": False})
        with self.assertRaises(ValidationError):
            record.with_user(self.user_manager).action_approve()

    def test_duplicate_date_shows_friendly_message(self):
        self._request()
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError) as error, self.env.cr.savepoint():
            self.Calendar.with_user(self.user_employee).create(
                {"employee_id": self.employee.id, "date": str(MONDAY), "reason": "Duplicado"}
            )
        message = str(_as_validation_error(self.env, error.exception))
        self.assertIn("Ya existe un registro de teletrabajo para este empleado en esa fecha", message)

    def test_manager_follows_hierarchy(self):
        record = self._request()
        self.assertEqual(record.manager_id, self.manager)
        self.employee.parent_id = self.role_employee
        self.assertEqual(record.manager_id, self.role_employee)

    def test_calendar_style_by_state(self):
        """Mismo criterio que Ausencias: aprobado sólido, pendiente rayado, rechazado tachado."""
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
        self.assertEqual(record.with_context(show_date=True).display_name, MONDAY.strftime("%d/%m/%Y"))
        self.assertEqual(self.Calendar.new({}).with_context(show_date=True).display_name, False)
        self.assertEqual(record.manual_request_type, "extra")
        self.assertEqual(record.available_weekday_ids, self.env.ref("Teletrabajo2.weekday_0"))
        self.assertFalse(record.with_user(self.user_manager).can_edit_employee_id)
        self.assertTrue(record.with_user(self.user_admin).can_edit_employee_id)
        base = self._request(TUESDAY, request_type="base", reason=False)
        self.assertFalse(base.manual_request_type)
        base.manual_request_type = False
        self.assertEqual(base.request_type, "base")


@tagged("post_install", "-at_install")
class TestBaseCalendar(TeletrabajoCommon):
    def test_validation_is_idempotent(self):
        self.config._apply_validation(MONDAY)
        records = self.Calendar.search([("employee_id", "=", self.employee.id)])
        self.assertEqual(len(records), 53)
        self.config._apply_validation(MONDAY)
        self.assertEqual(self.Calendar.search([("employee_id", "=", self.employee.id)]), records)

    def test_validation_without_days_clears_future(self):
        self.config._apply_validation(MONDAY)
        self.config.write({"telework_mon": False})
        self.config._apply_validation(MONDAY + WEEK)
        self.assertEqual(self._days(), [MONDAY])

    def test_approved_swap_consumes_quota(self):
        self.config.write({"max_telework_days": 1})
        target = self._base_day(MONDAY)
        self._request(WEDNESDAY, request_type="swap", swap_calendar_record_id=target.id, state="approved")
        target.unlink()
        self.config._apply_validation(MONDAY)
        self.assertEqual(self._days(request_type="base")[0], MONDAY + WEEK)

    def test_validation_respects_existing_requests(self):
        self._request(MONDAY, state="rejected")
        self.config._apply_validation(MONDAY)
        self.assertEqual(self._days(request_type="base")[0], MONDAY + WEEK)

    def test_public_validation_starts_today(self):
        self.config.with_user(self.user_manager).action_validate_telework()
        self.assertEqual(self.config.telework_state, "validated")
        self.assertGreaterEqual(self._days()[0], fields.Date.context_today(self.config))

    def test_limits(self):
        with self.assertRaises(ValidationError):
            self.config.write({"max_telework_days": -1})
        with self.assertRaises(ValidationError):
            self.config.write({"max_telework_days": 0})
