import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from conflowgen.comparisons.yard_throughput_comparison import YardThroughputComparison


class TestYardThroughputComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_yard_throughput_forwards_period_and_flow_direction(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda **kwargs: {self.day: 5.0},
            _get_throughput_over_time=lambda **kwargs: {self.day: 5.0},
        )
        with patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 8.0},
        ) as analysis:
            result = YardThroughputComparison(
                preview, direction="outbound", period="month", flow_direction="export"
            ).get_comparison()
        analysis.assert_any_call(
            direction="outbound",
            period="month",
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            flow_direction="export",
        )
        self.assertEqual(result.difference.loc[self.day], 3.0)

    def test_both_directions_sum_analysis_by_period(self):
        next_day = self.day + datetime.timedelta(days=1)
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=next_day.date(),
            get_throughput_over_time=lambda **kwargs: {self.day: 5.0},
            _get_throughput_over_time=lambda **kwargs: {self.day: 5.0},
        )
        with patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            side_effect=[
                {self.day: 3, next_day: 0}, {self.day: 2, next_day: 4},
                {self.day: 3, next_day: 0}, {self.day: 2, next_day: 4},
            ],
        ) as analysis:
            result = YardThroughputComparison(preview).get_comparison()

        self.assertEqual([call.kwargs["direction"] for call in analysis.call_args_list],
                         ["inbound", "outbound", "inbound", "outbound"])
        self.assertEqual(result.analysis.loc[self.day], 5)
        self.assertEqual(result.analysis.loc[next_day], 4)

    def test_preview_has_a_preceding_period_with_calculated_value(self):
        for period, first, previous, earlier in (
            ("day", datetime.datetime(2025, 1, 6), datetime.datetime(2025, 1, 5), datetime.datetime(2025, 1, 4)),
            ("week", datetime.datetime(2025, 1, 6), datetime.datetime(2024, 12, 30), datetime.datetime(2024, 12, 23)),
            ("month", datetime.datetime(2025, 1, 1), datetime.datetime(2024, 12, 1), datetime.datetime(2024, 11, 1)),
        ):
            for preceding_value in (0, 3):
                with self.subTest(period=period, preceding_value=preceding_value):
                    preview = SimpleNamespace(
                        start_date=first.date(),
                        end_date=first.date(),
                        get_throughput_over_time=Mock(return_value={first: 5.0}),
                        _get_throughput_over_time=Mock(return_value={previous: preceding_value, first: 5.0}),
                    )
                    with patch(
                        "conflowgen.comparisons.yard_throughput_comparison."
                        "YardThroughputAnalysis.get_throughput_over_time",
                        return_value={earlier: 0, previous: 2, first: 4},
                    ):
                        result = YardThroughputComparison(preview, direction="inbound", period=period).get_comparison()

                    self.assertEqual(result.preview.loc[previous], preceding_value)
                    self.assertEqual(result.preview.loc[first], 5.0)

    def test_comparison_extends_both_series_to_common_start_and_end(self):
        days = [self.day + datetime.timedelta(days=day) for day in range(7)]
        for shorter in ("preview", "analysis"):
            with self.subTest(shorter=shorter):
                full_preview = dict(zip(days, (8, 7, 6, 5, 4, 3, 2)))
                full_analysis = dict(zip(days, (1, 2, 3, 4, 5, 6, 7)))
                preview_data = full_preview if shorter == "analysis" else {
                    day: full_preview[day] for day in days[2:5]
                }
                analysis_data = full_analysis if shorter == "preview" else {
                    day: full_analysis[day] for day in days[2:5]
                }
                preview = SimpleNamespace(
                    start_date=days[0].date(),
                    end_date=days[-1].date(),
                    get_throughput_over_time=Mock(return_value=preview_data),
                    _get_throughput_over_time=Mock(return_value=full_preview),
                )
                with patch(
                    "conflowgen.comparisons.yard_throughput_comparison."
                    "YardThroughputAnalysis.get_throughput_over_time",
                    side_effect=[analysis_data, full_analysis],
                ):
                    result = YardThroughputComparison(preview, direction="inbound").get_comparison()

                self.assertEqual(result.preview.first_valid_index(), result.analysis.first_valid_index())
                self.assertEqual(result.preview.last_valid_index(), result.analysis.last_valid_index())
                self.assertFalse(result.preview.isna().any())
                self.assertFalse(result.analysis.isna().any())
                for day in days:
                    self.assertEqual(result.preview.loc[day], full_preview[day])
                    self.assertEqual(result.analysis.loc[day], full_analysis[day])

    def test_default_direction_combines_inbound_and_outbound(self):
        next_day = self.day + datetime.timedelta(days=1)
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=next_day.date(),
            get_throughput_over_time=lambda **kwargs: {self.day: 5.0, next_day: 4.0},
            _get_throughput_over_time=lambda **kwargs: {self.day: 5.0, next_day: 4.0},
        )
        with patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            side_effect=[
                {self.day: 3, next_day: 0}, {self.day: 2, next_day: 5},
                {self.day: 3, next_day: 0}, {self.day: 2, next_day: 5},
            ],
        ) as analysis:
            result = YardThroughputComparison(preview).get_comparison()

        parameters = {
            "period": "day",
            "start_date": self.day,
            "end_date": next_day.replace(hour=23, minute=59, second=59, microsecond=999999),
            "flow_direction": "all",
        }
        self.assertEqual(analysis.call_args_list[:2], [
            call(direction="inbound", **parameters),
            call(direction="outbound", **parameters),
        ])
        self.assertEqual(result.analysis.loc[[self.day, next_day]].to_dict(), {self.day: 5.0, next_day: 5.0})
        self.assertEqual(result.difference.loc[[self.day, next_day]].to_dict(), {self.day: 0.0, next_day: 1.0})

    def test_default_both_directions_combines_inbound_and_outbound(self):
        next_day = self.day + datetime.timedelta(days=1)
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=next_day.date(),
            get_throughput_over_time=lambda **kwargs: {self.day: 5.0, next_day: 4.0},
            _get_throughput_over_time=lambda **kwargs: {self.day: 5.0, next_day: 4.0},
        )
        with patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            side_effect=[
                {self.day: 3, next_day: 2}, {self.day: 4, next_day: 1},
                {self.day: 3, next_day: 2}, {self.day: 4, next_day: 1},
            ],
        ) as analysis:
            result = YardThroughputComparison(preview).get_comparison()
        parameters = {
            "period": "day",
            "start_date": self.day,
            "end_date": datetime.datetime.combine(next_day.date(), datetime.time.max),
            "flow_direction": "all",
        }
        self.assertEqual(analysis.call_args_list[:2], [
            call(direction="inbound", **parameters),
            call(direction="outbound", **parameters),
        ])
        self.assertEqual(result.analysis.loc[[self.day, next_day]].to_dict(), {self.day: 7.0, next_day: 3.0})
        self.assertEqual(result.difference.loc[[self.day, next_day]].to_dict(), {self.day: 2.0, next_day: -1.0})
