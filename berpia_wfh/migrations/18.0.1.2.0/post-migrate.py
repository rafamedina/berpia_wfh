"""Los avisos por correo salen en el idioma de quien los recibe.

Las plantillas se cargan una sola vez (noupdate), así que en las bases existentes no
reciben el idioma nuevo al actualizar. Se rellena solo si está vacío, para no pisar un
idioma puesto a mano.
"""

from odoo import SUPERUSER_ID, api

MANAGER_LANG = (
    "{{ object.employee_id.parent_id.user_id.lang"
    " or object.employee_id.parent_id.work_contact_id.lang or '' }}"
)
EMPLOYEE_LANG = (
    "{{ object.employee_id.user_id.lang"
    " or object.employee_id.work_contact_id.lang or '' }}"
)
TEMPLATES = {
    "berpia_wfh.mail_template_wfh_requested": MANAGER_LANG,
    "berpia_wfh.mail_template_wfh_approved": EMPLOYEE_LANG,
    "berpia_wfh.mail_template_wfh_rejected": EMPLOYEE_LANG,
}


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid, lang in TEMPLATES.items():
        template = env.ref(xmlid, raise_if_not_found=False)
        if template and not template.lang:
            template.lang = lang
