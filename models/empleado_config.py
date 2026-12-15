from collections import Counter
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .weekday_utils import WEEKDAY_FIELDS, get_active_weekday_codes

WEEKDAY_NAMES = [field for field, _code in WEEKDAY_FIELDS]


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
    @api.depends("employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_telework_limit(self):
        for rec in self:
            rec.can_edit_telework_limit = self.env.user._can_manage_telework(rec.employee_id)

    @api.depends_context("uid")
    @api.depends("employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_telework_days(self):
        for rec in self:
            is_own = rec.user_id == self.env.user
            rec.can_edit_telework_days = is_own or self.env.user._can_manage_telework(rec.employee_id)

    @api.model
    def _create_default(self, employees):
        """Crea la configuración inicial sin depender de los permisos ni del contexto de quien llama."""
        return self.sudo().with_context({}).create([{"employee_id": employee.id} for employee in employees])

    def write(self, vals):
        if not self.env.su:
            self._check_user_write(vals)
        if "telework_state" not in vals and not vals.keys().isdisjoint(["max_telework_days", *WEEKDAY_NAMES]):
            vals = {**vals, "telework_state": "draft"}
        return super().write(vals)

    def _check_user_write(self, vals):
        """Limita lo que un usuario puede modificar; la validación escribe con sudo() y no pasa por aquí."""
        if "employee_id" in vals and not self.env.user._is_teletrabajo_admin():
            raise ValidationError(_("No se puede cambiar el empleado de una configuración."))
        for rec in self:
            if "telework_state" in vals and not rec.can_edit_telework_limit:
                raise ValidationError(
                    _("Solo el responsable directo puede validar la configuración de teletrabajo de %s.")
                    % rec.employee_id.name
                )
            if "max_telework_days" in vals and not rec.can_edit_telework_limit:
                raise ValidationError(
                    _("Solo un responsable puede modificar el número máximo de días de teletrabajo de %s.")
                    % rec.employee_id.name
                )
            if not vals.keys().isdisjoint(WEEKDAY_NAMES) and not rec.can_edit_telework_days:
                raise ValidationError(
                    _("No puedes modificar los días base de teletrabajo de %s.") % rec.employee_id.name
                )

    def action_validate_telework(self):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user._can_manage_telework(self.employee_id):
            raise ValidationError(
                _("Solo el responsable directo puede validar la configuración de teletrabajo de %s.")
                % self.employee_id.name
            )
        self._apply_validation(fields.Date.context_today(self))
        return True

    def _apply_validation(self, start_date):
        """Marca la configuración como validada y ajusta los días base de un año desde start_date."""
        self.ensure_one()
        self.sudo().telework_state = "validated"
        self._sync_base_records(start_date, start_date + timedelta(days=365))

    def _sync_base_records(self, start_date, end_date):
        """Crea los días base que faltan y elimina los que sobran.

        Los que no cambian se conservan, para no romper los intercambios pendientes que los referencian.
        """
        self.ensure_one()
        Calendar = self.env["teletrabajo.calendario"].sudo()
        records = Calendar.search([("employee_id", "=", self.employee_id.id), ("date", ">=", start_date)])
        base_records = records.filtered(lambda r: r.request_type == "base" and r.state != "rejected")
        base_dates = self._get_base_dates(start_date, end_date, records - base_records)
        kept_records = base_records.filtered(lambda r: r.state == "approved" and r.date in base_dates)
        missing_dates = base_dates - set(kept_records.mapped("date"))

        (base_records - kept_records).unlink()
        # Creados directamente como aprobados: no emiten notificación de correo (diseño intencional).
        Calendar.with_context(mail_create_nosubscribe=True).create(
            [
                {"employee_id": self.employee_id.id, "date": day, "state": "approved", "request_type": "base"}
                for day in sorted(missing_dates)
            ]
        )

    def _get_base_dates(self, start_date, end_date, other_records):
        """Fechas que deben ser día base, respetando el cupo semanal y las fechas ya ocupadas."""
        self.ensure_one()
        active_codes = get_active_weekday_codes(self)
        occupied = set(other_records.mapped("date"))
        # Los días extra son excepciones: no consumen cupo ni desplazan días base.
        used = Counter(
            rec.date.isocalendar()[:2]
            for rec in other_records
            if rec.state == "approved" and rec.request_type != "extra"
        )
        base_dates = set()
        for offset in range((end_date - start_date).days + 1):
            day = start_date + timedelta(days=offset)
            week = day.isocalendar()[:2]
            if str(day.weekday()) in active_codes and day not in occupied and used[week] < self.max_telework_days:
                base_dates.add(day)
                used[week] += 1
        return base_dates

    @api.constrains("max_telework_days", *WEEKDAY_NAMES)
    def _check_telework_days_count(self):
        for rec in self:
            if rec.max_telework_days < 0:
                raise ValidationError(_("El número máximo de días de teletrabajo no puede ser negativo."))
            count = len(get_active_weekday_codes(rec))
            if count > rec.max_telework_days:
                raise ValidationError(
                    _(
                        "No puedes seleccionar %(count)s días base porque el máximo permitido para %(employee)s es %(limit)s."
                    )
                    % {"count": count, "employee": rec.employee_id.name, "limit": rec.max_telework_days}
                )
