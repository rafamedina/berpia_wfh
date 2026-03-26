# -*- coding: utf-8 -*-
import logging

from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class CalendarioTeletrabajo(models.Model):
    _name = "calendario.teletrabajo"
    _description = "CalendarioTeletrabajo"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Descripcion", required=True, copy=False, default=lambda self: _("Nuevo"))

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )

    date_start = fields.Date(string="Inicio", required=True, tracking=True)
    date_stop = fields.Date(string="Fin", required=True, tracking=True)
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("pending", "Pendiente de Aprobación"),
            ("approved", "Aprobado"),
            ("refused", "Rechazado"),
        ],
        string="Estado",
        default="draft",
        tracking=True,
    )
    manager_id = fields.Many2one(
        "hr.employee",
        string="Responsable",
        compute="_compute_manager_id",
        store=True,
        tracking=True,
    )
    telework_type = fields.Selection(
        [
            ("hybrid", "Híbrido"),
            ("full_remote", "100% Remoto"),
            ("punctual", "Puntual"),
        ],
        string="Modalidad",
        default="hybrid",
        required=True,
        tracking=True,
    )
    is_hatched = fields.Boolean(compute="_compute_is_hatched", string="Hatched", store=True)
    reason = fields.Text(string="Motivo", tracking=True)
    attachment_ids = fields.Many2many(
        "ir.attachment",
        string="Adjuntos",
        help="Archivos adjuntos a la solicitud de teletrabajo.",
    )

    @api.depends("employee_id")
    def _compute_manager_id(self):
        for request in self:
            request.manager_id = request.employee_id.parent_id

    @api.depends("state")
    def _compute_is_hatched(self):
        for request in self:
            request.is_hatched = request.state == "refused"
