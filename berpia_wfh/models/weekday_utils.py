"""Helpers de mapeo de días semanales para teletrabajo.

WEEKDAY_FIELDS es la única fuente de verdad del orden y relación entre
los Boolean de `berpia.wfh.employee.config` y el código ISO (L=0 ... D=6).
"""

WEEKDAY_FIELDS = (
    ("wfh_mon", "0"),
    ("wfh_tue", "1"),
    ("wfh_wed", "2"),
    ("wfh_thu", "3"),
    ("wfh_fri", "4"),
    ("wfh_sat", "5"),
    ("wfh_sun", "6"),
)

CODE_TO_FIELD = {code: field for field, code in WEEKDAY_FIELDS}


def get_active_weekday_codes(config):
    """Devuelve los códigos ISO activos en una config.

    :param config: recordset vacío o singleton de berpia.wfh.employee.config
    :return: lista de str (['0', '2', '4'] por ejemplo)
    """
    return [code for field, code in WEEKDAY_FIELDS if config[field]]
