"""Días de la semana: catálogo para los formularios y relación con los campos de la configuración."""

from odoo import fields, models

# Única fuente de verdad: código del día (0 = lunes, como date.weekday()) y su campo en la configuración.
WEEKDAY_FIELDS = {
    "0": "wfh_mon",
    "1": "wfh_tue",
    "2": "wfh_wed",
    "3": "wfh_thu",
    "4": "wfh_fri",
    "5": "wfh_sat",
    "6": "wfh_sun",
}


def get_active_weekday_codes(config):
    """Códigos de los días base marcados en una configuración, que puede estar vacía."""
    return [code for code, field in WEEKDAY_FIELDS.items() if config[field]]


class BerpiaWfhWeekday(models.Model):
    _name = "berpia.wfh.weekday"
    _description = "Día de la Semana"
    _order = "code"

    name = fields.Char(string="Día", required=True)
    code = fields.Char(string="Código", required=True, help="0 para Lunes, 6 para Domingo")
