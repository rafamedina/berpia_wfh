"""Días base: horizonte de 12 meses, ampliación automática cada 6 meses y festivos."""

from datetime import datetime, time

import pytz
from dateutil.relativedelta import relativedelta
from freezegun import freeze_time

from odoo.tests import tagged

from .common import FRIDAY, MONDAY, TUESDAY, WEDNESDAY, WEEK, WfhCommon

TZ = "Europe/Madrid"
YEAR = relativedelta(months=12)
HALF_YEAR = relativedelta(months=6)


@tagged("post_install", "-at_install", "berpia_wfh")
class TestBaseDaysExtension(WfhCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee.tz = TZ
        cls.calendar = cls.employee.resource_calendar_id
        cls.cron = cls.env.ref("berpia_wfh.ir_cron_extend_base_days")

    def _validate(self, day=MONDAY):
        with freeze_time(day):
            self.config._apply_validation(day)

    def _run_cron(self, day):
        with freeze_time(day):
            self.Config._cron_extend_base_days()

    def _holiday(self, day, calendar=None, company=None):
        """Festivo de un día completo en hora local, como lo guarda Odoo."""
        tz = pytz.timezone(TZ)

        def utc(moment):
            local = tz.localize(datetime.combine(day, moment))
            return local.astimezone(pytz.utc).replace(tzinfo=None)

        values = {
            "name": "Festivo",
            "date_from": utc(time.min),
            "date_to": utc(time(23, 59, 59)),
            "calendar_id": calendar.id if calendar else False,
        }
        Leaves = self.env["resource.calendar.leaves"]
        if company:
            Leaves = Leaves.with_company(company)
            values["company_id"] = company.id
        leave = Leaves.create(values)
        self.assertEqual(leave.company_id, company or self.env.company)
        return leave

    # Horizonte y ampliación

    def test_validation_generates_twelve_months(self):
        self._validate()
        self.assertEqual(self.config.wfh_generated_until, MONDAY + YEAR)
        days = self._days(request_type="base")
        self.assertEqual(days[0], MONDAY)
        self.assertLessEqual(days[-1], MONDAY + YEAR)
        self.assertGreater(days[-1], MONDAY + YEAR - WEEK)

    def test_cron_extends_six_months_more(self):
        self._validate()
        before = self._days(request_type="base")
        self._run_cron(MONDAY + HALF_YEAR)
        target = MONDAY + HALF_YEAR + YEAR
        self.assertEqual(self.config.wfh_generated_until, target)
        after = self._days(request_type="base")
        self.assertEqual(after[: len(before)], before)
        new_days = after[len(before) :]
        self.assertTrue(new_days)
        self.assertTrue(all(MONDAY + YEAR < d <= target for d in new_days))
        self.assertTrue(all(d.weekday() == 0 for d in new_days))

    def test_cron_keeps_cancelled_days(self):
        """Lo ya generado no se regenera: un día cancelado por el responsable sigue
        cancelado.
        """
        self._validate()
        cancelled = MONDAY + 10 * WEEK
        self.Calendar.search(
            [("employee_id", "=", self.employee.id), ("date", "=", cancelled)]
        ).unlink()
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertNotIn(cancelled, self._days())

    def test_cron_is_idempotent(self):
        self._validate()
        self._run_cron(MONDAY + HALF_YEAR)
        records = self.Calendar.search([("employee_id", "=", self.employee.id)])
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertEqual(
            self.Calendar.search([("employee_id", "=", self.employee.id)]), records
        )

    def test_cron_margin_never_below_six_months(self):
        self._validate()
        for months in (6, 12, 18):
            day = MONDAY + relativedelta(months=months)
            self._run_cron(day)
            self.assertGreaterEqual(self.config.wfh_generated_until, day + HALF_YEAR)

    def test_cron_continues_from_last_day_of_legacy_configs(self):
        """Configuraciones validadas antes de guardar hasta dónde se había generado."""
        self._validate()
        self.config.wfh_generated_until = False
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertEqual(self.config.wfh_generated_until, MONDAY + HALF_YEAR + YEAR)
        days = self._days(request_type="base")
        self.assertEqual(len(days), len(set(days)))
        self.assertGreater(days[-1], MONDAY + YEAR)

    def test_cron_skips_pending_and_archived(self):
        coworker_config = self._config(self.coworker)
        coworker_config.write({"max_wfh_days": 1, "wfh_tue": True})
        self._validate()
        with freeze_time(MONDAY):
            self.employee.active = False
        # Aunque la configuración siguiera validada, la tarea no genera para archivados.
        self.config.write({"wfh_state": "validated", "wfh_generated_until": MONDAY})
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertEqual(self.config.wfh_generated_until, MONDAY)
        self.assertEqual(self._days(), [MONDAY])
        self.assertFalse(self._days(employee=self.coworker))

    def test_cron_job(self):
        self.assertTrue(self.cron.active)
        self.assertEqual(
            (self.cron.interval_number, self.cron.interval_type), (6, "months")
        )
        self.assertEqual(self.cron.code.strip(), "model._cron_extend_base_days()")

    # Festivos

    def test_holiday_is_skipped_without_replacement(self):
        """Solo se quita ese día: no se cambia por otro de la semana y el resto de días
        base de esa semana se mantienen.
        """
        self.config.write({"wfh_wed": True})
        self._holiday(MONDAY, calendar=self.calendar)
        self._validate()
        week = [d for d in self._days() if d < MONDAY + WEEK]
        self.assertEqual(week, [WEDNESDAY])
        self.assertIn(MONDAY + WEEK, self._days())

    def test_holiday_for_all_calendars(self):
        self._holiday(MONDAY)
        self._validate()
        self.assertNotIn(MONDAY, self._days())

    def test_holiday_in_extension(self):
        self._validate()
        # Un lunes dentro del tramo que añade la tarea.
        day = MONDAY + YEAR + 4 * WEEK
        holiday = day - relativedelta(days=day.weekday())
        self._holiday(holiday, calendar=self.calendar)
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertNotIn(holiday, self._days())
        self.assertIn(holiday + WEEK, self._days())

    def test_other_calendar_or_company_holidays_do_not_apply(self):
        other_calendar = self.calendar.copy({"name": "Otro horario"})
        other_company = self.env["res.company"].create({"name": "Otra compañía"})
        self._holiday(MONDAY, calendar=other_calendar)
        self._holiday(MONDAY + WEEK, company=other_company)
        self._validate()
        self.assertIn(MONDAY, self._days())
        self.assertIn(MONDAY + WEEK, self._days())

    def test_holiday_only_affects_its_day(self):
        """El festivo se lee en la zona horaria del empleado: no se come el día
        siguiente ni el anterior.
        """
        self.config.write({"max_wfh_days": 3, "wfh_tue": True, "wfh_fri": True})
        self._holiday(TUESDAY, calendar=self.calendar)
        self._validate()
        week = [d for d in self._days() if d < MONDAY + WEEK]
        self.assertEqual(week, [MONDAY, FRIDAY])
