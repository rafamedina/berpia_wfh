"""Día de teletrabajo: campos, cálculos y validaciones.

Los permisos están en wfh_calendar_access.py, las acciones en wfh_calendar_flow.py
y los avisos por correo en wfh_calendar_mail.py.
"""

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .wfh_weekday import get_active_weekday_codes

# Tipos que se pueden solicitar a mano. Los días base solo los genera la configuración.
MANUAL_REQUEST_TYPES = [
    ("extra", "Extra remote work day"),
    ("swap", "Remote work day swap"),
    ("pattern_change", "Base day change"),
]


class BerpiaWfhCalendar(models.Model):
    _name = "berpia.wfh.calendar"
    _description = "Remote work calendar"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(compute="_compute_name", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )
    manager_id = fields.Many2one(
        "hr.employee",
        string="Manager",
        compute="_compute_manager_id",
        store=True,
    )
    date = fields.Date(required=True, tracking=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("requested", "Requested"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        string="Status",
        default="draft",
        copy=False,
        tracking=True,
    )
    request_type = fields.Selection(
        [("base", "Base day (automatic)"), *MANUAL_REQUEST_TYPES],
        string="Request type",
        default="extra",
        required=True,
        tracking=True,
    )
    manual_request_type = fields.Selection(
        MANUAL_REQUEST_TYPES,
        string="Manual request type",
        compute="_compute_manual_request_type",
        inverse="_inverse_manual_request_type",
    )
    reason = fields.Text(string="Request reason", tracking=True)
    rejection_reason = fields.Text(string="Rejection reason", tracking=True)
    day_to_replace_id = fields.Many2one(
        "berpia.wfh.weekday",
        string="Base day to change",
        ondelete="restrict",
        help="For 'Base day change', indicate which day of your weekly pattern you "
        "want to change.",
        tracking=True,
    )
    available_weekday_ids = fields.Many2many(
        "berpia.wfh.weekday",
        string="Available weekdays",
        compute="_compute_available_weekdays",
    )
    swap_calendar_record_id = fields.Many2one(
        "berpia.wfh.calendar",
        string="Day to cancel",
        ondelete="set null",
        help="Select the approved remote work day you will give up in exchange for "
        "the new date.",
        tracking=True,
    )
    can_edit_employee_id = fields.Boolean(
        string="Can change employee",
        compute="_compute_can_edit_employee_id",
    )
    display_approve_buttons = fields.Boolean(
        string="Show approval buttons",
        compute="_compute_display_approve_buttons",
    )
    # Nombres que reconoce la vista calendario de Odoo, con el mismo criterio que
    # Ausencias (hr.leave).
    is_hatched = fields.Boolean(string="Hatched", compute="_compute_calendar_style")
    is_striked = fields.Boolean(
        string="Struck through", compute="_compute_calendar_style"
    )

    _sql_constraints = [
        (
            "unique_employee_date",
            "unique(employee_id, date)",
            "A remote work record already exists for this employee on that date.\n\n"
            "If it was rejected, delete it before requesting it again. To swap one "
            "day for another, "
            "use 'New date' with the free day and select the current day in 'Day to "
            "cancel'.",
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
        """Muestra la fecha en lugar del empleado al elegir el día que se cancela en un
        intercambio.
        """
        if self.env.context.get("show_date"):
            for rec in self:
                rec.display_name = (
                    rec.date.strftime("%d/%m/%Y") if rec.date else rec.name
                )
        else:
            return super()._compute_display_name()

    @api.depends("employee_id.parent_id")
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id

    @api.depends("request_type")
    def _compute_manual_request_type(self):
        for rec in self:
            rec.manual_request_type = (
                rec.request_type if rec.request_type != "base" else False
            )

    def _inverse_manual_request_type(self):
        for rec in self:
            if rec.manual_request_type:
                rec.request_type = rec.manual_request_type

    @api.depends("employee_id")
    def _compute_available_weekdays(self):
        for rec in self:
            codes = get_active_weekday_codes(rec._get_wfh_config())
            rec.available_weekday_ids = self.env["berpia.wfh.weekday"].search(
                [("code", "in", codes)]
            )

    @api.depends_context("uid")
    def _compute_can_edit_employee_id(self):
        self.can_edit_employee_id = self.env.user.has_group(
            "berpia_wfh.group_wfh_manager"
        )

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
                raise ValidationError(_("The 'Request reason' field is required."))

    @api.constrains("request_type", "day_to_replace_id", "employee_id")
    def _check_replacement_required(self):
        for rec in self.filtered(lambda r: r.request_type == "pattern_change"):
            active_codes = get_active_weekday_codes(rec._get_wfh_config())
            if not active_codes:
                raise ValidationError(
                    _(
                        "You cannot request a base day change because you currently "
                        "have 0 remote work days configured."
                    )
                )
            if len(active_codes) > 1 and not rec.day_to_replace_id:
                raise ValidationError(
                    _(
                        "You have several base days configured. You must select which "
                        "one you want to change."
                    )
                )
            if rec.day_to_replace_id and rec.day_to_replace_id.code not in active_codes:
                raise ValidationError(
                    _("The day you want to change is not one of your base days.")
                )

    @api.constrains("request_type", "swap_calendar_record_id", "employee_id")
    def _check_swap_target(self):
        # sudo: el día indicado puede ser de otro empleado y no ser legible por el
        # usuario.
        for rec in self.sudo().filtered(lambda r: r.request_type == "swap"):
            target = rec.swap_calendar_record_id
            if target.employee_id != rec.employee_id or target.state != "approved":
                raise ValidationError(
                    _(
                        "You must select which approved day of the same employee you "
                        "want to replace."
                    )
                )

    # Utilidades

    def _get_wfh_config(self):
        """Configuración del empleado; vacía si todavía no tiene."""
        self.ensure_one()
        return (
            self.env["berpia.wfh.employee.config"]
            .sudo()
            .search([("employee_id", "=", self.employee_id.id)])
        )
