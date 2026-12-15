from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Date
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCalendario(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Categoría y Grupos
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_manager = cls.env.ref("Teletrabajo2.group_teletrabajo_manager")

        # Usuarios
        cls.user_employee_1 = cls.env["res.users"].create(
            {"name": "Empleado 1", "login": "emp1", "groups_id": [(4, cls.group_user.id)]}
        )
        cls.user_employee_2 = cls.env["res.users"].create(
            {"name": "Empleado 2", "login": "emp2", "groups_id": [(4, cls.group_user.id)]}
        )
        cls.user_manager = cls.env["res.users"].create(
            {"name": "Manager 1", "login": "mgr1", "groups_id": [(4, cls.group_user.id), (4, cls.group_manager.id)]}
        )

        # Empleados vinculados a los usuarios
        cls.employee_1 = cls.env["hr.employee"].create(
            {
                "name": "Empleado 1",
                "user_id": cls.user_manager.id,
            }
        )
        cls.employee_2 = cls.env["hr.employee"].create(
            {
                "name": "Empleado 2",
                "user_id": cls.user_employee_2.id,
                "parent_id": cls.employee_1.id,
            }
        )

    def test_01_privacy_user_access(self):
        """Un empleado solo puede ver sus propios registros."""
        # Registro de Empleado 2 (subordinado)
        rec_emp2 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-05-01"),
                "reason": "Test reason",
            }
        )

        # Empleado 2 ve su propio registro
        self.assertTrue(rec_emp2.with_user(self.user_employee_2).read(["date"]))

        # Empleado 2 intenta ver un registro de su Manager (Mgr1)
        rec_mgr1 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-05-01"),
                "reason": "Test reason manager",
            }
        )

        # Debería fallar o no devolver resultados en búsqueda
        search_res = (
            self.env["teletrabajo.calendario"].with_user(self.user_employee_2).search([("id", "=", rec_mgr1.id)])
        )
        self.assertFalse(search_res, "Un empleado no debería ver el registro de su manager")

    def test_02_privacy_manager_access(self):
        """Un manager ve sus registros y los de sus subordinados."""
        self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-05-02"),
                "reason": "Test reason 02",
            }
        )

        # Manager busca registros
        search_res = (
            self.env["teletrabajo.calendario"]
            .with_user(self.user_manager)
            .search([("employee_id", "=", self.employee_2.id)])
        )
        self.assertTrue(search_res, "El manager debería poder ver los registros de sus subordinados")

    def test_03_create_restriction(self):
        """Un empleado no puede crear registros para otros empleados."""
        with self.assertRaises(AccessError):
            self.env["teletrabajo.calendario"].with_user(self.user_employee_2).create(
                {
                    "employee_id": self.employee_1.id,
                    "date": Date.to_date("2026-05-03"),
                    "reason": "Unauthorized create attempt",
                }
            )

    def test_04_max_telework_days_constraint(self):
        """Test que valida que no se pueden poner más días base que el máximo permitido."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee_1.id)], limit=1)
        self.assertTrue(config, "La configuración debería haberse creado automáticamente")

        # Caso correcto: 2 días base, máximo 2
        config.write({"max_telework_days": 2, "telework_mon": True, "telework_tue": True, "telework_wed": False})

        # Caso incorrecto: Intentar poner 3 días base con máximo 2
        with self.assertRaises(ValidationError):
            config.write({"telework_wed": True})

    def test_05_user_cannot_write_other(self):
        """Un empleado no puede editar el registro de otro empleado."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-06-01"),
                "reason": "Test 05 reason",
            }
        )
        with self.assertRaises(AccessError):
            rec.with_user(self.user_employee_2).write({"reason": "acceso indebido"})

    def test_06_manager_scope_boundary(self):
        """Un manager no puede ver registros de empleados fuera de su equipo."""
        # Empleado 3 sin relación con el manager
        user_emp3 = self.env["res.users"].create(
            {"name": "Empleado 3", "login": "emp3", "groups_id": [(4, self.group_user.id)]}
        )
        employee_3 = self.env["hr.employee"].create({"name": "Empleado 3", "user_id": user_emp3.id})
        rec_emp3 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": employee_3.id,
                "date": Date.to_date("2026-06-02"),
                "reason": "Team boundary test",
            }
        )
        search_res = self.env["teletrabajo.calendario"].with_user(self.user_manager).search([("id", "=", rec_emp3.id)])
        self.assertFalse(search_res, "El manager no debería ver registros fuera de su equipo")

    def test_07_admin_sees_all(self):
        """El administrador ve todos los registros sin restricción."""
        group_admin = self.env.ref("Teletrabajo2.group_teletrabajo_admin")
        user_admin = self.env["res.users"].create(
            {"name": "Admin Test", "login": "admin_test", "groups_id": [(6, 0, [group_admin.id])]}
        )
        rec_emp2 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-06-03"),
                "reason": "Admin view test 1",
            }
        )
        rec_emp1 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-06-03"),
                "reason": "Admin view test 2",
            }
        )
        search_res = (
            self.env["teletrabajo.calendario"].with_user(user_admin).search([("id", "in", [rec_emp2.id, rec_emp1.id])])
        )
        self.assertEqual(len(search_res), 2, "El admin debe ver todos los registros")

    def test_08_display_approve_buttons(self):
        """Verifica que los botones de aprobación solo se muestran a quien corresponde."""
        # Solicitud de Empleado 2
        rec_emp2 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-07-01"),
                "state": "requested",
                "reason": "Buttons display test",
            }
        )

        # Empleado 2 NO debe ver los botones de su propia solicitud
        self.assertFalse(
            rec_emp2.with_user(self.user_employee_2).display_approve_buttons,
            "El empleado no debería ver los botones de aprobación de su propia solicitud",
        )

        # En Odoo 17+ el cache es global por cursor: invalidar antes de cambiar de usuario
        rec_emp2.invalidate_recordset(["display_approve_buttons"])

        # Manager 1 (responsable de Empleado 2) DEBE ver los botones
        rec_as_manager = rec_emp2.with_user(self.user_manager)
        self.assertTrue(
            rec_as_manager.display_approve_buttons,
            "El manager debería ver los botones de aprobación de la solicitud de su subordinado",
        )

        # Admin DEBE ver los botones siempre
        group_admin = self.env.ref("Teletrabajo2.group_teletrabajo_admin")
        user_admin = self.env["res.users"].create(
            {"name": "Admin Test", "login": "admin_test2", "groups_id": [(4, self.group_user.id), (4, group_admin.id)]}
        )
        self.assertTrue(
            rec_emp2.with_user(user_admin).display_approve_buttons,
            "El administrador siempre debería ver los botones de aprobación",
        )

    def test_09_teletrabajo_role_admin_self_approve(self):
        """Un usuario con rol 'admin' de teletrabajo puede aprobar su propia solicitud."""
        # Crear usuario con rol admin
        user_admin_role = self.env["res.users"].create(
            {
                "name": "Admin Role",
                "login": "admin_role",
                "groups_id": [(4, self.group_user.id)],
                "teletrabajo_role": "admin",
            }
        )
        employee = self.env["hr.employee"].create(
            {
                "name": "Admin Role Employee",
                "user_id": user_admin_role.id,
            }
        )

        # Crear solicitud
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": employee.id,
                "date": Date.to_date("2026-08-01"),
                "state": "requested",
                "reason": "Self approval test",
            }
        )

        self.env["teletrabajo.empleado.config"].search([("employee_id", "=", employee.id)]).max_telework_days = 1

        # El usuario con rol admin debería poder aprobarse a sí mismo sin error
        rec.with_user(user_admin_role).action_approve()
        self.assertEqual(rec.state, "approved", "El usuario con rol admin debería poder aprobar su propia solicitud")

    def test_10_sin_rol_no_self_approve(self):
        """Un usuario normal sin rol ni grupo admin no puede aprobar su propia solicitud."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-08-02"),
                "state": "requested",
                "reason": "Normal user self approval test",
            }
        )

        # Debería lanzar ValidationError
        with self.assertRaises(ValidationError):
            rec.with_user(self.user_employee_2).action_approve()

    def test_11_teletrabajo_role_admin_self_validate(self):
        """Un usuario con rol 'admin' de teletrabajo puede validar su propia configuración."""
        # Usuario con rol admin
        user_admin_role = self.env["res.users"].create(
            {
                "name": "Admin Role Config",
                "login": "admin_role_config",
                "groups_id": [(4, self.group_user.id)],
                "teletrabajo_role": "admin",
            }
        )
        employee = self.env["hr.employee"].create(
            {
                "name": "Admin Role Config Employee",
                "user_id": user_admin_role.id,
            }
        )

        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", employee.id)], limit=1)
        config.write(
            {
                "max_telework_days": 2,
                "telework_mon": True,
            }
        )

        # Validar configuración propia
        config.with_user(user_admin_role).action_validate_telework()
        self.assertEqual(
            config.telework_state, "validated", "El usuario con rol admin debería poder validar su propia configuración"
        )

    def test_12_telework_count_and_action(self):
        """Compute telework_count y acción abren el calendario del empleado."""
        self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-09-01"),
                "reason": "count test",
            }
        )
        self.assertEqual(self.employee_2.telework_count, 1)
        action = self.employee_2.action_view_telework_calendar()
        self.assertEqual(action["res_model"], "teletrabajo.calendario")
        self.assertIn(("employee_id", "=", self.employee_2.id), action["domain"])

    def test_13_action_view_telework_config_autocreates(self):
        """Si no hay config, action_view_telework_config la crea."""
        emp = self.env["hr.employee"].create({"name": "SinConfig"})
        self.env["teletrabajo.empleado.config"].search([("employee_id", "=", emp.id)]).unlink()
        action = emp.action_view_telework_config()
        self.assertTrue(action["res_id"])
        self.assertTrue(self.env["teletrabajo.empleado.config"].browse(action["res_id"]).exists())

    def test_14_pattern_change_swaps_base_day(self):
        """Aprobar un pattern_change intercambia el día base activo."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee_2.id)], limit=1)
        config.write({"max_telework_days": 1, "telework_mon": True})
        # Solicitud para pasar de lunes a miércoles a partir de 2026-10-07 (mie)
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-10-07"),
                "state": "requested",
                "request_type": "pattern_change",
                "reason": "Move to Wednesday",
            }
        )
        rec.with_user(self.user_manager).action_approve()
        self.assertFalse(config.telework_mon, "Lunes debe desactivarse")
        self.assertTrue(config.telework_wed, "Miércoles debe activarse")
