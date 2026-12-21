"""Configuración por empleado: límites, generación de días base y permisos."""

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import MONDAY, TUESDAY, WEDNESDAY, WEEK, WfhCommon


@tagged("post_install", "-at_install", "berpia_wfh")
class TestEmployeeConfig(WfhCommon):
    def test_limits(self):
        with self.assertRaises(ValidationError):
            self.config.write({"max_wfh_days": -1})
        with self.assertRaises(ValidationError):
            self.config.write({"max_wfh_days": 0})

    def test_validation_is_idempotent(self):
        self.config._apply_validation(MONDAY)
        records = self.Calendar.search([("employee_id", "=", self.employee.id)])
        self.assertEqual(len(records), 53)
        self.config._apply_validation(MONDAY)
        self.assertEqual(
            self.Calendar.search([("employee_id", "=", self.employee.id)]), records
        )

    def test_validation_without_days_clears_future(self):
        self.config._apply_validation(MONDAY)
        self.config.write({"wfh_mon": False})
        self.config._apply_validation(MONDAY + WEEK)
        self.assertEqual(self._days(), [MONDAY])

    def test_approved_swap_consumes_quota(self):
        self.config.write({"max_wfh_days": 1})
        target = self._base_day(MONDAY)
        self._request(
            WEDNESDAY,
            request_type="swap",
            swap_calendar_record_id=target.id,
            state="approved",
        )
        target.unlink()
        self.config._apply_validation(MONDAY)
        self.assertEqual(self._days(request_type="base")[0], MONDAY + WEEK)

    def test_validation_respects_existing_requests(self):
        self._request(MONDAY, state="rejected")
        self.config._apply_validation(MONDAY)
        self.assertEqual(self._days(request_type="base")[0], MONDAY + WEEK)

    def test_public_validation_starts_today(self):
        self.config.with_user(self.user_manager).action_validate_wfh()
        self.assertEqual(self.config.wfh_state, "validated")
        self.assertGreaterEqual(self._days()[0], fields.Date.context_today(self.config))

    def test_extra_day_keeps_base_days(self):
        """Un día extra aprobado no quita el día base de esa semana al validar."""
        self.config.write({"max_wfh_days": 1})
        self._request(TUESDAY, state="approved")
        self.config._apply_validation(MONDAY)
        self.assertEqual(self._days()[:2], [MONDAY, TUESDAY])


@tagged("post_install", "-at_install", "berpia_wfh")
class TestEmployeeConfigAccess(WfhCommon):
    def test_employee_cannot_validate(self):
        config = self.config.with_user(self.user_employee)
        with self.assertRaises(ValidationError):
            config.action_validate_wfh()
        with self.assertRaises(ValidationError):
            config.write({"wfh_state": "validated"})
        with self.assertRaises(ValidationError):
            config.write({"wfh_tue": True, "wfh_state": "validated"})

    def test_employee_change_requires_new_validation(self):
        self.config.wfh_state = "validated"
        self.config.with_user(self.user_employee).write(
            {"wfh_mon": False, "wfh_fri": True}
        )
        self.assertEqual(self.config.wfh_state, "draft")

    def test_employee_cannot_raise_limit(self):
        with self.assertRaises(ValidationError):
            self.config.with_user(self.user_employee).write({"max_wfh_days": 7})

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
        self.user_manager.groups_id += self.env.ref("berpia_wfh.group_wfh_manager")
        Config = self.Config.with_user(self.user_manager)
        self.config.with_user(self.user_manager).unlink()
        self.assertTrue(
            Config.create({"employee_id": self.employee.id, "max_wfh_days": 1})
        )
        own = self._config(self.manager)
        with self.assertRaises(AccessError):
            own.with_user(self.user_manager).unlink()
        own.unlink()
        with self.assertRaises(AccessError):
            Config.create({"employee_id": self.manager.id, "max_wfh_days": 7})

    def test_employee_cannot_create_or_delete_configs(self):
        with self.assertRaises(AccessError):
            self.config.with_user(self.user_employee).unlink()
        self.config.unlink()
        with self.assertRaises(AccessError):
            self.Config.with_user(self.user_employee).create(
                {"employee_id": self.employee.id, "max_wfh_days": 7}
            )

    def test_outsiders_cannot_validate(self):
        for user in (self.user_coworker, self.user_role):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.config.with_user(user).action_validate_wfh()

    def test_edit_flags(self):
        expected = {
            self.user_employee: (False, True),
            self.user_manager: (True, True),
            self.user_admin: (True, True),
        }
        for user, flags in expected.items():
            config = self.config.with_user(user)
            with self.subTest(user=user.login):
                self.assertEqual(
                    (config.can_edit_wfh_limit, config.can_edit_wfh_days), flags
                )

    def test_days_locked_for_non_managers(self):
        """Sin ser dueño, responsable ni administrador, se lee la ficha pero no se
        edita.
        """
        reader = self._create_user("tt_reader")
        self.env["ir.rule"].create(
            {
                "name": "Lectura ampliada",
                "model_id": self.env["ir.model"]._get_id("berpia.wfh.employee.config"),
                "domain_force": "[(1, '=', 1)]",
                "groups": [(4, self.env.ref("base.group_user").id)],
            }
        )
        with self.assertRaises(ValidationError):
            self.config.with_user(reader).write({"wfh_tue": True})

    def test_manager_edits_from_form(self):
        with Form(self.config.with_user(self.user_manager)) as form:
            form.max_wfh_days = 3
        self.assertEqual(self.config.max_wfh_days, 3)

    def test_visibility(self):
        configs = (
            self.config + self._config(self.coworker) + self._config(self.role_employee)
        )
        expected = {
            self.user_employee: self.config,
            self.user_manager: self.config + self._config(self.coworker),
            self.user_admin: configs,
        }
        for user, records in expected.items():
            with self.subTest(user=user.login):
                self.assertEqual(
                    self.Config.with_user(user).search([("id", "in", configs.ids)]),
                    records,
                )

    def test_role_admin_validates_own_config(self):
        config = self._config(self.role_employee).with_user(self.user_role)
        config.write({"max_wfh_days": 1, "wfh_mon": True})
        config.action_validate_wfh()
        self.assertEqual(config.wfh_state, "validated")
