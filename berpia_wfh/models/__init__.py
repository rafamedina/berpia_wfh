"""Carga de modelos. wfh_calendar debe ir antes que wfh_calendar_access y wfh_calendar_flow, que lo amplían."""

from . import (
    hr_employee,
    res_users,
    wfh_calendar,
    wfh_calendar_access,
    wfh_calendar_flow,
    wfh_employee_config,
    wfh_weekday,
)
