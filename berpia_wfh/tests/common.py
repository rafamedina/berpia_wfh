"""Usuarios, empleados y utilidades comunes a todos los tests."""

from datetime import date, timedelta

from odoo.tests import TransactionCase

# Lunes lejano: evita que los tests dependan de la fecha de ejecución.
MONDAY = date(2035, 3, 5)
TUESDAY, WEDNESDAY, THURSDAY, FRIDAY = (MONDAY + timedelta(days=n) for n in range(1, 5))
WEEK = timedelta(days=7)


class WfhCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Los textos se comprueban en inglés aunque el idioma por defecto de la base
        # sea otro (por ejemplo, si solo se ha cargado el español).
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Calendar = cls.env["berpia.wfh.calendar"]
        cls.Config = cls.env["berpia.wfh.employee.config"]
        cls.group_admin = cls.env.ref("berpia_wfh.group_wfh_admin")

        # El responsable no tiene el grupo "Responsable": le basta la jerarquía de RRHH.
        cls.user_manager = cls._create_user("tt_manager")
        cls.user_employee = cls._create_user("tt_employee")
        cls.user_coworker = cls._create_user("tt_coworker")
        cls.user_admin = cls._create_user("tt_admin", cls.group_admin)
        cls.user_role = cls._create_user("tt_role", wfh_role="admin")

        cls.manager = cls._create_employee(cls.user_manager)
        cls.employee = cls._create_employee(cls.user_employee, cls.manager)
        cls.coworker = cls._create_employee(cls.user_coworker, cls.manager)
        cls.role_employee = cls._create_employee(cls.user_role)

        cls.config = cls._config(cls.employee)
        cls.config.write({"max_wfh_days": 2, "wfh_mon": True})

    @classmethod
    def _create_user(cls, login, groups=None, **values):
        group_ids = cls.env.ref("base.group_user").ids + (groups.ids if groups else [])
        return (
            cls.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": login,
                    "login": login,
                    "email": f"{login}@test.example",
                    "groups_id": [(6, 0, group_ids)],
                    # Los textos se comprueban en inglés aunque la base tenga otros
                    # idiomas cargados.
                    "lang": "en_US",
                    **values,
                }
            )
        )

    @classmethod
    def _create_employee(cls, user, parent=None):
        return cls.env["hr.employee"].create(
            {
                "name": user.name,
                "user_id": user.id,
                "work_email": user.email,
                "parent_id": parent.id if parent else False,
            }
        )

    @classmethod
    def _config(cls, employee):
        return cls.Config.search([("employee_id", "=", employee.id)])

    def _request(self, day=MONDAY, employee=None, **values):
        """Crea una solicitud como superusuario, en el estado que pida el test."""
        return self.Calendar.create(
            {
                "employee_id": (employee or self.employee).id,
                "date": day,
                "reason": "Motivo",
                **values,
            }
        )

    def _swap(self, target, day=WEDNESDAY, **values):
        return self._request(
            day, request_type="swap", swap_calendar_record_id=target.id, **values
        )

    def _base_day(self, day):
        return self._request(day, request_type="base", state="approved")

    def _days(self, employee=None, **criteria):
        domain = [("employee_id", "=", (employee or self.employee).id)]
        domain += [(field, "=", value) for field, value in criteria.items()]
        return self.Calendar.search(domain, order="date").mapped("date")
