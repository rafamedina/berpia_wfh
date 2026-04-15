from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    max_telework_days = fields.Integer(
        string="Días Máximos de Teletrabajo",
        default=0,
        help="Número máximo de días de teletrabajo permitidos por semana.",
    )

    # Días base representados como booleanos para facilidad de uso en la vista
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
            "view_mode": "calendar,tree,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
            "target": "current",
        }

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
