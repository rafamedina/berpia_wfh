# Manifiesto: nombre, dependencias y archivos de datos, en el orden en que se cargan.
{
    "name": "berpia-wfh",
    "version": "18.0.1.0.0",
    "summary": "Gestión de días de teletrabajo por empleado",
    "author": "Wavext",
    "website": "https://wavext.com",
    "category": "Human Resources/Remote Work",
    "depends": ["hr", "mail"],
    "data": [
        "security/wfh_groups.xml",
        "security/ir.model.access.csv",
        "security/wfh_rules.xml",
        "data/wfh_weekday_data.xml",
        "data/mail_template_data.xml",
        "views/wfh_calendar_views.xml",
        "views/wfh_employee_config_views.xml",
        "views/hr_employee_views.xml",
        "views/res_users_views.xml",
        "views/wfh_menus.xml",
    ],
    "application": True,
    "license": "LGPL-3",
}
