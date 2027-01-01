import datetime
import unittest

from conflowgen.tools.time_windows import (
    get_day_based_time_window,
    get_hour_based_range,
    get_hour_based_time_window,
    get_month_based_time_window,
    get_next_period,
    get_period_start,
    get_previous_period,
    get_week_based_date,
    get_week_based_range,
    get_week_based_time_window,
)


class TestGetHourBasedTimeWindow(unittest.TestCase):
    def test_exact_hour(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 15, 14, 0, 0), get_hour_based_time_window(point_in_time))

    def test_middle_of_hour(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 45)
        self.assertEqual(datetime.datetime(2025, 1, 15, 14, 0, 0), get_hour_based_time_window(point_in_time))

    def test_with_microseconds(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 45, 123456)
        self.assertEqual(datetime.datetime(2025, 1, 15, 14, 0, 0), get_hour_based_time_window(point_in_time))


class TestGetWeekBasedDate(unittest.TestCase):
    def test_monday(self):
        # 2025-01-13 is a Monday
        point_in_time = datetime.datetime(2025, 1, 13, 10, 0, 0)
        self.assertEqual(datetime.date(2025, 1, 13), get_week_based_date(point_in_time))

    def test_wednesday(self):
        # 2025-01-15 is a Wednesday; week starts Monday 2025-01-13
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(datetime.date(2025, 1, 13), get_week_based_date(point_in_time))

    def test_sunday(self):
        # 2025-01-19 is a Sunday; week starts Monday 2025-01-13
        point_in_time = datetime.datetime(2025, 1, 19, 23, 0, 0)
        self.assertEqual(datetime.date(2025, 1, 13), get_week_based_date(point_in_time))

    def test_year_boundary(self):
        # 2025-01-01 is a Wednesday; week starts Monday 2024-12-30
        point_in_time = datetime.datetime(2025, 1, 1, 10, 0, 0)
        self.assertEqual(datetime.date(2024, 12, 30), get_week_based_date(point_in_time))


class TestGetHourBasedRange(unittest.TestCase):
    def test_normal_range_include_end(self):
        result = get_hour_based_range(
            start=datetime.datetime(2022, 8, 15, 21),
            end=datetime.datetime(2022, 8, 16, 9),
            include_end=True,
        )
        self.assertEqual(
            [
                datetime.datetime(2022, 8, 15, 21),
                datetime.datetime(2022, 8, 15, 22),
                datetime.datetime(2022, 8, 15, 23),
                datetime.datetime(2022, 8, 16, 0),
                datetime.datetime(2022, 8, 16, 1),
                datetime.datetime(2022, 8, 16, 2),
                datetime.datetime(2022, 8, 16, 3),
                datetime.datetime(2022, 8, 16, 4),
                datetime.datetime(2022, 8, 16, 5),
                datetime.datetime(2022, 8, 16, 6),
                datetime.datetime(2022, 8, 16, 7),
                datetime.datetime(2022, 8, 16, 8),
                datetime.datetime(2022, 8, 16, 9),
            ],
            result,
        )

    def test_normal_range_exclude_end(self):
        result = get_hour_based_range(
            start=datetime.datetime(2022, 8, 15, 21),
            end=datetime.datetime(2022, 8, 16, 9),
            include_end=False,
        )
        self.assertEqual(
            [
                datetime.datetime(2022, 8, 15, 21),
                datetime.datetime(2022, 8, 15, 22),
                datetime.datetime(2022, 8, 15, 23),
                datetime.datetime(2022, 8, 16, 0),
                datetime.datetime(2022, 8, 16, 1),
                datetime.datetime(2022, 8, 16, 2),
                datetime.datetime(2022, 8, 16, 3),
                datetime.datetime(2022, 8, 16, 4),
                datetime.datetime(2022, 8, 16, 5),
                datetime.datetime(2022, 8, 16, 6),
                datetime.datetime(2022, 8, 16, 7),
                datetime.datetime(2022, 8, 16, 8),
            ],
            result,
        )

    def test_same_hour_include_end(self):
        result = get_hour_based_range(
            start=datetime.datetime(2022, 8, 15, 21),
            end=datetime.datetime(2022, 8, 15, 21),
            include_end=True,
        )
        self.assertEqual([datetime.datetime(2022, 8, 15, 21)], result)

    def test_same_hour_exclude_end(self):
        result = get_hour_based_range(
            start=datetime.datetime(2022, 8, 15, 21),
            end=datetime.datetime(2022, 8, 15, 21),
            include_end=False,
        )
        self.assertEqual(0, len(result))


class TestGetWeekBasedRange(unittest.TestCase):
    def test_single_week(self):
        start = datetime.date(2025, 1, 6)  # Monday
        end = datetime.date(2025, 1, 6)  # Monday
        result = get_week_based_range(start, end)
        self.assertEqual([datetime.date(2025, 1, 6)], result)

    def test_multiple_weeks(self):
        start = datetime.date(2025, 1, 6)  # Monday
        end = datetime.date(2025, 1, 20)  # Monday
        result = get_week_based_range(start, end)
        self.assertEqual(
            [
                datetime.date(2025, 1, 6),
                datetime.date(2025, 1, 13),
                datetime.date(2025, 1, 20),
            ],
            result,
        )

    def test_across_month_boundary(self):
        start = datetime.date(2025, 1, 27)  # Monday
        end = datetime.date(2025, 2, 10)  # Monday
        result = get_week_based_range(start, end)
        self.assertEqual(
            [
                datetime.date(2025, 1, 27),
                datetime.date(2025, 2, 3),
                datetime.date(2025, 2, 10),
            ],
            result,
        )


class TestGetDayBasedTimeWindow(unittest.TestCase):
    def test_midnight(self):
        point_in_time = datetime.datetime(2025, 1, 15, 0, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 15, 0, 0, 0), get_day_based_time_window(point_in_time))

    def test_middle_of_day(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 45)
        self.assertEqual(datetime.datetime(2025, 1, 15, 0, 0, 0), get_day_based_time_window(point_in_time))

    def test_end_of_day(self):
        point_in_time = datetime.datetime(2025, 1, 15, 23, 59, 59)
        self.assertEqual(datetime.datetime(2025, 1, 15, 0, 0, 0), get_day_based_time_window(point_in_time))

    def test_with_microseconds(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 45, 123456)
        self.assertEqual(datetime.datetime(2025, 1, 15, 0, 0, 0), get_day_based_time_window(point_in_time))


class TestGetWeekBasedTimeWindow(unittest.TestCase):
    def test_monday(self):
        # 2025-01-13 is a Monday
        point_in_time = datetime.datetime(2025, 1, 13, 10, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 13, 0, 0, 0), get_week_based_time_window(point_in_time))

    def test_wednesday(self):
        # 2025-01-15 is a Wednesday; week starts Monday 2025-01-13
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(datetime.datetime(2025, 1, 13, 0, 0, 0), get_week_based_time_window(point_in_time))

    def test_sunday(self):
        # 2025-01-19 is a Sunday; week starts Monday 2025-01-13
        point_in_time = datetime.datetime(2025, 1, 19, 23, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 13, 0, 0, 0), get_week_based_time_window(point_in_time))

    def test_sunday_is_last_day_of_week(self):
        # 2025-01-12 is a Sunday; week starts Monday 2025-01-06
        point_in_time = datetime.datetime(2025, 1, 12, 12, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 6, 0, 0, 0), get_week_based_time_window(point_in_time))

    def test_year_boundary(self):
        # 2025-01-01 is a Wednesday; week starts Monday 2024-12-30
        point_in_time = datetime.datetime(2025, 1, 1, 10, 0, 0)
        self.assertEqual(datetime.datetime(2024, 12, 30, 0, 0, 0), get_week_based_time_window(point_in_time))


class TestGetMonthBasedTimeWindow(unittest.TestCase):
    def test_first_of_month(self):
        point_in_time = datetime.datetime(2025, 1, 1, 0, 0, 0)
        self.assertEqual(datetime.datetime(2025, 1, 1, 0, 0, 0), get_month_based_time_window(point_in_time))

    def test_middle_of_month(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(datetime.datetime(2025, 1, 1, 0, 0, 0), get_month_based_time_window(point_in_time))

    def test_end_of_month(self):
        point_in_time = datetime.datetime(2025, 1, 31, 23, 59, 59)
        self.assertEqual(datetime.datetime(2025, 1, 1, 0, 0, 0), get_month_based_time_window(point_in_time))

    def test_february(self):
        point_in_time = datetime.datetime(2025, 2, 14, 10, 0, 0)
        self.assertEqual(datetime.datetime(2025, 2, 1, 0, 0, 0), get_month_based_time_window(point_in_time))

    def test_december(self):
        point_in_time = datetime.datetime(2025, 12, 25, 10, 0, 0)
        self.assertEqual(datetime.datetime(2025, 12, 1, 0, 0, 0), get_month_based_time_window(point_in_time))


class TestGetPeriodStart(unittest.TestCase):
    def test_day_period(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 0, 0, 0),
            get_period_start("day", point_in_time),
        )

    def test_week_period(self):
        # 2025-01-15 is a Wednesday; week starts Monday 2025-01-13
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 13, 0, 0, 0),
            get_period_start("week", point_in_time),
        )

    def test_month_period(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 1, 0, 0, 0),
            get_period_start("month", point_in_time),
        )

    def test_invalid_period(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        with self.assertRaises(ValueError):
            get_period_start("year", point_in_time)

    def test_invalid_period_empty_string(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 0)
        with self.assertRaises(ValueError):
            get_period_start("", point_in_time)


class TestGetNextPeriod(unittest.TestCase):
    def test_next_day(self):
        period_start = datetime.datetime(2025, 1, 15, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 16, 0, 0, 0),
            get_next_period("day", period_start),
        )

    def test_next_day_year_boundary(self):
        period_start = datetime.datetime(2025, 12, 31, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2026, 1, 1, 0, 0, 0),
            get_next_period("day", period_start),
        )

    def test_next_week(self):
        period_start = datetime.datetime(2025, 1, 13, 0, 0, 0)  # Monday
        self.assertEqual(
            datetime.datetime(2025, 1, 20, 0, 0, 0),
            get_next_period("week", period_start),
        )

    def test_next_month(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 2, 1, 0, 0, 0),
            get_next_period("month", period_start),
        )

    def test_next_month_december(self):
        period_start = datetime.datetime(2025, 12, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2026, 1, 1, 0, 0, 0),
            get_next_period("month", period_start),
        )

    def test_next_month_february(self):
        period_start = datetime.datetime(2025, 2, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 3, 1, 0, 0, 0),
            get_next_period("month", period_start),
        )

    def test_invalid_period(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        with self.assertRaises(ValueError):
            get_next_period("year", period_start)

    def test_invalid_period_empty_string(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        with self.assertRaises(ValueError):
            get_next_period("", period_start)


class TestGetPreviousPeriodRoundTrip(unittest.TestCase):
    def test_previous_period_round_trips_at_year_boundary(self):
        start = datetime.datetime(2025, 1, 1)
        for period, expected in (
            ("hour", datetime.datetime(2024, 12, 31, 23)),
            ("day", datetime.datetime(2024, 12, 31)),
            ("week", datetime.datetime(2024, 12, 23)),
            ("month", datetime.datetime(2024, 12, 1)),
        ):
            with self.subTest(period=period):
                period_start = get_period_start(period, start)
                self.assertEqual(get_previous_period(period, period_start), expected)
                self.assertEqual(get_next_period(period, expected), period_start)

    def test_hour_period_start(self):
        self.assertEqual(
            get_period_start("hour", datetime.datetime(2025, 1, 1, 3, 42)),
            datetime.datetime(2025, 1, 1, 3),
        )

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            get_previous_period("year", datetime.datetime(2025, 1, 1))


class TestPeriodIteration(unittest.TestCase):
    """Test that iterating through periods produces correct sequences."""

    def test_iterate_days(self):
        start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        periods = [start]
        for _ in range(3):
            periods.append(get_next_period("day", periods[-1]))
        self.assertEqual(
            [
                datetime.datetime(2025, 1, 1, 0, 0, 0),
                datetime.datetime(2025, 1, 2, 0, 0, 0),
                datetime.datetime(2025, 1, 3, 0, 0, 0),
                datetime.datetime(2025, 1, 4, 0, 0, 0),
            ],
            periods,
        )

    def test_iterate_weeks(self):
        start = datetime.datetime(2025, 1, 6, 0, 0, 0)  # Monday
        periods = [start]
        for _ in range(2):
            periods.append(get_next_period("week", periods[-1]))
        self.assertEqual(
            [
                datetime.datetime(2025, 1, 6, 0, 0, 0),
                datetime.datetime(2025, 1, 13, 0, 0, 0),
                datetime.datetime(2025, 1, 20, 0, 0, 0),
            ],
            periods,
        )

    def test_iterate_months(self):
        start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        periods = [start]
        for _ in range(3):
            periods.append(get_next_period("month", periods[-1]))
        self.assertEqual(
            [
                datetime.datetime(2025, 1, 1, 0, 0, 0),
                datetime.datetime(2025, 2, 1, 0, 0, 0),
                datetime.datetime(2025, 3, 1, 0, 0, 0),
                datetime.datetime(2025, 4, 1, 0, 0, 0),
            ],
            periods,
        )

    def test_iterate_months_across_year(self):
        start = datetime.datetime(2025, 11, 1, 0, 0, 0)
        periods = [start]
        for _ in range(3):
            periods.append(get_next_period("month", periods[-1]))
        self.assertEqual(
            [
                datetime.datetime(2025, 11, 1, 0, 0, 0),
                datetime.datetime(2025, 12, 1, 0, 0, 0),
                datetime.datetime(2026, 1, 1, 0, 0, 0),
                datetime.datetime(2026, 2, 1, 0, 0, 0),
            ],
            periods,
        )


class TestGetPeriodStartHour(unittest.TestCase):
    def test_hour_period(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 30, 45)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 14, 0, 0),
            get_period_start("hour", point_in_time),
        )

    def test_hour_period_exact(self):
        point_in_time = datetime.datetime(2025, 1, 15, 14, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 14, 0, 0),
            get_period_start("hour", point_in_time),
        )


class TestGetNextPeriodHour(unittest.TestCase):
    def test_next_hour(self):
        period_start = datetime.datetime(2025, 1, 15, 14, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 15, 0, 0),
            get_next_period("hour", period_start),
        )

    def test_next_hour_day_boundary(self):
        period_start = datetime.datetime(2025, 1, 15, 23, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 16, 0, 0, 0),
            get_next_period("hour", period_start),
        )


class TestGetPreviousPeriod(unittest.TestCase):
    def test_previous_hour(self):
        period_start = datetime.datetime(2025, 1, 15, 14, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 13, 0, 0),
            get_previous_period("hour", period_start),
        )

    def test_previous_hour_day_boundary(self):
        period_start = datetime.datetime(2025, 1, 16, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 15, 23, 0, 0),
            get_previous_period("hour", period_start),
        )

    def test_previous_day(self):
        period_start = datetime.datetime(2025, 1, 15, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 14, 0, 0, 0),
            get_previous_period("day", period_start),
        )

    def test_previous_day_year_boundary(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2024, 12, 31, 0, 0, 0),
            get_previous_period("day", period_start),
        )

    def test_previous_week(self):
        period_start = datetime.datetime(2025, 1, 13, 0, 0, 0)  # Monday
        self.assertEqual(
            datetime.datetime(2025, 1, 6, 0, 0, 0),
            get_previous_period("week", period_start),
        )

    def test_previous_month(self):
        period_start = datetime.datetime(2025, 2, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2025, 1, 1, 0, 0, 0),
            get_previous_period("month", period_start),
        )

    def test_previous_month_january(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        self.assertEqual(
            datetime.datetime(2024, 12, 1, 0, 0, 0),
            get_previous_period("month", period_start),
        )

    def test_invalid_period(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        with self.assertRaises(ValueError):
            get_previous_period("year", period_start)

    def test_invalid_period_empty_string(self):
        period_start = datetime.datetime(2025, 1, 1, 0, 0, 0)
        with self.assertRaises(ValueError):
            get_previous_period("", period_start)
