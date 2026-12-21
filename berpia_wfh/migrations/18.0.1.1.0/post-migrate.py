"""Renombra en español el grupo Administrador.

Al actualizar, Odoo conserva la traducción que ya existía, así que el nombre nuevo solo
llegaría en inglés. Se cambia únicamente si sigue teniendo el nombre antiguo, para no
pisar un nombre puesto a mano.
"""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if not env["res.lang"].search_count([("code", "=", "es_ES")]):
        return
    group = env.ref("berpia_wfh.group_wfh_admin", raise_if_not_found=False)
    if group and group.with_context(lang="es_ES").name == "Administrador":
        group.update_field_translations(
            "name", {"es_ES": "Administrador (todos los empleados)"}
        )
