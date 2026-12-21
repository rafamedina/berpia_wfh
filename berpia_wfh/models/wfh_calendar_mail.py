"""Avisos por correo del flujo de teletrabajo.

Asunto, textos, remitente y destinatario se definen en plantillas que el cliente puede
editar.
Si una edición rompe la plantilla, se restaura la original para que el aviso salga
igualmente.
"""

import logging

from markupsafe import Markup

from odoo import _, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


# El modelo se reparte por temas en varios ficheros a propósito (ver wfh_calendar.py).
# pylint: disable=consider-merging-classes-inherited
class BerpiaWfhCalendar(models.Model):
    _inherit = "berpia.wfh.calendar"

    def _send_notification_email(self, template_xmlid):
        """Publica el aviso en la ficha y lo envía; si no es posible, lo anota sin
        bloquear la acción.
        """
        self.ensure_one()
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if not template:
            self._message_log(
                body=_(
                    "The email notification was not sent: the template no longer "
                    "exists."
                )
            )
            return
        values = self._render_notification(template)
        if not (values["email_from"] and values["email_to"]):
            self._message_log(
                body=_(
                    "The email notification was not sent: the sender or recipient "
                    "email is missing."
                )
            )
            return
        self.message_post_with_source(template, subtype_xmlid="mail.mt_comment")

    def _render_notification(self, template):
        """Genera el aviso para comprobar la plantilla antes de enviarla; si está rota,
        la restaura.
        """
        try:
            return self._render_template_fields(template)
        except UserError as error:
            _logger.warning(
                "Plantilla de correo rota, se restaura la original: %s", template.name
            )
            editor = template.write_uid
            template.sudo().reset_template()
            self._notify_template_restored(template, editor, error)
            return self._render_template_fields(template)

    def _render_template_fields(self, template):
        names = ("subject", "body_html", "email_from", "email_to")
        return {name: template._render_field(name, self.ids)[self.id] for name in names}

    def _notify_template_restored(self, template, editor, error):
        """Avisa a los administradores de teletrabajo y a quien editó la plantilla."""
        users = self.env.ref("berpia_wfh.group_wfh_admin").sudo().users | editor
        body = Markup("<p>%s</p><p><code>%s</code></p>") % (
            _(
                'The template "%s" had an error and the original was restored so the '
                "notification could be sent. "
                "Fix the error before editing it again.",
                template.name,
            ),
            error,
        )
        self.env["mail.thread"].sudo().with_context(
            mail_notify_author=True
        ).message_notify(
            partner_ids=users.partner_id.ids,
            subject=_("Email template restored: %s", template.name),
            body=body,
        )
