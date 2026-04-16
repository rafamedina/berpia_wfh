# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class TeletrabajoWeekday(models.Model):
    _name = "teletrabajo.weekday"
    _description = "Día de la Semana"
    _order = "code"

    name = fields.Char(string="Día", required=True)
    code = fields.Char(string="Código", required=True, help="0 para Lunes, 6 para Domingo")


class TeletrabajoCalendario(models.Model):
    _name = "teletrabajo.calendario"
    _description = "Teletrabajo Calendario"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    name = fields.Char(string="Nombre", compute="_compute_name", store=True)

    @api.depends("employee_id", "date")
    def _compute_name(self):
        for rec in self:
            rec.name = "Teletrabajo"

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

    request_type = fields.Selection(
        [
            ("exception", "Excepción"),
        ],
        string="Tipo de Solicitud",
        default="exception",
        required=True,
        tracking=True,
    )

    day_to_replace_id = fields.Many2one(
        "teletrabajo.weekday",
        string="Día a Sustituir",
        help="Si se aprueba por sustitución, qué día base de esta semana se reemplaza.",
        tracking=True,
    )

    available_weekday_ids = fields.Many2many("teletrabajo.weekday", compute="_compute_available_weekdays", store=False)

    reason = fields.Text(string="Motivo de la solicitud", tracking=True)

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

    @api.depends(
        "employee_id",
        "employee_id.telework_mon",
        "employee_id.telework_tue",
        "employee_id.telework_wed",
        "employee_id.telework_thu",
        "employee_id.telework_fri",
        "employee_id.telework_sat",
        "employee_id.telework_sun",
    )
    def _compute_available_weekdays(self):
        for rec in self:
            codes = []
            if rec.employee_id.telework_mon:
                codes.append("0")
            if rec.employee_id.telework_tue:
                codes.append("1")
            if rec.employee_id.telework_wed:
                codes.append("2")
            if rec.employee_id.telework_thu:
                codes.append("3")
            if rec.employee_id.telework_fri:
                codes.append("4")
            if rec.employee_id.telework_sat:
                codes.append("5")
            if rec.employee_id.telework_sun:
                codes.append("6")
            rec.available_weekday_ids = self.env["teletrabajo.weekday"].search([("code", "in", codes)])

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe una solicitud para este empleado en esta fecha.",
        ),
    ]

    def action_requested(self):
        template = self.env.ref("Teletrabajo2.email_template_teletrabajo_solicitud", raise_if_not_found=False)
        for rec in self:
            rec.state = "requested"
            if rec.employee_id.parent_id.user_id:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=rec.employee_id.parent_id.user_id.id,
                    summary=_("Solicitud de teletrabajo excepcional: %s") % rec.employee_id.name,
                    note=_("El empleado ha solicitado teletrabajo para el día %s") % rec.date,
                )
            if template and rec.employee_id.parent_id.work_email:
                template.send_mail(rec.id, force_send=True)

    def action_approve_sum(self):
        for rec in self:
            rec.state = "approved"
            rec._feedback_activities()

    def action_approve_sub(self):
        for rec in self:
            if not rec.day_to_replace_id:
                raise ValidationError(
                    _("Debes seleccionar qué día base vas a sustituir antes de aprobar por sustitución.")
                )

            current_weekday = rec.date.weekday()
            monday_of_week = rec.date - timedelta(days=current_weekday)
            target_date = monday_of_week + timedelta(days=int(rec.day_to_replace_id.code))

            base_record = self.env["teletrabajo.calendario"].search(
                [("employee_id", "=", rec.employee_id.id), ("date", "=", target_date), ("request_type", "=", "base")],
                limit=1,
            )

            if base_record:
                base_record.unlink()

            rec.state = "approved"
            rec._feedback_activities()

    def action_reject(self):
        for rec in self:
            rec.state = "rejected"
            rec._feedback_activities()

    def _feedback_activities(self):
        for rec in self:
            activities = rec.activity_ids.filtered(lambda a: a.user_id == self.env.user)
            activities.action_feedback(feedback=_("Procesado por el responsable."))
