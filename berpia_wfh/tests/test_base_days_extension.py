"""Días base: horizonte de 12 meses y ampliación automática cada 6 meses."""

from dateutil.relativedelta import relativedelta
from freezegun import freeze_time

from odoo.tests import tagged

from .common import MONDAY, WEEK, WfhCommon

YEAR = relativedelta(months=12)
HALF_YEAR = relativedelta(months=6)


@tagged("post_install", "-at_install", "berpia_wfh")
class TestBaseDaysExtension(WfhCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cron = cls.env.ref("berpia_wfh.ir_cron_extend_base_days")

    def _validate(self, day=MONDAY):
        with freeze_time(day):
            self.config._apply_validation(day)

    def _run_cron(self, day):
        with freeze_time(day):
            self.Config._cron_extend_base_days()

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
        self.employee.active = False
        self._run_cron(MONDAY + HALF_YEAR)
        self.assertEqual(self.config.wfh_generated_until, MONDAY + YEAR)
        self.assertFalse(self._days(employee=self.coworker))

    def test_cron_job(self):
        self.assertTrue(self.cron.active)
        self.assertEqual(
            (self.cron.interval_number, self.cron.interval_type), (6, "months")
        )
        self.assertEqual(self.cron.code.strip(), "model._cron_extend_base_days()")
