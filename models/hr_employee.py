# -*- coding: utf-8 -*-
from odoo import _, api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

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

    def action_view_telework_config(self):
        self.ensure_one()
        config = self.env["teletrabajo.empleado.config"].sudo().search([("employee_id", "=", self.id)], limit=1)
        if not config:
            config = self.env["teletrabajo.empleado.config"].sudo().create({"employee_id": self.id})

        return {
            "type": "ir.actions.act_window",
            "name": _("Configuración de Teletrabajo"),
            "res_model": "teletrabajo.empleado.config",
            "view_mode": "form",
            "res_id": config.id,
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        employees = super(HrEmployee, self).create(vals_list)
        for employee in employees:
            self.env["teletrabajo.empleado.config"].create({"employee_id": employee.id})
        return employees


class HrEmployeePublic(models.Model):
    _inherit = "hr.employee.public"

    telework_count = fields.Integer(compute="_compute_telework_count", string="Registros Teletrabajo")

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
        config = self.env["teletrabajo.empleado.config"].sudo().search([("employee_id", "=", self.id)], limit=1)
        if not config:
            config = self.env["teletrabajo.empleado.config"].sudo().create({"employee_id": self.id})

        return {
            "type": "ir.actions.act_window",
            "name": _("Configuración de Teletrabajo"),
            "res_model": "teletrabajo.empleado.config",
            "view_mode": "form",
            "res_id": config.id,
            "target": "current",
        }
