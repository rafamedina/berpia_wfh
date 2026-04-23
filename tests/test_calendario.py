from odoo.exceptions import AccessError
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
            {"name": "Manager 1", "login": "mgr1", "groups_id": [(6, 0, [cls.group_manager.id])]}
        )

        # Empleados vinculados a los usuarios
        cls.employee_1 = cls.env["hr.employee"].create(
            {
                "name": "Empleado 1",
                "user_id": cls.user_employee_1.id,
            }
        )
        cls.employee_2 = cls.env["hr.employee"].create(
            {
                "name": "Empleado 2",
                "user_id": cls.user_employee_2.id,
                "parent_id": cls.employee_1.id,
            }
        )

        # Actualizar el manager con el usuario manager
        cls.employee_1.write({"user_id": cls.user_manager.id})

    def test_01_privacy_user_access(self):
        """Un empleado solo puede ver sus propios registros."""
        # Registro de Empleado 2 (subordinado)
        rec_emp2 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-05-01"),
            }
        )

        # Empleado 2 ve su propio registro
        self.assertTrue(rec_emp2.with_user(self.user_employee_2).read(["date"]))

        # Empleado 2 intenta ver un registro de su Manager (Mgr1)
        rec_mgr1 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-05-01"),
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
                }
            )

    def test_05_user_cannot_write_other(self):
        """Un empleado no puede editar el registro de otro empleado."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-06-01"),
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
            }
        )
        rec_emp1 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_1.id,
                "date": Date.to_date("2026-06-03"),
            }
        )
        search_res = (
            self.env["teletrabajo.calendario"].with_user(user_admin).search([("id", "in", [rec_emp2.id, rec_emp1.id])])
        )
        self.assertEqual(len(search_res), 2, "El admin debe ver todos los registros")

    def test_04_max_telework_days_constraint(self):
        """Test que valida que no se pueden poner más días base que el máximo permitido."""
        from odoo.exceptions import ValidationError

        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee_1.id)], limit=1)
        self.assertTrue(config, "La configuración debería haberse creado automáticamente")

        # Caso correcto: 2 días base, máximo 2
        config.write({"max_telework_days": 2, "telework_mon": True, "telework_tue": True, "telework_wed": False})

        # Caso incorrecto: Intentar poner 3 días base con máximo 2
        with self.assertRaises(ValidationError):
            config.write({"telework_wed": True})

    def test_08_display_approve_buttons(self):
        """Verifica que los botones de aprobación solo se muestran a quien corresponde."""
        # Solicitud de Empleado 2
        rec_emp2 = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee_2.id,
                "date": Date.to_date("2026-07-01"),
                "state": "requested",
            }
        )

        # Empleado 2 NO debe ver los botones de su propia solicitud
        self.assertFalse(
            rec_emp2.with_user(self.user_employee_2).display_approve_buttons,
            "El empleado no debería ver los botones de aprobación de su propia solicitud",
        )

        # Manager 1 (responsable de Empleado 2) DEBE ver los botones
        self.assertTrue(
            rec_emp2.with_user(self.user_manager).display_approve_buttons,
            "El manager debería ver los botones de aprobación de la solicitud de su subordinado",
        )

        # Admin DEBE ver los botones siempre
        group_admin = self.env.ref("Teletrabajo2.group_teletrabajo_admin")
        user_admin = self.env["res.users"].create(
            {"name": "Admin Test", "login": "admin_test2", "groups_id": [(6, 0, [group_admin.id])]}
        )
        self.assertTrue(
            rec_emp2.with_user(user_admin).display_approve_buttons,
            "El administrador siempre debería ver los botones de aprobación",
        )
