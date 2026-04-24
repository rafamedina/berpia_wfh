from odoo.fields import Date
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMailNotifications(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.group_user = cls.env.ref("base.group_user")
        cls.group_manager = cls.env.ref("Teletrabajo2.group_teletrabajo_manager")

        cls.user_employee = cls.env["res.users"].create(
            {"name": "Emp Mail", "login": "emp_mail", "email": "emp@test.com", "groups_id": [(4, cls.group_user.id)]}
        )
        cls.user_manager = cls.env["res.users"].create(
            {
                "name": "Mgr Mail",
                "login": "mgr_mail",
                "email": "mgr@test.com",
                "groups_id": [(4, cls.group_user.id), (4, cls.group_manager.id)],
            }
        )

        cls.employee_manager = cls.env["hr.employee"].create({"name": "Mgr Mail Emp", "user_id": cls.user_manager.id})
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Emp Mail Emp",
                "user_id": cls.user_employee.id,
                "work_email": "emp@test.com",
                "parent_id": cls.employee_manager.id,
            }
        )

    def _mails_for(self, record):
        return self.env["mail.mail"].search(
            [
                ("model", "=", "teletrabajo.calendario"),
                ("res_id", "=", record.id),
            ]
        )

    def test_01_requested_sends_email_to_manager(self):
        """action_requested envía correo al responsable del empleado."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-06-10"),
                "request_type": "extra",
                "reason": "Test notificacion",
            }
        )
        mails_before = len(self._mails_for(rec))
        rec.action_requested()
        mails_after = self._mails_for(rec)
        self.assertGreater(len(mails_after), mails_before, "Debe crearse al menos un mail.mail tras action_requested")
        mail = mails_after[0]
        self.assertIn("mgr@test.com", mail.email_to or "")

    def test_02_approved_sends_email_to_employee(self):
        """action_approve envía correo al empleado solicitante."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-06-11"),
                "request_type": "extra",
                "state": "requested",
                "reason": "Test aprobacion",
            }
        )
        mails_before = len(self._mails_for(rec))
        rec.with_user(self.user_manager).action_approve()
        mails_after = self._mails_for(rec)
        self.assertGreater(len(mails_after), mails_before, "Debe crearse al menos un mail.mail tras action_approve")
        mail = mails_after[0]
        self.assertIn("emp@test.com", mail.email_to or "")

    def test_03_rejected_sends_email_with_reason(self):
        """action_reject envía correo al empleado con el motivo de denegación."""
        rec = self.env["teletrabajo.calendario"].create(
            {
                "employee_id": self.employee.id,
                "date": Date.to_date("2026-06-12"),
                "request_type": "extra",
                "state": "requested",
                "reason": "Test rechazo",
                "rejection_reason": "No procede en esa semana",
            }
        )
        mails_before = len(self._mails_for(rec))
        rec.with_user(self.user_manager).action_reject()
        mails_after = self._mails_for(rec)
        self.assertGreater(len(mails_after), mails_before, "Debe crearse al menos un mail.mail tras action_reject")
        mail = mails_after[0]
        self.assertIn("emp@test.com", mail.email_to or "")
        self.assertIn("No procede en esa semana", mail.body_html or "")

    def test_04_base_records_no_email(self):
        """La validación masiva de config no dispara correos de notificación."""
        config = self.env["teletrabajo.empleado.config"].search([("employee_id", "=", self.employee.id)], limit=1)
        config.with_user(self.user_manager).write(
            {
                "max_telework_days": 1,
                "telework_mon": True,
            }
        )

        mails_before = self.env["mail.mail"].search_count(
            [
                ("model", "=", "teletrabajo.calendario"),
            ]
        )
        config.with_user(self.user_manager).action_validate_telework(start_date_override=Date.to_date("2026-07-06"))
        mails_after = self.env["mail.mail"].search_count(
            [
                ("model", "=", "teletrabajo.calendario"),
            ]
        )
        self.assertEqual(mails_before, mails_after, "La generación de registros base no debe enviar correos")
