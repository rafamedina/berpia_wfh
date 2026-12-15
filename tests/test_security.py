from datetime import timedelta

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import MONDAY, TeletrabajoCommon


@tagged("post_install", "-at_install")
class TestCalendarSecurity(TeletrabajoCommon):
    def _create_as_employee(self, context=None, **values):
        return (
            self.Calendar.with_user(self.user_employee)
            .with_context(**(context or {}))
            .create({"employee_id": self.employee.id, "date": MONDAY, "reason": "Motivo", **values})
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
        """Quien gestiona al empleado crea, mueve y corrige registros en cualquier estado."""
        for user in (self.user_manager, self.user_admin):
            record = self.Calendar.with_user(user).create(
                {"employee_id": self.employee.id, "date": MONDAY, "reason": "Motivo", "state": "approved"}
            )
            record.write({"date": MONDAY + timedelta(days=1)})
            record.write({"state": "draft"})
            self.assertEqual((record.state, record.date), ("draft", MONDAY + timedelta(days=1)))
            record.unlink()

    def test_manager_cannot_take_approved_day_from_team(self):
        record = self._request(state="approved").with_user(self.user_manager)
        with self.assertRaises(ValidationError):
            record.write({"employee_id": self.manager.id})

    def test_cannot_turn_request_into_base_day(self):
        with self.assertRaises(ValidationError):
            self._request().with_user(self.user_employee).write({"request_type": "base"})

    def test_employee_cannot_edit_resolved_request(self):
        for state in ("approved", "rejected"):
            record = self._request(state=state)
            for values in ({"date": MONDAY + timedelta(days=1)}, {"reason": "Otro"}, {"request_type": "swap"}):
                with self.subTest(state=state, values=values), self.assertRaises(ValidationError):
                    record.with_user(self.user_employee).write(values)
            record.unlink()

    def test_employee_edits_unresolved_request(self):
        for state in ("draft", "requested"):
            record = self._request(state=state).with_user(self.user_employee)
            record.write({"date": MONDAY + timedelta(days=1), "reason": "Otro"})
            self.assertEqual((record.state, record.reason), (state, "Otro"))
            record.unlink()

    def test_cannot_reassign_to_other_employee(self):
        with self.assertRaises(AccessError):
            self._request().with_user(self.user_employee).write({"employee_id": self.manager.id})

    def test_manager_can_reassign_within_team(self):
        record = self._request().with_user(self.user_manager)
        record.write({"employee_id": self.coworker.id})
        self.assertEqual(record.employee_id, self.coworker)

    def test_employee_cannot_write_rejection_reason(self):
        with self.assertRaises(ValidationError):
            self._request(state="requested").with_user(self.user_employee).write({"rejection_reason": "x"})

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
        record = self._request(state="requested", rejection_reason="x").with_user(self.user_employee)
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
                with self.subTest(user=user.login, action=action), self.assertRaises(AccessError):
                    getattr(record.with_user(user), action)()
        with self.assertRaises(AccessError):
            self._request(MONDAY + timedelta(days=1)).with_user(self.user_coworker).action_requested()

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
        foreign = self.env["hr.employee"].create({"name": "Ajeno", "company_id": company.id})
        record = self._request(employee=foreign)
        config = self._config(foreign)
        admin = self.user_admin
        self.assertFalse(self.Calendar.with_user(admin).search([("id", "=", record.id)]))
        self.assertFalse(self.Config.with_user(admin).search([("id", "=", config.id)]))
        admin.company_ids += company
        allowed = {"allowed_company_ids": admin.company_ids.ids}
        self.assertTrue(self.Calendar.with_user(admin).with_context(**allowed).search([("id", "=", record.id)]))
        self.assertTrue(self.Config.with_user(admin).with_context(**allowed).search([("id", "=", config.id)]))


@tagged("post_install", "-at_install")
class TestConfigSecurity(TeletrabajoCommon):
    def test_employee_cannot_validate(self):
        config = self.config.with_user(self.user_employee)
        with self.assertRaises(ValidationError):
            config.action_validate_telework()
        with self.assertRaises(ValidationError):
            config.write({"telework_state": "validated"})
        with self.assertRaises(ValidationError):
            config.write({"telework_tue": True, "telework_state": "validated"})

    def test_employee_change_requires_new_validation(self):
        self.config.telework_state = "validated"
        self.config.with_user(self.user_employee).write({"telework_mon": False, "telework_fri": True})
        self.assertEqual(self.config.telework_state, "draft")

    def test_employee_cannot_raise_limit(self):
        with self.assertRaises(ValidationError):
            self.config.with_user(self.user_employee).write({"max_telework_days": 7})

    def test_config_cannot_be_moved_to_other_employee(self):
        target = self.env["hr.employee"].create({"name": "Sin config"})
        self._config(target).unlink()
        with self.assertRaises(ValidationError):
            self.config.with_user(self.user_employee).write({"employee_id": target.id})

    def test_admin_can_change_config_employee(self):
        target = self.env["hr.employee"].create({"name": "Sin config"})
        self._config(target).unlink()
        self.config.with_user(self.user_admin).write({"employee_id": target.id})
        self.assertEqual(self.config.employee_id, target)

    def test_manager_group_handles_team_configs_but_not_own(self):
        self.user_manager.groups_id += self.env.ref("Teletrabajo2.group_teletrabajo_manager")
        Config = self.Config.with_user(self.user_manager)
        self.config.with_user(self.user_manager).unlink()
        self.assertTrue(Config.create({"employee_id": self.employee.id, "max_telework_days": 1}))
        own = self._config(self.manager)
        with self.assertRaises(AccessError):
            own.with_user(self.user_manager).unlink()
        own.unlink()
        with self.assertRaises(AccessError):
            Config.create({"employee_id": self.manager.id, "max_telework_days": 7})

    def test_employee_cannot_create_or_delete_configs(self):
        with self.assertRaises(AccessError):
            self.config.with_user(self.user_employee).unlink()
        self.config.unlink()
        with self.assertRaises(AccessError):
            self.Config.with_user(self.user_employee).create({"employee_id": self.employee.id, "max_telework_days": 7})

    def test_outsiders_cannot_validate(self):
        for user in (self.user_coworker, self.user_role):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.config.with_user(user).action_validate_telework()

    def test_edit_flags(self):
        expected = {
            self.user_employee: (False, True),
            self.user_manager: (True, True),
            self.user_admin: (True, True),
        }
        for user, flags in expected.items():
            config = self.config.with_user(user)
            with self.subTest(user=user.login):
                self.assertEqual((config.can_edit_telework_limit, config.can_edit_telework_days), flags)

    def test_days_locked_for_non_managers(self):
        """Quien lee la ficha sin ser dueño, responsable ni administrador no la edita."""
        reader = self._create_user("tt_reader")
        self.env["ir.rule"].create(
            {
                "name": "Lectura ampliada",
                "model_id": self.env["ir.model"]._get_id("teletrabajo.empleado.config"),
                "domain_force": "[(1, '=', 1)]",
                "groups": [(4, self.env.ref("base.group_user").id)],
            }
        )
        with self.assertRaises(ValidationError):
            self.config.with_user(reader).write({"telework_tue": True})

    def test_manager_edits_from_form(self):
        with Form(self.config.with_user(self.user_manager)) as form:
            form.max_telework_days = 3
        self.assertEqual(self.config.max_telework_days, 3)


@tagged("post_install", "-at_install")
class TestEmployeeConfigCreation(TeletrabajoCommon):
    def test_hr_officer_creates_employee(self):
        user_hr = self._create_user("tt_hr", self.env.ref("hr.group_hr_user"))
        employee = self.env["hr.employee"].with_user(user_hr).create({"name": "Nuevo"})
        self.assertTrue(self._config(employee))

    def test_config_button_opens_own_config(self):
        for record in (self.employee, self.env["hr.employee.public"].browse(self.employee.id)):
            action = record.with_user(self.user_employee).action_view_telework_config()
            self.assertEqual(action["res_id"], self.config.id)

    def test_config_button_recreates_missing_config_with_safe_defaults(self):
        self.config.unlink()
        public = self.env["hr.employee.public"].browse(self.employee.id).with_user(self.user_employee)
        public.with_context(
            default_max_telework_days=7, default_telework_state="validated"
        ).action_view_telework_config()
        config = self._config(self.employee)
        self.assertEqual((config.max_telework_days, config.telework_state), (0, "draft"))

    def test_config_button_denied_for_other_employee(self):
        self.config.unlink()
        public = self.env["hr.employee.public"].browse(self.employee.id)
        with self.assertRaises(AccessError):
            public.with_user(self.user_coworker).action_view_telework_config()
        self.assertFalse(self._config(self.employee))
