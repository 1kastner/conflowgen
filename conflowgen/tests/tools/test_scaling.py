import datetime
import unittest

from conflowgen.tools import scaling


class TestGetScenarioDurationDays(unittest.TestCase):
    def test_single_day(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 2)
        self.assertEqual(1, scaling.get_scenario_duration_days(start, end))

    def test_multiple_days(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 11)
        self.assertEqual(10, scaling.get_scenario_duration_days(start, end))

    def test_across_month(self):
        start = datetime.date(2025, 1, 30)
        end = datetime.date(2025, 2, 5)
        self.assertEqual(6, scaling.get_scenario_duration_days(start, end))


class TestGetPeriodDivisor(unittest.TestCase):
    def test_day(self):
        self.assertEqual(10.0, scaling.get_period_divisor("day", 10))

    def test_week(self):
        # 14 days = 2 weeks
        self.assertEqual(2.0, scaling.get_period_divisor("week", 14))

    def test_month(self):
        # ~30.44 days = ~1 month
        divisor = scaling.get_period_divisor("month", 30)
        self.assertAlmostEqual(30 / scaling.AVERAGE_DAYS_PER_MONTH, divisor)

    def test_year(self):
        # 365 days = 1 year
        self.assertEqual(1.0, scaling.get_period_divisor("year", 365))

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            scaling.get_period_divisor("invalid", 10)

    def test_zero_duration(self):
        with self.assertRaises(ValueError):
            scaling.get_period_divisor("day", 0)

    def test_negative_duration(self):
        with self.assertRaises(ValueError):
            scaling.get_period_divisor("day", -5)


class TestScaleValue(unittest.TestCase):
    def test_scale_to_day(self):
        # 100 containers over 10 days = 10 containers/day
        self.assertEqual(10.0, scaling.scale_value(100, 10, "day"))

    def test_scale_to_week(self):
        # 140 containers over 14 days = 70 containers/week
        self.assertEqual(70.0, scaling.scale_value(140, 14, "week"))

    def test_scale_to_month(self):
        # 304.375 containers over 30.4375 days (1 month) = 304.375 containers/month
        result = scaling.scale_value(304.375, 30, "month")
        # 30 days = 30/30.4375 months, so 304.375 / (30/30.4375) = 308.81...
        expected = 304.375 / (30 / scaling.AVERAGE_DAYS_PER_MONTH)
        self.assertAlmostEqual(expected, result, places=5)

    def test_scale_to_year(self):
        # 3650 containers over 365 days = 3650 containers/year
        self.assertEqual(3650.0, scaling.scale_value(3650, 365, "year"))


class TestGetPeriodLabel(unittest.TestCase):
    def test_day(self):
        self.assertEqual("daily", scaling.get_period_label("day"))

    def test_week(self):
        self.assertEqual("weekly", scaling.get_period_label("week"))

    def test_month(self):
        self.assertEqual("monthly", scaling.get_period_label("month"))

    def test_year(self):
        self.assertEqual("annual", scaling.get_period_label("year"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            scaling.get_period_label("invalid")


class TestGetPeriodUnitLabel(unittest.TestCase):
    def test_day(self):
        self.assertEqual("(daily)", scaling.get_period_unit_label("day"))

    def test_week(self):
        self.assertEqual("(weekly)", scaling.get_period_unit_label("week"))

    def test_month(self):
        self.assertEqual("(monthly)", scaling.get_period_unit_label("month"))

    def test_year(self):
        self.assertEqual("(annual)", scaling.get_period_unit_label("year"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            scaling.get_period_unit_label("invalid")


class TestValidPeriods(unittest.TestCase):
    def test_valid_periods(self):
        self.assertEqual(("day", "week", "month", "year"), scaling.VALID_PERIODS)

    def test_validate_period_with_custom_periods(self):
        periods = ("hour", "day")
        scaling.validate_period("hour", periods)
        with self.assertRaisesRegex(ValueError, "Invalid period 'year'"):
            scaling.validate_period("year", periods)

    def test_default_periods_reject_hour(self):
        with self.assertRaisesRegex(ValueError, "Invalid period 'hour'"):
            scaling.validate_period("hour")
