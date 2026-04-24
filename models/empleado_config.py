from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .weekday_utils import WEEKDAY_FIELDS, get_active_weekday_codes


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

    @api.depends_context("uid")
    @api.depends("employee_id", "employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_telework_limit(self):
        for rec in self:
            is_admin = self.env.user._is_teletrabajo_admin()
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user
            rec.can_edit_telework_limit = is_admin or is_subordinate

    @api.depends_context("uid")
    @api.depends("employee_id", "employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_telework_days(self):
        for rec in self:
            is_admin = self.env.user._is_teletrabajo_admin()
            is_own = rec.user_id == self.env.user
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user
            rec.can_edit_telework_days = is_admin or is_own or is_subordinate

    def write(self, vals):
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
            is_teletrabajo_admin = self.env.user._is_teletrabajo_admin()
            is_own = rec.user_id == self.env.user
            is_subordinate = rec.employee_id.parent_id.user_id == self.env.user

            if "max_telework_days" in vals:
                if not (is_teletrabajo_admin or is_subordinate):
                    raise ValidationError(
                        _("Solo un responsable puede modificar el número máximo de días de teletrabajo de %s.")
                        % rec.employee_id.name
                    )

            if any(field in vals for field in weekday_fields):
                if not (is_teletrabajo_admin or is_own or is_subordinate):
                    raise ValidationError(
                        _("No puedes modificar los días base de teletrabajo de %s.") % rec.employee_id.name
                    )

        all_telework_fields = ["max_telework_days"] + weekday_fields
        if any(field in vals for field in all_telework_fields) and "telework_state" not in vals:
            vals["telework_state"] = "draft"

        return super(TeletrabajoEmpleadoConfig, self).write(vals)

    def action_validate_telework(self, start_date_override=False):
        self.ensure_one()
        is_admin = self.env.user._is_teletrabajo_admin()
        is_subordinate = self.employee_id.parent_id.user_id == self.env.user
        if not (is_admin or is_subordinate or self.env.su):
            raise ValidationError(
                _("Solo el responsable directo puede validar la configuración de teletrabajo de %s.")
                % self.employee_id.name
            )

        self.telework_state = "validated"
        start_date = start_date_override or fields.Date.today()
        end_date = start_date + timedelta(days=365)

        self._clear_future_base_records(start_date)

        active_days = [int(code) for code in get_active_weekday_codes(self)]
        if not active_days:
            return True

        exception_counts = self._load_exception_counts(start_date, end_date)
        self._generate_base_records(start_date, end_date, active_days, exception_counts)
        return True

    def _clear_future_base_records(self, start_date):
        self.ensure_one()
        self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", start_date),
                ("request_type", "=", "base"),
                ("state", "not in", ["rejected"]),
            ]
        ).unlink()

    def _load_exception_counts(self, start_date, end_date):
        self.ensure_one()
        exceptions = self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date", ">=", start_date),
                ("date", "<=", end_date),
                # Los registros 'base' nunca deben contarse como excepciones.
                ("request_type", "in", ("extra", "swap", "pattern_change")),
                ("state", "=", "approved"),
            ]
        )
        counts = {}
        for ex in exceptions:
            isoweek = ex.date.isocalendar()[:2]
            counts[isoweek] = counts.get(isoweek, 0) + 1
        return counts

    def _generate_base_records(self, start_date, end_date, active_days, exception_counts):
        self.ensure_one()
        existing_dates = set(
            self.env["teletrabajo.calendario"]
            .search(
                [
                    ("employee_id", "=", self.employee_id.id),
                    ("date", ">=", start_date),
                    ("date", "<=", end_date),
                ]
            )
            .mapped("date")
        )

        vals_list = []
        current = start_date
        while current <= end_date:
            if current.weekday() in active_days:
                isoweek = current.isocalendar()[:2]
                if exception_counts.get(isoweek, 0) < self.max_telework_days:
                    if current not in existing_dates:
                        vals_list.append(
                            {
                                "employee_id": self.employee_id.id,
                                "date": current,
                                "state": "approved",
                                "request_type": "base",
                            }
                        )
                        exception_counts[isoweek] = exception_counts.get(isoweek, 0) + 1
            current += timedelta(days=1)

        if vals_list:
            # Registros base: creados directamente como 'approved' sin pasar por action_approve,
            # por tanto NO emiten notificación de correo (diseño intencional).
            self.env["teletrabajo.calendario"].with_context(
                mail_notify_force_send=False,
                mail_auto_subscribe_notify=False,
                mail_create_nosubscribe=True,
            ).create(vals_list)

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

            count = sum(1 for field, _ in WEEKDAY_FIELDS if rec[field])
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
