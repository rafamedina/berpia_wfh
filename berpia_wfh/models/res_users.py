"""Usuario: rol de administrador de teletrabajo y regla que decide quién gestiona a cada
empleado.
"""

from odoo import fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    wfh_role = fields.Selection(
        [("admin", "Approves own requests")],
        string="Remote work-Wavext",
        default=False,
        help="For people without a manager: they can approve their own remote work "
        "requests. It does not give access to other employees; for that, use the "
        "'Administrator (all employees)' group.",
    )

    def _is_wfh_admin(self):
        """Devuelve True si el usuario tiene rol admin de teletrabajo o pertenece al
        grupo admin.
        """
        self.ensure_one()
        return self.sudo().wfh_role == "admin" or self.has_group(
            "berpia_wfh.group_wfh_admin"
        )

    def _can_manage_wfh(self, employee):
        """Devuelve True si el usuario resuelve el teletrabajo del empleado:
        administrador o responsable directo.
        """
        self.ensure_one()
        employee = employee.sudo()
        is_manager = employee.parent_id.user_id == self and employee.user_id != self
        return is_manager or self._is_wfh_admin()
