{
    "name": "Teletrabajo2",
    "version": "18.0.1.0.0",
    "summary": "Gestión de días de teletrabajo por empleado",
    "author": "Wavext",
    "website": "https://wavext.com",
    "category": "Human Resources/Remote Work",
    "depends": ["base", "web", "hr", "mail"],
    "data": [
        "data/teletrabajo_weekday_data.xml",
        "security/teletrabajo_security.xml",
        "security/ir.model.access.csv",
        "security/teletrabajo_rules.xml",
        "data/mail_templates.xml",
        "views/res_users_views.xml",
        "views/empleado_config_views.xml",
        "views/hr_employee_views.xml",
        "views/calendario_teletrabajo_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "Teletrabajo2/static/src/**/*",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
    "license": "LGPL-3",
}
