"""Flujo de una solicitud de teletrabajo: enviar, aprobar, denegar y avisar por correo."""

from odoo import _, models
from odoo.exceptions import ValidationError

from .wfh_weekday import WEEKDAY_FIELDS, get_active_weekday_codes


class BerpiaWfhCalendar(models.Model):
    _inherit = "berpia.wfh.calendar"

    def action_requested(self):
        for rec in self:
            rec.check_access("write")
            if rec.state != "draft":
                raise ValidationError(_("Solo se pueden enviar solicitudes en borrador."))
            rec._check_swap_target()
            rec.sudo().state = "requested"
            rec._message_log(body=_("Solicitud de teletrabajo enviada para el día %s.") % rec.date)
            rec._send_notification_email("berpia_wfh.mail_template_wfh_requested")

    def action_approve(self):
        for rec in self:
            rec._check_can_process()
            # Las condiciones pueden haber cambiado desde que se creó la solicitud.
            rec._check_swap_target()
            rec._check_replacement_required()
            if rec.request_type == "swap":
                rec.sudo().swap_calendar_record_id.unlink()
            rec.sudo().state = "approved"
            if rec.request_type == "pattern_change":
                rec._apply_pattern_change()
            rec._send_notification_email("berpia_wfh.mail_template_wfh_approved")
            rec._close_own_activities()

    def action_reject(self):
        for rec in self:
            rec._check_can_process()
            if not rec.rejection_reason:
                raise ValidationError(_("Debes indicar un motivo de denegación antes de rechazar la solicitud."))
            rec.sudo().state = "rejected"
            rec._send_notification_email("berpia_wfh.mail_template_wfh_rejected")
            rec._close_own_activities()

    def _apply_pattern_change(self):
        """Sustituye el día base en la configuración y regenera el calendario desde la fecha solicitada."""
        self.ensure_one()
        config = self._get_wfh_config()
        old_code = self.day_to_replace_id.code or get_active_weekday_codes(config)[0]
        new_code = str(self.date.weekday())
        config.write({WEEKDAY_FIELDS[old_code]: False, WEEKDAY_FIELDS[new_code]: True})
        config._apply_validation(self.date)

    def _send_notification_email(self, template_xmlid):
        """Envía el aviso; si falta una dirección lo anota en la ficha, sin bloquear la acción."""
        self.ensure_one()
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if not template:
            return
        addresses = [template._render_field(field, self.ids)[self.id] for field in ("email_from", "email_to")]
        if not all(addresses):
            self._message_log(
                body=_("No se ha enviado el aviso por correo: falta el email del remitente o del destinatario.")
            )
            return
        self.with_context(
            mail_notify_force_send=True,
            mail_auto_subscribe_notify=False,
        ).message_post_with_source(
            template,
            subtype_xmlid="mail.mt_comment",
        )

    def _close_own_activities(self):
        activities = self.activity_ids.filtered(lambda activity: activity.user_id == self.env.user)
        activities.action_feedback(feedback=_("Procesado por el responsable."))
