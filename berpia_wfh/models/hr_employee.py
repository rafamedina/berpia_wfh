"""Empleado: contador, accesos a su teletrabajo, creación automática de su
configuración y limpieza de sus días futuros al archivarlo.
"""

from odoo import _, api, fields, models
from odoo.tools import format_date


class BerpiaWfhEmployeeMixin(models.AbstractModel):
    _name = "berpia.wfh.employee.mixin"
    _description = (
        "Common remote work actions and fields for hr.employee and hr.employee.public"
    )

    wfh_count = fields.Integer(
        compute="_compute_wfh_count",
        string="Remote work records",
    )

    def _compute_wfh_count(self):
        for rec in self:
            rec.wfh_count = self.env["berpia.wfh.calendar"].search_count(
                [("employee_id", "=", rec.id)]
            )

    def action_view_wfh_calendar(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Remote work calendar"),
            "res_model": "berpia.wfh.calendar",
            "view_mode": "calendar,list,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
            "target": "current",
        }

    def action_view_wfh_config(self):
        self.ensure_one()
        Config = self.env["berpia.wfh.employee.config"]
        config = Config.sudo().search(
            [("employee_id", "=", self.id)]
        ) or Config._create_default(self)
        config.with_env(self.env).check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Remote work configuration"),
            "res_model": "berpia.wfh.employee.config",
            "view_mode": "form",
            "res_id": config.id,
            "target": "current",
        }


class HrEmployee(models.Model):
    _name = "hr.employee"
    _inherit = ["hr.employee", "berpia.wfh.employee.mixin"]

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        self.env["berpia.wfh.employee.config"]._create_default(employees)
        return employees

    def write(self, vals):
        result = super().write(vals)
        if "active" in vals and not vals["active"]:
            self.filtered(lambda employee: not employee.active)._wfh_clear_future_days()
        return result

    def _wfh_clear_future_days(self):
        """Al archivar: quita sus días de teletrabajo futuros y deja su configuración
        pendiente de validar, por si vuelve.

        Los días pasados se conservan como historial. Si ya tiene una fecha de salida
        futura, se conservan también los días hasta esa fecha. Se hace con sudo():
        quien archiva suele ser de RRHH y no gestiona el teletrabajo del empleado.
        """
        today = fields.Date.context_today(self)
        Calendar = self.env["berpia.wfh.calendar"].sudo()
        Config = self.env["berpia.wfh.employee.config"].sudo()
        for employee in self.sudo():
            cutoff = max(today, employee.departure_date or today)
            days = Calendar.search(
                [("employee_id", "=", employee.id), ("date", ">", cutoff)]
            )
            count = len(days)
            days.unlink()
            config = Config.search([("employee_id", "=", employee.id)])
            if not config:
                continue
            config.write({"wfh_state": "draft", "wfh_generated_until": False})
            config._message_log(
                body=_(
                    "Employee archived: %(count)s future remote work days after "
                    "%(date)s have been removed. If the employee comes back, validate "
                    "the configuration again.",
                    count=count,
                    date=format_date(self.env, cutoff),
                )
            )


class HrEmployeePublic(models.Model):
    _name = "hr.employee.public"
    _inherit = ["hr.employee.public", "berpia.wfh.employee.mixin"]
