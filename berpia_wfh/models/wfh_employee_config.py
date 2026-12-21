"""Configuración de teletrabajo de cada empleado: máximo semanal, días base y generación
del calendario.
"""

import logging
from collections import Counter
from datetime import datetime, time, timedelta

import pytz
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .wfh_weekday import WEEKDAY_FIELDS, get_active_weekday_codes

DAY_FIELDS = tuple(WEEKDAY_FIELDS.values())
# Días base generados por delante. La tarea programada vuelve a ampliar hasta aquí
# cada 6 meses, así que nunca quedan menos de 6 meses generados.
HORIZON = relativedelta(months=12)

_logger = logging.getLogger(__name__)


class BerpiaWfhEmployeeConfig(models.Model):
    _name = "berpia.wfh.employee.config"
    _description = "Employee remote work configuration"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "employee_id"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        ondelete="cascade",
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        related="employee_id.user_id",
        store=True,
        index=True,
        string="User",
        readonly=True,
    )
    parent_user_id = fields.Many2one(
        "res.users",
        related="employee_id.parent_id.user_id",
        store=True,
        string="Manager user",
        readonly=True,
    )
    wfh_state = fields.Selection(
        [("draft", "Pending validation"), ("validated", "Validated")],
        string="Remote work configuration status",
        default="draft",
        tracking=True,
    )
    max_wfh_days = fields.Integer(
        string="Maximum remote work days",
        default=0,
        help="Maximum number of remote work days allowed per week.",
    )
    can_edit_wfh_limit = fields.Boolean(
        compute="_compute_can_edit_wfh_limit",
        string="Can edit remote work limit",
    )
    can_edit_wfh_days = fields.Boolean(
        compute="_compute_can_edit_wfh_days",
        string="Can edit remote work base days",
    )
    wfh_generated_until = fields.Date(
        string="Base days generated until",
        readonly=True,
        copy=False,
        help="Last date for which base days have been generated. They are extended "
        "automatically every 6 months.",
    )
    wfh_mon = fields.Boolean("Monday")
    wfh_tue = fields.Boolean("Tuesday")
    wfh_wed = fields.Boolean("Wednesday")
    wfh_thu = fields.Boolean("Thursday")
    wfh_fri = fields.Boolean("Friday")
    wfh_sat = fields.Boolean("Saturday")
    wfh_sun = fields.Boolean("Sunday")

    _sql_constraints = [
        (
            "unique_employee_id",
            "unique(employee_id)",
            "A configuration already exists for this employee.",
        ),
    ]

    # Cálculos

    @api.depends_context("uid")
    @api.depends("employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_wfh_limit(self):
        for rec in self:
            rec.can_edit_wfh_limit = self.env.user._can_manage_wfh(rec.employee_id)

    @api.depends_context("uid")
    @api.depends("employee_id.parent_id.user_id", "user_id")
    def _compute_can_edit_wfh_days(self):
        for rec in self:
            is_own = rec.user_id == self.env.user
            rec.can_edit_wfh_days = is_own or self.env.user._can_manage_wfh(
                rec.employee_id
            )

    # Validaciones

    @api.constrains("max_wfh_days", *DAY_FIELDS)
    def _check_wfh_days_count(self):
        for rec in self:
            if rec.max_wfh_days < 0:
                raise ValidationError(
                    _("The maximum number of remote work days cannot be negative.")
                )
            count = len(get_active_weekday_codes(rec))
            if count > rec.max_wfh_days:
                raise ValidationError(
                    _(
                        "You cannot select %(count)s base days because the maximum "
                        "allowed for %(employee)s is %(limit)s."
                    )
                    % {
                        "count": count,
                        "employee": rec.employee_id.name,
                        "limit": rec.max_wfh_days,
                    }
                )

    # Creación y permisos

    @api.model
    def _create_default(self, employees):
        """Crea la configuración inicial sin depender de los permisos ni del contexto de
        quien llama.
        """
        clean_env = self.env(context={}, su=True)
        return self.with_env(clean_env).create(
            [{"employee_id": employee.id} for employee in employees]
        )

    def write(self, vals):
        if not self.env.su:
            self._check_user_write(vals)
        if "wfh_state" not in vals and not vals.keys().isdisjoint(
            ["max_wfh_days", *DAY_FIELDS]
        ):
            vals = {**vals, "wfh_state": "draft"}
        return super().write(vals)

    def _check_user_write(self, vals):
        """Limita lo que un usuario puede modificar; la validación escribe con sudo() y
        no pasa por aquí.
        """
        if "employee_id" in vals and not self.env.user._is_wfh_admin():
            raise ValidationError(
                _("The employee of a configuration cannot be changed.")
            )
        for rec in self:
            if "wfh_state" in vals and not rec.can_edit_wfh_limit:
                raise ValidationError(
                    _(
                        "Only the direct manager can validate the remote work "
                        "configuration of %s."
                    )
                    % rec.employee_id.name
                )
            if "max_wfh_days" in vals and not rec.can_edit_wfh_limit:
                raise ValidationError(
                    _(
                        "Only a manager can change the maximum number of remote work "
                        "days of %s."
                    )
                    % rec.employee_id.name
                )
            if not vals.keys().isdisjoint(DAY_FIELDS) and not rec.can_edit_wfh_days:
                raise ValidationError(
                    _("You cannot change the remote work base days of %s.")
                    % rec.employee_id.name
                )

    # Validación y días base

    def action_validate_wfh(self):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user._can_manage_wfh(self.employee_id):
            raise ValidationError(
                _(
                    "Only the direct manager can validate the remote work "
                    "configuration of %s."
                )
                % self.employee_id.name
            )
        self._apply_validation(fields.Date.context_today(self))
        return True

    def _apply_validation(self, start_date):
        """Marca la configuración como validada y ajusta los días base desde
        start_date hasta el horizonte.
        """
        self.ensure_one()
        end_date = start_date + HORIZON
        self.sudo().write({"wfh_state": "validated", "wfh_generated_until": end_date})
        self._sync_base_records(start_date, end_date)

    @api.model
    def _cron_extend_base_days(self):
        """Amplía los días base de las configuraciones validadas hasta el horizonte.

        Solo genera las fechas nuevas: lo ya generado no se toca, para respetar los
        días que el responsable haya cancelado.
        """
        today = fields.Date.context_today(self)
        target = today + HORIZON
        configs = self.sudo().search(
            [
                ("wfh_state", "=", "validated"),
                ("employee_id.active", "=", True),
                "|",
                ("wfh_generated_until", "=", False),
                ("wfh_generated_until", "<", target),
            ]
        )
        for config in configs:
            last = config.wfh_generated_until or config._get_last_base_day()
            start = max(last + timedelta(days=1), today) if last else today
            try:
                with self.env.cr.savepoint():
                    config._sync_base_records(start, target)
                    config.wfh_generated_until = target
            except Exception:
                # Un empleado con datos inconsistentes no debe frenar al resto.
                _logger.exception(
                    "No se han podido ampliar los días base de %s",
                    config.employee_id.name,
                )

    def _get_last_base_day(self):
        """Último día base existente: para configuraciones validadas antes de que se
        guardara hasta dónde se había generado.
        """
        self.ensure_one()
        last = (
            self.env["berpia.wfh.calendar"]
            .sudo()
            .search(
                [
                    ("employee_id", "=", self.employee_id.id),
                    ("request_type", "=", "base"),
                ],
                order="date desc",
                limit=1,
            )
        )
        return last.date

    def _sync_base_records(self, start_date, end_date):
        """Crea los días base que faltan y elimina los que sobran.

        Los que no cambian se conservan, para no romper los intercambios pendientes que
        los referencian.
        """
        self.ensure_one()
        Calendar = self.env["berpia.wfh.calendar"].sudo()
        # Desde el lunes de esa semana, para que el cupo cuente lo que ya hay en ella.
        week_start = start_date - timedelta(days=start_date.weekday())
        records = Calendar.search(
            [("employee_id", "=", self.employee_id.id), ("date", ">=", week_start)]
        )
        base_records = records.filtered(
            lambda r: r.date >= start_date
            and r.request_type == "base"
            and r.state != "rejected"
        )
        base_dates = self._get_base_dates(start_date, end_date, records - base_records)
        kept_records = base_records.filtered(
            lambda r: r.state == "approved" and r.date in base_dates
        )
        missing_dates = base_dates - set(kept_records.mapped("date"))

        (base_records - kept_records).unlink()
        # Creados directamente como aprobados: no emiten notificación de correo (diseño
        # intencional).
        Calendar.with_context(mail_create_nosubscribe=True).create(
            [
                {
                    "employee_id": self.employee_id.id,
                    "date": day,
                    "state": "approved",
                    "request_type": "base",
                }
                for day in sorted(missing_dates)
            ]
        )

    def _get_base_dates(self, start_date, end_date, other_records):
        """Fechas que deben ser día base, respetando el cupo semanal y las fechas ya
        ocupadas.
        """
        self.ensure_one()
        active_codes = get_active_weekday_codes(self)
        occupied = set(other_records.mapped("date"))
        # Un día base en festivo no se genera ni se cambia por otro: se pide a mano.
        holidays = self._get_public_holidays(start_date, end_date)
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
            if (
                str(day.weekday()) in active_codes
                and day not in occupied
                and day not in holidays
                and used[week] < self.max_wfh_days
            ):
                base_dates.add(day)
                used[week] += 1
        return base_dates

    def _get_public_holidays(self, start_date, end_date):
        """Fechas festivas del empleado: ausencias generales de su compañía, de su
        horario o de todos los horarios (mismo criterio que Ausencias).
        """
        self.ensure_one()
        employee = self.employee_id.sudo()
        calendar = (
            employee.resource_calendar_id or employee.company_id.resource_calendar_id
        )
        tz = pytz.timezone(employee.tz or calendar.tz or "UTC")

        def to_utc(day, moment):
            local = tz.localize(datetime.combine(day, moment))
            return local.astimezone(pytz.utc).replace(tzinfo=None)

        leaves = (
            self.env["resource.calendar.leaves"]
            .sudo()
            .search(
                [
                    ("resource_id", "=", False),
                    ("company_id", "=", employee.company_id.id),
                    ("calendar_id", "in", [calendar.id, False]),
                    ("date_from", "<=", to_utc(end_date, time.max)),
                    ("date_to", ">=", to_utc(start_date, time.min)),
                ]
            )
        )
        days = set()
        for leave in leaves:
            first = pytz.utc.localize(leave.date_from).astimezone(tz).date()
            last = pytz.utc.localize(leave.date_to).astimezone(tz).date()
            days.update(
                first + timedelta(days=n) for n in range((last - first).days + 1)
            )
        return days
