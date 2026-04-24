from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from psycopg2.errors import UniqueViolation

from .weekday_utils import CODE_TO_FIELD, get_active_weekday_codes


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

    @api.depends("employee_id", "date", "request_type")
    def _compute_name(self):
        for rec in self:
            type_label = dict(self._fields["request_type"].selection).get(rec.request_type, "")
            employee_name = rec.employee_id.name or ""
            rec.name = f"{employee_name}" if employee_name else type_label or "Nuevo Registro de Teletrabajo"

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
    @api.depends("employee_id", "employee_id.parent_id.user_id")
    def _compute_display_approve_buttons(self):
        is_admin = self.env.user._is_teletrabajo_admin()
        for rec in self:
            if is_admin:
                rec.display_approve_buttons = True
            else:
                manager_user = rec.sudo().employee_id.parent_id.user_id
                rec.display_approve_buttons = bool(manager_user) and manager_user == self.env.user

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
        string="Tipo de Solicitud",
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
        for rec in self:
            if rec.request_type == "pattern_change":
                config = (
                    self.env["teletrabajo.empleado.config"]
                    .sudo()
                    .search([("employee_id", "=", rec.employee_id.id)], limit=1)
                )
                days_selected = get_active_weekday_codes(config) if config else []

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

    @api.model_create_multi
    def create(self, vals_list):
        try:
            return super().create(vals_list)
        except UniqueViolation as e:
            sample_date = next((v.get("date") for v in vals_list if v.get("date")), None)
            raise ValidationError(
                _(
                    "Ya tienes un registro de teletrabajo para el %s.\n\n"
                    "CONSEJO: si quieres CAMBIAR un día por otro, usa 'Nueva Fecha' con el día libre "
                    "y elige el día actual de teletrabajo en 'Día que quieres cancelar'."
                )
                % (sample_date.strftime("%d/%m/%Y") if sample_date else "")
            ) from e

    def _send_notification_email(self, template_xmlid):
        self.ensure_one()
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if not template:
            return
        self.with_context(
            mail_notify_force_send=True,
            mail_auto_subscribe_notify=False,
        ).message_post_with_source(
            template,
            subtype_xmlid="mail.mt_comment",
        )

    def action_approve(self):
        for rec in self:
            rec._check_self_approval()
            if rec.request_type == "swap":
                rec._process_swap_approval()
            elif rec.request_type == "pattern_change":
                rec._process_pattern_change_approval()
            rec.state = "approved"
            if rec.request_type != "base":
                rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_approved")
            rec._feedback_activities()

    def _check_self_approval(self):
        self.ensure_one()
        if self.employee_id.user_id == self.env.user and not self.env.user._is_teletrabajo_admin():
            raise ValidationError(
                _("No puedes aprobar tu propia solicitud de teletrabajo. Debe hacerlo tu responsable directo.")
            )

    def _process_swap_approval(self):
        self.ensure_one()
        if not self.swap_calendar_record_id:
            raise ValidationError(_("Debes seleccionar qué día aprobado quieres sustituir."))
        self.swap_calendar_record_id.unlink()

    def _process_pattern_change_approval(self):
        self.ensure_one()
        config = (
            self.env["teletrabajo.empleado.config"].sudo().search([("employee_id", "=", self.employee_id.id)], limit=1)
        )
        if not config:
            return

        if self.day_to_replace_id:
            old_code = self.day_to_replace_id.code
        else:
            old_code = next(iter(get_active_weekday_codes(config)), "")

        new_code = str(self.date.weekday())
        vals = {}
        if old_code:
            vals[CODE_TO_FIELD[old_code]] = False
        vals[CODE_TO_FIELD[new_code]] = True
        config.write(vals)
        config.action_validate_telework(start_date_override=self.date)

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
        tracking=True,
    )

    @api.depends("employee_id")
    def _compute_manager_id(self):
        for request in self:
            request.manager_id = request.employee_id.parent_id

    @api.depends("employee_id")
    def _compute_available_weekdays(self):
        for rec in self:
            config = (
                self.env["teletrabajo.empleado.config"]
                .sudo()
                .search([("employee_id", "=", rec.employee_id.id)], limit=1)
            )
            codes = get_active_weekday_codes(config) if config else []
            rec.available_weekday_ids = self.env["teletrabajo.weekday"].search([("code", "in", codes)])

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe una solicitud para este empleado en esta fecha.",
        ),
    ]

    def action_requested(self):
        ctx = dict(self.env.context, mail_notify_force_send=False, mail_auto_subscribe_notify=False)
        for rec in self.with_context(ctx):
            rec.state = "requested"
            rec.message_post(
                body=_("Solicitud de teletrabajo enviada para el día %s.") % rec.date,
                subtype_xmlid="mail.mt_note",
            )
            if rec.request_type != "base":
                rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_requested")

    def action_reject(self):
        for rec in self:
            if not rec.rejection_reason:
                raise ValidationError(_("Debes indicar un motivo de denegación antes de rechazar la solicitud."))
            rec.state = "rejected"
            rec._send_notification_email("Teletrabajo2.mail_template_teletrabajo_rejected")
            rec._feedback_activities()

    def _feedback_activities(self):
        for rec in self:
            activities = rec.activity_ids.filtered(lambda a: a.user_id == self.env.user)
            activities.action_feedback(feedback=_("Procesado por el responsable."))
