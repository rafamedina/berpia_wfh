# -*- coding: utf-8 -*-
{
    'name': 'Teletrabajo2',
    'version': '1.0.0',
    'summary': """ Teletrabajo2 Summary """,
    'author': '',
    'website': '',
    'category': '',
    'depends': ['base', 'web'],
    'data': [
        'views/calendario_teletrabajo_views.xml',
        'security/ir.model.access.csv'
    ],
    'assets': {
              'web.assets_backend': [
                  'Teletrabajo2/static/src/**/*'
              ],
          },
    'application': True,
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
