from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"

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

    telework_mon = fields.Boolean("Lunes")
    telework_tue = fields.Boolean("Martes")
    telework_wed = fields.Boolean("Miércoles")
    telework_thu = fields.Boolean("Jueves")
    telework_fri = fields.Boolean("Viernes")
    telework_sat = fields.Boolean("Sábado")
    telework_sun = fields.Boolean("Domingo")

    telework_count = fields.Integer(compute="_compute_telework_count", string="Registros Teletrabajo")

    def _compute_telework_count(self):
        for employee in self:
            employee.telework_count = self.env["teletrabajo.calendario"].search_count(
                [("employee_id", "=", employee.id)]
            )

    def action_view_telework_calendar(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Calendario de Teletrabajo"),
            "res_model": "teletrabajo.calendario",
            "view_mode": "calendar,list,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
            "target": "current",
        }

    def write(self, vals):
        telework_fields = [
            "max_telework_days",
            "telework_mon",
            "telework_tue",
            "telework_wed",
            "telework_thu",
            "telework_fri",
            "telework_sat",
            "telework_sun",
        ]
        if any(field in vals for field in telework_fields) and "telework_state" not in vals:
            vals["telework_state"] = "draft"
        return super(HrEmployee, self).write(vals)

    def action_validate_telework(self):
        self.ensure_one()
        if not self.env.user.has_group("Teletrabajo2.group_teletrabajo_manager"):
            raise ValidationError(_("Solo un responsable puede validar la configuración de teletrabajo."))

        self.telework_state = "validated"

        start_date = fields.Date.today()
        end_date = start_date + timedelta(days=365)

        # 1. Limpiar registros base futuros
        self.env["teletrabajo.calendario"].search(
            [
                ("employee_id", "=", self.id),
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
                ("employee_id", "=", self.id),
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

        while current_date <= end_date:
            if current_date.weekday() in active_days:
                isoweek = current_date.isocalendar()[:2]
                # Solo creamos el día base si la semana no tiene ya el cupo lleno por excepciones
                if exception_weeks.get(isoweek, 0) < self.max_telework_days:
                    vals_list.append(
                        {"employee_id": self.id, "date": current_date, "state": "approved", "request_type": "base"}
                    )
                    # Consumimos un hueco del cupo semanal para este día base generado
                    exception_weeks[isoweek] = exception_weeks.get(isoweek, 0) + 1
            current_date += timedelta(days=1)

        if vals_list:
            self.env["teletrabajo.calendario"].create(vals_list)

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
        for employee in self:
            if employee.max_telework_days < 0:
                raise ValidationError(_("El número máximo de días de teletrabajo no puede ser negativo."))

            days_selected = [
                employee.telework_mon,
                employee.telework_tue,
                employee.telework_wed,
                employee.telework_thu,
                employee.telework_fri,
                employee.telework_sat,
                employee.telework_sun,
            ]
            count = sum(1 for day in days_selected if day)
            if count > employee.max_telework_days:
                if employee.max_telework_days == 1:
                    raise ValidationError(
                        _(
                            "El empleado %s solo tiene permitido 1 día de teletrabajo. Por favor, selecciona solo un día base."
                        )
                        % employee.name
                    )
                raise ValidationError(
                    _("No puedes seleccionar %s días base porque el máximo permitido para %s es %s.")
                    % (count, employee.name, employee.max_telework_days)
                )
