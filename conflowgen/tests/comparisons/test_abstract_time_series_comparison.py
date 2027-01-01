import unittest
import datetime

import numpy as np

from conflowgen.comparisons import AbstractTimeSeriesComparison


class TestAbstractTimeSeriesComparison(unittest.TestCase):
    def test_aligns_sorted_union_without_changing_values(self):
        first = datetime.datetime(2025, 1, 2)
        second = datetime.datetime(2025, 1, 1)
        comparison = AbstractTimeSeriesComparison(
            {first: 12, second: 5},
            {first: 9, datetime.datetime(2025, 1, 3): 20},
        ).get_comparison()
        self.assertEqual(list(comparison.index), [second, first, datetime.datetime(2025, 1, 3)])
        self.assertEqual(comparison.preview.loc[first], 12)
        self.assertEqual(comparison.analysis.loc[first], 9)
        self.assertEqual(comparison.difference.loc[first], -3)

    def test_missing_buckets_remain_nan_and_difference_is_nan(self):
        comparison = AbstractTimeSeriesComparison(
            {1: 2}, {2: 7}
        ).get_comparison()
        self.assertTrue(np.isnan(comparison.preview.loc[2]))
        self.assertTrue(np.isnan(comparison.analysis.loc[1]))
        self.assertTrue(np.isnan(comparison.difference.loc[1]))
        self.assertTrue(np.isnan(comparison.difference.loc[2]))

    def test_empty_series(self):
        comparison = AbstractTimeSeriesComparison({}, {}).get_comparison()
        self.assertTrue(comparison.preview.empty)
        self.assertTrue(comparison.analysis.empty)
        self.assertTrue(comparison.difference.empty)

    def test_rejects_non_mapping_data(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison([1, 2], {}).get_comparison()

    def test_rejects_non_numeric_values(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison({1: "not a number"}, {}).get_comparison()

    def test_rejects_mixed_incompatible_time_key_types(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison(
                {datetime.datetime(2025, 1, 1): 1}, {1: 2}
            ).get_comparison()

    def test_rejects_duplicate_keys_from_custom_mapping(self):
        class DuplicateMapping(dict):
            def items(self):
                return [(1, 2), (1, 3)]

        with self.assertRaises(ValueError):
            AbstractTimeSeriesComparison(DuplicateMapping(), {}).get_comparison()


class TestConcreteComparisons(unittest.TestCase):
    def test_truck_gate_compares_calendar_timestamps(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from conflowgen.comparisons import TruckGateThroughputComparison

        preview = SimpleNamespace(
            start_date=datetime.date(2025, 1, 6),
            end_date=datetime.date(2025, 1, 19),
            get_truck_arrivals_over_time=lambda inbound, outbound: {
                datetime.datetime(2025, 1, 6, 0): 8,
                datetime.datetime(2025, 1, 6, 1): 4,
            },
        )
        monday = datetime.datetime(2025, 1, 6, 0)
        tuesday = datetime.datetime(2025, 1, 7, 0)
        with patch(
            "conflowgen.comparisons.time_series_comparisons.TruckGateThroughputAnalysis.get_throughput_over_time",
            return_value={monday: 10, tuesday: 6},
        ):
            data = TruckGateThroughputComparison(preview).get_comparison()
        self.assertEqual(list(data.index), [monday, monday + datetime.timedelta(hours=1), tuesday])
        self.assertEqual(data.preview.loc[monday], 8)
        self.assertEqual(data.analysis.loc[monday], 10)
        self.assertEqual(data.difference.loc[monday], 2)
        self.assertTrue(np.isnan(data.preview.loc[tuesday]))

    def test_quay_comparison_rejects_hour_period(self):
        from conflowgen.comparisons import QuaySideThroughputComparison
        with self.assertRaises(ValueError):
            QuaySideThroughputComparison(None, period="hour")


class TestComparisonReport(unittest.TestCase):
    def test_report_creates_two_axes_and_text(self):
        from conflowgen.comparisons import YardThroughputComparisonReport
        report = YardThroughputComparisonReport(
            AbstractTimeSeriesComparison({1: 4, 2: 6}, {1: 5, 2: 3})
        )
        self.assertIn("2 comparable", report.get_report_as_text())
        figure = report.get_report_as_graph()
        self.assertEqual(len(figure.axes), 2)
        self.assertEqual(list(figure.axes[1].lines[0].get_ydata()), [1.0, -3.0])
        import matplotlib.pyplot as plt
        plt.close(figure)
