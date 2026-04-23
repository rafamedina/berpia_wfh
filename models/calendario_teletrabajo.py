# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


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
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )

    can_edit_employee_id = fields.Boolean(
        compute="_compute_can_edit_employee_id",
        string="Puede cambiar empleado",
    )

    @api.depends("employee_id")
    def _compute_can_edit_employee_id(self):
        is_manager = self.env.user.has_group("Teletrabajo2.group_teletrabajo_manager")
        for rec in self:
            rec.can_edit_employee_id = is_manager

    display_approve_buttons = fields.Boolean(
        compute="_compute_display_approve_buttons",
        string="Mostrar botones de aprobación",
    )

    def _compute_display_approve_buttons(self):
        is_manager = self.env.user.has_group("Teletrabajo2.group_teletrabajo_manager")
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
        for rec in self:
            if is_admin:
                rec.display_approve_buttons = True
            elif is_manager:
                # Solo mostrar si no es su propia solicitud
                rec.display_approve_buttons = rec.employee_id.user_id != self.env.user
            else:
                rec.display_approve_buttons = False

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

    @api.onchange("manual_request_type")
    def _onchange_manual_request_type(self):
        if self.manual_request_type:
            self.request_type = self.manual_request_type

    day_to_replace_id = fields.Many2one(
        "teletrabajo.weekday",
        string="Día Base a Cambiar",
        help="Para 'Cambio de Día Base', indica qué día de tu patrón semanal quieres cambiar.",
        tracking=True,
    )

    swap_calendar_record_id = fields.Many2one(
        "teletrabajo.calendario",
        string="Día que quieres cancelar",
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
                days_selected = []
                if config:
                    if config.telework_mon:
                        days_selected.append("0")
                    if config.telework_tue:
                        days_selected.append("1")
                    if config.telework_wed:
                        days_selected.append("2")
                    if config.telework_thu:
                        days_selected.append("3")
                    if config.telework_fri:
                        days_selected.append("4")
                    if config.telework_sat:
                        days_selected.append("5")
                    if config.telework_sun:
                        days_selected.append("6")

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

    @api.constrains("date", "employee_id")
    def _check_unique_date_friendly(self):
        for rec in self:
            existing = self.env["teletrabajo.calendario"].search(
                [("employee_id", "=", rec.employee_id.id), ("date", "=", rec.date), ("id", "!=", rec.id)], limit=1
            )

            if existing:
                raise ValidationError(
                    _(
                        "Ya tienes un registro de teletrabajo para el %s.\n\n"
                        "CONSEJO: Si lo que quieres es CAMBIAR un día por otro, debes crear esta solicitud "
                        "seleccionando en 'Nueva Fecha' el día que actualmente tienes LIBRE, y luego elegir "
                        "tu antiguo día de teletrabajo en la casilla 'Día que quieres cancelar'."
                    )
                    % rec.date.strftime("%d/%m/%Y")
                )

    def action_approve(self):
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
        for rec in self:
            if rec.employee_id.user_id == self.env.user and not is_admin:
                raise ValidationError(
                    _("No puedes aprobar tu propia solicitud de teletrabajo. Debe hacerlo tu responsable directo.")
                )

            if rec.request_type == "swap":
                if not rec.swap_calendar_record_id:
                    raise ValidationError(_("Debes seleccionar qué día aprobado quieres sustituir."))
                # Eliminamos el día que el usuario quería cambiar
                rec.swap_calendar_record_id.unlink()

            if rec.request_type == "pattern_change":
                config = (
                    self.env["teletrabajo.empleado.config"]
                    .sudo()
                    .search([("employee_id", "=", rec.employee_id.id)], limit=1)
                )
                if config:
                    old_code = ""
                    if rec.day_to_replace_id:
                        old_code = rec.day_to_replace_id.code
                    else:
                        if config.telework_mon:
                            old_code = "0"
                        elif config.telework_tue:
                            old_code = "1"
                        elif config.telework_wed:
                            old_code = "2"
                        elif config.telework_thu:
                            old_code = "3"
                        elif config.telework_fri:
                            old_code = "4"
                        elif config.telework_sat:
                            old_code = "5"
                        elif config.telework_sun:
                            old_code = "6"

                    new_code = str(rec.date.weekday())
                    mapping = {
                        "0": "telework_mon",
                        "1": "telework_tue",
                        "2": "telework_wed",
                        "3": "telework_thu",
                        "4": "telework_fri",
                        "5": "telework_sat",
                        "6": "telework_sun",
                    }

                    vals = {mapping[old_code]: False, mapping[new_code]: True}
                    config.write(vals)
                    config.action_validate_telework(start_date_override=rec.date)

            rec.state = "approved"
            rec._feedback_activities()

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
            codes = []
            if config:
                if config.telework_mon:
                    codes.append("0")
                if config.telework_tue:
                    codes.append("1")
                if config.telework_wed:
                    codes.append("2")
                if config.telework_thu:
                    codes.append("3")
                if config.telework_fri:
                    codes.append("4")
                if config.telework_sat:
                    codes.append("5")
                if config.telework_sun:
                    codes.append("6")
            rec.available_weekday_ids = self.env["teletrabajo.weekday"].search([("code", "in", codes)])

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe una solicitud para este empleado en esta fecha.",
        ),
    ]

    def _notify_record_by_email(self, message, recipients_data, msg_vals=False, **kwargs):
        return []

    def action_requested(self):
        ctx = dict(self.env.context, mail_notify_force_send=False, mail_auto_subscribe_notify=False)
        for rec in self.with_context(ctx):
            rec.state = "requested"
            rec.message_post(
                body=_("Solicitud de teletrabajo enviada para el día %s.") % rec.date,
                subtype_xmlid="mail.mt_note",
            )

    def action_approve_sum(self):
        for rec in self:
            rec.state = "approved"
            rec._feedback_activities()

    def action_approve_sub(self):
        for rec in self:
            if not rec.day_to_replace_id:
                raise ValidationError(
                    _("Debes seleccionar qué día base vas a sustituir antes de aprobar por sustitución.")
                )

            current_weekday = rec.date.weekday()
            monday_of_week = rec.date - timedelta(days=current_weekday)
            target_date = monday_of_week + timedelta(days=int(rec.day_to_replace_id.code))

            base_record = self.env["teletrabajo.calendario"].search(
                [("employee_id", "=", rec.employee_id.id), ("date", "=", target_date), ("request_type", "=", "base")],
                limit=1,
            )

            if base_record:
                base_record.unlink()

            rec.state = "approved"
            rec._feedback_activities()

    def action_reject(self):
        for rec in self:
            if not rec.rejection_reason:
                raise ValidationError(_("Debes indicar un motivo de denegación antes de rechazar la solicitud."))
            rec.state = "rejected"
            rec._feedback_activities()

    def _feedback_activities(self):
        for rec in self:
            activities = rec.activity_ids.filtered(lambda a: a.user_id == self.env.user)
            activities.action_feedback(feedback=_("Procesado por el responsable."))
