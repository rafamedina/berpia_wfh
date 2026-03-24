# -*- coding: utf-8 -*-
import logging

from odoo import models, fields

_logger = logging.getLogger(__name__)


class CalendarioTeletrabajo(models.Model):
    _name = "calendario.teletrabajo"
    _description = "CalendarioTeletrabajo"

    name = fields.Char("Name")
