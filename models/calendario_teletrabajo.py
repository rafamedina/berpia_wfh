from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .weekday_utils import CODE_TO_FIELD, get_active_weekday_codes

# Campos que solo cambian mediante las acciones del flujo o por cálculo.
FLOW_FIELDS = {"state", "manager_id"}

# Contenido de la solicitud: editable únicamente en borrador.
REQUEST_FIELDS = {
    "employee_id",
    "date",
    "request_type",
    "manual_request_type",
    "reason",
    "day_to_replace_id",
    "swap_calendar_record_id",
}


class TeletrabajoWeekday(models.Model):
    _name = "teletrabajo.weekday"
    _description = "Día de la Semana"
    _order = "code"

    name = fields.Char(string="Día", required=True)
    code = fields.Char(string="Código", required=True, help="0 para Lunes, 6 para Domingo")


class TeletrabajoCalendario(models.Model):
    _name = "teletrabajo.calendario"
    _description = "Teletrabajo Calendario"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    name = fields.Char(string="Nombre", compute="_compute_name", store=True)

    @api.depends("employee_id")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.employee_id.name

    @api.depends("date")
    @api.depends_context("show_date")
    def _compute_display_name(self):
        if self.env.context.get("show_date"):
            for rec in self:
                rec.display_name = rec.date.strftime("%d/%m/%Y") if rec.date else rec.name
        else:
            super()._compute_display_name()

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )

    can_edit_employee_id = fields.Boolean(
        compute="_compute_can_edit_employee_id",
        string="Puede cambiar empleado",
    )

    @api.depends_context("uid")
    def _compute_can_edit_employee_id(self):
        is_manager = self.env.user.has_group("Teletrabajo2.group_teletrabajo_manager")
        for rec in self:
            rec.can_edit_employee_id = is_manager

    display_approve_buttons = fields.Boolean(
        compute="_compute_display_approve_buttons",
        string="Mostrar botones de aprobación",
    )

    @api.depends_context("uid")
    @api.depends("employee_id.parent_id.user_id", "employee_id.user_id")
    def _compute_display_approve_buttons(self):
        for rec in self:
            rec.display_approve_buttons = self.env.user._can_manage_telework(rec.employee_id)

    date = fields.Date(string="Fecha", required=True, tracking=True)
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("requested", "Solicitado"),
            ("approved", "Aprobado"),
            ("rejected", "Rechazado"),
        ],
        string="Estado",
        default="draft",
        copy=False,
        tracking=True,
    )

    request_type = fields.Selection(
        [
            ("base", "Día Base (Automático)"),
            ("extra", "Día Extra de Teletrabajo"),
            ("swap", "Cambio de Día de Teletrabajo"),
            ("pattern_change", "Cambio de Día Base"),
        ],
        string="Tipo de Solicitud",
        default="extra",
        required=True,
        tracking=True,
    )

    manual_request_type = fields.Selection(
        [
            ("extra", "Día Extra de Teletrabajo"),
            ("swap", "Cambio de Día de Teletrabajo"),
            ("pattern_change", "Cambio de Día Base"),
        ],
        string="Tipo de Solicitud Manual",
        compute="_compute_manual_request_type",
        inverse="_inverse_manual_request_type",
        store=False,
    )

    @api.depends("request_type")
    def _compute_manual_request_type(self):
        for rec in self:
            if rec.request_type in ["extra", "swap", "pattern_change"]:
                rec.manual_request_type = rec.request_type
            else:
                rec.manual_request_type = False

    def _inverse_manual_request_type(self):
        for rec in self:
            if rec.manual_request_type:
                rec.request_type = rec.manual_request_type

    day_to_replace_id = fields.Many2one(
        "teletrabajo.weekday",
        string="Día Base a Cambiar",
        ondelete="restrict",
        help="Para 'Cambio de Día Base', indica qué día de tu patrón semanal quieres cambiar.",
        tracking=True,
    )

    swap_calendar_record_id = fields.Many2one(
        "teletrabajo.calendario",
        string="Día que quieres cancelar",
        ondelete="set null",
        help="Selecciona el día de teletrabajo aprobado que vas a devolver a cambio de la nueva fecha.",
        tracking=True,
    )

    available_weekday_ids = fields.Many2many("teletrabajo.weekday", compute="_compute_available_weekdays", store=False)

    @api.constrains("request_type", "day_to_replace_id", "employee_id")
    def _check_replacement_required(self):
        for rec in self.filtered(lambda r: r.request_type == "pattern_change"):
            days_selected = get_active_weekday_codes(rec._get_telework_config())
            if not days_selected:
                raise ValidationError(
                    _(
                        "No puedes solicitar un Cambio de Día Base porque actualmente tienes 0 días de teletrabajo configurados."
                    )
                )
            if len(days_selected) > 1 and not rec.day_to_replace_id:
                raise ValidationError(
                    _("Tienes varios días base configurados. Debes seleccionar cuál de ellos quieres cambiar.")
                )
            if rec.day_to_replace_id and rec.day_to_replace_id.code not in days_selected:
                raise ValidationError(_("El día que quieres cambiar no es uno de tus días base."))

    @api.constrains("request_type", "swap_calendar_record_id", "employee_id")
    def _check_swap_target(self):
        # sudo: el día indicado puede ser de otro empleado y no ser legible por el usuario.
        for rec in self.sudo().filtered(lambda r: r.request_type == "swap"):
            target = rec.swap_calendar_record_id
            if target.employee_id != rec.employee_id or target.state != "approved":
                raise ValidationError(_("Debes seleccionar qué día aprobado del mismo empleado quieres sustituir."))

    def _get_telework_config(self):
        """Configuración del empleado; vacía si todavía no tiene."""
        self.ensure_one()
        return self.env["teletrabajo.empleado.config"].sudo().search([("employee_id", "=", self.employee_id.id)])

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Se comprueba el resultado y no los valores: el contexto también puede fijar valores por defecto.
        if not self.env.su and any(rec.state != "draft" or rec.request_type == "base" for rec in records):
            raise ValidationError(_("Las solicitudes de teletrabajo se crean siempre en borrador."))
        return records

    def write(self, vals):
        if not self.env.su:
            self._check_user_write(vals)
        result = super().write(vals)
        if "employee_id" in vals:
            # Las reglas de registro deben cumplirse también con el empleado nuevo.
            self.check_access("write")
        return result

    def _check_user_write(self, vals):
        """Limita lo que un usuario puede modificar fuera de las acciones del flujo.

        Las acciones validan permisos y escriben con sudo(), por lo que no pasan por aquí.
        """
        if FLOW_FIELDS & vals.keys() or vals.get("request_type") == "base":
            raise ValidationError(_("El estado de una solicitud solo cambia mediante los botones de la ficha."))
        if REQUEST_FIELDS & vals.keys() and any(rec.state != "draft" for rec in self):
            raise ValidationError(_("Solo se pueden modificar las solicitudes en borrador."))
        if "rejection_reason" in vals and not all(self.env.user._can_manage_telework(rec.employee_id) for rec in self):
            raise ValidationError(_("Solo el responsable puede indicar el motivo de la denegación."))

    @api.ondelete(at_uninstall=False)
    def _unlink_except_approved(self):
        if self.env.su:
            return
        for rec in self:
            if rec.state == "approved" and not self.env.user._can_manage_telework(rec.employee_id):
                raise ValidationError(_("Solo el responsable puede cancelar un día de teletrabajo aprobado."))

    def _send_notification_email(self, template_xmlid):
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

    def _check_can_process(self):
        """Solo el responsable directo o un administrador resuelven una solicitud pendiente."""
        self.ensure_one()
        self.check_access("write")
        if not self.env.user._can_manage_telework(self.employee_id):
            raise ValidationError(
                _("No puedes aprobar ni denegar esta solicitud de teletrabajo. Debe hacerlo el responsable directo.")
            )
        if self.state != "requested":
            raise ValidationError(_("Solo se pueden aprobar o denegar solicitudes pendientes."))

    def _check_weekly_quota(self):
        self.ensure_one()
        monday = self.date - timedelta(days=self.date.weekday())
        approved = self.sudo().search_count(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", monday),
                ("date", "<", monday + timedelta(days=7)),
                ("state", "=", "approved"),
            ]
        )
        limit = self._get_telework_config().max_telework_days
        if approved >= limit:
            raise ValidationError(
                _("%(employee)s ya ha alcanzado su máximo de %(limit)s días de teletrabajo en esa semana.")
                % {"employee": self.employee_id.name, "limit": limit}
            )

    def action_approve(self):
        for rec in self:
            rec._check_can_process()
            # Las condiciones pueden haber cambiado desde que se creó la solicitud.
            rec._check_swap_target()
            rec._check_replacement_required()
            if rec.request_type == "swap":
                rec.sudo().swap_calendar_record_id.unlink()
            if rec.request_type != "pattern_change":
                rec._check_weekly_quota()
            rec.sudo().state = "approved"
            if rec.request_type == "pattern_change":
                rec._process_pattern_change_approval()
            rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_approved")
            rec._feedback_activities()

    def _process_pattern_change_approval(self):
        self.ensure_one()
        config = self._get_telework_config()
        old_code = self.day_to_replace_id.code or get_active_weekday_codes(config)[0]
        new_code = str(self.date.weekday())
        config.write({CODE_TO_FIELD[old_code]: False, CODE_TO_FIELD[new_code]: True})
        # Desde el lunes de esa semana, para no sumar el día antiguo y el nuevo, pero sin tocar días pasados.
        monday = self.date - timedelta(days=self.date.weekday())
        config._apply_validation(max(monday, fields.Date.context_today(self)))

    reason = fields.Text(string="Motivo de la solicitud", tracking=True)

    @api.constrains("reason", "request_type")
    def _check_reason_required(self):
        for rec in self:
            if rec.request_type != "base" and not rec.reason:
                raise ValidationError(_("El campo 'Motivo de la solicitud' es obligatorio."))

    rejection_reason = fields.Text(string="Motivo de la denegación", tracking=True)

    manager_id = fields.Many2one(
        "hr.employee",
        string="Responsable",
        compute="_compute_manager_id",
        store=True,
    )

    @api.depends("employee_id.parent_id")
    def _compute_manager_id(self):
        for request in self:
            request.manager_id = request.employee_id.parent_id

    @api.depends("employee_id")
    def _compute_available_weekdays(self):
        for rec in self:
            codes = get_active_weekday_codes(rec._get_telework_config())
            rec.available_weekday_ids = self.env["teletrabajo.weekday"].search([("code", "in", codes)])

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe un registro de teletrabajo para este empleado en esa fecha.\n\n"
            "Si fue rechazado, elimínalo antes de volver a solicitarla. Si quieres cambiar un día por otro, "
            "usa 'Nueva Fecha' con el día libre y elige el día actual en 'Día que quieres cancelar'.",
        ),
    ]

    def action_requested(self):
        for rec in self:
            rec.check_access("write")
            if rec.state != "draft":
                raise ValidationError(_("Solo se pueden enviar solicitudes en borrador."))
            rec._check_swap_target()
            rec.sudo().state = "requested"
            rec._message_log(body=_("Solicitud de teletrabajo enviada para el día %s.") % rec.date)
            rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_requested")

    def action_reject(self):
        for rec in self:
            rec._check_can_process()
            if not rec.rejection_reason:
                raise ValidationError(_("Debes indicar un motivo de denegación antes de rechazar la solicitud."))
            rec.sudo().state = "rejected"
            rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_rejected")
            rec._feedback_activities()

    def _feedback_activities(self):
        activities = self.activity_ids.filtered(lambda a: a.user_id == self.env.user)
        activities.action_feedback(feedback=_("Procesado por el responsable."))
