# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class TeletrabajoEmpleadoConfig(models.Model):
    _name = "teletrabajo.empleado.config"
    _description = "Configuración de Teletrabajo por Empleado"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "employee_id"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="cascade",
        index=True,
    )

    user_id = fields.Many2one(
        "res.users",
        related="employee_id.user_id",
        store=True,
        index=True,
        string="Usuario",
        readonly=True,
    )

    parent_user_id = fields.Many2one(
        "res.users",
        related="employee_id.parent_id.user_id",
        store=True,
        string="Usuario Responsable",
        readonly=True,
    )

    telework_state = fields.Selection(
        [("draft", "Pendiente de Validación"), ("validated", "Validado")],
        string="Estado Configuración Teletrabajo",
        default="draft",
        tracking=True,
    )

    max_telework_days = fields.Integer(
        string="Días Máximos de Teletrabajo",
        default=0,
        help="Número máximo de días de teletrabajo permitidos por semana.",
    )

    can_edit_telework_limit = fields.Boolean(
        compute="_compute_can_edit_telework_limit",
        string="Puede editar límite de teletrabajo",
    )

    can_edit_telework_days = fields.Boolean(
        compute="_compute_can_edit_telework_days",
        string="Puede editar días base de teletrabajo",
    )

    telework_mon = fields.Boolean("Lunes")
    telework_tue = fields.Boolean("Martes")
    telework_wed = fields.Boolean("Miércoles")
    telework_thu = fields.Boolean("Jueves")
    telework_fri = fields.Boolean("Viernes")
    telework_sat = fields.Boolean("Sábado")
    telework_sun = fields.Boolean("Domingo")

    _sql_constraints = [
        ("unique_employee_id", "unique(employee_id)", "Ya existe una configuración para este empleado."),
    ]

    def _compute_can_edit_telework_limit(self):
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
        for rec in self:
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user
            # El límite lo edita el admin o el responsable directo
            rec.can_edit_telework_limit = is_admin or is_subordinate

    def _compute_can_edit_telework_days(self):
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
        for rec in self:
            is_own = rec.user_id == self.env.user
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user
            # Los días los edita el admin, el propio empleado o el responsable directo
            rec.can_edit_telework_days = is_admin or is_own or is_subordinate

    def write(self, vals):
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")

        weekday_fields = [
            "telework_mon",
            "telework_tue",
            "telework_wed",
            "telework_thu",
            "telework_fri",
            "telework_sat",
            "telework_sun",
        ]

        for rec in self:
            is_own = rec.user_id == self.env.user
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user

            if "max_telework_days" in vals:
                if not (is_admin or is_subordinate):
                    raise ValidationError(
                        _("Solo un responsable puede modificar el número máximo de días de teletrabajo de %s.")
                        % rec.employee_id.name
                    )

            if any(field in vals for field in weekday_fields):
                if not (is_admin or is_own or is_subordinate):
                    raise ValidationError(
                        _("No puedes modificar los días base de teletrabajo de %s.") % rec.employee_id.name
                    )

        all_telework_fields = ["max_telework_days"] + weekday_fields
        if any(field in vals for field in all_telework_fields) and "telework_state" not in vals:
            vals["telework_state"] = "draft"

        return super(TeletrabajoEmpleadoConfig, self).write(vals)

    def _notify_record_by_email(self, message, recipients_data, msg_vals=False, **kwargs):
        return []

    def action_validate_telework(self, start_date_override=False):
        self.ensure_one()
        is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
        is_subordinate = self.employee_id.parent_id.user_id == self.env.user

        if not (is_admin or is_subordinate or self.env.su):
            raise ValidationError(
                _("Solo el responsable directo puede validar la configuración de teletrabajo de %s.")
                % self.employee_id.name
            )

        self.telework_state = "validated"

        if start_date_override:
            start_date = start_date_override
        else:
            start_date = fields.Date.today()

        end_date = start_date + timedelta(days=365)

        # 1. Limpiar registros base futuros
        self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", start_date),
                ("request_type", "=", "base"),
                ("state", "not in", ["rejected"]),
            ]
        ).unlink()

        # 2. Mapeo de días base
        active_days = []
        if self.telework_mon:
            active_days.append(0)
        if self.telework_tue:
            active_days.append(1)
        if self.telework_wed:
            active_days.append(2)
        if self.telework_thu:
            active_days.append(3)
        if self.telework_fri:
            active_days.append(4)
        if self.telework_sat:
            active_days.append(5)
        if self.telework_sun:
            active_days.append(6)

        if not active_days:
            return True

        # 3. Obtener todas las excepciones ya aprobadas para el periodo
        exceptions = self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", start_date),
                ("date", "<=", end_date),
                ("request_type", "=", "exception"),
                ("state", "=", "approved"),
            ]
        )
        # Diccionario de {semana_iso: count_excepciones}
        exception_weeks = {}
        for ex in exceptions:
            isoweek = ex.date.isocalendar()[:2]  # (año, semana)
            exception_weeks[isoweek] = exception_weeks.get(isoweek, 0) + 1

        current_date = start_date
        vals_list = []

        # 4. Obtener fechas que ya tienen algún registro para evitar duplicados
        existing_records = self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", start_date),
                ("date", "<=", end_date),
            ]
        )
        existing_dates = set(existing_records.mapped("date"))

        while current_date <= end_date:
            if current_date.weekday() in active_days:
                isoweek = current_date.isocalendar()[:2]
                # Solo creamos el día base si la semana tiene cupo Y la fecha no tiene ya un registro
                if exception_weeks.get(isoweek, 0) < self.max_telework_days:
                    if current_date not in existing_dates:
                        vals_list.append(
                            {
                                "employee_id": self.employee_id.id,
                                "date": current_date,
                                "state": "approved",
                                "request_type": "base",
                            }
                        )
                        # Consumimos un hueco del cupo semanal
                        exception_weeks[isoweek] = exception_weeks.get(isoweek, 0) + 1
            current_date += timedelta(days=1)

        if vals_list:
            self.env["teletrabajo.calendario"].with_context(
                mail_notify_force_send=False,
                mail_auto_subscribe_notify=False,
                mail_create_nosubscribe=True,
            ).create(vals_list)

        return True

    @api.constrains(
        "max_telework_days",
        "telework_mon",
        "telework_tue",
        "telework_wed",
        "telework_thu",
        "telework_fri",
        "telework_sat",
        "telework_sun",
    )
    def _check_telework_days_count(self):
        for rec in self:
            if rec.max_telework_days < 0:
                raise ValidationError(_("El número máximo de días de teletrabajo no puede ser negativo."))

            days_selected = [
                rec.telework_mon,
                rec.telework_tue,
                rec.telework_wed,
                rec.telework_thu,
                rec.telework_fri,
                rec.telework_sat,
                rec.telework_sun,
            ]
            count = sum(1 for day in days_selected if day)
            if count > rec.max_telework_days:
                if rec.max_telework_days == 1:
                    raise ValidationError(
                        _(
                            "El empleado %s solo tiene permitido 1 día de teletrabajo. Por favor, selecciona solo un día base."
                        )
                        % rec.employee_id.name
                    )
                raise ValidationError(
                    _("No puedes seleccionar %s días base porque el máximo permitido para %s es %s.")
                    % (count, rec.employee_id.name, rec.max_telework_days)
                )
