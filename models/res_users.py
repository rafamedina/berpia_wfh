from odoo import fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    teletrabajo_role = fields.Selection(
        [("admin", "Administrador")],
        string="Teletrabajo-Wavext",
        default=False,
    )

    def _is_teletrabajo_admin(self):
        """Devuelve True si el usuario tiene rol admin de teletrabajo o pertenece al grupo admin."""
        self.ensure_one()
        return self.sudo().teletrabajo_role == "admin" or self.has_group("Teletrabajo2.group_teletrabajo_admin")

    def _can_manage_telework(self, employee):
        """Devuelve True si el usuario resuelve el teletrabajo del empleado: administrador o responsable directo."""
        self.ensure_one()
        employee = employee.sudo()
        is_manager = employee.parent_id.user_id == self and employee.user_id != self
        return is_manager or self._is_teletrabajo_admin()
