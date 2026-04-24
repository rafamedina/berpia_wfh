from odoo import _, api, fields, models


class TeletrabajoEmployeeMixin(models.AbstractModel):
    _name = "teletrabajo.employee.mixin"
    _description = "Acciones y campos comunes de teletrabajo para hr.employee y hr.employee.public"

    telework_count = fields.Integer(
        compute="_compute_telework_count",
        string="Registros Teletrabajo",
    )

    def _compute_telework_count(self):
        for rec in self:
            rec.telework_count = self.env["teletrabajo.calendario"].search_count([("employee_id", "=", rec.id)])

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

    def action_view_telework_config(self):
        self.ensure_one()
        Config = self.env["teletrabajo.empleado.config"].sudo()
        config = Config.search([("employee_id", "=", self.id)], limit=1)
        if not config:
            config = Config.create({"employee_id": self.id})
        return {
            "type": "ir.actions.act_window",
            "name": _("Configuración de Teletrabajo"),
            "res_model": "teletrabajo.empleado.config",
            "view_mode": "form",
            "res_id": config.id,
            "target": "current",
        }


class HrEmployee(models.Model):
    _name = "hr.employee"
    _inherit = ["hr.employee", "teletrabajo.employee.mixin"]

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        for employee in employees:
            self.env["teletrabajo.empleado.config"].create({"employee_id": employee.id})
        return employees


class HrEmployeePublic(models.Model):
    _name = "hr.employee.public"
    _inherit = ["hr.employee.public", "teletrabajo.employee.mixin"]
