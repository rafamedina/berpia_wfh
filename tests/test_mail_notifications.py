from datetime import timedelta

from odoo.addons.mail.tests.common import MailCase
from odoo.tests import tagged

from .common import MONDAY, TeletrabajoCommon


@tagged("post_install", "-at_install")
class TestMailNotifications(TeletrabajoCommon, MailCase):
    def _run(self, record, user, action):
        with self.mock_mail_gateway():
            getattr(record.with_user(user), action)()
        return self._new_mails

    def test_01_requested_sends_email_to_manager(self):
        mails = self._run(self._request(), self.user_employee, "action_requested")
        self.assertEqual(mails.recipient_ids, self.user_manager.partner_id)
        self.assertIn(self.employee.name, mails.subject)

    def test_02_approved_sends_email_to_employee(self):
        mails = self._run(self._request(state="requested"), self.user_manager, "action_approve")
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)
        self.assertIn("2035", mails.subject)
        self.assertIn("aprobada", mails.subject)

    def test_03_rejected_sends_email_with_reason(self):
        record = self._request(state="requested", rejection_reason="No procede esa semana")
        mails = self._run(record, self.user_manager, "action_reject")
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)
        self.assertIn("2035", mails.subject)
        self.assertIn("rechazada", mails.subject)
        self.assertIn("No procede esa semana", mails.body_html)

    def test_04_base_records_no_email(self):
        with self.mock_mail_gateway():
            self.config.with_user(self.user_manager).action_validate_telework()
        self.assertFalse(self._new_mails)

    def test_05_approver_without_email(self):
        """Si quien aprueba no tiene email, el aviso sale en nombre de la compañía."""
        self.user_manager.partner_id.email = False
        self.env.company.email = "empresa@test.example"
        record = self._request(state="requested")
        mails = self._run(record, self.user_manager, "action_approve")
        self.assertEqual(record.state, "approved")
        self.assertIn("empresa@test.example", mails.email_from)
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)

    def test_06_missing_recipient_is_logged(self):
        self.employee.parent_id = False
        record = self._request()
        self.assertFalse(self._run(record, self.user_employee, "action_requested"))
        self.assertEqual(record.state, "requested")
        self.assertTrue(record.message_ids.filtered(lambda m: "No se ha enviado el aviso" in m.body))

    def test_07_missing_sender_is_logged(self):
        self.user_manager.partner_id.email = False
        self.env.company.partner_id.email = False
        self.env.company.alias_domain_id = False
        record = self._request(state="requested")
        self.assertFalse(self._run(record, self.user_manager, "action_approve"))
        self.assertEqual(record.state, "approved")
        self.assertTrue(record.message_ids.filtered(lambda m: "No se ha enviado el aviso" in m.body))

    def test_08_missing_template_does_not_block(self):
        self.env.ref("Teletrabajo2.mail_template_teletrabajo_approved").unlink()
        record = self._request(MONDAY + timedelta(days=1), state="requested")
        self.assertFalse(self._run(record, self.user_manager, "action_approve"))
        self.assertEqual(record.state, "approved")
