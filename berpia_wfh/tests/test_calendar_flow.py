"""Flujo de solicitudes: enviar, aprobar y denegar cada tipo."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import FRIDAY, MONDAY, THURSDAY, TUESDAY, WEDNESDAY, WEEK, WfhCommon


@tagged("post_install", "-at_install", "berpia_wfh")
class TestCalendarFlow(WfhCommon):
    def test_full_cycle(self):
        record = self._request().with_user(self.user_employee)
        record.action_requested()
        self.assertEqual(record.state, "requested")
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")

    def test_actions_respect_current_state(self):
        for state in ("requested", "approved", "rejected"):
            with (
                self.subTest(action="request", state=state),
                self.assertRaises(ValidationError),
            ):
                self._request(state=state).action_requested()
        for state in ("draft", "approved", "rejected"):
            record = self._request(state=state, rejection_reason="x").with_user(
                self.user_manager
            )
            with (
                self.subTest(action="approve", state=state),
                self.assertRaises(ValidationError),
            ):
                record.action_approve()
            with (
                self.subTest(action="reject", state=state),
                self.assertRaises(ValidationError),
            ):
                record.action_reject()
            record.sudo().unlink()

    def test_reject_requires_reason(self):
        with self.assertRaises(ValidationError):
            self._request(state="requested").with_user(
                self.user_manager
            ).action_reject()

    def test_processing_closes_own_activity(self):
        record = self._request(state="requested")
        record.activity_schedule(
            "mail.mail_activity_data_todo", user_id=self.user_manager.id
        )
        record.activity_schedule(
            "mail.mail_activity_data_todo", user_id=self.user_admin.id
        )
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.activity_ids.user_id, self.user_admin)

    def test_extra_day_can_exceed_weekly_limit(self):
        self._base_day(MONDAY)
        self._base_day(TUESDAY)
        extras = self._request(THURSDAY, state="requested") + self._request(
            FRIDAY, state="requested"
        )
        extras.with_user(self.user_manager).action_approve()
        self.assertEqual(
            self._days(state="approved"), [MONDAY, TUESDAY, THURSDAY, FRIDAY]
        )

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
        self._swap(target, state="requested").with_user(
            self.user_manager
        ).action_approve()
        self.assertEqual(self._days(state="approved"), [MONDAY, TUESDAY, WEDNESDAY])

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
        target = self.Calendar.search(
            [("employee_id", "=", self.employee.id), ("date", "=", MONDAY)]
        )
        record = self._swap(target, state="requested")
        self.config._apply_validation(MONDAY)
        self.assertEqual(record.swap_calendar_record_id, target)
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")

    def test_pattern_change_moves_base_day(self):
        self.config.write({"max_wfh_days": 1})
        self.config._apply_validation(MONDAY)
        record = self._request(
            WEDNESDAY, request_type="pattern_change", state="requested"
        )
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(record.state, "approved")
        self.assertEqual((self.config.wfh_mon, self.config.wfh_wed), (False, True))
        self.assertEqual(self.config.wfh_state, "validated")
        self.assertEqual(self._days()[:3], [MONDAY, WEDNESDAY, WEDNESDAY + WEEK])

    def test_pattern_change_keeps_other_base_days(self):
        self.config.write({"wfh_tue": True})
        self.config._apply_validation(MONDAY)
        record = self._request(
            THURSDAY,
            request_type="pattern_change",
            state="requested",
            day_to_replace_id=self.env.ref("berpia_wfh.weekday_0").id,
        )
        record.with_user(self.user_manager).action_approve()
        self.assertEqual(
            self._days()[:5],
            [MONDAY, TUESDAY, THURSDAY, TUESDAY + WEEK, THURSDAY + WEEK],
        )

    def test_pattern_change_rechecked_on_approval(self):
        record = self._request(
            WEDNESDAY, request_type="pattern_change", state="requested"
        )
        self.config.write({"wfh_mon": False})
        with self.assertRaises(ValidationError):
            record.with_user(self.user_manager).action_approve()
