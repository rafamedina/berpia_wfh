from odoo.exceptions import AccessError
from odoo.fields import Date
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEmpleadoConfig(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Grupos
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_manager = cls.env.ref("Teletrabajo2.group_teletrabajo_manager")
        cls.group_admin = cls.env.ref("Teletrabajo2.group_teletrabajo_admin")

        # Usuarios
        cls.user_employee = cls.env["res.users"].create(
            {"name": "Empleado", "login": "emp_cfg", "groups_id": [(4, cls.group_user.id)]}
        )
        cls.user_other_employee = cls.env["res.users"].create(
            {"name": "Otro Empleado", "login": "emp_other", "groups_id": [(4, cls.group_user.id)]}
        )
        cls.user_manager = cls.env["res.users"].create(
            {"name": "Manager", "login": "mgr_cfg", "groups_id": [(4, cls.group_user.id), (4, cls.group_manager.id)]}
        )
        cls.user_admin = cls.env["res.users"].create(
            {"name": "Admin", "login": "admin_cfg", "groups_id": [(4, cls.group_user.id), (4, cls.group_admin.id)]}
        )

        # Empleados
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Empleado",
                "user_id": cls.user_employee.id,
                "parent_id": cls.env["hr.employee"].create({"name": "Manager Emp", "user_id": cls.user_manager.id}).id,
            }
        )
        cls.other_employee = cls.env["hr.employee"].create(
            {
                "name": "Otro Empleado",
                "user_id": cls.user_other_employee.id,
            }
        )

    def test_01_auto_creation(self):
        """La configuración se crea automáticamente al crear un empleado."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)])
        self.assertTrue(config, "Configuración no creada para el empleado")

    def test_02_privacy_user_access(self):
        """Un usuario normal solo ve su propia configuración."""
        config_own = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)])
        config_other = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.other_employee.id)])

        # Empleado ve su config
        search_own = (
            self.env["teletrabajo.empleado.config"].with_user(self.user_employee).search([("id", "=", config_own.id)])
        )
        self.assertTrue(search_own)

        # Empleado NO ve otra config
        search_other = (
            self.env["teletrabajo.empleado.config"].with_user(self.user_employee).search([("id", "=", config_other.id)])
        )
        self.assertFalse(search_other)

    def test_03_manager_access(self):
        """Un manager ve su equipo."""
        config_sub = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)])

        # Manager ve config del subordinado
        search_sub = (
            self.env["teletrabajo.empleado.config"].with_user(self.user_manager).search([("id", "=", config_sub.id)])
        )
        self.assertTrue(search_sub)

    def test_04_validate_creates_records(self):
        """Validar la configuración crea registros en el calendario."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)], limit=1)

        # Configurar 2 días
        config.with_user(self.user_manager).write(
            {
                "max_telework_days": 2,
                "telework_mon": True,
                "telework_tue": True,
            }
        )

        # Validar
        config.with_user(self.user_manager).action_validate_telework()
        self.assertEqual(config.telework_state, "validated")

        # Comprobar que hay registros creados
        count = self.env["teletrabajo.calendario"].search_count(
            [("employee_id", "=", self.employee.id), ("request_type", "=", "base")]
        )
        self.assertGreater(count, 0, "No se crearon registros base")

    def test_06_hr_hierarchy_access(self):
        """Un usuario que es responsable directo (HR hierarchy) puede editar sin tener el grupo de seguridad de manager."""
        # Quitamos el grupo de manager al usuario manager (que es el padre en HR)
        self.user_manager.write({"groups_id": [(3, self.group_manager.id)]})

        config_sub = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)], limit=1)

        # Debería poder leer y escribir gracias a la regla jerárquica
        config_sub.with_user(self.user_manager).write({"max_telework_days": 4})
        self.assertEqual(config_sub.max_telework_days, 4)

    def test_07_extra_days_consume_weekly_quota(self):
        """Los días 'extra' aprobados deben descontarse del cupo semanal al revalidar."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)], limit=1)
        # Max 1 día semanal, lunes como base
        config.with_user(self.user_manager).write(
            {
                "max_telework_days": 1,
                "telework_mon": True,
                "telework_tue": False,
            }
        )
        # Un día extra aprobado el martes de la misma semana (2026-05-05)
        self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-05-05"),
                "state": "approved",
                "request_type": "extra",
                "reason": "Extra puntual",
            }
        )
        config.with_user(self.user_manager).action_validate_telework(start_date_override=Date.to_date("2026-05-04"))
        # No debe existir un registro 'base' para el lunes 2026-05-04
        base_mon = self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee.id),
                ("date", "=", Date.to_date("2026-05-04")),
                ("request_type", "=", "base"),
            ]
        )
        self.assertFalse(base_mon, "El cupo semanal debe contar el día extra ya aprobado")
