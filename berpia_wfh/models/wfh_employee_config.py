"""Configuración de teletrabajo de cada empleado: máximo semanal, días base y generación
del calendario.
"""

from collections import Counter
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .wfh_weekday import WEEKDAY_FIELDS, get_active_weekday_codes

DAY_FIELDS = tuple(WEEKDAY_FIELDS.values())


class BerpiaWfhEmployeeConfig(models.Model):
    _name = "berpia.wfh.employee.config"
    _description = "Employee Remote Work Configuration"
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
        string="Manager User",
        readonly=True,
    )
    wfh_state = fields.Selection(
        [("draft", "Pending Validation"), ("validated", "Validated")],
        string="Remote Work Configuration Status",
        default="draft",
        tracking=True,
    )
    max_wfh_days = fields.Integer(
        string="Maximum Remote Work Days",
        default=0,
        help="Maximum number of remote work days allowed per week.",
    )
    can_edit_wfh_limit = fields.Boolean(
        compute="_compute_can_edit_wfh_limit",
        string="Can Edit Remote Work Limit",
    )
    can_edit_wfh_days = fields.Boolean(
        compute="_compute_can_edit_wfh_days",
        string="Can Edit Remote Work Base Days",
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
        """Marca la configuración como validada y ajusta los días base de un año desde
        start_date.
        """
        self.ensure_one()
        self.sudo().wfh_state = "validated"
        self._sync_base_records(start_date, start_date + timedelta(days=365))

    def _sync_base_records(self, start_date, end_date):
        """Crea los días base que faltan y elimina los que sobran.

        Los que no cambian se conservan, para no romper los intercambios pendientes que
        los referencian.
        """
        self.ensure_one()
        Calendar = self.env["berpia.wfh.calendar"].sudo()
        records = Calendar.search(
            [("employee_id", "=", self.employee_id.id), ("date", ">=", start_date)]
        )
        base_records = records.filtered(
            lambda r: r.request_type == "base" and r.state != "rejected"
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
                and used[week] < self.max_wfh_days
            ):
                base_dates.add(day)
                used[week] += 1
        return base_dates
