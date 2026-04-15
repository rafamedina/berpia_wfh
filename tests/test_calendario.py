from odoo.exceptions import AccessError
from odoo.fields import Date
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCalendario(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Categoría y Grupos
        cls.group_user = cls.env.ref("Teletrabajo2.group_teletrabajo_user")
        cls.group_manager = cls.env.ref("Teletrabajo2.group_teletrabajo_manager")

        # Usuarios
        cls.user_employee_1 = cls.env["res.users"].create(
            {"name": "Empleado 1", "login": "emp1", "groups_id": [(6, 0, [cls.group_user.id])]}
        )
        cls.user_employee_2 = cls.env["res.users"].create(
            {"name": "Empleado 2", "login": "emp2", "groups_id": [(6, 0, [cls.group_user.id])]}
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

    def test_04_max_telework_days_constraint(self):
        """Test que valida que no se pueden poner más días base que el máximo permitido."""
        from odoo.exceptions import ValidationError

        # Caso correcto: 2 días base, máximo 2
        self.employee_1.write(
            {"max_telework_days": 2, "telework_mon": True, "telework_tue": True, "telework_wed": False}
        )

        # Caso incorrecto: Intentar poner 3 días base con máximo 2
        with self.assertRaises(ValidationError):
            self.employee_1.write({"telework_wed": True})
