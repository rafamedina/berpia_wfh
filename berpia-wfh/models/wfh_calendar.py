"""Día de teletrabajo: campos, cálculos y validaciones.

Los permisos están en wfh_calendar_access.py, las acciones en wfh_calendar_flow.py
y los avisos por correo en wfh_calendar_mail.py.
"""

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .wfh_weekday import get_active_weekday_codes

# Tipos que se pueden solicitar a mano. Los días base solo los genera la configuración.
MANUAL_REQUEST_TYPES = [
    ("extra", "Día Extra de Teletrabajo"),
    ("swap", "Cambio de Día de Teletrabajo"),
    ("pattern_change", "Cambio de Día Base"),
]


class BerpiaWfhCalendar(models.Model):
    _name = "berpia.wfh.calendar"
    _description = "Teletrabajo Calendario"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Nombre", compute="_compute_name", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )
    manager_id = fields.Many2one(
        "hr.employee",
        string="Responsable",
        compute="_compute_manager_id",
        store=True,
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
        copy=False,
        tracking=True,
    )
    request_type = fields.Selection(
        [("base", "Día Base (Automático)"), *MANUAL_REQUEST_TYPES],
        string="Tipo de Solicitud",
        default="extra",
        required=True,
        tracking=True,
    )
    manual_request_type = fields.Selection(
        MANUAL_REQUEST_TYPES,
        string="Tipo de Solicitud Manual",
        compute="_compute_manual_request_type",
        inverse="_inverse_manual_request_type",
    )
    reason = fields.Text(string="Motivo de la solicitud", tracking=True)
    rejection_reason = fields.Text(string="Motivo de la denegación", tracking=True)
    day_to_replace_id = fields.Many2one(
        "berpia.wfh.weekday",
        string="Día Base a Cambiar",
        ondelete="restrict",
        help="Para 'Cambio de Día Base', indica qué día de tu patrón semanal quieres cambiar.",
        tracking=True,
    )
    available_weekday_ids = fields.Many2many("berpia.wfh.weekday", compute="_compute_available_weekdays")
    swap_calendar_record_id = fields.Many2one(
        "berpia.wfh.calendar",
        string="Día que quieres cancelar",
        ondelete="set null",
        help="Selecciona el día de teletrabajo aprobado que vas a devolver a cambio de la nueva fecha.",
        tracking=True,
    )
    can_edit_employee_id = fields.Boolean(
        string="Puede cambiar empleado",
        compute="_compute_can_edit_employee_id",
    )
    display_approve_buttons = fields.Boolean(
        string="Mostrar botones de aprobación",
        compute="_compute_display_approve_buttons",
    )
    # Nombres que reconoce la vista calendario de Odoo, con el mismo criterio que Ausencias (hr.leave).
    is_hatched = fields.Boolean(string="Rayado", compute="_compute_calendar_style")
    is_striked = fields.Boolean(string="Tachado", compute="_compute_calendar_style")

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "Ya existe un registro de teletrabajo para este empleado en esa fecha.\n\n"
            "Si fue rechazado, elimínalo antes de volver a solicitarla. Si quieres cambiar un día por otro, "
            "usa 'Nueva Fecha' con el día libre y elige el día actual en 'Día que quieres cancelar'.",
        ),
    ]

    # Cálculos

    @api.depends("employee_id")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.employee_id.name

    @api.depends("date")
    @api.depends_context("show_date")
    def _compute_display_name(self):
        """Muestra la fecha en lugar del empleado al elegir el día que se cancela en un intercambio."""
        if self.env.context.get("show_date"):
            for rec in self:
                rec.display_name = rec.date.strftime("%d/%m/%Y") if rec.date else rec.name
        else:
            super()._compute_display_name()

    @api.depends("employee_id.parent_id")
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id

    @api.depends("request_type")
    def _compute_manual_request_type(self):
        for rec in self:
            rec.manual_request_type = rec.request_type if rec.request_type != "base" else False

    def _inverse_manual_request_type(self):
        for rec in self:
            if rec.manual_request_type:
                rec.request_type = rec.manual_request_type

    @api.depends("employee_id")
    def _compute_available_weekdays(self):
        for rec in self:
            codes = get_active_weekday_codes(rec._get_wfh_config())
            rec.available_weekday_ids = self.env["berpia.wfh.weekday"].search([("code", "in", codes)])

    @api.depends_context("uid")
    def _compute_can_edit_employee_id(self):
        self.can_edit_employee_id = self.env.user.has_group("berpia-wfh.group_wfh_manager")

    @api.depends_context("uid")
    @api.depends("employee_id.parent_id.user_id", "employee_id.user_id")
    def _compute_display_approve_buttons(self):
        for rec in self:
            rec.display_approve_buttons = self.env.user._can_manage_wfh(rec.employee_id)

    @api.depends("state")
    def _compute_calendar_style(self):
        for rec in self:
            rec.is_striked = rec.state == "rejected"
            rec.is_hatched = rec.state not in ("approved", "rejected")

    # Validaciones

    @api.constrains("reason", "request_type")
    def _check_reason_required(self):
        for rec in self:
            if rec.request_type != "base" and not rec.reason:
                raise ValidationError(_("El campo 'Motivo de la solicitud' es obligatorio."))

    @api.constrains("request_type", "day_to_replace_id", "employee_id")
    def _check_replacement_required(self):
        for rec in self.filtered(lambda r: r.request_type == "pattern_change"):
            active_codes = get_active_weekday_codes(rec._get_wfh_config())
            if not active_codes:
                raise ValidationError(
                    _(
                        "No puedes solicitar un Cambio de Día Base porque actualmente tienes 0 días de teletrabajo configurados."
                    )
                )
            if len(active_codes) > 1 and not rec.day_to_replace_id:
                raise ValidationError(
                    _("Tienes varios días base configurados. Debes seleccionar cuál de ellos quieres cambiar.")
                )
            if rec.day_to_replace_id and rec.day_to_replace_id.code not in active_codes:
                raise ValidationError(_("El día que quieres cambiar no es uno de tus días base."))

    @api.constrains("request_type", "swap_calendar_record_id", "employee_id")
    def _check_swap_target(self):
        # sudo: el día indicado puede ser de otro empleado y no ser legible por el usuario.
        for rec in self.sudo().filtered(lambda r: r.request_type == "swap"):
            target = rec.swap_calendar_record_id
            if target.employee_id != rec.employee_id or target.state != "approved":
                raise ValidationError(_("Debes seleccionar qué día aprobado del mismo empleado quieres sustituir."))

    # Utilidades

    def _get_wfh_config(self):
        """Configuración del empleado; vacía si todavía no tiene."""
        self.ensure_one()
        return self.env["berpia.wfh.employee.config"].sudo().search([("employee_id", "=", self.employee_id.id)])
