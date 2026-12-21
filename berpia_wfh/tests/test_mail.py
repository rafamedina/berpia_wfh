"""Avisos por correo: remitente, destinatario, diseño, plantillas editadas y casos en
los que no se envían.
"""

from odoo.tests import tagged
from odoo.tools import mute_logger
from odoo.tools.safe_eval import safe_eval

from odoo.addons.mail.tests.common import MailCase

from .common import WfhCommon


@tagged("post_install", "-at_install", "berpia_wfh")
class TestMail(WfhCommon, MailCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.email = "empresa@test.example"
        cls.user_editor = cls._create_user(
            "tt_editor", cls.env.ref("mail.group_mail_template_editor")
        )
        cls.template = cls.env.ref("berpia_wfh.mail_template_wfh_approved")

    def _run(self, record, user, action):
        with self.mock_mail_gateway():
            getattr(record.with_user(user), action)()
        return self._new_mails

    def test_requested_sends_email_to_manager(self):
        mails = self._run(self._request(), self.user_employee, "action_requested")
        self.assertEqual(mails.recipient_ids, self.user_manager.partner_id)
        self.assertIn(self.employee.name, mails.subject)

    def test_approved_sends_email_to_employee(self):
        mails = self._run(
            self._request(state="requested"), self.user_manager, "action_approve"
        )
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)
        self.assertIn("2035", mails.subject)
        self.assertIn("approved", mails.subject)

    def test_rejected_sends_email_with_reason(self):
        record = self._request(
            state="requested", rejection_reason="No procede esa semana"
        )
        mails = self._run(record, self.user_manager, "action_reject")
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)
        self.assertIn("2035", mails.subject)
        self.assertIn("rejected", mails.subject)
        self.assertIn("No procede esa semana", mails.body_html)

    def test_base_records_no_email(self):
        with self.mock_mail_gateway():
            self.config.with_user(self.user_manager).action_validate_wfh()
        self.assertFalse(self._new_mails)

    def test_sender_is_the_company(self):
        mails = self._run(
            self._request(state="requested"), self.user_manager, "action_approve"
        )
        self.assertIn("empresa@test.example", mails.email_from)

    def test_approver_without_email(self):
        self.user_manager.partner_id.email = False
        record = self._request(state="requested")
        mails = self._run(record, self.user_manager, "action_approve")
        self.assertEqual(record.state, "approved")
        self.assertEqual(mails.recipient_ids, self.user_employee.partner_id)

    def test_layout(self):
        mails = self._run(self._request(), self.user_employee, "action_requested")
        self.assertTrue(mails.subject.startswith("[Remote Work] "))
        self.assertIn("Kind regards", mails.body_html)
        self.assertIn(self.env.company.name, mails.body_html)
        self.assertIn("View in Berpia", mails.body_html)
        self.assertNotIn("Powered by", mails.body_html)

    def test_message_stays_in_the_record(self):
        record = self._request()
        self._run(record, self.user_employee, "action_requested")
        message = record.message_ids.filtered(
            lambda m: "New remote work request" in (m.subject or "")
        )
        self.assertIn("Reason", message.body)

    # Plantillas editables

    def test_updates_keep_edited_templates(self):
        for name in ("requested", "approved", "rejected"):
            data = self.env["ir.model.data"].search(
                [
                    ("module", "=", "berpia_wfh"),
                    ("name", "=", f"mail_template_wfh_{name}"),
                ]
            )
            self.assertTrue(data.noupdate, name)

    def test_only_template_editors_see_the_menu(self):
        action = self.env.ref("berpia_wfh.action_wfh_mail_templates")
        templates = (
            self.env["mail.template"]
            .with_user(self.user_editor)
            .search(safe_eval(action.domain))
        )
        self.assertEqual(len(templates), 3)
        self.assertIn(self.template, templates)
        menu = self.env.ref("berpia_wfh.menu_wfh_mail_templates")
        self.assertIn(menu.id, menu.with_user(self.user_editor)._visible_menu_ids())
        for user in (self.user_admin, self.user_employee):
            self.assertNotIn(menu.id, menu.with_user(user)._visible_menu_ids())

    def test_edited_template_is_used(self):
        self.template.with_user(self.user_editor).write(
            {
                "subject": "Vale, {{ object.employee_id.name }}",
                "body_html": "<p>Texto del cliente</p>",
            }
        )
        mails = self._run(
            self._request(state="requested"), self.user_manager, "action_approve"
        )
        self.assertEqual(mails.subject, f"Vale, {self.employee.name}")
        self.assertIn("Texto del cliente", mails.body_html)

    def test_broken_template_is_restored_and_sent(self):
        original = self.template.subject
        broken = {
            "subject": "{{ object.no_existe }}",
            "body_html": "<p><t t-out='object.no_existe'/></p>",
            "email_to": "{{ object.no_existe }}",
        }
        for field, value in broken.items():
            with (
                self.subTest(field=field),
                mute_logger(
                    "odoo.addons.mail.models.mail_render_mixin",
                    "odoo.addons.berpia_wfh.models.wfh_calendar_mail",
                ),
            ):
                self.template.with_user(self.user_editor).write({field: value})
                record = self._request(state="requested")
                mails = self._run(record, self.user_manager, "action_approve")
                self.assertEqual(record.state, "approved")
                self.assertEqual(self.template.subject, original)
                sent = mails.filtered(
                    lambda m: m.recipient_ids == self.user_employee.partner_id
                )
                self.assertIn("has been approved", sent.subject)
                for user in (self.user_admin, self.user_editor):
                    warning = mails.filtered(
                        lambda m, user=user: user.partner_id in m.recipient_ids
                    )
                    self.assertIn(self.template.name, warning.subject)
                record.unlink()

    def test_missing_recipient_is_logged(self):
        self.employee.parent_id = False
        record = self._request()
        self.assertFalse(self._run(record, self.user_employee, "action_requested"))
        self.assertEqual(record.state, "requested")
        self.assertTrue(
            record.message_ids.filtered(
                lambda m: "The email notification was not sent" in m.body
            )
        )

    def test_missing_sender_is_logged(self):
        self.user_manager.partner_id.email = False
        self.env.company.partner_id.email = False
        self.env.company.alias_domain_id = False
        record = self._request(state="requested")
        self.assertFalse(self._run(record, self.user_manager, "action_approve"))
        self.assertEqual(record.state, "approved")
        self.assertTrue(
            record.message_ids.filtered(
                lambda m: "The email notification was not sent" in m.body
            )
        )

    def test_missing_template_does_not_block(self):
        self.env.ref("berpia_wfh.mail_template_wfh_approved").unlink()
        record = self._request(state="requested")
        self.assertFalse(self._run(record, self.user_manager, "action_approve"))
        self.assertEqual(record.state, "approved")
        self.assertTrue(
            record.message_ids.filtered(
                lambda m: "The email notification was not sent" in m.body
            )
        )
