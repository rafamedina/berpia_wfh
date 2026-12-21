"""Permisos sobre los días de teletrabajo, probados con usuarios reales."""

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import MONDAY, TUESDAY, WfhCommon


@tagged("post_install", "-at_install", "berpia_wfh")
class TestCalendarAccess(WfhCommon):
    def _create_as_employee(self, context=None, **values):
        return (
            self.Calendar.with_user(self.user_employee)
            .with_context(**(context or {}))
            .create(
                {
                    "employee_id": self.employee.id,
                    "date": MONDAY,
                    "reason": "Motivo",
                    **values,
                }
            )
        )

    def test_create_only_as_draft_request(self):
        self.assertEqual(self._create_as_employee().state, "draft")

    def test_cannot_create_approved(self):
        with self.assertRaises(ValidationError):
            self._create_as_employee(state="approved")

    def test_cannot_create_approved_through_context_default(self):
        with self.assertRaises(ValidationError):
            self._create_as_employee(context={"default_state": "approved"})

    def test_cannot_create_base_day(self):
        with self.assertRaises(ValidationError):
            self._create_as_employee(request_type="base")

    def test_employee_cannot_write_state(self):
        for state in ("draft", "requested", "rejected"):
            record = self._request(state=state)
            with self.subTest(state=state), self.assertRaises(ValidationError):
                record.with_user(self.user_employee).write({"state": "approved"})
            record.unlink()

    def test_manager_and_admin_keep_full_control(self):
        """Quien gestiona al empleado crea, mueve y corrige registros en cualquier
        estado.
        """
        for user in (self.user_manager, self.user_admin):
            record = self.Calendar.with_user(user).create(
                {
                    "employee_id": self.employee.id,
                    "date": MONDAY,
                    "reason": "Motivo",
                    "state": "approved",
                }
            )
            record.write({"date": TUESDAY})
            record.write({"state": "draft"})
            self.assertEqual((record.state, record.date), ("draft", TUESDAY))
            record.unlink()

    def test_manager_cannot_take_approved_day_from_team(self):
        record = self._request(state="approved").with_user(self.user_manager)
        with self.assertRaises(ValidationError):
            record.write({"employee_id": self.manager.id})

    def test_cannot_turn_request_into_base_day(self):
        with self.assertRaises(ValidationError):
            self._request().with_user(self.user_employee).write(
                {"request_type": "base"}
            )

    def test_employee_cannot_edit_resolved_request(self):
        for state in ("approved", "rejected"):
            record = self._request(state=state)
            for values in (
                {"date": TUESDAY},
                {"reason": "Otro"},
                {"request_type": "swap"},
            ):
                with (
                    self.subTest(state=state, values=values),
                    self.assertRaises(ValidationError),
                ):
                    record.with_user(self.user_employee).write(values)
            record.unlink()

    def test_employee_edits_unresolved_request(self):
        for state in ("draft", "requested"):
            record = self._request(state=state).with_user(self.user_employee)
            record.write({"date": TUESDAY, "reason": "Otro"})
            self.assertEqual((record.state, record.reason), (state, "Otro"))
            record.unlink()

    def test_cannot_reassign_to_other_employee(self):
        with self.assertRaises(AccessError):
            self._request().with_user(self.user_employee).write(
                {"employee_id": self.manager.id}
            )

    def test_manager_can_reassign_within_team(self):
        record = self._request().with_user(self.user_manager)
        record.write({"employee_id": self.coworker.id})
        self.assertEqual(record.employee_id, self.coworker)

    def test_employee_cannot_write_rejection_reason(self):
        with self.assertRaises(ValidationError):
            self._request(state="requested").with_user(self.user_employee).write(
                {"rejection_reason": "x"}
            )

    def test_employee_cannot_delete_approved_day(self):
        with self.assertRaises(ValidationError):
            self._request(state="approved").with_user(self.user_employee).unlink()

    def test_employee_can_delete_other_states(self):
        for state in ("draft", "requested", "rejected"):
            record = self._request(state=state)
            record.with_user(self.user_employee).unlink()
            self.assertFalse(record.exists())

    def test_manager_can_delete_approved_day(self):
        record = self._request(state="approved")
        record.with_user(self.user_manager).unlink()
        self.assertFalse(record.exists())

    def test_employee_cannot_approve_or_reject_own_request(self):
        record = self._request(state="requested", rejection_reason="x").with_user(
            self.user_employee
        )
        with self.assertRaises(ValidationError):
            record.action_approve()
        with self.assertRaises(ValidationError):
            record.action_reject()

    def test_being_your_own_manager_does_not_allow_self_approval(self):
        self.employee.parent_id = self.employee
        record = self._request(state="requested").with_user(self.user_employee)
        self.assertFalse(record.display_approve_buttons)
        with self.assertRaises(ValidationError):
            record.action_approve()

    def test_outsiders_cannot_act(self):
        record = self._request(state="requested", rejection_reason="x")
        for user in (self.user_coworker, self.user_role):
            for action in ("action_approve", "action_reject"):
                with (
                    self.subTest(user=user.login, action=action),
                    self.assertRaises(AccessError),
                ):
                    getattr(record.with_user(user), action)()
        with self.assertRaises(AccessError):
            self._request(TUESDAY).with_user(self.user_coworker).action_requested()

    def test_direct_manager_sees_buttons_without_group(self):
        record = self._request(state="requested").with_user(self.user_manager)
        arch = record.get_view(view_type="form")["arch"]
        self.assertIn("action_approve", arch)
        self.assertIn("action_reject", arch)
        self.assertTrue(record.display_approve_buttons)

    def test_employee_creates_request_from_form(self):
        """El formulario real funciona con las protecciones activas."""
        with Form(self.Calendar.with_user(self.user_employee)) as form:
            form.date = MONDAY
            form.reason = "Motivo"
        self.assertEqual(form.record.state, "draft")
        self.assertEqual(form.record.employee_id, self.employee)

    def test_manager_rejects_from_form(self):
        record = self._request(state="requested").with_user(self.user_manager)
        with Form(record) as form:
            form.rejection_reason = "No procede"
        record.action_reject()
        self.assertEqual(record.state, "rejected")

    def test_company_isolation(self):
        company = self.env["res.company"].create({"name": "Otra"})
        foreign = self.env["hr.employee"].create(
            {"name": "Ajeno", "company_id": company.id}
        )
        record = self._request(employee=foreign)
        config = self._config(foreign)
        admin = self.user_admin
        self.assertFalse(
            self.Calendar.with_user(admin).search([("id", "=", record.id)])
        )
        self.assertFalse(self.Config.with_user(admin).search([("id", "=", config.id)]))
        admin.company_ids += company
        allowed = {"allowed_company_ids": admin.company_ids.ids}
        self.assertTrue(
            self.Calendar.with_user(admin)
            .with_context(**allowed)
            .search([("id", "=", record.id)])
        )
        self.assertTrue(
            self.Config.with_user(admin)
            .with_context(**allowed)
            .search([("id", "=", config.id)])
        )

    def test_visibility(self):
        """El empleado ve lo suyo, el responsable lo suyo y lo de su equipo, y el
        administrador todo.
        """
        own, coworker, manager, outsider = (
            self._request(employee=employee)
            for employee in (
                self.employee,
                self.coworker,
                self.manager,
                self.role_employee,
            )
        )
        everything = own + coworker + manager + outsider
        expected = {
            self.user_employee: own,
            self.user_manager: own + coworker + manager,
            self.user_role: outsider,
            self.user_admin: everything,
        }
        for user, records in expected.items():
            with self.subTest(user=user.login):
                visible = self.Calendar.with_user(user).search(
                    [("id", "in", everything.ids)]
                )
                self.assertEqual(visible, records)

    def test_cannot_touch_other_employee(self):
        with self.assertRaises(AccessError):
            self._create_as_employee(employee_id=self.coworker.id)
        with self.assertRaises(AccessError):
            self._request(employee=self.coworker).with_user(self.user_employee).write(
                {"reason": "Otro"}
            )

    def test_role_admin_approves_own_request(self):
        record = self._request(
            employee=self.role_employee, state="requested"
        ).with_user(self.user_role)
        self.assertTrue(record.display_approve_buttons)
        record.action_approve()
        self.assertEqual(record.state, "approved")
