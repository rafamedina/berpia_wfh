"""Empleado: contador, accesos a su teletrabajo y creación automática de su
configuración.
"""

from odoo import _, api, fields, models


class BerpiaWfhEmployeeMixin(models.AbstractModel):
    _name = "berpia.wfh.employee.mixin"
    _description = (
        "Common remote work actions and fields for hr.employee and hr.employee.public"
    )

    wfh_count = fields.Integer(
        compute="_compute_wfh_count",
        string="Remote Work Records",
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
            "name": _("Remote Work Calendar"),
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
            "name": _("Remote Work Configuration"),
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


class HrEmployeePublic(models.Model):
    _name = "hr.employee.public"
    _inherit = ["hr.employee.public", "berpia.wfh.employee.mixin"]
