"""Helpers de mapeo de días semanales para teletrabajo.

WEEKDAY_FIELDS es la única fuente de verdad del orden y relación entre
los Boolean de `teletrabajo.empleado.config` y el código ISO (L=0 ... D=6).
"""

WEEKDAY_FIELDS = (
    ("telework_mon", "0"),
    ("telework_tue", "1"),
    ("telework_wed", "2"),
    ("telework_thu", "3"),
    ("telework_fri", "4"),
    ("telework_sat", "5"),
    ("telework_sun", "6"),
)

CODE_TO_FIELD = {code: field for field, code in WEEKDAY_FIELDS}
FIELD_TO_CODE = {field: code for field, code in WEEKDAY_FIELDS}


def get_active_weekday_codes(config):
    """Devuelve los códigos ISO activos en una config.

    :param config: recordset singleton de teletrabajo.empleado.config
    :return: lista de str (['0', '2', '4'] por ejemplo)
    """
    return [code for field, code in WEEKDAY_FIELDS if config[field]]
