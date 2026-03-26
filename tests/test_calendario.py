from odoo.tests import TransactionCase
from odoo.fields import Date


class TestCalendario(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Test Employee",
            }
        )

    def test_01_create_calendario(self):
        """Test creating a telework calendar record."""
        calendario = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-04-01"),
                "state": "draft",
            }
        )
        self.assertEqual(calendario.state, "draft")
        self.assertEqual(calendario.employee_id, self.employee)

    def test_02_unique_constraint(self):
        """Test that an employee cannot have two records for the same date."""
        self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-04-01"),
            }
        )
        with self.assertRaises(Exception):  # Odoo raises IntegrityError or similar
            self.env["teletrabajo.calendario"].create(
                {
                    "employee_id": self.employee.id,
                    "date": Date.to_date("2026-04-01"),
                }
            )
