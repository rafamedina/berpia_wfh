"""Carga de modelos.

wfh_calendar debe ir antes que los wfh_calendar_*, que lo amplían.
"""

from . import (
    hr_employee,
    res_users,
    wfh_calendar,
    wfh_calendar_access,
    wfh_calendar_flow,
    wfh_calendar_mail,
    wfh_employee_config,
    wfh_weekday,
)
