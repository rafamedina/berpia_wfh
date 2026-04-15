{
    "name": "Teletrabajo2",
    "version": "1.0.0",
    "summary": "Teletrabajo2 Summary",
    "author": "",
    "website": "",
    "category": "",
    "depends": ["base", "web", "hr", "hr_skills", "mail"],
    "data": [
        "security/teletrabajo_security.xml",
        "security/ir.model.access.csv",
        "security/teletrabajo_rules.xml",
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
