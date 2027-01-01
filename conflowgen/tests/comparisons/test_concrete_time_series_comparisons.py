import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from conflowgen.comparisons import (
    QuaySideThroughputComparison,
    RailGateThroughputComparison,
    TruckGateThroughputComparison,
    YardCapacityComparison,
    YardThroughputComparison,
)


class TestConcreteTimeSeriesComparisons(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_quay_side_forwards_period_and_direction_consistently(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda period, direction: {self.day: 10.0},
        )
        with patch(
            "conflowgen.comparisons.time_series_comparisons.QuaySideThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 12.0},
        ) as analysis:
            result = QuaySideThroughputComparison(
                preview, direction="inbound", period="week"
            ).get_comparison()
        self.assertEqual(result.preview.loc[self.day], 10.0)
        self.assertEqual(result.analysis.loc[self.day], 12.0)
        self.assertEqual(result.difference.loc[self.day], 2.0)
        analysis.assert_called_once_with(
            inbound=True, outbound=False,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            period="week"
        )

    def test_rail_gate_selects_inbound_only_and_converts_dates(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_daily_teu_over_time=lambda: {
                self.day.date(): SimpleNamespace(inbound=18.0, outbound=7.0)
            }
        )
        with patch(
            "conflowgen.comparisons.time_series_comparisons.RailGateThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 16.0},
        ) as analysis:
            result = RailGateThroughputComparison(
                preview, inbound=True, outbound=False
            ).get_comparison()
        analysis.assert_called_once_with(
            inbound=True,
            outbound=False,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
        )
        self.assertEqual(result.preview.loc[self.day], 18.0)
        self.assertEqual(result.analysis.loc[self.day], 16.0)
        self.assertEqual(result.difference.loc[self.day], -2.0)

    def test_rail_gate_rejects_both_directions_disabled(self):
        with self.assertRaises(ValueError):
            RailGateThroughputComparison(None, inbound=False, outbound=False)

    def test_truck_gate_uses_preview_horizon_and_week_hour_buckets(self):
        preview = SimpleNamespace(
            start_date=datetime.date(2025, 1, 6),
            end_date=datetime.date(2025, 1, 19),
            get_weekly_truck_arrivals=lambda inbound, outbound: {0: 8, 24: 4},
        )
        monday = datetime.datetime(2025, 1, 6, 0)
        next_monday = datetime.datetime(2025, 1, 13, 0)
        with patch(
            "conflowgen.comparisons.time_series_comparisons.TruckGateThroughputAnalysis.get_throughput_over_time",
            return_value={
                monday: 10,
                datetime.datetime(2025, 1, 7, 0): 0,
                next_monday: 14,
                datetime.datetime(2025, 1, 14, 0): 0,
            },
        ) as analysis:
            result = TruckGateThroughputComparison(preview).get_comparison()
        analysis.assert_called_once_with(
            inbound=True,
            outbound=True,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 19, 23, 59, 59, 999999),
        )
        self.assertEqual(result.analysis.loc[0], 12.0)
        self.assertEqual(result.difference.loc[0], 4.0)
        self.assertEqual(result.analysis.loc[24], 0.0)

    def test_yard_capacity_compares_teu_series_with_same_filters(self):
        preview = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda storage_requirement, smoothen_peaks:
                SimpleNamespace(teu={self.day: 30.0})
        )
        analysis_object = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda storage_requirement, smoothen_peaks:
                SimpleNamespace(teu={self.day: 27.5})
        )
        result = YardCapacityComparison(
            preview, analysis_object, storage_requirement="empty", smoothen_peaks=False
        ).get_comparison()
        self.assertEqual(result.preview.loc[self.day], 30.0)
        self.assertEqual(result.analysis.loc[self.day], 27.5)
        self.assertEqual(result.difference.loc[self.day], -2.5)

    def test_yard_throughput_forwards_period_and_flow_direction(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda direction, period: {self.day: 5.0},
        )
        with patch(
            "conflowgen.comparisons.time_series_comparisons.YardThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 8.0},
        ) as analysis:
            result = YardThroughputComparison(
                preview, direction="outbound", period="month", flow_direction="export"
            ).get_comparison()
        analysis.assert_called_once_with(
            direction="outbound",
            period="month",
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            flow_direction="export",
        )
        self.assertEqual(result.difference.loc[self.day], 3.0)


if __name__ == "__main__":
    unittest.main()
