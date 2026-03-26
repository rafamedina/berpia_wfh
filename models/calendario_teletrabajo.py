# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class TeletrabajoCalendario(models.Model):
    _name = "teletrabajo.calendario"
    _description = "Teletrabajo Calendario"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )
    date = fields.Date(string="Fecha", required=True, tracking=True)
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("requested", "Solicitado"),
            ("approved", "Aprobado"),
            ("rejected", "Rechazado"),
        ],
        string="Estado",
        default="draft",
        tracking=True,
    )

    # Keeping some existing logic if useful, or simplifying to spec
    manager_id = fields.Many2one(
        "hr.employee",
        string="Responsable",
        compute="_compute_manager_id",
        store=True,
        tracking=True,
    )

    @api.depends("employee_id")
    def _compute_manager_id(self):
        for request in self:
            request.manager_id = request.employee_id.parent_id

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe una solicitud para este empleado en esta fecha.",
        ),
    ]
