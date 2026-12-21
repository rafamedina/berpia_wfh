"""Permisos sobre los días de teletrabajo: qué puede crear, modificar, resolver y borrar
cada usuario.

El responsable directo y el administrador tienen control completo. El empleado solo
solicita.
Las acciones de wfh_calendar_flow.py comprueban _check_can_process y escriben con
sudo(), sin estos límites.
"""

from odoo import _, api, models
from odoo.exceptions import ValidationError

# Contenido de la solicitud: el empleado no lo modifica una vez resuelta.
REQUEST_FIELDS = {
    "employee_id",
    "date",
    "request_type",
    "manual_request_type",
    "reason",
    "day_to_replace_id",
    "swap_calendar_record_id",
}


# El modelo se reparte por temas en varios ficheros a propósito (ver wfh_calendar.py).
# pylint: disable=consider-merging-classes-inherited
class BerpiaWfhCalendar(models.Model):
    _inherit = "berpia.wfh.calendar"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Se comprueba el resultado y no los valores: el contexto también puede fijar
        # valores por defecto.
        records._check_unmanaged_is_draft()
        return records

    def write(self, vals):
        self._check_unmanaged_write(vals)
        result = super().write(vals)
        if "employee_id" in vals:
            # Permisos y reglas deben cumplirse también con el empleado nuevo.
            self.check_access("write")
            self._check_unmanaged_is_draft()
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_approved(self):
        if any(rec.state == "approved" for rec in self._filter_unmanaged()):
            raise ValidationError(
                _("Only the manager can cancel an approved remote work day.")
            )

    def _filter_unmanaged(self):
        """Registros de empleados que el usuario no gestiona."""
        if self.env.su:
            return self.browse()
        return self.filtered(
            lambda rec: not self.env.user._can_manage_wfh(rec.employee_id)
        )

    def _check_unmanaged_is_draft(self):
        if any(
            rec.state != "draft" or rec.request_type == "base"
            for rec in self._filter_unmanaged()
        ):
            raise ValidationError(
                _(
                    "Remote work requests are created as drafts and approved by the "
                    "manager."
                )
            )

    def _check_unmanaged_write(self, vals):
        unmanaged = self._filter_unmanaged()
        if not unmanaged:
            return
        if "state" in vals or vals.get("request_type") == "base":
            raise ValidationError(
                _("The status of a request can only be changed with the form buttons.")
            )
        if REQUEST_FIELDS & vals.keys() and any(
            rec.state in ("approved", "rejected") for rec in unmanaged
        ):
            raise ValidationError(
                _(
                    "You cannot modify a request that has already been approved or "
                    "rejected."
                )
            )
        if "rejection_reason" in vals:
            raise ValidationError(_("Only the manager can enter the rejection reason."))

    def _check_can_process(self):
        """Solo el responsable directo o un administrador resuelven una solicitud
        pendiente.
        """
        self.ensure_one()
        self.check_access("write")
        if not self.env.user._can_manage_wfh(self.employee_id):
            raise ValidationError(
                _(
                    "You cannot approve or reject this remote work request. The "
                    "direct manager must do it."
                )
            )
        if self.state != "requested":
            raise ValidationError(
                _("Only pending requests can be approved or rejected.")
            )
