{
    "name": "Teletrabajo2",
    "version": "1.0.0",
    "summary": "Teletrabajo2 Summary",
    "author": "",
    "website": "",
    "category": "",
    "depends": ["base", "web", "hr", "hr_skills", "mail"],
    "data": [
        "data/teletrabajo_weekday_data.xml",
        "data/mail_template_data.xml",
        "security/teletrabajo_security.xml",
        "security/ir.model.access.csv",
        "security/teletrabajo_rules.xml",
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
